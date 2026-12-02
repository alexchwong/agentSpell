"""Browser workbench: a standard-library localhost UI over the same runner.

    agentspell ui [--port 0] [--workdir ./agentspell-ui] [--open]

Binds to 127.0.0.1 only. Every API call needs the session token printed in the URL, and the
Host header must be loopback (protects against cross-site requests and DNS rebinding).
API keys come from the environment (``OPENROUTER_API_KEY``) or an optional per-session field
held in memory only; reports and job files never contain them.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from ._util import read_limited, sanitise_error, write_json
from ._version import __version__
from .agent import Agent
from .documents import Document
from .engine import Limits
from .errors import AgentSpellError
from .paths import example_path, resource_root
from .skills import load_skill, load_skills, WorkerSkill
from .selfroute import SELF_LIMITS

MAX_BODY = 8 * 1024 * 1024
_SAFE = re.compile(r"[^A-Za-z0-9._ ()\[\]-]")


def _safe_name(name: str) -> str:
    base = Path(str(name)).name.strip()
    base = _SAFE.sub("_", base)[:120].strip(" .")
    if not base:
        raise ValueError("invalid file name")
    return base


class RunHandle:
    def __init__(self, key: str, route: str, job_dir: Path, summary: dict):
        self.key, self.route, self.job_dir, self.summary = key, route, job_dir, summary
        self.events: list[dict] = []
        self.result = None
        self.error: dict | None = None
        self.stop = None
        self.thread: threading.Thread | None = None
        self.lock = threading.Lock()

    def on_event(self, ev: dict) -> None:
        with self.lock:
            self.events.append(ev)


class Workbench:
    def __init__(self, workdir: Path):
        self.workdir = Path(workdir).resolve()
        for d in ("agents", "skills", "evidence", "jobs"):
            (self.workdir / d).mkdir(parents=True, exist_ok=True)
        self.runs: dict[str, RunHandle] = {}
        self.session_keys: dict[str, str] = {}
        self.token = secrets.token_urlsafe(18)

    # library ------------------------------------------------------------------------------
    def agent_paths(self) -> dict[str, Path]:
        out = {"pkg:generic": resource_root() / "agents" / "generic" / "AGENT.md",
               "pkg:reviewer": example_path("reviewer/AGENT.md")}
        for p in sorted((self.workdir / "agents").glob("*.md")):
            out[f"up:{p.name}"] = p
        return out

    def skill_paths(self) -> dict[str, Path]:
        out = {"pkg:quote-evidence": example_path("skills/quote-evidence/SKILL.md")}
        for p in sorted((self.workdir / "skills").glob("*/SKILL.md")):
            out[f"up:{p.parent.name}"] = p
        return out

    def evidence_paths(self) -> dict[str, Path]:
        return {p.name: p for p in sorted((self.workdir / "evidence").iterdir()) if p.is_file()}

    def state(self) -> dict:
        agents, skills = [], []
        for k, p in self.agent_paths().items():
            try:
                a = Agent.load(p)
                agents.append({"id": k, "agent_id": a.id, "revision": a.revision, "description": a.description,
                               "requested": list(a.requested), "text": p.read_text(encoding="utf-8")})
            except AgentSpellError as e:
                agents.append({"id": k, "error": str(e)})
        for k, p in self.skill_paths().items():
            try:
                s = load_skill(p)
                skills.append({"id": k, "name": s.name, "description": s.description,
                               "requires": list(s.required_capabilities), "sha256": s.digest})
            except AgentSpellError as e:
                skills.append({"id": k, "error": str(e)})
        evidence = [{"id": k, "chars": len(p.read_text(encoding="utf-8", errors="replace"))}
                    for k, p in self.evidence_paths().items()]
        runs = [{"key": h.key, "route": h.route, "status": self._status(h), "task": h.summary.get("task", "")[:80]}
                for h in reversed(list(self.runs.values()))]
        return {"version": __version__, "workdir": str(self.workdir), "agents": agents, "skills": skills,
                "evidence": evidence, "builtin_tools": ["read_excerpt"], "runs": runs,
                "openrouter_key_in_env": bool(os.environ.get("OPENROUTER_API_KEY", "").strip()),
                "session_key_set": bool(self.session_keys.get("openrouter"))}

    def upload(self, body: dict) -> dict:
        kind, name, text = body.get("kind"), body.get("name"), body.get("text")
        if not isinstance(text, str) or not isinstance(name, str):
            raise ValueError("upload needs name and text")
        raw = text.encode("utf-8")
        if kind == "agent":
            a = Agent.from_bytes(raw, label=name)
            p = self.workdir / "agents" / (_safe_name(name) if name.endswith(".md") else _safe_name(name) + ".md")
            if p.exists():
                raise ValueError(f"an uploaded agent named {p.name} already exists; delete it first")
            p.write_bytes(raw)
            return {"id": f"up:{p.name}", "agent_id": a.id}
        if kind == "skill":
            s = WorkerSkill.from_bytes(raw, label=name)   # loose attachment: staged under its validated name
            p = self.workdir / "skills" / s.name / "SKILL.md"
            if p.exists() or s.name == "quote-evidence":
                raise ValueError(f"a skill named {s.name!r} already exists; delete it first")
            p.parent.mkdir(parents=True)
            p.write_bytes(raw)
            return {"id": f"up:{s.name}", "name": s.name}
        if kind == "evidence":
            Document(name, text)  # label rules
            if raw[:5] == b"%PDF-" or "\x00" in text[:4096]:
                raise ValueError("binary file: convert PDFs to UTF-8 text first")
            p = self.workdir / "evidence" / _safe_name(name)
            if p.name != name:
                raise ValueError(f"evidence name {name!r} contains characters not allowed in a file name here")
            if p.exists():
                raise ValueError(f"evidence {name!r} already exists; delete it first")
            p.write_bytes(raw)
            return {"id": p.name}
        raise ValueError("kind must be agent, skill or evidence")

    def delete(self, body: dict) -> dict:
        kind, ident = body.get("kind"), str(body.get("id", ""))
        if kind == "agent" and ident.startswith("up:"):
            p = self.agent_paths().get(ident)
        elif kind == "skill" and ident.startswith("up:"):
            p = self.skill_paths().get(ident)
        elif kind == "evidence":
            p = self.evidence_paths().get(ident)
        else:
            raise ValueError("only uploaded items can be deleted")
        if p is None:
            raise ValueError("not found")
        p.unlink()
        if kind == "skill":
            p.parent.rmdir()
        return {"deleted": ident}

    # configuration -> runner inputs (same loader and preflight as Python and the CLI) -----
    def _agent(self, cfg: dict) -> Agent:
        path = self.agent_paths().get(cfg.get("agent"))
        if path is None:
            raise ValueError("select an agent")
        text = cfg.get("agent_text")
        original = read_limited(path)
        if text is None or text.encode("utf-8") == original:
            return Agent.load(path)
        return Agent.from_text(text, label=f"{path} (edited in workbench)")

    def _inputs(self, cfg: dict):
        agent = self._agent(cfg)
        sp = self.skill_paths()
        skills = []
        for sid in cfg.get("skills") or []:
            if sid not in sp:
                raise ValueError(f"unknown skill {sid!r}")
            skills.append(sp[sid])
        ep = self.evidence_paths()
        docs = []
        for ev in cfg.get("evidence") or []:
            p = ep.get(ev.get("id"))
            if p is None:
                raise ValueError(f"unknown evidence {ev.get('id')!r}")
            docs.append(Document(p.name, p.read_text(encoding="utf-8"), bool(ev.get("inline", False))))
        task = cfg.get("task") or ""
        tools = [t for t in cfg.get("tools") or [] if t]
        bad = set(tools) - {"read_excerpt"}
        if bad:
            raise ValueError(f"unknown tools {sorted(bad)}")
        output = None
        if cfg.get("output_schema"):
            output = {"type": "json", "schema": json.loads(cfg["output_schema"])}
        lim = cfg.get("limits") or {}
        base = (SELF_LIMITS if cfg.get("route") == "self" else Limits()).to_dict()
        for k in base:
            if lim.get(k) not in (None, ""):
                base[k] = type(base[k])(lim[k])
        return agent, skills, docs, task, tools, output, Limits(**base)

    def _binding(self, cfg: dict):
        from modelspell import Endpoint
        from .api_route import model
        m = cfg.get("model") or {}
        kind = m.get("endpoint") or "openrouter"
        key = self.session_keys.get(kind)
        ep = Endpoint(kind, base_url=m.get("base_url") or None, api_key=key or None)
        settings = {}
        if m.get("max_tokens"):
            settings["max_tokens"] = int(m["max_tokens"])
        if m.get("reasoning"):
            settings["reasoning"] = m["reasoning"]
        if m.get("temperature") not in (None, ""):
            settings["temperature"] = float(m["temperature"])
        if m.get("provider"):
            settings["provider"] = {"order": [m["provider"]], "allow_fallbacks": False}
        if not m.get("model"):
            raise ValueError("choose a model")
        return model(ep, m["model"], local=bool(m.get("local")),
                     rate_limit_retries=int(m.get("rate_limit_retries") or 0), **settings)

    def preflight(self, cfg: dict) -> dict:
        from .capabilities import excerpt_reader
        from .prepare import prepare
        agent, skills, docs, task, tools, output, limits = self._inputs(cfg)
        caps = [excerpt_reader(docs)] if "read_excerpt" in tools else []
        spec = prepare(agent, task or "(task not set)", route=cfg.get("route") or "modelspell", context=docs,
                       capabilities=caps, skills=skills, output=output, limits=limits,
                       local_only=bool(cfg.get("local_only")))
        out = spec.summary()
        out["instructions"] = spec.instructions()
        if not task.strip():
            out["warnings"] = ["task is empty"]
        if cfg.get("route") != "self":
            b = self._binding(cfg)
            if cfg.get("local_only") and (not b.local or b.endpoint.kind == "openrouter"):
                out.setdefault("warnings", []).append("local only: this binding is not declared local; Run will refuse it")
        return out

    # runs ---------------------------------------------------------------------------------
    def start(self, cfg: dict) -> dict:
        agent, skills, docs, task, tools, output, limits = self._inputs(cfg)
        key = uuid.uuid4().hex[:12]
        job_dir = self.workdir / "jobs" / key
        summary = {"task": task, "route": cfg.get("route"), "local_only": bool(cfg.get("local_only")),
                   "host": cfg.get("host") or None, "config": {k: v for k, v in cfg.items() if k != "agent_text"}}
        if cfg.get("route") == "self":
            from .selfroute import start_self
            ex = start_self(agent, task, job_dir=job_dir, context=docs, grant=tools, skills=skills, output=output,
                            limits=limits, local_only=bool(cfg.get("local_only")),
                            host=cfg.get("host") or "workbench operator")
            h = RunHandle(key, "self", job_dir, summary)
            self.runs[key] = h
            return {"key": key, "run_id": ex.run_id}
        from .api_route import StopHandle, run
        from .capabilities import excerpt_reader
        binding = self._binding(cfg)
        caps = [excerpt_reader(docs)] if "read_excerpt" in tools else []
        h = RunHandle(key, "modelspell", job_dir, summary)
        h.stop = StopHandle()

        def work():
            try:
                h.result = run(agent, task, model=binding, context=docs, capabilities=caps, skills=skills,
                               output=output, limits=limits, local_only=bool(cfg.get("local_only")),
                               stop=h.stop, job_dir=job_dir, on_event=h.on_event)
            except Exception as e:  # preflight or unexpected: shown as the actual error
                h.error = {"kind": type(e).__name__, "message": sanitise_error(e, 2000)}

        h.thread = threading.Thread(target=work, daemon=True)
        self.runs[key] = h
        h.thread.start()
        return {"key": key}

    def _status(self, h: RunHandle) -> str:
        if h.route == "self":
            from .selfroute import peek_self
            try:
                return peek_self(h.job_dir)["status"]
            except Exception:
                return "unknown"
        if h.error:
            return "error"
        return h.result.status if h.result else "running"

    def view(self, key: str) -> dict:
        h = self.runs.get(key)
        if h is None:
            raise ValueError("unknown run")
        out = {"key": key, "route": h.route, "summary": h.summary, "status": self._status(h)}
        if h.route == "self":
            from .selfroute import peek_self
            out["self"] = peek_self(h.job_dir)
            if "result" in out["self"]:
                out["result"] = out["self"].pop("result")
        else:
            with h.lock:
                out["events"] = list(h.events)
            if h.error:
                out["error"] = h.error
            if h.result is not None:
                out["result"] = h.result.to_dict()
        return out

    def stop(self, key: str) -> dict:
        h = self.runs.get(key)
        if h is None:
            raise ValueError("unknown run")
        if h.route == "self":
            from .selfroute import stop_self
            return stop_self(h.job_dir).to_dict()
        h.stop.stop()
        return {"stopping": True}

    def advance(self, key: str, reply: str) -> dict:
        from .selfroute import advance_self
        h = self.runs.get(key)
        if h is None or h.route != "self":
            raise ValueError("not a self run")
        return advance_self(h.job_dir, reply).to_dict()

    def report(self, key: str) -> dict:
        v = self.view(key)
        rep = {"format": "agentspell.workbench_report/1", "agentspell": __version__, **v}
        res = v.get("result")
        if res and res.get("text"):
            from .audit import audit, evidence_from
            jd = self.runs[key].job_dir
            rep["quote_audit"] = audit(res["text"], evidence_from(res, jd if jd.is_dir() else None))
        return rep

    def models(self, body: dict) -> dict:
        from modelspell import Endpoint, list_models, list_providers
        kind = body.get("endpoint") or "openrouter"
        ep = Endpoint(kind, base_url=body.get("base_url") or None, api_key=self.session_keys.get(kind))
        if body.get("model"):
            ps = list_providers(ep, body["model"])
            return {"providers": [{"name": p.name, "slug": p.slug, "context_length": p.context_length,
                                   "tools": "tools" in p.supported_parameters} for p in ps]}
        ms = list_models(ep)
        return {"models": [{"id": m.id, "name": m.name, "context_length": m.context_length,
                            "tools": m.supports_tools} for m in ms[:500]]}


INDEX = None


def _index() -> bytes:
    global INDEX
    if INDEX is None:
        INDEX = resources.files("agentspell").joinpath("resources/ui/index.html").read_bytes()
    return INDEX


def make_handler(wb: Workbench):
    class H(BaseHTTPRequestHandler):
        server_version = "agentspell-ui"

        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj, extra=None) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8"),
                       "application/json; charset=utf-8", extra)

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in ("127.0.0.1", "localhost", "::1")

        def _authorised(self, query: dict) -> bool:
            tok = self.headers.get("X-AgentSpell-Token") or (query.get("token") or [""])[0]
            return self._host_ok() and secrets.compare_digest(tok, wb.token)

        def do_GET(self):
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == "/favicon.ico":
                return self._send(204, b"", "image/x-icon")
            if not self._authorised(q):
                return self._send(403, b"forbidden: open the URL printed by `agentspell ui`", "text/plain")
            try:
                if u.path == "/":
                    return self._send(200, _index(), "text/html; charset=utf-8")
                if u.path == "/api/state":
                    return self._json(200, wb.state())
                m = re.fullmatch(r"/api/run/([0-9a-f]{12})", u.path)
                if m:
                    return self._json(200, wb.view(m.group(1)))
                m = re.fullmatch(r"/api/report/([0-9a-f]{12})", u.path)
                if m:
                    return self._json(200, wb.report(m.group(1)), {
                        "Content-Disposition": f'attachment; filename="agentspell-report-{m.group(1)}.json"'})
                return self._send(404, b"not found", "text/plain")
            except Exception as e:
                return self._json(400, {"error": {"kind": type(e).__name__, "message": sanitise_error(e, 2000)}})

        def do_POST(self):
            u = urlparse(self.path)
            if not self._authorised({}):
                return self._send(403, b"forbidden", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                return self._json(413, {"error": {"kind": "too_large", "message": f"body over {MAX_BODY} bytes"}})
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
                routes = {
                    "/api/upload": lambda: wb.upload(body),
                    "/api/delete": lambda: wb.delete(body),
                    "/api/preflight": lambda: wb.preflight(body),
                    "/api/run": lambda: wb.start(body),
                    "/api/stop": lambda: wb.stop(body.get("key")),
                    "/api/advance": lambda: wb.advance(body.get("key"), body.get("reply") or ""),
                    "/api/models": lambda: wb.models(body),
                    "/api/session-key": lambda: self._set_key(body),
                }
                fn = routes.get(u.path)
                if fn is None:
                    return self._send(404, b"not found", "text/plain")
                return self._json(200, fn())
            except Exception as e:
                return self._json(400, {"error": {"kind": type(e).__name__, "message": sanitise_error(e, 2000)}})

        def _set_key(self, body: dict) -> dict:
            kind = body.get("endpoint") or "openrouter"
            key = (body.get("key") or "").strip()
            if key:
                wb.session_keys[kind] = key
            else:
                wb.session_keys.pop(kind, None)
            return {"session_key_set": bool(key)}

    return H


def serve(port: int = 0, workdir: str | Path = "agentspell-ui", open_browser: bool = False,
          ready: threading.Event | None = None, holder: dict | None = None) -> None:
    wb = Workbench(Path(workdir))
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(wb))
    url = f"http://127.0.0.1:{httpd.server_address[1]}/?token={wb.token}"
    print(json.dumps({"workbench": url, "workdir": str(wb.workdir)}), flush=True)
    if holder is not None:
        holder.update(url=url, httpd=httpd, wb=wb)
    if ready is not None:
        ready.set()
    if open_browser:
        import webbrowser
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
