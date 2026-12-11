"""Job persistence: in memory (default for API runs) or in a job directory (self route,
or any run given ``job_dir``). Dispatch intents are written before a callable is invoked."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ._util import atomic_write, read_json, write_json


def _key(call_id: str) -> str:
    return hashlib.sha256(call_id.encode("utf-8")).hexdigest()[:24]


class MemoryStore:
    job_dir: Path | None = None

    def __init__(self) -> None:
        self.events: list[dict] = []
        self._intents: dict[str, dict] = {}
        self._done: dict[str, dict] = {}
        self.state: dict | None = None

    def save_state(self, state: dict) -> None:
        self.state = json.loads(json.dumps(state))

    def event(self, ev: dict) -> None:
        self.events.append(ev)

    def write_intent(self, call_id: str, rec: dict) -> None:
        self._intents[call_id] = rec

    def write_done(self, call_id: str, rec: dict) -> None:
        self._done[call_id] = rec

    def get_intent(self, call_id: str) -> dict | None:
        return self._intents.get(call_id)

    def get_done(self, call_id: str) -> dict | None:
        return self._done.get(call_id)

    def stop_requested(self) -> bool:
        return False

    def all_events(self) -> list[dict]:
        return list(self.events)


class DirStore(MemoryStore):
    """Layout::

        job.json            run specification (no credentials)
        state.json          mutable state (atomic replace)
        events.jsonl        append-only event log
        snapshot/           exact agent, skill and evidence bytes used by every turn
        requests/<t>.json   full logical request for each self turn
        replies/<t>.json    claimed self replies (created with O_EXCL)
        dispatch/<k>.intent.json / <k>.done.json
        result.json         terminal result
        STOP                Stop flag (written by `agentspell stop`)
        lock                advisory lock for advance/show/stop
    """

    def __init__(self, job_dir: Path) -> None:
        super().__init__()
        self.job_dir = Path(job_dir)
        (self.job_dir / "dispatch").mkdir(parents=True, exist_ok=True)

    def save_state(self, state: dict) -> None:
        write_json(self.job_dir / "state.json", state)
        self.state = state

    def load_state(self) -> dict:
        self.state = read_json(self.job_dir / "state.json")
        return self.state

    def event(self, ev: dict) -> None:
        with open(self.job_dir / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
            f.flush()

    def all_events(self) -> list[dict]:
        p = self.job_dir / "events.jsonl"
        if not p.is_file():
            return []
        out = []
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    out.append({"type": "corrupt_event_line"})
        return out

    def _p(self, call_id: str, suffix: str) -> Path:
        return self.job_dir / "dispatch" / f"{_key(call_id)}.{suffix}.json"

    def write_intent(self, call_id: str, rec: dict) -> None:
        write_json(self._p(call_id, "intent"), rec)

    def write_done(self, call_id: str, rec: dict) -> None:
        write_json(self._p(call_id, "done"), rec)

    def get_intent(self, call_id: str) -> dict | None:
        p = self._p(call_id, "intent")
        return read_json(p) if p.is_file() else None

    def get_done(self, call_id: str) -> dict | None:
        p = self._p(call_id, "done")
        return read_json(p) if p.is_file() else None

    def stop_requested(self) -> bool:
        return (self.job_dir / "STOP").is_file()

    def write_text(self, rel: str, text: str) -> Path:
        p = self.job_dir / rel
        atomic_write(p, text)
        return p
