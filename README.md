# Session Orchestrator

A parent/child coordination layer for several Claude Code sessions working on the same project.

When more than one session works a single repository, two things go wrong: results are reported
nowhere in particular, and the same question reaches the human from three different tabs. This
plugin designates **one** session as the project's orchestrator, gives the others a deterministic
way to find it, and makes every decision route through it so the human is asked once.

It is three small pieces and no daemon: a naming convention, a JSON file per project, and a
protocol written as skills and a rule.

## How it works

- **Naming convention.** The orchestrator of project `foo` is the session named `orq-foo`. The
  project slug is derived from the session's cwd — the folder above `code/` in bare+worktree
  layouts, otherwise the cwd basename.
- **Registry.** `~/.claude/orchestrators/<project>.json` records the orchestrator's name, session
  id, pid, cwd and tmux window. One file per project; no state in memory.
- **Self-identification.** `orq.py` finds the session it is running inside by walking the process
  ancestry (`/proc/<pid>/stat`, with a `ps` fallback on macOS) until it hits a matching
  `~/.claude/sessions/<pid>.json`.
- **Liveness.** A registry entry only counts if its pid is alive (`kill(pid, 0)`) and the live
  session still carries the expected name. `resolve` falls back to the name convention when the
  registry file is stale, so a session renamed by hand is still found.

## What ships

| Piece | What it does |
|---|---|
| `skills/orchestrator` | Turns the current session into the orchestrator: identity, conflict check, rename, registration, and the role to hold for the rest of the session. |
| `skills/orchestrator/scripts/orq.py` | The helper: `whoami`, `slug`, `register`, `resolve`. JSON output, exit 2 when no orchestrator is live. |
| `skills/spawn-tmux-agent` | Starts worker agents: one new tmux window per agent in the current tmux session, each running `claude` with its prompt from a file. |
| `skills/orq-status` | A plain-language table of what every session of the project is doing and how it is going, for when the human asks "how is everything going". |
| `rules/orchestrator-worker.md` | The worker-side half: how the other sessions resolve the orchestrator, report back, and route their questions through it. |

## Install

As a plugin:

```
/plugin marketplace add mcampbellr/claude-orchestrator
/plugin install session-orchestrator@session-orchestrator
```

Then install the worker-side rule by hand — a plugin cannot add an import to your `CLAUDE.md`, and
without it the other sessions do not know they should report back:

```bash
cp rules/orchestrator-worker.md ~/.claude/rules/orchestrator-worker.md
```

and add this line to `~/.claude/CLAUDE.md`:

```
@rules/orchestrator-worker.md
```

As plain user-level skills instead of a plugin, copy `skills/orchestrator`, `skills/orq-status` and `skills/spawn-tmux-agent`
into `~/.claude/skills/` and install the rule the same way. The skills resolve their scripts
in either layout.

## Usage

```
/orchestrator            # in the session that should become the parent
/orchestrator my-slug    # override the slug derived from the cwd
/orq-status              # the orchestrator's status table
```

The first run prints a `/rename orq-<project>` line for you to run: **a session cannot rename
itself** — only `/rename`, `claude -n <name>`, the session picker (`Ctrl+R`) or the desktop UI can
([docs](https://code.claude.com/docs/en/sessions.md)). The skill asks you to run it, waits, then
registers. Renaming does not interrupt the session and survives `/clear` and resume.

From then on, the orchestrator delegates with `SendMessage` and `notify_when_idle: true`, tracks
every delegated item, and reports only verified outcomes — an idle notice means a turn ended, not
that the work succeeded.

## Requirements

- Claude Code with cross-session messaging (`ListAgents`, `SendMessage`) and named sessions.
- Python 3.9+ on `PATH` as `python3`.
- Linux or macOS. The process-ancestry lookup reads `/proc` and falls back to `ps`; Windows is not
  supported.

## Design notes and limits

- **One orchestrator per project.** `register` refuses if another live session already holds the
  name, and the skill asks the human instead of registering a second one.
- **No permission laundering.** A tool call denied in one session is never handed to another
  session to run; it goes back to the human. The rule states this explicitly on both sides.
- **The human's direct answer wins.** If the human answers a child session instead of the
  orchestrator, that session relays the answer verbatim and the orchestrator drops its own version.
- **Stepping down** is deleting the registry file.

## License

MIT — see [LICENSE](LICENSE).
