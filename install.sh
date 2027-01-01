#!/usr/bin/env bash
# cs installer — tmux workspace for Claude Code: ftree (file tree + previews) | claude, per folder.
#
#   ./install.sh --local                         your own laptop (macOS / Linux): single user, no ssh tunnel
#   ./install.sh --server [--ssh-target u@host]  a shared server people ssh into (one tmux session per person,
#                                                laptop helper for downloads / uploads / clipboard paste)
# Options:
#   --no-claude     leave ~/.claude alone (hooks, status line, usage-dock + copy-buttons mods)
#   --no-tmux-conf  leave ~/.tmux.conf alone
#   --dry-run       show what would change, change nothing
#
# Safe to run again (e.g. after git pull): files that differ are backed up as <file>.bak-<date> first.
set -euo pipefail

REPO=$(cd "$(dirname "$0")" && pwd)
MODE= SSH_TARGET= CLAUDE=1 TMUXCONF=1 DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --local) MODE=local ;;
    --server) MODE=server ;;
    --ssh-target) SSH_TARGET=${2:?--ssh-target needs user@host}; shift ;;
    --ssh-target=*) SSH_TARGET=${1#*=} ;;
    --no-claude) CLAUDE=0 ;;
    --no-tmux-conf) TMUXCONF=0 ;;
    --dry-run) DRY=1 ;;
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $1 (see --help)" >&2; exit 1 ;;
  esac
  shift
done
if [ -z "$MODE" ]; then
  case "$(uname -s)" in Darwin) MODE=local ;; *) [ -n "${SSH_CONNECTION:-}" ] && MODE=server || MODE=local ;; esac
  echo "No --local / --server given: using --$MODE (guessed from this machine)."
fi
case "$SSH_TARGET" in *[!A-Za-z0-9@._:-]*) echo "bad --ssh-target '$SSH_TARGET'" >&2; exit 1 ;; esac

OS=$(uname -s); STAMP=$(date +%Y-%m-%d)
BIN=$HOME/.local/bin LIB=$HOME/.local/lib CONF=${XDG_CONFIG_HOME:-$HOME/.config}
SHARE=$HOME/.local/share CLAUDE_DIR=$HOME/.claude MODS_DIR=$HOME/.local/share/cs/claude-mods
B=$'\033[1m' D=$'\033[2m' G=$'\033[32m' Y=$'\033[33m' R=$'\033[0m'
say() { printf '%s\n' "$*"; }
ok() { printf '%s✓%s %s\n' "$G" "$R" "$*"; }
warn() { printf '%s!%s %s\n' "$Y" "$R" "$*"; WARNED=1; }
run() { if [ $DRY = 1 ]; then say "  would: $*"; else "$@"; fi; }
WARNED=0

# ---------- 1. what this machine has ----------
say "${B}cs install ($MODE, $OS)${R}"
need_hint() {  # how to get a missing tool here
  if [ "$OS" = Darwin ]; then echo "brew install $1"
  elif command -v apt-get >/dev/null; then echo "sudo apt install $1"
  elif command -v dnf >/dev/null; then echo "sudo dnf install $1"
  else echo "install $1 with your package manager"; fi
}
MISSING=0
for t in tmux python3 git vim less; do
  command -v "$t" >/dev/null || { warn "$t is missing: $(need_hint "$t")"; MISSING=1; }
done
[ $MISSING = 0 ] || { say "Install the missing tools above, then run this again."; exit 1; }

PY=$(command -v python3)
"$PY" -c 'import sys, curses; sys.exit(sys.version_info < (3, 8))' 2>/dev/null ||
  { warn "python3 ($PY) must be 3.8+ with curses: $(need_hint python3)"; exit 1; }
TMUX_V=$(tmux -V | sed 's/[^0-9.]//g')
"$PY" - "$TMUX_V" <<'E' || warn "tmux $TMUX_V is too old (needs 3.3+ for popups / extended keys): $(need_hint tmux)"
import sys
v = tuple(int(x) for x in (sys.argv[1].split(".") + ["0"])[:2] if x.isdigit())
sys.exit(v < (3, 3))
E
LESS_V=$(less --version 2>/dev/null | head -1 | sed 's/^less \([0-9]*\).*/\1/')
case "$LESS_V" in ''|*[!0-9]*) LESS_V=0 ;; esac
[ "$LESS_V" -ge 582 ] || warn "less $LESS_V is old (previews need 582+ for mouse wheel and D): $(need_hint less)"
command -v ffmpeg >/dev/null || warn "ffmpeg missing (optional): picture previews and some audio formats need it: $(need_hint ffmpeg)"
command -v jq >/dev/null || warn "jq missing (optional): the Claude status line needs it: $(need_hint jq)"
command -v claude >/dev/null || warn "claude (Claude Code) not found: https://docs.anthropic.com/en/docs/claude-code — cs opens it in every tab"
if [ "$MODE" = local ] && [ "$OS" != Darwin ] && ! command -v xdg-open >/dev/null; then
  warn "xdg-open missing: b / D in ftree can't open files or folders (install xdg-utils)"
fi

# ---------- 2. copy files (backup when different) ----------
put() {  # put SRC DEST [mode]
  local src=$1 dest=$2 mode=${3:-}
  if [ -e "$dest" ] && cmp -s "$src" "$dest"; then return; fi
  run mkdir -p "$(dirname "$dest")"
  if [ -e "$dest" ]; then run cp -p "$dest" "$dest.bak-$STAMP"; fi
  run cp "$src" "$dest"
  [ -z "$mode" ] || run chmod "$mode" "$dest"
  CHANGED=$((CHANGED + 1))
}
CHANGED=0
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

# scripts: "#!/usr/bin/python3" becomes this machine's python3 (keeps flags such as -sS)
for f in "$REPO"/bin/*; do
  n=$(basename "$f")
  "$PY" - "$f" "$TMP/$n" "$PY" <<'E'
import sys
src, dst, py = sys.argv[1:4]
data = open(src, "rb").read()
if data.startswith(b"#!/usr/bin/python3"):
    data = b"#!" + py.encode() + data[len(b"#!/usr/bin/python3"):]
open(dst, "wb").write(data)
E
  put "$TMP/$n" "$BIN/$n" 755
done
put "$REPO/lib/cs/vibe.py" "$LIB/cs/vibe.py"
put "$REPO/lib/cs/space.py" "$LIB/cs/space.py"
for f in "$REPO"/share/ftree/agent/*; do put "$f" "$SHARE/ftree/agent/$(basename "$f")"; done
put "$REPO/config/cs/keys.txt" "$CONF/cs/keys.txt"
put "$REPO/config/ftree/preview.vim" "$CONF/ftree/preview.vim"
for f in "$REPO"/config/ftree/vim/colors/*; do put "$f" "$CONF/ftree/vim/colors/$(basename "$f")"; done
[ $TMUXCONF = 0 ] || put "$REPO/tmux/tmux.conf" "$HOME/.tmux.conf"
ok "scripts in $BIN, config in $CONF/cs and $CONF/ftree ($CHANGED file(s) new or updated)"

# ---------- 3. mode ----------
if [ "$MODE" = local ]; then
  [ -e "$CONF/cs/local" ] || { run mkdir -p "$CONF/cs"; run sh -c "echo 'cs local mode (install.sh --local); delete for server mode' > '$CONF/cs/local'"; }
  ok "local mode: single user ($(id -un)), b / D / drops use this computer, no helper or tunnel"
else
  [ ! -e "$CONF/cs/local" ] || run rm -f "$CONF/cs/local"
  if [ -z "$SSH_TARGET" ]; then  # keep the target an earlier --ssh-target filled in
    SSH_TARGET=$(sed -n "s/^TARGET_DEFAULT='\([A-Za-z0-9@._:-]*\)'.*/\1/p" "$HOME/ftree-setup/ftree-setup.sh" 2>/dev/null | grep -v '^__' || true)
  fi
  sed "s/__CS_SSH_TARGET__/${SSH_TARGET:-__CS_SSH_TARGET__}/" "$REPO/ftree-setup/ftree-setup.sh" > "$TMP/ftree-setup.sh"
  sed "s/__CS_SSH_TARGET__/${SSH_TARGET:-__CS_SSH_TARGET__}/" "$REPO/ftree-setup/ftree-setup.cmd" > "$TMP/ftree-setup.cmd"
  put "$TMP/ftree-setup.sh" "$HOME/ftree-setup/ftree-setup.sh"
  put "$TMP/ftree-setup.cmd" "$HOME/ftree-setup/ftree-setup.cmd"
  put "$REPO/ftree-setup/README.txt" "$HOME/ftree-setup/README.txt"
  ok "server mode: hand out ~/ftree-setup to people who ssh in${SSH_TARGET:+ (default target $SSH_TARGET)}"
fi

# tmux-256color terminfo is missing on stock macOS: apps inside tmux (ftree, vim, less) would fail to start
if ! infocmp tmux-256color >/dev/null 2>&1; then
  if ! grep -qs 'default-terminal' "$CONF/cs/tmux.local.conf"; then
    run mkdir -p "$CONF/cs"
    run sh -c "printf '%s\n' '# no tmux-256color terminfo on this machine (install.sh)' 'set -g default-terminal \"screen-256color\"' >> '$CONF/cs/tmux.local.conf'"
    ok "no tmux-256color terminfo here: screen-256color set in $CONF/cs/tmux.local.conf"
  fi
fi

# ---------- 4. python packages for previews (rich: Markdown / HTML, pypdf: PDF) ----------
PKGS=
"$PY" -c 'import rich' 2>/dev/null || PYTHONPATH="$LIB/ftree-py" "$PY" -c 'import rich' 2>/dev/null || PKGS="rich"
PYTHONPATH="$LIB/ftree-py" "$PY" -c 'import pypdf' 2>/dev/null || PKGS="$PKGS pypdf"
if [ -n "${PKGS# }" ]; then
  if "$PY" -m pip --version >/dev/null 2>&1; then
    run "$PY" -m pip install --quiet --disable-pip-version-check --target "$LIB/ftree-py" $PKGS &&
      ok "installed$PKGS into $LIB/ftree-py" || warn "pip couldn't install$PKGS (previews of Markdown / PDF won't work)"
  elif command -v uv >/dev/null; then
    run uv pip install --quiet --python "$PY" --target "$LIB/ftree-py" $PKGS &&
      ok "installed$PKGS into $LIB/ftree-py (uv)" || warn "uv couldn't install$PKGS"
  else
    warn "no pip / uv for $PY: install$PKGS yourself:  $PY -m pip install --target $LIB/ftree-py$PKGS"
  fi
fi

# ---------- 5. Claude Code: attention hooks, status line, usage-dock + copy-buttons mods ----------
if [ $CLAUDE = 1 ]; then
  put "$REPO/claude/statusline-command.sh" "$CLAUDE_DIR/statusline-command.sh" 755
  if [ $DRY = 0 ]; then
    mkdir -p "$MODS_DIR"
    (cd "$REPO/claude/mods" && tar cf - .) | (cd "$MODS_DIR" && tar xf -)
  fi
  sed -e "s#__CLAUDE_DIR__#$CLAUDE_DIR#g" -e "s#__MODS_DIR__#$MODS_DIR#g" "$REPO/claude/settings.template.json" > "$TMP/tpl.json"
  "$PY" - "$CLAUDE_DIR/settings.json" "$TMP/tpl.json" "$STAMP" "$DRY" <<'E'
import json, os, shutil, sys
path, tpl_path, stamp, dry = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] == "1"
tpl = json.load(open(tpl_path))
try:
    cur = json.load(open(path))
except FileNotFoundError:
    cur = {}
except ValueError:
    print(f"! {path} isn't valid JSON: left alone"); sys.exit()
new = json.loads(json.dumps(cur))
notes = []
# hooks: add the cs-attn ones that aren't there yet (matched by command), keep everything else
hooks = new.setdefault("hooks", {})
for event, groups in tpl["hooks"].items():
    have = {h.get("command") for g in hooks.get(event, []) for h in g.get("hooks", [])}
    for g in groups:
        if not any(h["command"] in have for h in g["hooks"]):
            hooks.setdefault(event, []).append(g)
if "statusLine" not in new:
    new["statusLine"] = tpl["statusLine"]
elif new["statusLine"] != tpl["statusLine"]:
    notes.append(f"kept your own statusLine (cs's is {tpl['statusLine']['command']})")
new.setdefault("enabledPlugins", {}).update(tpl["enabledPlugins"])
new.setdefault("extraKnownMarketplaces", {}).update(tpl["extraKnownMarketplaces"])
for k, v in tpl.items():  # plain preferences: only where you have none
    if k not in ("hooks", "statusLine", "enabledPlugins", "extraKnownMarketplaces"):
        new.setdefault(k, v)
if new == cur:
    print(f"\033[32m✓\033[0m {path}: already has the cs hooks / status line / mods")
elif dry:
    print(f"  would: update {path} (cs hooks, status line, usage-dock + copy-buttons mods)")
else:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    existed = os.path.exists(path)
    if existed:
        shutil.copy2(path, f"{path}.bak-{stamp}")
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(new, f, indent=2); f.write("\n")
    os.replace(tmp, path)
    print(f"\033[32m✓\033[0m {path}: cs hooks, status line, usage-dock + copy-buttons mods added" + (f" (backup .bak-{stamp})" if existed else ""))
for n in notes:
    print("  " + n)
E
fi

# ---------- 6. PATH ----------
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) warn "$BIN is not in your PATH. Add this to your shell profile (~/.zshrc / ~/.bashrc):
      export PATH=\"\$HOME/.local/bin:\$PATH\"" ;;
esac

say ""
say "${B}Done.${R} Open a terminal in a project folder and run:  ${B}cs${R}"
say "  ${D}tree | claude in that folder · Alt+/ = all keys · Alt+T = look · cs help = commands${R}"
if tmux ls >/dev/null 2>&1 && [ $TMUXCONF = 1 ]; then
  say "  ${D}tmux is already running: reload its config with  tmux source-file ~/.tmux.conf${R}"
fi
[ "$MODE" = local ] && [ "$OS" = Darwin ] &&
  say "  ${D}Terminal tips: iTerm2 → Profiles → Keys → Left Option = Esc+ (Alt shortcuts); kitty / ghostty show sharp pictures${R}"
[ $WARNED = 0 ] || say "  ${Y}See the ! notes above.${R}"
