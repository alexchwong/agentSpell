"""Owner tooling fixtures: no GitHub or OpenRouter calls."""
import json
import runpy
from subprocess import CompletedProcess
from types import SimpleNamespace
import zipfile

import pytest

from conftest import ROOT


@pytest.fixture
def owner(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    return runpy.run_path(str(ROOT / "scripts/owner_checks.py"))


def test_candidate_announcement_rejects_newest_if_stale(owner):
    def comment(date, head):
        return {"author": {"login": "alexchwong"}, "createdAt": date,
                "body": f"""**Current candidate → `aaaaaaa`**
| Workflow run | 12345, attempt 3 |
| Artifact | `agentSpell-candidate-pr1-aaaaaaa` |
| Tested commit / tree | `{'a' * 40}` / `{'b' * 40}` |
| PR head | `{head}` |
| ZIP SHA-256 | `{'d' * 64}` |
"""}
    pr = {"state": "OPEN", "headRefName": "devel", "baseRefName": "main", "headRefOid": "c" * 40,
          "comments": [comment("2026-12-01", "c" * 40)]}
    assert owner["candidate_announcement"](pr)["run_id"] == "12345"
    pr["comments"].append(comment("2026-12-02", "e" * 40))
    with pytest.raises(ValueError, match="stale"):
        owner["candidate_announcement"](pr)


@pytest.mark.parametrize("second,context,expected", [
    ("succeeded", ["paper.txt", "r1"], True),
    ("failed", ["paper.txt", "r1"], False),
    ("succeeded", ["paper.txt", "r2"], False),
])
def test_harness_checks_status_and_context_even_on_exit_zero(owner, second, context, expected):
    first_line = json.dumps({"first": "succeeded", "second": second})
    stdout = f"""{first_line}
===== first: succeeded (run r1) =====
context: ['paper.txt']
result
===== second: {second} (run r2) =====
context: ['paper.txt']
result
===== critique: succeeded (run r3) =====
context: {context!r}
result
"""
    assert owner["harness_passed"](CompletedProcess([], 0, stdout, ""), ["paper.txt"]) == expected


def test_outer_asset_tampering_rejected(owner, tmp_path):
    asset = tmp_path / "artifact.zip"
    asset.write_bytes(b"initial")
    (tmp_path / "SHA256SUMS").write_text(f"{owner['digest'](asset)}  {asset.name}\n")
    assert set(owner["verify_assets"](tmp_path)) == {"artifact.zip", "SHA256SUMS"}
    asset.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="digest mismatch"):
        owner["verify_assets"](tmp_path)


def test_unsafe_archive_member_rejected_before_extraction(owner, tmp_path):
    path = tmp_path / "artifact.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("agentspell/../escape", "fixture")
    with pytest.raises(ValueError, match="unsafe"):
        owner["verify_zip"](path, "candidate", {})


def test_audit_rejects_missing_required_status_checks(owner, monkeypatch, tmp_path):
    audit = owner["audit"]
    rules = [{"type": "deletion"}, {"type": "non_fast_forward"},
             {"type": "pull_request", "parameters": {"required_approving_review_count": 0}},
             {"type": "required_status_checks", "parameters": {"required_status_checks": [
                 {"context": name} for name in owner["required_checks"]() - {"candidate"}]}}]
    monkeypatch.setitem(audit.__globals__, "api", lambda _: rules)
    assert not audit(None, tmp_path)
    assert json.loads((tmp_path / "settings.json").read_text())["missing_status_checks"] == ["candidate"]


@pytest.mark.parametrize("changed", [False, True])
def test_final_requires_compatible_payload(owner, monkeypatch, tmp_path, changed):
    final = owner["final"]
    env = final.__globals__
    source, merge = "a" * 40, "b" * 40
    qualified, built = tmp_path / "candidate.zip", tmp_path / "final.zip"
    for index, path in enumerate((qualified, built)):
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("agentspell/install.py", "changed" if changed and index else "same")
            zf.writestr("agentspell/MANIFEST.json", str(index))
    run = {"head_sha": merge, "head_branch": "main", "event": "push", "conclusion": "success", "id": 123}
    responses = {f"git/commits/{merge}": {"parents": [{"sha": "old"}, {"sha": source}], "tree": {"sha": "new"}},
                 f"compare/{source}...{source}": {"status": "identical"},
                 f"actions/workflows/main-package.yml/runs?head_sha={merge}&branch=main&event=push&per_page=100":
                     {"total_count": 1, "workflow_runs": [run]}}
    monkeypatch.setitem(env, "api", responses.__getitem__)
    monkeypatch.setitem(env, "pr_view", lambda: {"state": "MERGED", "mergeCommit": {"oid": merge}, "headRefOid": source})
    monkeypatch.setitem(env, "verify_zip", lambda *args: {"source": {"tree": "tested", "pr_head_sha": source}})
    monkeypatch.setitem(env, "download", lambda *args: None)
    monkeypatch.setitem(env, "verify_bundle", lambda *args: (built, {"fixture": "digest"}))
    args = SimpleNamespace(qualified_zip=qualified, qualified_sha256=owner["digest"](qualified))
    assert final(args, tmp_path) is not changed
    evidence = json.loads((tmp_path / "final.json").read_text())
    assert evidence["G11"] == ("not passed" if changed else "pass")
    assert evidence["comparison"]["requalify"] == (["install"] if changed else [])