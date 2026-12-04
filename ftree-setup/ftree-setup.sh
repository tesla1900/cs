#!/bin/sh
# ftree tunnel setup, run on YOUR computer: Linux, macOS, WSL, Git Bash on Windows.
#   sh ftree-setup.sh            (any shell: bash, zsh, fish, ...; Windows without Git Bash: ftree-setup.cmd)
# You must already be able to ssh into the server. Nothing secret is in this file: the real installer
# comes over your own ssh login, then
#  1. ~/.ssh/config: your entry for the server gets "LocalForward 8790 localhost:8790" (backup first),
#     or a new "Host <server login>" entry is added
#  2. the ftree-get helper is installed (D in ftree saves to your Downloads, drag-drop uploads)
# Run it again any time; it only adds what is missing.
TARGET_DEFAULT='__CS_SSH_TARGET__'  # filled in by install.sh --server --ssh-target user@host
say() { printf '%s\n' "$*"; }
ask() {  # ask <prompt> <default>: reads the keyboard even when this script is piped into sh
  printf '%s' "$1" >&2
  read -r ans </dev/tty || ans=""
  [ -n "$ans" ] && printf '%s' "$ans" || printf '%s' "$2"
}
die() { say "✗ $*"; exit 1; }

command -v ssh >/dev/null 2>&1 || die "no ssh command found. Install OpenSSH (e.g. sudo apt install openssh-client), then run this again."
case "$(uname -s 2>/dev/null)" in
  MINGW*|MSYS*|CYGWIN*) KIND=ps1 ;;  # Git Bash: the Windows helper (PowerShell), same %USERPROFILE%\.ssh\config
  *) KIND=sh; command -v curl >/dev/null 2>&1 || die "this needs curl (e.g. sudo apt install curl), then run this again." ;;
esac

say "ftree tunnel setup"
say ""
case "$TARGET_DEFAULT" in __*) TARGET_DEFAULT= ;; esac
TARGET=$(ask "How do you ssh into the server? ${TARGET_DEFAULT:+[$TARGET_DEFAULT] }(user@host or your ssh alias): " "$TARGET_DEFAULT")
TARGET=$(printf '%s' "$TARGET" | sed 's/^ssh[[:space:]]*//; s/[[:space:]]*$//')
case "$TARGET" in *[!A-Za-z0-9@._:-]*|"") die "\"$TARGET\" doesn't look like user@host or an alias" ;; esac
# the address your ssh really goes to (alias -> HostName), so the installer finds your existing entry
HOST=$(ssh -G "$TARGET" 2>/dev/null | awk '$1 == "hostname" { print $2; exit }')
[ -n "$HOST" ] || HOST=${TARGET#*@}
case "$HOST" in *[!A-Za-z0-9._:-]*|"") die "can't work out the server address from \"$TARGET\"" ;; esac

say "Connecting to $TARGET ..."
NAMES=$(ssh -o ClearAllForwardings=yes "$TARGET" 'cat ~/.config/cs/users 2>/dev/null; echo ftree-ok') ||
  die "ssh $TARGET failed. Check that it works by itself first: ssh $TARGET"
case "$NAMES" in *ftree-ok*) ;; *) die "ssh $TARGET didn't answer as expected" ;; esac
NAMES=$(printf '%s\n' "$NAMES" | grep -v '^ftree-ok$' | grep -E '^[A-Za-z0-9._-]+$')

say ""
if [ -n "$NAMES" ]; then
  say "Your name in cs (the name you pick when cs asks \"who are you?\"):"
  printf '%s\n' "$NAMES" | awk '{ printf "  %2d) %s\n", NR, $0 }'
  pick=$(ask "Number or name: " "")
  case "$pick" in
    ''|*[!0-9]*) NAME=$pick ;;
    *) NAME=$(printf '%s\n' "$NAMES" | sed -n "${pick}p") ;;
  esac
else
  NAME=$(ask "Your name in cs (the name you pick when cs asks \"who are you?\"): " "")
fi
case "$NAME" in *[!A-Za-z0-9._-]*|"") die "name must be letters, digits, . _ - (got \"$NAME\")" ;; esac

TMPF=$(mktemp "${TMPDIR:-/tmp}/ftree-install.XXXXXX") || die "can't create a temp file"
trap 'rm -f "$TMPF" "$TMPF.ps1"' EXIT
ssh -o ClearAllForwardings=yes "$TARGET" "FTREE_SERVER_HOST='$HOST' ~/.local/bin/ftree-audio --installer $KIND '$NAME'" >"$TMPF" ||
  die "couldn't fetch the installer from the server"
grep -q 'Installs ftree-get' "$TMPF" || die "the server sent something unexpected (is ftree on it up to date?)"

say ""
if [ "$KIND" = ps1 ]; then
  mv "$TMPF" "$TMPF.ps1"
  WIN=$(cygpath -w "$TMPF.ps1" 2>/dev/null || printf '%s' "$TMPF.ps1")
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$WIN" || die "the installer failed"
else
  sh "$TMPF" || die "the installer failed"
fi
if grep -qi microsoft /proc/version 2>/dev/null; then
  say ""
  say "WSL: this set up the tunnel for ssh inside WSL; downloads go to ~/Downloads in WSL."
  say "  Using ssh from Windows itself (PowerShell, cmd, Windows Terminal)? Run ftree-setup.cmd there too."
fi
say ""
say "Done. Close this ssh session (if you have one open) and connect again: the tunnel comes with it."
