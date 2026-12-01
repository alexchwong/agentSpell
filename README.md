# agentSpell

Run one agent on one assignment. A harness imports agentSpell, supplies a task, evidence and a few Python callables, and receives a result. Each model turn is answered either through [modelSpell](https://github.com/alexchwong/modelSpell) (an API route) or by the coding assistant already running the job (`self`).

Status: pre-release, developed on `devel`. See `docs/STATUS.md`.

Licensed under MIT.
