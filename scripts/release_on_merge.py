#!/usr/bin/env python3
"""Verify the qualified PR's candidate and publish the exact verified main artifact."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import tempfile

from compare_artifacts import compare
from owner_checks import digest, gh, require, required_checks, verify_assets, verify_bundle

ROOT = Path(__file__).resolve().parents[1]
RECORD = "release-qualification"
ALLOWED = {"identical", "documentation_only", "provenance_only"}


def api(repo, path):
    return json.loads(gh("api", f"repos/{repo}/{path}"))


def existing_tag(repo, version):
    ref = f"refs/tags/v{version}"
    matches = [r for r in api(repo, f"git/matching-refs/tags/v{version}") if r["ref"] == ref]
    return {k: matches[0]["object"][k] for k in ("type", "sha")} if matches else None


def artifact(repo, run, name, *, required=True):
    data = api(repo, f"actions/runs/{run}/artifacts?name={name}&per_page=100")
    matches = [a for a in data["artifacts"] if a["name"] == name and not a["expired"]]
    require(len(matches) <= 1, f"ambiguous artifact {name} in run {run}")
    require(matches or not required, f"missing artifact {name} in run {run}")
    return matches[0] if matches else None


def download(repo, run, name, directory):
    gh("run", "download", str(run), "-R", repo, "--name", name, "--dir", str(directory))


def qualify(repo, identity, candidate_dir, work):
    """Compare against the checked-in reference descriptor, never a PR comment."""
    version, run = identity["version"], identity["workflow_run"]
    reference = json.loads((ROOT / "release/qualification.json").read_bytes())
    require(reference["version"] == version, "no qualified reference for this version")
    name = f"agentSpell-candidate-pr{identity['pr_number']}-{identity['commit'][:7]}"
    asset = artifact(repo, run, name)
    zip_path, _ = verify_bundle(candidate_dir, "candidate", identity, version=version)
    download(repo, reference["run"], reference["artifact"], work)
    baseline = work / reference["zip"]
    require(digest(baseline) == reference["sha256"], "qualified reference digest mismatch")
    comparison = compare(baseline, zip_path)
    require(comparison["verdict"] in ALLOWED,
            f"candidate payload changed; requalify: {comparison['requalify']}")
    print(f"Qualification: {comparison['verdict']} against {baseline.name}")
    return {**identity, "artifact_id": asset["id"], "sha256": digest(zip_path),
            "reference_sha256": reference["sha256"], "verdict": comparison["verdict"]}


def verify_candidate(repo, commit, tree, version, final_zip, download_dir):
    merge = api(repo, f"git/commits/{commit}")
    prs = api(repo, f"commits/{commit}/pulls?per_page=100")
    matches = [p for p in prs if p["merged_at"] and p["merge_commit_sha"] == commit
               and p["base"]["ref"] == "main" and p["head"]["ref"] == "devel"
               and p["head"]["repo"]["full_name"] == repo]
    require(len(matches) == 1, "expected one merged same-repository devel → main PR")
    pr = matches[0]
    number, head = pr["number"], pr["head"]["sha"]
    parents = [p["sha"] for p in merge["parents"]]
    require(len(parents) == 2 and parents[1] == head and merge["tree"]["sha"] == tree,
            "expected a merge commit of the qualified PR head")
    records = api(repo, "actions/workflows/pr-release-checks.yml/runs?event=pull_request"
                  f"&head_sha={head}&branch=devel&status=success&per_page=100")
    require(records["total_count"] <= 100, "too many candidate runs for exact head")
    matches = []
    for run in records["workflow_runs"]:
        require((run["path"], run["event"], run["head_branch"], run["head_sha"], run["conclusion"]) == (
            ".github/workflows/pr-release-checks.yml", "pull_request", "devel", head, "success"),
            "unexpected candidate workflow metadata")
        if artifact(repo, run["id"], RECORD, required=False):
            directory = download_dir.parent / str(run["id"])
            download(repo, run["id"], RECORD, directory)
            record = json.loads((directory / "qualification.json").read_bytes())
            if (record["pr_number"], record["pr_head_sha"], record["parents"], record["tree"]) == (
                    str(number), head, parents, tree):
                matches.append((str(run["id"]), record))
    require(len(matches) == 1, "expected one qualification record for the exact merged PR and tree")
    run_id, record = matches[0]
    reference = json.loads((ROOT / "release/qualification.json").read_bytes())
    require(record["workflow_run"] == run_id and record["version"] == version
            and record["reference_sha256"] == reference["sha256"] and record["verdict"] in ALLOWED,
            "qualification record does not match the run, version or reference")
    jobs = api(repo, f"actions/runs/{run_id}/jobs?filter=latest&per_page=100")["jobs"]
    require({j["name"] for j in jobs if j["conclusion"] == "success"} >= required_checks() | {RECORD},
            "qualified run did not pass all release checks")
    tested = api(repo, f"git/commits/{record['commit']}")
    require(tested["tree"]["sha"] == tree and [p["sha"] for p in tested["parents"]] == parents,
            "tested commit does not match the merge tree and parents")
    name = f"agentSpell-candidate-pr{number}-{record['commit'][:7]}"
    require(artifact(repo, run_id, name)["id"] == record["artifact_id"], "qualified artifact ID mismatch")
    download(repo, run_id, name, download_dir)
    candidate, _ = verify_bundle(download_dir, "candidate", record, version=version)
    comparison = compare(candidate, final_zip)
    require(comparison["verdict"] in ALLOWED,
            f"final payload differs from the qualified candidate: {comparison['requalify']}")
    print(f"G11: {comparison['verdict']} against qualified PR #{number}, run {run_id}")


def verify_public(repo, version, commit, assets, directory, *, tag):
    require(tag == {"type": "commit", "sha": commit}, "public tag does not point to the merge commit")
    release = api(repo, f"releases/tags/v{version}")
    require(not release["draft"] and not release["prerelease"], "release is not final")
    gh("release", "download", f"v{version}", "-R", repo, "--dir", str(directory))
    require(verify_assets(directory) == assets, "public assets differ from the verified final artifact")
    print(f"G12: verified {release['html_url']} and all {len(assets)} public assets")


def release_notes(news, version, repo, run, path, manifest, assets):
    heading = re.search(rf"^## {re.escape(version)}\s*$", news, re.M)
    require(heading is not None, "version missing from NEWS.md")
    changes = re.split(r"^## ", news[heading.end():], maxsplit=1, flags=re.M)[0].strip()
    require(bool(changes), "release notes are empty")
    model = manifest["wheels"]["modelspell"]
    wheel = Path(manifest["wheels"]["agentspell"]["file"]).name
    return (f"## Changes\n\n{changes}\n\n## Install\n\n"
            f"Offline ZIP: `{path.name}` (SHA-256 `{assets[path.name]}`). "
            "Extract it and run `python3 agentspell/install.py`.\n\n"
            f"```text\nmodelSpell @ {model['upstream_url']}#sha256={model['sha256']}\n"
            f"agentSpell @ https://github.com/{repo}/releases/download/v{version}/{wheel}"
            f"#sha256={assets[wheel]}\n```\n\nBuilt from `{manifest['source']['commit']}` by main-package run {run}.\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("qualify", "verify", "publish"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verified-checksums")
    parser.add_argument("--record", type=Path)
    args = parser.parse_args(argv)
    repo, commit, run = (os.environ[key] for key in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID"))
    if args.mode == "qualify":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
        pr = event["pull_request"]
        require(os.environ["GITHUB_EVENT_NAME"] == "pull_request" and args.record is not None
                and pr["head"]["repo"]["full_name"] == repo and pr["head"]["ref"] == "devel"
                and pr["base"]["ref"] == "main", "qualification requires a same-repository devel → main PR")
        tested = api(repo, f"git/commits/{commit}")
        parents = [p["sha"] for p in tested["parents"]]
        require(parents == [pr["base"]["sha"], pr["head"]["sha"]], "tested PR merge parents do not match event")
        version = json.loads((args.directory / "MANIFEST.json").read_bytes())["version"]
        with tempfile.TemporaryDirectory() as temp:
            record = qualify(repo, {"version": version, "commit": commit, "tree": tested["tree"]["sha"],
                                    "parents": parents, "workflow_run": run, "pr_number": str(pr["number"]),
                                    "pr_head_sha": parents[1]}, args.directory, Path(temp))
        args.record.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        return
    require(os.environ["GITHUB_EVENT_NAME"] == "push" and os.environ["GITHUB_REF"] == "refs/heads/main",
            "release must run from a push to main")
    manifest = json.loads((args.directory / "MANIFEST.json").read_bytes())
    version, tree = manifest["version"], manifest["source"]["tree"]
    require(re.fullmatch(r"\d+\.\d+\.\d+", version), "expected a final X.Y.Z version")
    path, assets = verify_bundle(args.directory, "final", {
        "commit": commit, "tree": tree, "workflow_run": run,
    }, version=version)
    with tempfile.TemporaryDirectory(prefix="agentspell-release-") as temp:
        work = Path(temp)
        tag = existing_tag(repo, version)
        if args.mode == "verify":
            if tag and tag != {"type": "commit", "sha": commit}:
                release = api(repo, f"releases/tags/v{version}")
                require(not release["draft"] and not release["prerelease"], "existing version is not a final release")
                print(f"v{version} is already released; leaving it untouched")
                return
            verify_candidate(repo, commit, tree, version, path, work / "candidate")
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
                print(f"checksums={assets['SHA256SUMS']}", file=out)
            return
        require(args.verified_checksums == assets["SHA256SUMS"], "artifact differs from G11 verification")
        if not tag:
            notes = work / "notes.md"
            notes.write_text(release_notes(Path("NEWS.md").read_text(encoding="utf-8"), version, repo, run,
                                           path, manifest, assets), encoding="utf-8")
            gh("release", "create", f"v{version}", "-R", repo, "--target", commit,
               "--title", f"agentSpell {version}", "--notes-file", str(notes),
               *(str(args.directory.resolve() / name) for name in sorted(assets)))
        verify_public(repo, version, commit, assets, work / "public", tag=existing_tag(repo, version))


if __name__ == "__main__":
    main()