#!/bin/sh
# Installs ftree-get (ftree's helper for your computer) for __SUSER__@__SERVER__, Linux / macOS.
# Run on YOUR computer while the ssh tunnel is up:  curl -s "http://localhost:__PORT__/agent.sh?..." | sh
#  1. writes ~/.local/bin/ftree-get
#  2. ~/.ssh/config: adds the tunnel + autostart to the existing entry for this server (backup first),
#     or adds a "Host <server login>" entry if there is none
#  3. starts the helper
PORT=__PORT__
SERVER='__SERVER__'
SUSER='__SUSER__'
FUSER='__USER__'
say() { printf '%s\n' "$*"; }

command -v curl >/dev/null 2>&1 || { say "ftree: this needs curl (e.g. sudo apt install curl), then run the command again."; exit 1; }

# ---- 1. the helper ----
BIN="$HOME/.local/bin"
HELPER="$BIN/ftree-get"
mkdir -p "$BIN" || exit 1
[ -f "$HELPER" ] && sh "$HELPER" --stop >/dev/null 2>&1
cat > "$HELPER.new" <<'FTREE_HELPER_EOF'
__HELPER__
FTREE_HELPER_EOF
chmod 700 "$HELPER.new" && mv "$HELPER.new" "$HELPER" || exit 1
say "✓ helper installed: $HELPER"

# ---- 2. ~/.ssh/config ----
CONF="$HOME/.ssh/config"
mkdir -p "$HOME/.ssh" && chmod 700 "$HOME/.ssh" 2>/dev/null
[ -f "$CONF" ] || { : > "$CONF"; chmod 600 "$CONF"; }
LF="LocalForward $PORT localhost:$PORT"
PLC="PermitLocalCommand yes"
LC="LocalCommand sh \"%d/.local/bin/ftree-get\" --bg"
# the first Host entry whose HostName (or Host pattern) is this server: start line, name, what it has already
info=$(awk -v ip="$SERVER" -v port="$PORT" '
  function flush() { if (inhost && hit && !found) { found = 1; print start, (alias == "" ? "-" : alias), lf, plc, lc } }
  {
    line = $0; sub(/^[ \t]+/, "", line); sub(/[ \t\r]+$/, "", line)
    key = tolower(line); sub(/[ \t=].*/, "", key)
    val = line; sub(/^[^ \t=]+[ \t]*=?[ \t]*/, "", val); gsub(/"/, "", val)
  }
  key == "host" || key == "match" {
    flush(); inhost = (key == "host"); start = NR; hit = 0; lf = 0; plc = 0; lc = 0; alias = ""
    if (inhost) {
      n = split(val, pats, /[ \t]+/)
      for (i = 1; i <= n; i++) { if (pats[i] == ip) hit = 1; if (alias == "" && pats[i] !~ /[*?!]/) alias = pats[i] }
    }
    next
  }
  inhost && key == "hostname" && val == ip { hit = 1 }
  inhost && key == "localforward" && val ~ ("^((localhost|127\\.0\\.0\\.1):)?" port "[ \t]") { lf = 1 }
  inhost && key == "permitlocalcommand" { plc = (tolower(val) == "yes") ? 1 : 2 }
  inhost && key == "localcommand" { lc = (val ~ /ftree-get/) ? 1 : 2 }
  END { flush() }' "$CONF")

backup() { b="$CONF.bak-ftree-$(date +%Y%m%d-%H%M%S)"; cp -p "$CONF" "$b" && say "  (backup: $b)"; }

if [ -n "$info" ]; then
  set -- $info
  start=$1; alias=$2; has_lf=$3; has_plc=$4; has_lc=$5
  [ "$alias" = - ] && alias=$SERVER
  add=""
  [ "$has_lf" = 1 ] || add="$add    $LF\n"
  if [ "$has_lc" = 2 ]; then
    say "! Host $alias already has its own LocalCommand, left as it is. To start the helper with ssh, append to it:"
    say "      ; sh \"%d/.local/bin/ftree-get\" --bg"
  else
    [ "$has_plc" = 1 ] || add="$add    $PLC\n"
    [ "$has_lc" = 1 ] || add="$add    $LC\n"
  fi
  if [ -n "$add" ]; then
    backup
    tmp=$(mktemp "${TMPDIR:-/tmp}/ftree-sshconf.XXXXXX") || exit 1
    awk -v s="$start" -v add="$add" 'NR == s { print; printf "%s", add; next } { print }' "$CONF" > "$tmp" &&
      cat "$tmp" > "$CONF"
    rm -f "$tmp"
    say "✓ ~/.ssh/config: added to your existing \"Host $alias\" entry (line $start):"
    printf '%b' "$add"
  else
    say "✓ ~/.ssh/config: \"Host $alias\" already has the tunnel and the autostart"
  fi
else
  alias=$SUSER  # the server's login name as the alias ("ssh <login>")
  grep -qiE "^[[:space:]]*host[[:space:]=](.*[[:space:]])?$SUSER([[:space:]]|\$)" "$CONF" && alias=$SUSER-ftree
  [ -s "$CONF" ] && backup
  # the address too, so "ssh $SUSER@$SERVER" (what people type today) also brings the tunnel
  printf '\nHost %s %s\n    HostName %s\n    User %s\n    %s\n    %s\n    %s\n' "$alias" "$SERVER" "$SERVER" "$SUSER" "$LF" "$PLC" "$LC" >> "$CONF"
  say "✓ ~/.ssh/config: no entry for $SERVER yet, added:"
  printf '    Host %s %s\n        HostName %s\n        User %s\n        %s\n        %s\n        %s\n' "$alias" "$SERVER" "$SERVER" "$SUSER" "$LF" "$PLC" "$LC"
fi

# ---- 3. start it ----
sh "$HELPER" --bg
i=0
while [ $i -lt 16 ]; do
  if curl -s -m 2 "http://localhost:$PORT/status" | grep -q "\"agents\": {[^}]*\"$FUSER\""; then
    say "✓ helper connected: D in ftree now saves to your Downloads folder, and you can drop files onto ftree"
    say "  From now on connect with:  ssh $alias   (it brings the tunnel and starts the helper)"
    exit 0
  fi
  sleep 0.5; i=$((i + 1))
done
say "✓ helper started; it connects once the tunnel is up. Reconnect with:  ssh $alias"
