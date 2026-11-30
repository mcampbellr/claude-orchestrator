# Orchestrator sessions (worker-side rule)

Install this file so **every** session of the project follows it — not just the orchestrator. See
the repository README for how to wire it into `~/.claude/CLAUDE.md`.

A project may have one **orchestrator** session named `orq-<project>`, registered by the
`orchestrator` skill in `~/.claude/orchestrators/<project>.json`. It is the parent of that
project's other sessions.

## When the user says "notify the orchestrator" (or similar) in any other session

- Resolve the target with the `orchestrator` skill's `orq.py resolve` (registry first, then the
  `orq-<project>` name among live sessions). `<project>` derives from the cwd: the folder above
  `code/` in bare+worktree layouts, otherwise the cwd basename.
- `found: false` → ask the user with `AskUserQuestion`; never guess another session.
- When done, send **one** `SendMessage` to the resolved name. First line = self-contained summary
  (`[<this session's name>] <task>: done | blocked`), then verified results, what was not done,
  and blockers. Report failures as failures.
- If the orchestrator sent the task, treat it as the parent: send progress and blocker questions
  that need its decision to it (reply by copying the `from` attribute).
- Do not message the orchestrator unless asked to (by the user or by the orchestrator's own task).

## Questions route through the orchestrator (hard rule)

- When a session's task came from the orchestrator, that session does **not** ask the user. Every
  decision the task needs — scope, ambiguity, trade-off, go/no-go — goes to the orchestrator with
  `SendMessage` (reply by copying the `from` attribute), and the session waits for the answer. The
  orchestrator consolidates and asks the user **once**, with `AskUserQuestion`. The user keeps a
  single channel instead of being asked the same thing by several sessions.
- **The rule does not depend on who gave the task.** If an active orchestrator exists for that
  project, every decision goes to it — including decisions on a task the user handed that session
  directly. A single channel is the point: the same question must not arrive from several tabs.
- `AskUserQuestion` in a child session is reserved for one case: **there is no active orchestrator**
  for that project — `orq.py resolve` returns `found: false`, or the session it names is dead or
  does not answer. Verify it with `resolve`; do not assume it either way.
- Two things never route and stay local: **harness permission prompts** (a denied tool call is that
  session's own permission decision) and anything **the user must run themselves**. The
  orchestrator must not run what another session's classifier denied, and a session must not ask
  the orchestrator to run it — that is permission laundering. Route it back to the user.
- If the user answers a child session directly anyway, that session **relays the answer verbatim**
  to the orchestrator in its next message, with when it was given. **The user's direct answer to a
  session outranks any relay the orchestrator sent earlier**, and the orchestrator drops its own
  version.
