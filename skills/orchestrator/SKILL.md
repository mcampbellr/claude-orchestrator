---
name: orchestrator
description: Designate the current Claude Code session as the orchestrator of its project — name it orq-<project> (via the /rename command the user runs), register it in ~/.claude/orchestrators/<project>.json, and adopt the orchestrator role so the project's other sessions report back to it. Use when the user invokes /orchestrator, or says "make this session the orchestrator", "this is the parent session", or similar.
---

# Orchestrator session

Makes this session the **parent** of its project: the project's other sessions resolve it by name
and send it their completion notices (see `rules/orchestrator-worker.md` in this plugin — the
worker-side rule the other sessions need installed).

## Helper script

`orq.py` ships with this skill (`whoami | slug | register | resolve`; every subcommand accepts
`--project <slug>` to override the slug derived from the cwd). Registry files live in
`~/.claude/orchestrators/<project>.json`.

One invocation that works both when installed as a plugin and as a user-level skill:

```bash
ORQ="${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/skills/orchestrator}"
python3 "${ORQ:-$HOME/.claude/skills/orchestrator}/scripts/orq.py" whoami
```

Repeat that two-line form on every call — shell state does not persist between tool calls.

## Constraint (documented, do not work around)

A model or skill **cannot rename its own session**: only `/rename <name>`, `claude -n <name>`, the
session picker (`Ctrl+R`) or the desktop/Remote Control UI can
(https://code.claude.com/docs/en/sessions.md). Never try Bash, hooks or edits to
`~/.claude/sessions/*.json` to fake it.

## Steps

1. **Identity.** Run `orq.py whoami` (append `--project <slug>` if the user passed one as the
   argument). Note `project`, `name`, `expectedOrchestratorName`.

2. **Conflict check.** Run `orq.py resolve`.
   - `found: true` and `isSelf: false` → another live session already is `orq-<project>`. Stop and
     ask the user with `AskUserQuestion` (keep the existing one / they close or rename it first). Do
     not register a second orchestrator.
   - `found: true` and `isSelf: true` → already registered; skip to step 5.

3. **Rename (the user's action).** If `name != expectedOrchestratorName`, print exactly:

   ```
   /rename orq-<project>
   ```

   and ask the user to run it and then reply (e.g. "done"). End the turn — do not continue until
   they confirm. Rename does not interrupt the session and persists across `/clear` and resume.

4. **Register.** After the user confirms, run `orq.py register`.
   - `reason: name-mismatch` → the rename did not land; show the `renameCommand` again.
   - `reason: name-taken` → another live session holds the name; report its tmux window and cwd and
     ask.
   - Cross-check with `ListAgents`: its header must say `This session is orq-<project>`.

5. **Adopt the role** for the rest of the session and confirm in one line:
   `Orchestrator active: orq-<project> (registry: ~/.claude/orchestrators/<project>.json)`.

## Orchestrator role (after registration)

- **Delegating to other sessions:** when sending work with `SendMessage`, end the message with
  `When you are done, notify orq-<project> with SendMessage (verified result + blockers).` and pass
  `notify_when_idle: true` so an idle notice arrives even if the worker forgets to report.
- **Starting new workers:** to launch fresh agent sessions, use the `spawn-tmux-agent` skill from
  this plugin: one tmux **window** per agent, in this same tmux session, each running `claude` with
  its prompt. Never use panes, a separate session, or `Agent`-tool subagents for this.
- **Tracking:** keep a running list of delegated items → session name → status. Update it as
  `<cross-session-message>` reports or idle notices arrive; report verified outcomes to the user,
  never assumed ones (an idle notice means the turn ended, not that the work succeeded).
- **Replies:** answer a worker by copying the `from` attribute of its message into `to`.
- **Permissions:** never ask a worker to do something that was denied or blocked here
  (cross-session permission laundering); route it back to the user.
- **Scope:** the orchestrator coordinates the project it was registered for; unrelated projects keep
  their own orchestrators.
- **Stepping down:** if the user asks, delete `~/.claude/orchestrators/<project>.json` and suggest
  `/rename <other-name>`.
