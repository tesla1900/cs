#!/bin/sh
# ftree-get: your computer's side of ftree on __SUSER__@__SERVER__ (Linux / macOS).
#  - D in ftree (or in its previews) saves the file, or a folder as .zip, into your Downloads folder
#  - files you drop onto ftree are uploaded to the folder you pick there, after you confirm here
#  - u / U (or the buttons) in ftree open a file / folder picker here: what you choose is uploaded
#  - Alt+V in cs sends the picture in your clipboard (screenshot, copied image) to your Claude prompt
# It reaches ftree through the ssh tunnel (LocalForward __PORT__ localhost:__PORT__). ssh starts it
# (LocalCommand in ~/.ssh/config) and it stops by itself after 30 min without the tunnel.
#   ftree-get            run in the foreground (Ctrl+C stops)
#   ftree-get --bg       start in the background unless it is already running
#   ftree-get --stop     stop it                ftree-get --status   is it running?
# Saves to $FTREE_DEST if set, else your Downloads folder. Log: ~/.cache/ftree-get/log
# Never uploaded, even when dropped: ssh / gpg / cloud keys and credentials, .env files, browser profiles.
VERSION=3
PORT=__PORT__
TOKEN='__TOKEN__'
FUSER='__USER__'
SERVER='__SERVER__'
BASE="http://localhost:$PORT"
STATE="$HOME/.cache/ftree-get"
PIDF="$STATE/pid"
TAB=$(printf '\t')
OS=$(uname -s)
export COPYFILE_DISABLE=1  # macOS tar: no ._ AppleDouble files in folder uploads
# left out of folder uploads (and refused as dropped items, see is_blocked)
EXCL="--exclude=.ssh --exclude=.gnupg --exclude=.aws --exclude=.kube --exclude=.docker --exclude=.azure
 --exclude=.password-store --exclude=Keychains --exclude=.env --exclude=.env.* --exclude=*.env
 --exclude=id_rsa* --exclude=id_ed25519* --exclude=id_ecdsa* --exclude=id_dsa* --exclude=*.pem
 --exclude=*.p12 --exclude=*.pfx --exclude=*.ppk --exclude=*.kdbx --exclude=.netrc --exclude=.git-credentials
 --exclude=.pgpass --exclude=.npmrc --exclude=.pypirc --exclude=.DS_Store"

dest_dir() {
  d=$FTREE_DEST
  if [ -z "$d" ] && [ "$OS" != Darwin ] && command -v xdg-user-dir >/dev/null 2>&1; then
    d=$(xdg-user-dir DOWNLOAD 2>/dev/null)
  fi
  if [ -z "$d" ] || [ "$d" = "$HOME" ]; then d="$HOME/Downloads"; fi
  printf '%s' "$d"
}
DEST=$(dest_dir)

running() { [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF" 2>/dev/null)" 2>/dev/null; }

urlenc() { printf '%s' "$1" | od -An -v -tx1 | tr -d ' \n' | sed 's/../%&/g'; }

notify() {  # title text
  case "$OS" in
    Darwin) osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv)' \
              -e 'end run' "$1" "$2" >/dev/null 2>&1 ;;
    *) command -v notify-send >/dev/null 2>&1 && notify-send -a ftree "$1" "$2" >/dev/null 2>&1 ;;
  esac
}

confirm() {  # message -> 0 upload, 1 cancel, 2 no dialog program
  case "$OS" in
    Darwin)
      osascript -e 'on run argv' -e 'activate' -e 'display dialog (item 1 of argv) with title "ftree" buttons {"Cancel", "Upload"} default button "Upload" cancel button "Cancel" with icon note' \
        -e 'end run' "$1" >/dev/null 2>&1 ;;
    *)
      if command -v zenity >/dev/null 2>&1; then
        zenity --question --no-markup --title=ftree --ok-label=Upload --cancel-label=Cancel --width=420 --text="$1" 2>/dev/null
      elif command -v kdialog >/dev/null 2>&1; then
        kdialog --title ftree --yes-label Upload --no-label Cancel --yesno "$1" 2>/dev/null
      elif command -v notify-send >/dev/null 2>&1; then
        [ "$(notify-send -w -u critical -A upload=Upload -A cancel=Cancel ftree "$1" 2>/dev/null)" = upload ]
      else
        return 2
      fi ;;
  esac
}

choose() {  # files|folder prompt -> the chosen paths, one per line; 1 cancelled, 2 no picker program
  case "$OS" in
    Darwin)
      if [ "$1" = folder ]; then what="choose folder"; else what="choose file"; fi
      osascript -e 'on run argv' -e 'activate' \
        -e "set fs to ($what with prompt (item 1 of argv) with multiple selections allowed)" \
        -e 'set out to ""' -e 'repeat with f in fs' -e 'set out to out & POSIX path of f & linefeed' -e 'end repeat' \
        -e 'return out' -e 'end run' "$2" 2>/dev/null ;;
    *)
      if command -v zenity >/dev/null 2>&1; then
        if [ "$1" = folder ]; then
          zenity --file-selection --directory --multiple --separator='
' --title="$2" 2>/dev/null
        else
          zenity --file-selection --multiple --separator='
' --title="$2" 2>/dev/null
        fi
      elif command -v kdialog >/dev/null 2>&1; then
        if [ "$1" = folder ]; then kdialog --title "$2" --getexistingdirectory "$HOME" 2>/dev/null
        else kdialog --title "$2" --getopenfilename "$HOME" --multiple --separate-output 2>/dev/null; fi
      else
        return 2
      fi ;;
  esac
}

report() {  # job state msg -> the server's reply
  curl -s -m 10 -H "X-Ftree-Token: $TOKEN" --data-urlencode "id=$1" --data-urlencode "state=$2" \
    --data-urlencode "msg=$3" "$BASE/job" 2>/dev/null
}

uniq_path() {  # dir name -> dir/name, or "dir/name (1).ext" ... when taken
  case "$2" in ?*.*) stem=${2%.*}; ext=.${2##*.} ;; *) stem=$2; ext= ;; esac
  p="$1/$2"; i=1
  while [ -e "$p" ] || [ -L "$p" ]; do p="$1/$stem ($i)$ext"; i=$((i + 1)); done
  printf '%s' "$p"
}

is_blocked() {  # keys, credentials, browser profiles: never uploaded, whatever the server asks for
  case "/$1/" in
    */.ssh/*|*/.gnupg/*|*/.aws/*|*/.kube/*|*/.docker/*|*/.azure/*|*/.password-store/*|*/Keychains/*|\
    */.mozilla/*|*/google-chrome/*|*/chromium/*|*/Google/Chrome/*|*/BraveSoftware/*|*/Firefox/Profiles/*) return 0 ;;
  esac
  case "$(basename "$1")" in
    .env|.env.*|*.env|id_rsa*|id_ed25519*|id_ecdsa*|id_dsa*|*.pem|*.p12|*.pfx|*.ppk|*.kdbx|\
    .netrc|.git-credentials|.pgpass|.npmrc|.pypirc) return 0 ;;
  esac
  return 1
}

download() {  # job url name
  name=$(printf '%s' "$3" | tr -d '/\\')
  case "$name" in ''|.|..) name=download ;; esac
  if ! mkdir -p "$DEST"; then report "$1" error "can't create $DEST" >/dev/null; return; fi
  tmp="$DEST/.$name.ftree-part"
  if curl -sf -H "X-Ftree-Token: $TOKEN" -o "$tmp" "$BASE$2"; then
    out=$(uniq_path "$DEST" "$name")
    mv "$tmp" "$out"
    report "$1" done "$out" >/dev/null
    notify "Downloaded from $SERVER" "$(basename "$out")"
  else
    rm -f "$tmp"
    report "$1" error "download failed" >/dev/null
    notify ftree "Download failed: $name"
  fi
}

upload() {  # job server-folder local-path...
  id=$1; sdest=$2; shift 2
  [ -e "$1" ] || [ -L "$1" ] || return 0  # dropped on another computer of yours: that one's helper takes it
  if [ -z "$PICKED" ]; then
    case $(report "$id" claim "") in *'"ok": true'*) ;; *) return 0 ;; esac
  fi
  list=$(mktemp "${TMPDIR:-/tmp}/ftree-up.XXXXXX") || return
  n=0; names=""; blocked=""; dirs=""
  for p in "$@"; do
    b=$(basename "$p")
    if is_blocked "$p"; then blocked="$blocked${blocked:+, }$b"; continue; fi
    [ -e "$p" ] || continue
    printf '%s\n' "$p" >> "$list"
    n=$((n + 1))
    [ -d "$p" ] && dirs=1
    if [ $n -le 8 ]; then names="$names
   $b$([ -d "$p" ] && printf '/   (folder)')"; fi
  done
  [ $n -gt 8 ] && names="$names
   ... and $((n - 8)) more"
  if [ $n -eq 0 ]; then
    rm -f "$list"
    report "$id" error "nothing to upload${blocked:+ (never sent: $blocked)}" >/dev/null
    return
  fi
  msg="Upload to $SERVER:$sdest
$names"
  [ -n "$blocked" ] && msg="$msg

Never sent (keys / credentials): $blocked"
  [ -n "$dirs" ] && msg="$msg

Folders leave out .env files, keys and credentials."
  if [ -n "$PICKED" ]; then rc=0; else confirm "$msg"; rc=$?; fi  # picked here = already chosen by you
  if [ $rc -ne 0 ]; then
    rm -f "$list"
    if [ $rc -eq 2 ]; then report "$id" error "no dialog program on this computer: install zenity" >/dev/null
    else report "$id" cancelled "" >/dev/null; fi
    return
  fi
  report "$id" uploading "" >/dev/null
  fail=""
  while IFS= read -r p; do
    b=$(basename "$p")
    if [ -d "$p" ]; then
      (cd "$(dirname "$p")" && set -f && tar -czf - $EXCL "$b") |
        curl -sf -H "X-Ftree-Token: $TOKEN" -H "X-Ftree-Job: $id" -H "X-Ftree-Kind: tgz" \
          -H "X-Ftree-Name: $(urlenc "$b")" -T - "$BASE/upload" >/dev/null || fail="$fail${fail:+, }$b"
    else
      curl -sf -H "X-Ftree-Token: $TOKEN" -H "X-Ftree-Job: $id" -H "X-Ftree-Kind: file" \
        -H "X-Ftree-Name: $(urlenc "$b")" -T "$p" "$BASE/upload" >/dev/null || fail="$fail${fail:+, }$b"
    fi
  done < "$list"
  rm -f "$list"
  if [ -n "$fail" ]; then
    report "$id" error "failed: $fail" >/dev/null
    notify ftree "Upload failed: $fail"
  else
    report "$id" done "${blocked:+never sent: $blocked}" >/dev/null
    notify "Uploaded to $SERVER" "$n item(s) to $sdest"
  fi
}

pick() {  # job server-folder files|folder: u / U in ftree, the picker opens here
  id=$1; sdest=$2
  case $(report "$id" claim "") in *'"ok": true'*) ;; *) return 0 ;; esac
  if [ "$3" = folder ]; then what="a folder"; else what="files"; fi
  list=$(choose "$3" "Upload $what to $SERVER:$sdest"); rc=$?
  if [ $rc -eq 2 ]; then report "$id" error "no file picker on this computer: install zenity" >/dev/null; return; fi
  if [ $rc -ne 0 ] || [ -z "$list" ]; then report "$id" cancelled "" >/dev/null; return; fi
  oldifs=$IFS; IFS='
'; set -f
  set -- $list
  IFS=$oldifs; set +f
  PICKED=1 upload "$id" "$sdest" "$@"
}

is_image() { case "$1" in *.[Pp][Nn][Gg]|*.[Jj][Pp][Gg]|*.[Jj][Pp][Ee][Gg]|*.[Gg][Ii][Ff]|*.[Ww][Ee][Bb][Pp]) return 0 ;; esac; return 1; }

clip_read() {  # file -> the clipboard picture into file (png) / prints the path of a copied image file;
  # 1 no picture, 2 no clipboard program
  case "$OS" in
    Darwin)
      # an image file copied in Finder first (its clipboard also holds the file's icon as a picture)
      f=$(osascript -e 'try' -e 'return POSIX path of (the clipboard as «class furl»)' -e 'end try' -e 'return ""' 2>/dev/null)
      if [ -n "$f" ] && is_image "$f" && [ -f "$f" ]; then printf '%s' "$f"; return 0; fi
      r=$(osascript -e 'on run argv' -e 'try' -e 'set d to (the clipboard as «class PNGf»)' -e 'on error' \
            -e 'return "none"' -e 'end try' \
            -e 'set f to open for access (POSIX file (item 1 of argv)) with write permission' \
            -e 'set eof f to 0' -e 'write d to f' -e 'close access f' -e 'return "png"' -e 'end run' "$1" 2>/dev/null)
      [ "$r" = png ] && return 0
      return 1 ;;
  esac
  # Linux: Wayland, else X11 (the helper started from your desktop's terminal knows the display)
  if [ -n "$WAYLAND_DISPLAY" ] && command -v wl-paste >/dev/null 2>&1; then
    types=$(wl-paste --list-types 2>/dev/null); get() { wl-paste --no-newline --type "$1" 2>/dev/null; }
  elif command -v xclip >/dev/null 2>&1 && [ -n "${DISPLAY:-}" ]; then
    types=$(xclip -selection clipboard -t TARGETS -o 2>/dev/null); get() { xclip -selection clipboard -t "$1" -o 2>/dev/null; }
  else
    return 2
  fi
  for t in image/png image/jpeg image/webp image/gif; do
    printf '%s\n' "$types" | grep -qx "$t" || continue
    out=$1; [ "$t" = image/png ] || out="$1.${t#image/}"
    get "$t" > "$out" && [ -s "$out" ] || continue
    [ "$out" = "$1" ] || printf '%s' "$out"
    return 0
  done
  if printf '%s\n' "$types" | grep -qx text/uri-list; then  # an image file copied in the file manager
    f=$(get text/uri-list | tr -d '\r' | grep '^file://' | head -n 1 | sed 's|^file://[^/]*||')
    f=$(printf '%b' "$(printf '%s' "$f" | sed 's/%\([0-9A-Fa-f][0-9A-Fa-f]\)/\\x\1/g')")
    [ -n "$f" ] && { printf '%s' "$f"; return 0; }
  fi
  return 1
}

clip() {  # job server-folder: Alt+V in cs, the clipboard picture goes up
  id=$1
  case $(report "$id" claim "") in *'"ok": true'*) ;; *) return 0 ;; esac
  tmp=$(mktemp "${TMPDIR:-/tmp}/ftree-clip.XXXXXX") || { report "$id" error "can't make a temp file" >/dev/null; return; }
  src=$(clip_read "$tmp"); rc=$?
  if [ $rc -eq 2 ]; then
    rm -f "$tmp"
    if [ -n "$WAYLAND_DISPLAY" ]; then why="install wl-clipboard (wl-paste)"; else why="install xclip"; fi
    report "$id" error "no-tool: $why on this computer" >/dev/null; return
  fi
  name="clip-$(date +%Y%m%d-%H%M%S)"
  if [ $rc -ne 0 ]; then rm -f "$tmp"; report "$id" error "no-image" >/dev/null; return; fi
  if [ -z "$src" ]; then src=$tmp; name="$name.png"
  else
    case "$src" in "$tmp".*) name="$name.${src##*.}" ;;
      *) if ! is_image "$src" || ! [ -f "$src" ]; then rm -f "$tmp"; report "$id" error "no-image" >/dev/null; return; fi
         if is_blocked "$src"; then rm -f "$tmp"; report "$id" error "never sent: $(basename "$src")" >/dev/null; return; fi
         name=$(basename "$src") ;;
    esac
  fi
  report "$id" uploading "" >/dev/null
  if curl -sf -H "X-Ftree-Token: $TOKEN" -H "X-Ftree-Job: $id" -H "X-Ftree-Kind: file" \
      -H "X-Ftree-Name: $(urlenc "$name")" -T "$src" "$BASE/upload" >/dev/null; then
    report "$id" done "" >/dev/null
  else
    report "$id" error "upload failed" >/dev/null
  fi
  case "$src" in "$tmp"*) rm -f "$src" ;; esac
  rm -f "$tmp"
}

handle() {  # one line from the server: download<TAB>job<TAB>url<TAB>name | upload<TAB>job<TAB>dir<TAB>path...
  oldifs=$IFS; IFS=$TAB; set -f
  set -- $1
  IFS=$oldifs; set +f
  case "$1" in
    download) download "$2" "$3" "$4" & ;;
    upload) shift; upload "$@" & ;;
    pick) pick "$2" "$3" "$4" & ;;
    clip) clip "$2" "$3" & ;;
  esac
}

serve() {  # $1 = bg: give up after 30 min without the tunnel (ssh starts it again next time)
  mkdir -p "$STATE"
  echo $$ > "$PIDF"
  SUB=
  # stopping: also the connection and its reader (children of the subshell), else they'd go on as a ghost
  trap 'rm -f "$PIDF"; if [ -n "$SUB" ]; then pkill -P "$SUB"; kill "$SUB"; fi 2>/dev/null; exit 0' INT TERM
  away=0
  while :; do
    (curl -sN -y 40 -Y 1 -H "X-Ftree-Token: $TOKEN" \
        "$BASE/agent-events?u=$FUSER&os=$OS&v=$VERSION&dest=$(urlenc "$DEST")" 2>/dev/null |
      while IFS= read -r line; do handle "$line"; done) &
    SUB=$!
    wait $SUB
    if curl -s -o /dev/null -m 3 "$BASE/status"; then away=0; else away=$((away + 5)); fi
    if [ "$1" = bg ] && [ $away -ge 1800 ]; then break; fi
    sleep 5
  done
  rm -f "$PIDF"
}

case "$1" in
  --bg)
    running && exit 0
    mkdir -p "$STATE"
    nohup sh "$0" --serve-bg >> "$STATE/log" 2>&1 < /dev/null &
    exit 0 ;;
  --serve-bg) serve bg ;;
  --stop)
    if running; then kill "$(cat "$PIDF")"; echo "ftree-get stopped"; else echo "ftree-get is not running"; fi ;;
  --status)
    if running; then echo "ftree-get is running (pid $(cat "$PIDF")), saving to $DEST"
    else echo "ftree-get is not running"; fi ;;
  ""|--fg)
    if running; then echo "ftree-get already runs in the background (ftree-get --stop first)"; exit 1; fi
    echo "ftree-get: waiting for ftree on localhost:$PORT, saving to $DEST (Ctrl+C stops)"
    serve fg ;;
  *) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
