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
from owner_checks import candidate_announcement, gh, require, required_checks, verify_assets, verify_bundle


def api(repo, path):
    return json.loads(gh("api", f"repos/{repo}/{path}"))


def existing_tag(repo, version):
    ref = f"refs/tags/v{version}"
    matches = [r for r in api(repo, f"git/matching-refs/tags/v{version}") if r["ref"] == ref]
    return {k: matches[0]["object"][k] for k in ("type", "sha")} if matches else None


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
    details = json.loads(gh("pr", "view", str(number), "-R", repo, "--json",
                            "state,headRefOid,headRefName,baseRefName,comments"))
    announced = candidate_announcement(details, number=number, repo=repo, state="MERGED")
    require((announced["pr_head_sha"], announced["tree"]) == (head, tree),
            "qualified candidate is not for the merged PR head and tree")
    run_id = announced["run_id"]
    run = api(repo, f"actions/runs/{run_id}")
    require((run["path"], run["event"], run["head_branch"], run["head_sha"], run["conclusion"]) == (
        ".github/workflows/pr-release-checks.yml", "pull_request", "devel", head, "success"),
        "qualified run is not the successful PR release workflow for this head")
    # Actions can return an empty pull_requests list after merge. Bind the run to
    # the PR using the verified ZIP's PR/run/head provenance and the tested commit
    # using its tree and ordered parents below, not that mutable API association.
    jobs = api(repo, f"actions/runs/{run_id}/jobs?filter=latest&per_page=100")["jobs"]
    require({j["name"] for j in jobs if j["conclusion"] == "success"} >= required_checks(),
            "qualified run did not pass all release checks")
    tested = api(repo, f"git/commits/{announced['commit']}")
    require(tested["tree"]["sha"] == tree and [p["sha"] for p in tested["parents"]] == parents,
            "tested commit does not match the merge tree and parents")
    gh("run", "download", run_id, "-R", repo, "--name", announced["artifact"], "--dir", str(download_dir))
    candidate, _ = verify_bundle(download_dir, "candidate", {
        **announced, "workflow_run": run_id, "pr_number": str(number),
    }, version=version)
    comparison = compare(candidate, final_zip)
    require(comparison["verdict"] in {"identical", "documentation_only", "provenance_only"},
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
    parser.add_argument("mode", choices=("verify", "publish"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--verified-checksums")
    args = parser.parse_args(argv)
    repo, commit, run = (os.environ[key] for key in ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID"))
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