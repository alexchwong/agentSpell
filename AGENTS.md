# Instructions for coding assistants

agentSpell is a standalone Python library that runs one agent on one assignment.

1. **The plan is the contract.** Read `docs/agentSpell_development_plan_v1.4.md` before changing anything. If code and plan disagree, the plan wins unless `docs/STATUS.md` records an owner decision.
2. **Status is the handoff.** Read `docs/STATUS.md` first. Continue the first unfinished milestone. Update it in the same commit as the work it describes. Do not rely on any earlier chat history.
3. **Branches.** Develop on `devel`. Never push to `main`, merge into `main`, tag, or publish a release. Open a `devel` → `main` PR only when the owner asks. One assistant at a time on `devel`.
4. **Commits.** Scoped, tested commits. State in the message that you are acting on behalf of alexchwong.
5. **Dependencies.** modelSpell (pinned wheel, digest in `release/modelspell.lock.json`) is the only runtime dependency. Standard library only otherwise, including the UI and installer. Test tools (pytest) are dev-only.
6. **Verification.** `python -m pytest` must pass before every commit. See `DEVEL.md` for release builds.
7. **Secrets.** Never commit, log or print credentials. Never put them in job directories, manifests or artifacts.
