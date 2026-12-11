#!/usr/bin/env bash
# Open a new WINDOW in the tmux session this Claude runs in and start `claude` with a prompt.
# usage: spawn.sh --name <window> --cwd <dir> --prompt-file <file> [--mode auto] [--accept-trust]
set -euo pipefail

name="" cwd="" prompt_file="" mode="auto" accept_trust=0
while [ $# -gt 0 ]; do
  case "$1" in
    --name) name="$2"; shift 2 ;;
    --cwd) cwd="$2"; shift 2 ;;
    --prompt-file) prompt_file="$2"; shift 2 ;;
    --mode) mode="$2"; shift 2 ;;
    --accept-trust) accept_trust=1; shift ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

[ -n "$name" ] && [ -n "$cwd" ] && [ -n "$prompt_file" ] || { echo "required: --name --cwd --prompt-file" >&2; exit 2; }
[ -n "${TMUX:-}" ] && [ -n "${TMUX_PANE:-}" ] || { echo "not running inside tmux: no current session to add windows to" >&2; exit 3; }
[ -d "$cwd" ] || { echo "cwd does not exist: $cwd" >&2; exit 2; }
[ -s "$prompt_file" ] || { echo "prompt file missing or empty: $prompt_file" >&2; exit 2; }

session=$(tmux display-message -p -t "$TMUX_PANE" '#{session_name}')
prompt_file=$(readlink -f "$prompt_file")

# The window runs a tiny launcher so the prompt never passes through tmux/shell quoting.
launcher=$(mktemp "${TMPDIR:-/tmp}/spawn-tmux-agent.XXXXXX.sh")
cat > "$launcher" <<LAUNCH
#!/usr/bin/env bash
cd $(printf '%q' "$cwd") || exit 1
claude --permission-mode $(printf '%q' "$mode") -n $(printf '%q' "$name") "\$(cat $(printf '%q' "$prompt_file"))"
exec "\${SHELL:-bash}"
LAUNCH
chmod +x "$launcher"

pane=$(tmux new-window -d -P -F '#{pane_id}' -t "$session:" -n "$name" -c "$cwd" "$launcher")
window=$(tmux display-message -p -t "$pane" '#{session_name}:#{window_index}')

# Claude asks to trust a folder the first time; detect it so the caller is never left with a silent stall.
state="started"
for _ in $(seq 1 20); do
  sleep 0.5
  screen=$(tmux capture-pane -p -t "$pane" || true)
  if grep -q 'I trust this folder' <<<"$screen"; then
    if [ "$accept_trust" = 1 ]; then
      tmux send-keys -t "$pane" Down
      tmux send-keys -t "$pane" Enter
      state="started (folder trust accepted)"
    else
      state="waiting on folder trust prompt"
    fi
    break
  fi
  grep -qE 'auto mode on|bypass permissions|accept edits' <<<"$screen" && break
done

printf '%s\t%s\t%s\n' "$window" "$pane" "$state"
