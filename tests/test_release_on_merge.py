"""Merge-to-release checks with no GitHub writes or network access."""
import json
from pathlib import Path
import zipfile

import pytest

from conftest import ROOT


@pytest.fixture
def release(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    import release_on_merge
    return release_on_merge


@pytest.mark.parametrize("mismatch", [None, "tree", "parents", "missing check", "payload"])
def test_compare_qualified_pr_before_release(release, monkeypatch, tmp_path, mismatch):
    merge, base, head, tested, tree = (c * 40 for c in "abcde")
    parents = [{"sha": base}, {"sha": head}]
    repo, number, run = "owner/repo", 42, "123"
    pr = {"number": number, "merged_at": "2026-12-11", "merge_commit_sha": merge,
          "base": {"ref": "main", "sha": base}, "head": {"ref": "devel", "sha": head, "repo": {"full_name": repo}}}
    details = {"state": "MERGED", "headRefName": "devel", "baseRefName": "main", "headRefOid": head,
               "comments": [{"author": {"login": "owner"}, "createdAt": "2026-12-11", "body": f"""**Current candidate**
| PR head | `{head}` |
| Tested commit / tree | `{tested}` / `{base if mismatch == 'tree' else tree}` |
| Workflow run | {run} |
| Artifact | `agentSpell-candidate-pr42-{tested[:7]}` |
| ZIP SHA-256 | `{'f' * 64}` |
"""}]}
    jobs = sorted(release.required_checks())
    responses = {f"git/commits/{merge}": {"parents": parents, "tree": {"sha": tree}},
                 f"git/commits/{tested}": {"parents": parents[::-1] if mismatch == "parents" else parents,
                                             "tree": {"sha": tree}},
                 f"commits/{merge}/pulls?per_page=100": [pr],
                 f"actions/runs/{run}": {"path": ".github/workflows/pr-release-checks.yml", "event": "pull_request",
                                         "head_branch": "devel", "head_sha": head, "conclusion": "success", "pull_requests": []},
                 f"actions/runs/{run}/jobs?filter=latest&per_page=100": {"jobs": [
                     {"name": n, "conclusion": "success"} for n in (jobs[:-1] if mismatch == "missing check" else jobs)]}}
    monkeypatch.setattr(release, "api", lambda r, p: responses[p])
    commands = []

    def gh(*args):
        commands.append(args[:2])
        return json.dumps(details)

    monkeypatch.setattr(release, "gh", gh)
    candidate, final = tmp_path / "candidate.zip", tmp_path / "final.zip"
    for path, text in ((candidate, "same"), (final, "changed" if mismatch == "payload" else "same")):
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("agentspell/install.py", text)
            zf.writestr("agentspell/MANIFEST.json", path.name)

    def verify(directory, kind, expected, *, version):
        assert (kind, expected["sha256"], expected["workflow_run"], expected["pr_number"], version) == (
            "candidate", "f" * 64, run, "42", "1.2.3")
        return candidate, {}

    monkeypatch.setattr(release, "verify_bundle", verify)
    args = (repo, merge, tree, "1.2.3", final, tmp_path / "candidate")
    if mismatch:
        with pytest.raises(ValueError, match={"tree": "head and tree", "parents": "tree and parents", "missing check": "all release checks",
                                              "payload": "payload differs"}[mismatch]):
            release.verify_candidate(*args)
    else:
        release.verify_candidate(*args)
    assert commands == ([('pr', 'view'), ('run', 'download')] if mismatch in (None, "payload") else [('pr', 'view')])


@pytest.mark.parametrize("changed", [False, True])
def test_publish_needs_verified_checksum(release, monkeypatch, tmp_path, changed):
    commit = "a" * 40
    for key, value in {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": commit, "GITHUB_RUN_ID": "123",
                       "GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main"}.items():
        monkeypatch.setenv(key, value)
    (tmp_path / "MANIFEST.json").write_text(json.dumps({"version": "0.1.0", "source": {"tree": "tree"}}))
    assets = {name: "hash" for name in ("SHA256SUMS", "MANIFEST.json", "a.zip", "a.whl", "b.whl")}
    monkeypatch.setattr(release, "verify_bundle", lambda *a, **kw: (Path("a.zip"), assets))
    monkeypatch.setattr(release, "release_notes", lambda *a: "notes")
    tag = iter((None, {"type": "commit", "sha": commit}))
    monkeypatch.setattr(release, "existing_tag", lambda *a: next(tag))
    commands = []
    monkeypatch.setattr(release, "gh", lambda *a: commands.append(a))
    checked = []
    monkeypatch.setattr(release, "verify_public", lambda *a, **kw: checked.append(kw["tag"]))
    args = ["publish", str(tmp_path), "--verified-checksums", "changed" if changed else "hash"]
    if changed:
        with pytest.raises(ValueError, match="differs from G11"):
            release.main(args)
        assert not commands and not checked
    else:
        release.main(args)
        assert len(commands) == 1 and commands[0][:3] == ("release", "create", "v0.1.0")
        assert {Path(p).name for p in commands[0][-5:]} == set(assets)
        assert checked == [{"type": "commit", "sha": commit}]


def test_verify_skips_existing_release_without_enabling_publish(release, monkeypatch, tmp_path):
    for key, value in {"GITHUB_REPOSITORY": "owner/repo", "GITHUB_SHA": "a" * 40, "GITHUB_RUN_ID": "123",
                       "GITHUB_EVENT_NAME": "push", "GITHUB_REF": "refs/heads/main",
                       "GITHUB_OUTPUT": str(tmp_path / "output")}.items():
        monkeypatch.setenv(key, value)
    (tmp_path / "MANIFEST.json").write_text(json.dumps({"version": "0.1.0", "source": {"tree": "tree"}}))
    monkeypatch.setattr(release, "verify_bundle", lambda *a, **kw: (Path("a.zip"), {}))
    monkeypatch.setattr(release, "existing_tag", lambda *a: {"type": "commit", "sha": "b" * 40})
    monkeypatch.setattr(release, "api", lambda *a: {"draft": False, "prerelease": False})
    monkeypatch.setattr(release, "verify_candidate", lambda *a: pytest.fail("should skip a released version"))
    release.main(["verify", str(tmp_path)])
    assert not (tmp_path / "output").exists()