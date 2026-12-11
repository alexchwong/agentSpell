#!/usr/bin/env python3
"""Repo-only owner release checks. See DEVEL.md; never merge, dispatch, or publish."""
from __future__ import annotations

import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import zipfile

import check_artifact
from compare_artifacts import compare

REPO = "alexchwong/agentSpell"
PR = 1
VERSION = "0.1.0"
GUIDE_COMMIT = "a532c545697146f5e5a4ae11ab901ffda0fa8251"
HEX = r"[0-9a-f]"
ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def process(argv, cwd=None):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, errors="replace")


def command(argv, description, cwd=None):
    result = process(argv, cwd)
    require(result.returncode == 0, f"{description} failed (exit {result.returncode})")
    return result.stdout


def gh(*args):
    return command(["gh", *args], f"GitHub {args[0]} {args[1]}")


def api(path):
    return json.loads(gh("api", f"repos/{REPO}/{path}".rstrip("/")))


def pr_view():
    return json.loads(gh("pr", "view", str(PR), "-R", REPO, "--json",
                         "state,headRefOid,headRefName,baseRefName,mergeCommit,comments"))


def required_checks():
    return {"candidate"} | {f"test ({os}, {v})" for os in ("ubuntu-latest", "macos-latest")
                            for v in ("3.10", "3.11", "3.12", "3.13")} | {
        f"install-matrix ({os}, {v})" for os in ("ubuntu-latest", "macos-latest") for v in ("3.10", "3.13")}


def candidate_announcement(pr):
    require((pr["state"], pr["headRefName"], pr["baseRefName"]) == ("OPEN", "devel", "main"),
            "expected open devel → main release PR")
    comments = [c for c in pr["comments"] if re.match(r"^\s*[#* ]*Current candidate\b", c["body"], re.I)]
    require(bool(comments), "no Current candidate announcement; ask the builder to record one")
    newest = max(comments, key=lambda c: c["createdAt"])
    require(newest["author"]["login"] == REPO.split("/")[0], "newest announcement is not from the owner account")

    def field(name, pattern):
        matches = re.findall(rf"^\|\s*{re.escape(name)}\s*\|\s*{pattern}[^|\n]*\|", newest["body"], re.M)
        require(len(matches) == 1, f"ambiguous or missing candidate field: {name}")
        return matches[0]

    head = field("PR head", rf"`({HEX}{{40}})`")
    require(head == pr["headRefOid"], "candidate announcement is stale for the current PR head")
    commit, tree = field("Tested commit / tree", rf"`({HEX}{{40}})`\s*/\s*`({HEX}{{40}})`")
    run = field("Workflow run", r"([0-9]+)\b")
    artifact = field("Artifact", r"`([A-Za-z0-9-]+)`")
    require(artifact == f"agentSpell-candidate-pr{PR}-{commit[:7]}", "unexpected candidate artifact name")
    return {"commit": commit, "tree": tree, "pr_head_sha": head, "run_id": run, "artifact": artifact,
            "sha256": field("ZIP SHA-256", rf"`({HEX}{{64}})`")}


def verify_zip(path, kind, expected):
    actual = digest(path)
    require(actual == expected.get("sha256", actual), "ZIP digest does not match the expected SHA-256")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) and all(
            n.startswith("agentspell/") and all(p not in ("", ".", "..") for p in n.rstrip("/").split("/"))
            and "\\" not in n for n in names), "unsafe or duplicate member in release ZIP")
        manifest = json.loads(archive.read("agentspell/MANIFEST.json"))
    provenance = manifest["source"]
    require(manifest["version"] == VERSION and provenance["kind"] == kind, "wrong release version or build kind")
    for key in ("commit", "tree", "pr_head_sha", "workflow_run", "pr_number"):
        if key in expected:
            require(provenance.get(key) == expected[key], f"ZIP manifest {key} mismatch")
    require(check_artifact.main([str(path), "--expect-commit", provenance["commit"]]) == 0,
            "release ZIP layout/checksum check failed")
    return manifest


def verify_assets(directory):
    entries = {}
    for line in (directory / "SHA256SUMS").read_text().splitlines():
        match = re.fullmatch(rf"({HEX}{{64}})  ([A-Za-z0-9_.-]+)", line)
        require(match is not None, "malformed outer SHA256SUMS entry")
        value, name = match.groups()
        require(name not in entries and name not in (".", "..", "SHA256SUMS"), "invalid outer asset name")
        entries[name] = value
    require(set(p.name for p in directory.iterdir()) == set(entries) | {"SHA256SUMS"}, "outer asset set mismatch")
    for name, value in entries.items():
        require(digest(directory / name) == value, f"outer asset digest mismatch: {name}")
    entries["SHA256SUMS"] = digest(directory / "SHA256SUMS")
    return entries


def verify_bundle(directory, kind, expected):
    assets = verify_assets(directory)
    path = directory / f"agentspell-{VERSION}-{expected['commit'][:7]}.zip"
    manifest = verify_zip(path, kind, expected)
    with zipfile.ZipFile(path) as archive:
        require(archive.read("agentspell/MANIFEST.json") == (directory / "MANIFEST.json").read_bytes(),
                "outer and inner manifests differ")
    wheels = {PurePosixPath(w["file"]).name: w["sha256"] for w in manifest["wheels"].values()}
    require(len(wheels) == 2 and set(assets) == {path.name, *wheels, "MANIFEST.json", "SHA256SUMS"}
            and all(assets[n] == h for n, h in wheels.items()), "outer and inner wheel assets disagree")
    return path, assets


def download(run, artifact, directory):
    gh("run", "download", run, "-R", REPO, "--name", artifact, "--dir", str(directory))


def candidate(args, work):
    announced = candidate_announcement(pr_view())
    run = api(f"actions/runs/{announced['run_id']}")
    require((run["path"], run["event"], run["head_branch"], run["head_sha"], run["conclusion"]) == (
        ".github/workflows/pr-release-checks.yml", "pull_request", "devel", announced["pr_head_sha"], "success"),
        "announced candidate run is not the successful release check for the current head")
    jobs = api(f"actions/runs/{announced['run_id']}/jobs?filter=latest&per_page=100")["jobs"]
    require({j["name"] for j in jobs if j["conclusion"] == "success"} >= required_checks(),
            "not all 13 required candidate jobs are green")
    commit = api(f"git/commits/{announced['commit']}")
    require(commit["tree"]["sha"] == announced["tree"] and
            announced["pr_head_sha"] in [p["sha"] for p in commit["parents"]],
            "announced tested tree/merge parents do not match GitHub")
    ancestry = api(f"compare/{GUIDE_COMMIT}...{announced['pr_head_sha']}")
    require(ancestry["status"] in ("identical", "ahead"), "candidate predates the second-edition owner guide")
    expected = {**announced, "workflow_run": announced["run_id"], "pr_number": str(PR)}
    if args.zip:
        # Copy before checking to keep the verified input with the attempt.
        path = work / "candidate.zip"
        shutil.copyfile(args.zip, path)
        verify_zip(path, "candidate", expected)
    else:
        directory = work / "artifact"
        download(announced["run_id"], announced["artifact"], directory)
        path, _ = verify_bundle(directory, "candidate", expected)
    require(candidate_announcement(pr_view()) == announced, "candidate announcement or PR head changed during setup")
    return path, announced


def papers_from(directory, work):
    pdfs = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    require(len(pdfs) == 9 and len({p.stem.casefold() for p in pdfs}) == 9,
            "expected exactly nine PDFs with distinct names")
    target = work / "papers"
    target.mkdir(mode=0o700)
    paths, hashes = [], []
    for pdf in pdfs:
        text = target / f"{pdf.stem}.txt"
        command(["pdftotext", str(pdf.resolve()), str(text)], f"pdftotext for {pdf.name}")
        require(len("".join(text.read_text(encoding="utf-8").split())) >= 600,
                f"nearly empty extraction: {pdf.name}; resolve with the owner before running")
        paths.append(text)
        hashes.append({"pdf_sha256": digest(pdf), "text_sha256": digest(text)})
    return paths, hashes


def harness_passed(result, paper_labels):
    if result.returncode:
        return False
    lines = result.stdout.splitlines()
    try:
        if json.loads(lines[0]) != {"first": "succeeded", "second": "succeeded"}:
            return False
        headings = [(i, re.fullmatch(r"===== (first|second|critique): succeeded \(run ([^\s()]+)\) =====", line))
                    for i, line in enumerate(lines) if line.startswith("===== ")]
        if len(headings) != 3 or any(m is None for _, m in headings):
            return False
        if [m[1] for _, m in headings] != ["first", "second", "critique"]:
            return False
        ids = [m[2] for _, m in headings]
        if len(set(ids)) != 3 or set(ids).intersection(paper_labels):
            return False
        contexts = [ast.literal_eval(lines[i + 1].removeprefix("context: ")) for i, _ in headings
                    if lines[i + 1].startswith("context: ")]
        return len(contexts) == 3 and all(isinstance(c, list) for c in contexts) and [Counter(c) for c in contexts] == [
            Counter(paper_labels), Counter(paper_labels), Counter([*paper_labels, ids[0]])]
    except (IndexError, ValueError, SyntaxError, TypeError):
        return False


def save(work, name, payload):
    with (work / name).open("x", encoding="utf-8") as out:
        out.write(json.dumps(payload, indent=2) + "\n")


def logged(work, name, argv, cwd):
    result = process(argv, cwd)
    for stream in ("stdout", "stderr"):
        (work / f"{name}.{stream}.txt").write_text(getattr(result, stream), encoding="utf-8")
    return result


def qualify(args, work):
    require(not args.live or (args.papers and args.model and args.provider),
            "--live requires --papers, --model and --provider")
    require(not args.live or re.fullmatch(r"[\w.-]+/[\w.:-]+", args.model), "expected model author/slug")
    require(not args.live or re.fullmatch(r"[\w./-]+", args.provider), "expected provider slug")
    path, announced = candidate(args, work)
    papers, hashes = papers_from(args.papers, work) if args.papers else ([], [])
    with zipfile.ZipFile(path) as archive:
        archive.extractall(work)
    installed = work / "agentspell"
    clean = work / "clean"
    clean.mkdir()
    install = logged(work, "install", [sys.executable, "-I", str(installed / "install.py")], clean)
    require(install.returncode == 0, "offline candidate install failed; see install logs")
    python = [str(installed / ".venv/bin/python"), "-I"]
    tool = [*python, str(installed / "tools/qualify.py")]
    command([*tool, "check", "--help"], "packaged qualification helper check", clean)
    summary = {"candidate": announced, "platform": platform.platform(), "python": platform.python_version(),
               "utc": datetime.now(timezone.utc).isoformat(), "papers": hashes, "G6": "unrun", "G7": "unrun"}
    save(work, "preflight.json", summary)
    if not args.live:
        return True
    require(candidate_announcement(pr_view()) == announced, "candidate changed before the paid trial")
    model = ["--model", args.model, "--provider", args.provider]
    inputs = [str(p) for p in papers]
    raw = work / "evidence"
    raw.mkdir(mode=0o700)
    jobs = raw / "api"
    report = raw / "api.json"
    trial = logged(raw, "api", [*tool, "api", *model, "--out", str(jobs), *inputs], clean)
    collected = logged(raw, "collect", [*tool, "collect", "--label", announced["commit"],
                       "--job", str(jobs / "noskill"), "--job", str(jobs / "skill"), "--out", str(report)], clean)
    checked = logged(raw, "check", [*tool, "check", str(report)], clean) if report.is_file() else None
    runs = json.loads(report.read_text())["runs"] if report.is_file() else []
    g6 = trial.returncode == collected.returncode == 0 and checked is not None and checked.returncode == 0
    g7 = "skipped after unsuccessful G6"
    if g6:
        harness = logged(raw, "harness", [*python, str(installed / "examples/harness.py"),
                         "--endpoint", "openrouter", *model, *inputs], clean)
        g7 = "pass" if harness_passed(harness, [p.name for p in papers]) else "not passed"
    save(work, "qualification.json", {**summary, "model": args.model, "provider": args.provider,
         "G6": "pass" if g6 else "not passed", "G7": g7,
         "runs": [{"status": r["status"], "run_id": r.get("run_id"),
                   "quote_counts": (r.get("quote_audit") or {}).get("counts")} for r in runs]})
    return g6 and g7 == "pass"


def final(args, work):
    reference = work / "qualified.zip"
    shutil.copyfile(args.qualified_zip, reference)
    qualified = verify_zip(reference, "candidate", {"sha256": args.qualified_sha256, "pr_number": str(PR)})
    pr = pr_view()
    require(pr["state"] == "MERGED" and pr["mergeCommit"], "release PR has not been merged")
    sha = pr["mergeCommit"]["oid"]
    commit = api(f"git/commits/{sha}")
    require(len(commit["parents"]) == 2 and commit["parents"][1]["sha"] == pr["headRefOid"],
            "expected the owner to use Create a merge commit on the release PR")
    ancestry = api(f"compare/{qualified['source']['pr_head_sha']}...{pr['headRefOid']}")
    require(ancestry["status"] in ("identical", "ahead"), "qualified PR head is not an ancestor of the merged head")
    runs = api(f"actions/workflows/main-package.yml/runs?head_sha={sha}&branch=main&event=push&per_page=100")
    require(runs["total_count"] == 1, "expected exactly one main-package run for the release merge")
    run, = runs["workflow_runs"]
    require((run["head_sha"], run["head_branch"], run["event"], run["conclusion"]) == (sha, "main", "push", "success"),
            "main-package for the release merge is not successful")
    run_id = str(run["id"])
    bundle = work / "artifact"
    download(run_id, f"agentSpell-main-{sha[:7]}", bundle)
    tree = commit["tree"]["sha"]
    path, hashes = verify_bundle(bundle, "final", {"commit": sha, "tree": tree, "workflow_run": run_id})
    result = compare(reference, path)
    ok = result["verdict"] in ("identical", "provenance_only", "documentation_only")
    save(work, "final.json", {"G11": "pass" if ok else "not passed", "run_id": run_id, "version": VERSION,
         "commit": sha, "tree": tree, "candidate_tree": qualified["source"]["tree"], "assets": hashes,
         "comparison": {k: result[k] for k in ("verdict", "requalify", "differences", "sha256")}})
    return ok


def public(args, work):
    evidence = json.loads(args.final_report.read_text())
    require(evidence.get("G11") == "pass" and evidence.get("version") == VERSION, "need a passing G11 report")
    tag = api(f"git/ref/tags/v{VERSION}")["object"]
    if tag["type"] == "tag":
        tag = api(f"git/tags/{tag['sha']}")["object"]
    require((tag["type"], tag["sha"]) == ("commit", evidence["commit"]),
            "release tag does not point at verified merge")
    require(api("")["visibility"] == "public", "repository is not public")
    directory = work / "assets"
    directory.mkdir()
    gh("release", "download", f"v{VERSION}", "-R", REPO, "--dir", str(directory))
    hashes = verify_assets(directory)
    require(hashes == evidence["assets"], "public assets differ from the G11 artifact")
    release = api(f"releases/tags/v{VERSION}")
    require(not release["draft"] and not release["prerelease"], "release is not a public final release")
    save(work, "public.json", {"tag": f"v{VERSION}", "commit": evidence["commit"],
         "url": release["html_url"], "assets": hashes})
    return True


def audit(args, work):
    rules = api("rules/branches/main?per_page=100")
    kinds = {r["type"] for r in rules}
    pr_rules = [r for r in rules if r["type"] == "pull_request"]
    checks = {c["context"] for r in rules if r["type"] == "required_status_checks"
              for c in r["parameters"]["required_status_checks"]}
    result = process(["gh", "api", f"repos/{REPO}/environments/release"])
    env = json.loads(result.stdout) if result.returncode == 0 else None
    reviewers = [r for r in (env or {}).get("protection_rules", []) if r["type"] == "required_reviewers"]
    branch_policy = (env or {}).get("deployment_branch_policy") or {}
    branch_rules = api("environments/release/deployment-branch-policies?per_page=100")["branch_policies"] \
        if branch_policy.get("custom_branch_policies") else []
    report = {
        "non_deletion_rule": "deletion" in kinds,
        "non_force_push_rule": "non_fast_forward" in kinds,
        "pull_request_rule_with_zero_approvals": bool(pr_rules) and all(
            r["parameters"]["required_approving_review_count"] == 0 for r in pr_rules),
        "missing_status_checks": sorted(required_checks() - checks),
        "release_environment": "visible" if env else "not found or unreadable",
        "owner_reviewer": any(not r.get("prevent_self_review") and any(
            u["type"] == "User" and u["reviewer"].get("login") == REPO.split("/")[0] for u in r["reviewers"])
            for r in reviewers),
        "main_only_branch_policy": len(branch_rules) == 1 and branch_rules[0]["name"] == "main"
        and branch_rules[0].get("type") == "branch",
    }
    save(work, "settings.json", report)
    return all(not v if k == "missing_status_checks" else v for k, v in report.items() if k != "release_environment")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="step", required=True)
    for name in ("qualify", "final", "public", "audit"):
        p = sub.add_parser(name)
        p.add_argument("--work", required=True, type=Path, help="new attempt directory; never overwritten")
    q, f, p = [sub.choices[name] for name in ("qualify", "final", "public")]
    q.add_argument("--zip", type=Path, help="local inner ZIP; still checked against the GitHub announcement")
    q.add_argument("--papers", type=Path)
    q.add_argument("--live", action="store_true", help="authorize paid OpenRouter requests and sending public evidence")
    q.add_argument("--model")
    q.add_argument("--provider")
    f.add_argument("--qualified-zip", required=True, type=Path)
    f.add_argument("--qualified-sha256", required=True, help="digest from the recorded qualification")
    p.add_argument("--final-report", required=True, type=Path)
    args = parser.parse_args()
    work = args.work.expanduser().resolve()
    try:
        require(work != ROOT and ROOT not in work.parents, "choose a private workspace outside the checkout")
        work.mkdir(mode=0o700, parents=True)
        ok = {"qualify": qualify, "final": final, "public": public, "audit": audit}[args.step](args, work)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        print(f"{args.step}: {e}", file=sys.stderr)
        return 2
    print(f"{args.step}: {'OK' if ok else 'not passed'}; records: {work}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())