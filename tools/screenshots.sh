#!/usr/bin/env bash
# screenshots.sh OUT_DIR FONT_DIR — retakes docs/screenshots: a made-up project in its own tmux server and its own
# cs settings (nobody's sessions or prefs are touched), captured from an outer tmux -> ansi2html.py -> headless Chromium.
#   FONT_DIR   JetBrainsMonoNerdFontMono-{Regular,Bold}.ttf
#   THEME      space (default) | dusk | xmas ; arcade.png is always Neon Arcade
#   CHROME     a Chromium / headless_shell binary
# Needs cs installed (~/.local/bin) and a logged-in claude: one short Haiku prompt fills the Claude pane.
set -uo pipefail
OUT=$(realpath "$1") FONT=$(realpath "$2") TOOLS=$(cd "$(dirname "$0")" && pwd)
THEME=${THEME:-space} CHROME=${CHROME:-chromium} COLS=160 ROWS=42
arcade=; if [ "$THEME" != arcade ]; then THEME=arcade "$0" "$@" & arcade=$!; fi
W=$(mktemp -d); P=$W/code/acme-app
unset TMUX TMUX_PANE
export XDG_CONFIG_HOME=$W/cfg TMUX_TMPDIR=$W/inner
mkdir -p "$P"/{assets,docs,logs,src/api,tests} "$W"/{inner,outer} "$XDG_CONFIG_HOME/cs/vibe"
inner() { tmux "$@"; }
outer() { TMUX_TMPDIR=$W/outer tmux "$@"; }
trap 'inner kill-server; outer kill-server; rm -rf "$W"' EXIT

# ---------- the demo project ----------
cd "$P"
cat > README.md <<'M'
# acme-app

A tiny demo service used for the **cs** screenshots.

## Features

- REST API with health checks
- Background jobs with retries
- Structured logging

## Quick start

```sh
make dev
curl localhost:8000/health
```

| Endpoint | Method | Notes |
|---|---|---|
| `/health` | GET | liveness probe |
| `/items` | GET, POST | paginated |

> Tip: press **e** in ftree to open the source instead.
M
echo 'logs/old' > .gitignore; echo 'FROM python:3.12' > Dockerfile; echo '{"name": "acme-app"}' > package.json
echo 'print("hi")' > src/app.py; echo 'x = 1' > src/utils.py; touch src/api/items.py tests/test_app.py docs/guide.md
ffmpeg -v error -f lavfi -i mandelbrot=size=960x600:rate=1 -frames:v 1 assets/hero.png
git init -q; git add -A; git -c user.name=demo -c user.email=demo@example.com commit -qm init
echo 'print("hello")' > src/app.py; echo 'jobs = []' > src/jobs.py
python3 - > logs/server.log <<'M'
import random
random.seed(4); t = 9 * 3600 + 400
L = ["INFO  GET /health 200 2ms", "INFO  POST /items 201 14ms", "INFO  GET /items?page=2 200 9ms", "DEBUG cache hit items:page:2",
     "DEBUG pool size=8 idle=5", "INFO  job sync-catalog finished in 1.2s", "WARN  slow query 812ms on items_by_tag",
     "ERROR job send-digest failed: timeout after 30s (retry 1/3)"]
for _ in range(90):
    t += random.randint(1, 9)
    print(f"2026-01-15 {t//3600:02}:{t//60%60:02}:{t%60:02} {random.choice(L)}")
M

# ---------- cs, as the person "you" ----------
cp ~/.config/cs/keys.txt "$XDG_CONFIG_HOME/cs/"
printf 'theme=%s\nmode=on\nidle=0\nlevel=noob\noffer=%s\nchosen=1\n' "$THEME" "$(date +%Y)" > "$XDG_CONFIG_HOME/cs/vibe/you.conf"
sed 's/#{pane_current_path} /~\/code\/acme-app /' ~/.tmux.conf > "$W/tmux.conf"   # not this machine's temp folder
# no status line / usage bars: they would show this machine and account
echo '{"statusLine":{"type":"command","command":"echo \"~/code/acme-app\""},"enabledPlugins":{"usage-dock@local-mods":false,"xmas@local-mods":true,"space@local-mods":true,"copy-buttons@local-mods":true}}' > "$W/claude.json"
inner -f "$W/tmux.conf" new-session -d -s claude-you -n home -x $COLS -y $((ROWS - 1)) -c "$P" 'sleep 600'
sleep .5
work=$(inner new-window -P -F '#{window_id}' -t claude-you: -n acme-app -c "$P" ftree)
cl=$(inner split-window -P -F '#{pane_id}' -t "$work" -h -l $((COLS - 29)) -c "$P" "claude --model haiku --settings $W/claude.json")
tree=$(inner list-panes -t "$work" -F '#{pane_id}' | head -1)
inner new-window -d -t claude-you: -n docs-site 'sleep 600'; inner new-window -d -t claude-you: -n infra 'sleep 600'
inner set -w -t claude-you:docs-site @w_attn wait; inner set -w -t claude-you:infra @w_attn done
cs-vibe apply claude-you
outer -f /dev/null new-session -d -s o -x $COLS -y $ROWS "env -u TMUX -u TMUX_PANE TERM=xterm-256color TMUX_TMPDIR=$W/inner tmux attach -t claude-you"
sleep .5
outer has-session -t o || { echo "the outer tmux did not attach" >&2; exit 1; }
outer set -g status off; outer set -s escape-time 0

screen() { inner capture-pane -p -t "$cl"; }
wait_for() { local i; for ((i = 0; i < $2 * 4; i++)); do screen | grep -q "$1" && return; sleep .25; done; echo "timed out waiting for: $1" >&2; screen >&2; exit 1; }
keys() { local k; for k in "$@"; do outer send-keys -t o "$k"; sleep .15; done; }
jobs_=()
shot() {  # NAME TITLE
  outer capture-pane -e -p -t o > "$W/$1.raw"
  python3 - "$W/$1.raw" "$OUT/$1.ansi" "$P" <<'M'
import re, sys
s = open(sys.argv[1], encoding="utf-8").read()
home = "~/code/acme-app"
s = s.replace(sys.argv[3], home.ljust(len(sys.argv[3])))
for n in range(len(sys.argv[3]) - 1, 2, -1):   # cut off by a popup on top of it
    s = s.replace(sys.argv[3][:n], home[:n].ljust(n))
# this account's plan, this machine's other sessions (colour codes may sit between the words)
s = re.sub(r" · Claude (Max|Pro|Team|Enterprise)", lambda m: " " * len(m[0]), s)
gap = r"(?:\x1b\[[\d;:]*m| )*"
s = re.sub(rf"·{gap}←{gap}\d+{gap}agents?", lambda m: "".join(p if p[0] == "\x1b" else " " * len(p) for p in re.findall(r"\x1b\[[\d;:]*m|[^\x1b]+", m[0])), s)
open(sys.argv[2], "w", encoding="utf-8").write(s)
M
  local bg; bg=$(PYTHONPATH=$HOME/.local/lib/cs python3 -c "import sys, vibe; b = vibe.THEMES[sys.argv[1]]['bg']; print(b if isinstance(b, str) else '#%02x%02x%02x' % tuple(b))" "$THEME")
  python3 "$TOOLS/ansi2html.py" "$OUT/$1.ansi" "$OUT/$1.html" $COLS $ROWS "$2" "$FONT" "$bg" > "$OUT/$1.size"
  "$CHROME" --headless --no-sandbox --disable-gpu --hide-scrollbars --allow-file-access-from-files --user-data-dir="$W/chrome-$1" \
    --force-device-scale-factor=2 --default-background-color=00000000 --window-size=1520,910 \
    --screenshot="$OUT/$1.png" "file://$OUT/$1.html" 2>/dev/null &
  jobs_+=($!)
}

wait_for '❯' 20
if screen | grep -q 'Trust this folder'; then inner send-keys -t "$cl" Down; sleep .4; inner send-keys -t "$cl" Enter; sleep 1; wait_for 'acme-app' 15; fi
sleep 2
inner send-keys -t "$cl" "How do I run this? Don't use tools. Reply exactly: one sentence, a sh code block with 'make dev' and 'curl localhost:8000/health', then one sentence with a markdown link to https://example.com/acme/docs/getting-started"
sleep .7; inner send-keys -t "$cl" Enter
wait_for 'copy link' 30
inner select-pane -t "$tree"
keys g j j j j l j j; sleep 1.5      # src open, app.py selected
if [ "$THEME" = arcade ]; then shot arcade "theme: Neon Arcade"; wait "${jobs_[@]}"; exit; fi
shot workspace "cs — tree | claude"
keys G Enter; sleep 2;  shot markdown "Enter on a .md — rendered preview";  keys q; sleep .5
keys g j l j Enter; sleep 3; shot image "Enter on a picture — preview in the terminal"; keys q; sleep .5; keys h h
keys g j j j l j Enter; sleep 2; shot logs "Enter on a log — live viewer, follows new lines"; keys q; sleep .5
keys M-/; sleep 1.5; shot cheatsheet "Alt+/ — every key on one sheet"; keys q; sleep .5
keys M-t; sleep 1.5; shot themes "Alt+T — look & motion"; keys Escape; sleep .5
scene() {  # NAME SECONDS [ACT]: the idle scene, that long after it starts (space: which of the cat's acts comes first)
  inner set -t claude-you lock-command "$HOME/.local/bin/cs-vibe scene ${3:-} --session claude-you"
  keys M-l; sleep "$2"; shot "$1" "Alt+L (or idle) — idle scene"; keys Space; sleep 1
}
if [ "$THEME" = space ]; then
  scene scene "${SCENE_SECS:-10}" fall; scene space-kick 2.4 kick; scene space-play 9 play
else scene scene "${SCENE_SECS:-12}"; fi
wait "${jobs_[@]}" $arcade
