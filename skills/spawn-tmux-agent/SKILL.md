---
name: spawn-tmux-agent
description: Open a new tmux WINDOW in the same tmux session this Claude runs in and start a real `claude` process there with a prompt, one window per agent. Use when the user asks to launch agents with tmux ("lanzá N agentes con tmux", "un agente por ticket", "abrí una ventana con claude para X", "spawn-tmux-agent"), or when an orchestrator fans work out to new sessions.
---

# spawn-tmux-agent

The orchestrator's tool for starting worker sessions. These rules come from repeated corrections by
the user, and they are not optional:

- **Windows, never panes.** One tmux window per agent; never `split-window`.
- **In THIS tmux session**, the one the launching Claude runs in (`$TMUX_PANE` → `#{session_name}`).
  Never a separate session, and never another socket.
- **Real `claude` processes**, not `Agent`-tool subagents.

## Usage

1. Write each agent's prompt to a durable file (not a scratchpad the agent may outlive), e.g.
   `<project>/.agents/prompts/<name>.md`. When several agents share instructions, put them in one
   common brief and have each prompt say "read and follow `<brief path>`" plus its own specifics.
2. For each agent, up to the number the user asked for:

   ```bash
   SPAWN="${CLAUDE_PLUGIN_ROOT:+$CLAUDE_PLUGIN_ROOT/skills/spawn-tmux-agent}"
   "${SPAWN:-$HOME/.claude/skills/spawn-tmux-agent}/scripts/spawn.sh" \
     --name <short-window-name> --cwd <working dir> --prompt-file <file> \
     [--mode auto] [--accept-trust]
   ```

   It prints `session:window  pane_id  state`.
   - `--mode`: the `claude` permission mode (default `auto`).
   - `--accept-trust`: answer Claude Code's "trust this folder" prompt. Pass it only when the user
     has authorized it. Without the flag, a pending prompt is reported as
     `waiting on folder trust prompt`; tell the user.
3. Check once, with no watcher: `tmux capture-pane -p -t <pane_id> | tail` should show the agent
   working. Report a table of window → agent.

## When the launching session is the orchestrator

- Name each worker so it can be told apart (the script passes `--name` to `claude -n`).
- Put the reporting instruction in the prompt: "When you are done, notify orq-<project> with
  SendMessage (verified result + blockers)." Workers then route their questions to the orchestrator
  (see `rules/orchestrator-worker.md`).
- Track window → task → status in the orchestrator's ledger file.

## Rules

- Outside tmux the script exits 3. Tell the user; do not create a detached session instead.
- No polling loops. Check only when the user asks or a report arrives.
- To stop agents you started: `tmux kill-window -t <session:window>`. Only your own.
- Several `claude` processes plus their builds share the host's RAM. When the work is heavy, the
  shared brief must serialize tests and builds behind one common `flock`.
