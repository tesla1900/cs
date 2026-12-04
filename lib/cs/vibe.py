"""cs vibe — the shared look of the cs workspace: palettes, per-person settings, pixel sprites.

Used by cs-vibe (CLI), ftree, ftree-render, cs-keys, cs-pick and the vim previews, so every tool
draws from the same two palettes (dusk = muted neon, arcade = vivid synthwave).

Settings live per person in ~/.config/cs/vibe/<name>.conf (key=value lines) (name = tmux session claude-<name>):
  theme  dusk | arcade        mode  on | calm | off  (calm = colours, no motion; off = no extras)
  idle   minutes before the lofi scene appears, 0 = never
  level  noob | pro           (noob = [+ claude] [✕ claude] buttons top right; pro = keys only)
"""
import math, os, sys, time

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "cs", "vibe")
BIN = os.path.expanduser("~/.local/bin/cs-vibe")

THEMES = {
    "dusk": dict(label="Lofi Dusk", blurb="muted neon, easy on the eyes",
                 bg="#1b1c2e", panel="#25263d", line="#3a3c5c", fg="#d3d6ee", dim="#7a7ea3",
                 pink="#e892c4", cyan="#7fd6e6", violet="#b69cf0", amber="#e8c07d", mint="#8fdcb4",
                 red="#e5788f", blue="#86a8f0", orange="#eba083"),
    "arcade": dict(label="Neon Arcade", blurb="vivid synthwave, full RGB",
                   bg="#120f24", panel="#1d1838", line="#3d3270", fg="#efeaff", dim="#8c82c4",
                   pink="#ff4fb8", cyan="#29f0ff", violet="#a56bff", amber="#ffd23f", mint="#3dffa0",
                   red="#ff4d6d", blue="#4d8bff", orange="#ff8a3d"),
}
DEFAULT_THEME = "dusk"
COLOR_KEYS = ("bg", "panel", "line", "fg", "dim", "pink", "cyan", "violet", "amber", "mint", "red", "blue", "orange")
DRIFT = ("violet", "pink", "amber", "mint", "cyan", "blue")  # the badge slowly walks through these
DRIFT_PERIOD = 240.0  # seconds for one full lap
IDLE_CHOICES = (5, 10, 20, 0)
MODES = ("on", "calm", "off")
LEVELS = ("noob", "pro")  # noob is the default for everyone who never picked one
DEFAULTS = {"theme": DEFAULT_THEME, "mode": "on", "idle": 5, "level": "noob"}

# one place says what colour each kind of code token gets; the vim scheme, the rich/Pygments theme
# and the preview cards in the menu are all generated from it
SYNTAX = {"comment": "dim", "keyword": "pink", "string": "mint", "number": "orange", "constant": "amber",
          "function": "cyan", "type": "violet", "builtin": "blue", "decorator": "blue", "operator": "pink",
          "punct": "punct", "variable": "fg", "tag": "pink", "attr": "violet", "error": "red"}


# ---------------------------------------------------------------- colour helpers
def rgb(h):
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hx(c):
    return "#%02x%02x%02x" % tuple(int(round(max(0, min(255, v)))) for v in c)


def mix(a, b, t):
    a, b = (rgb(a) if isinstance(a, str) else a), (rgb(b) if isinstance(b, str) else b)
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def mixh(a, b, t):
    return hx(mix(a, b, t))


def theme(name):
    key = name if name in THEMES else DEFAULT_THEME
    t = dict(THEMES[key])
    t["name"] = key
    t["punct"] = mixh(t["fg"], t["dim"], 0.5)
    return t


def to256(h):
    """Nearest xterm-256 colour index (curses can't do truecolor)."""
    r, g, b = rgb(h) if isinstance(h, str) else h
    levels = (0, 95, 135, 175, 215, 255)

    def near(v):
        return min(range(6), key=lambda i: abs(levels[i] - v))
    ci = (near(r), near(g), near(b))
    cube = (levels[ci[0]], levels[ci[1]], levels[ci[2]])
    gi = max(0, min(23, round((((r + g + b) / 3) - 8) / 10)))
    gv = 8 + 10 * gi
    d = lambda c: sum((x - y) ** 2 for x, y in zip(c, (r, g, b)))
    return 232 + gi if d((gv, gv, gv)) < d(cube) else 16 + 36 * ci[0] + 6 * ci[1] + ci[2]


def fgc(c):
    c = rgb(c) if isinstance(c, str) else tuple(int(v) for v in c)
    return "\033[38;2;%d;%d;%dm" % c


def bgc(c):
    c = rgb(c) if isinstance(c, str) else tuple(int(v) for v in c)
    return "\033[48;2;%d;%d;%dm" % c


# ---------------------------------------------------------------- per-person settings
def clean_who(who):
    ok = who and all(c.isalnum() or c in "_.-" for c in who) and who.isascii()
    return who if ok else "_default"


def person_from_session(session):
    return session[len("claude-"):] if session and session.startswith("claude-") else ""


def prefs_path(who):
    return os.path.join(CONF, clean_who(who) + ".conf")


def load_prefs(who):
    d = dict(DEFAULTS, chosen=False)
    try:
        with open(prefs_path(who)) as f:
            for line in f:
                k, _, v = line.strip().partition("=")
                if k in d:
                    d[k] = v == "1" if k == "chosen" else v
    except OSError:
        pass
    if d["theme"] not in THEMES:
        d["theme"] = DEFAULT_THEME
    if d["mode"] not in MODES:
        d["mode"] = "on"
    if d["level"] not in LEVELS:
        d["level"] = "noob"
    try:
        d["idle"] = int(d["idle"])
    except (TypeError, ValueError):
        d["idle"] = 5
    return d


def save_prefs(who, d):
    os.makedirs(CONF, exist_ok=True)
    tmp = prefs_path(who) + ".tmp"
    with open(tmp, "w") as f:
        f.write(f"theme={d['theme']}\nmode={d['mode']}\nidle={d['idle']}\nlevel={d.get('level', 'noob')}\nchosen={1 if d.get('chosen') else 0}\n")
    os.replace(tmp, prefs_path(who))


def who_am_i(session=None):
    import subprocess
    """Which person: explicit session, FTREE_USER (ftree's popups), the tmux session of this pane, CS_USER."""
    if session:
        return person_from_session(session)
    if os.environ.get("FTREE_USER"):
        return os.environ["FTREE_USER"]
    if os.environ.get("TMUX"):
        cmd = ["tmux", "display-message", "-p"] + (["-t", os.environ["TMUX_PANE"]] if os.environ.get("TMUX_PANE") else [])
        try:
            s = subprocess.run(cmd + ["#S"], capture_output=True, text=True, timeout=2).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            s = ""
        if person_from_session(s):
            return person_from_session(s)
    return os.environ.get("CS_USER", "")


def my_theme(session=None):
    return theme(load_prefs(who_am_i(session))["theme"])


def prefs_mtime(who):
    try:
        return os.stat(prefs_path(who)).st_mtime
    except OSError:
        return 0.0


# ---------------------------------------------------------------- tmux
def tmux(*args):
    import subprocess
    try:
        return subprocess.run(["tmux", *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None


def apply_session(session):
    """Push this person's theme and motion settings into their tmux session (colours are @t_* user options
    that the global styles in ~/.tmux.conf read, so each session can look different)."""
    pr = load_prefs(person_from_session(session))
    t = theme(pr["theme"])
    target = f"={session}:"
    cmd = []
    for k in COLOR_KEYS:
        cmd += ["set-option", "-t", target, f"@t_{k}", t[k], ";"]
    # attention highlight (cs-attn): dim amber for the tab pulse, faint pane tints; @v_motion turns the pulse off
    cmd += ["set-option", "-t", target, "@t_amber2", mixh(t["amber"], t["bg"], .45), ";",
            "set-option", "-t", target, "@t_tint_wait", mixh(t["bg"], t["amber"], .07), ";",
            "set-option", "-t", target, "@t_tint_done", mixh(t["bg"], t["mint"], .05), ";",
            "set-option", "-t", target, "@v_motion", pr["mode"], ";",
            "set-option", "-t", target, "@v_level", pr["level"], ";"]  # noob = top-right Claude buttons
    cmd += ["set-option", "-t", target, "@t_name", t["name"], ";",
            "set-option", "-t", target, "status-interval", "2" if pr["mode"] == "on" else "15", ";",
            "set-option", "-t", target, "lock-after-time", "0", ";",  # idle is watched by maybe_lock(), see below
            "set-option", "-t", target, "lock-command", f"{BIN} scene", ";",
            "refresh-client", "-S"]
    tmux(*cmd)


def live_sessions():
    r = tmux("list-sessions", "-F", "#S")
    return [s for s in (r.stdout.split() if r else []) if s == "claude" or s.startswith("claude-")]


# ---------------------------------------------------------------- status bar (called by tmux every 2 s)
EQ = "▁▂▃▄▅▆▇█"


def drift_color(t, now=None):
    now = time.time() if now is None else now
    pos = (now % DRIFT_PERIOD) / DRIFT_PERIOD * len(DRIFT)
    i = int(pos)
    return mixh(t[DRIFT[i % len(DRIFT)]], t[DRIFT[(i + 1) % len(DRIFT)]], pos - i)


def equalizer(t, now, n=7):
    step = int(now // 2)
    out = []
    for i in range(n):
        v = 0.5 + 0.5 * math.sin(step * (0.9 + 0.37 * i) + i * 1.7)
        v *= 0.55 + 0.45 * math.sin(step * 0.31 + i * 2.3)
        h = max(0, min(7, int(abs(v) * 8)))
        out.append(f"#[fg={mixh(t['pink'], t['cyan'], i / (n - 1))}]{EQ[h]}")
    return "".join(out)


def maybe_lock(session, pr, activity, attached, locked):
    """Idle scene: tmux's own lock-after-time never fires here, so the status job (runs every few seconds
    while someone is attached) starts the scene itself once the session has had no input for `idle` minutes.
    tmux hands in #{session_activity} #{session_attached} #{@v_locked} as arguments (no extra process).
    @v_locked remembers the activity stamp we already showed it for, so it can't fire twice for the same
    quiet spell; after a key dismisses it, it comes back after another full idle period (a screensaver)."""
    if pr["mode"] == "off" or pr["idle"] <= 0 or not activity.isdigit() or attached in ("", "0") or locked == activity:
        return
    limit = float(os.environ.get("CS_VIBE_IDLE_SECONDS") or pr["idle"] * 60)
    if time.time() - int(activity) >= limit:
        target = f"={session}:"
        tmux("set-option", "-t", target, "@v_locked", activity, ";", "lock-session", "-t", target)


def pulse_borders(session, now):
    """Attention pulse (cs-attn): flip @attn_ph on windows whose Claude waits on you; pane-border-style in
    ~/.tmux.conf reads it (amber / dim amber). Same 2 s phase as the tab pill. Only borders repaint (~2 KB)."""
    ph = str(int(now // 2) % 2)
    r = tmux("list-windows", "-t", f"={session}", "-F", "#{window_id} #{@w_attn}")
    cmd = []
    for line in (r.stdout if r else "").splitlines():
        wid, _, st = line.partition(" ")
        if st == "wait":
            cmd += ["set-option", "-w", "-t", wid, "@attn_ph", ph, ";"]
    if cmd:
        tmux(*cmd[:-1])


def status_right(session, activity="", attached="", locked="", attn=""):
    pr = load_prefs(person_from_session(session))
    t = theme(pr["theme"])
    now = time.time()
    maybe_lock(session, pr, activity, attached, locked)
    if attn == "wait" and pr["mode"] == "on" and attached not in ("", "0"):
        pulse_borders(session, now)
    clock = time.strftime("%H:%M", time.localtime(now))
    if pr["mode"] == "off":
        return f"#[bg={t['violet']},fg={t['bg']},bold] {clock} #[default]"
    acc = drift_color(t, now) if pr["mode"] == "on" else t["violet"]
    dither = "".join(f"#[fg={mixh(t['bg'], acc, f)},bg={t['bg']}]{ch}" for ch, f in (("░", .35), ("▒", .6), ("▓", .85)))
    eq = (equalizer(t, now) + " ") if pr["mode"] == "on" else ""
    return f"{eq}{dither}#[fg={t['bg']},bg={acc},bold] {clock} #[default]"


# ---------------------------------------------------------------- generated colour schemes
def pygments_style(name):
    """A Pygments Style class in the theme's colours (rich Syntax / Markdown code blocks)."""
    from pygments.style import Style
    from pygments.token import (Comment, Error, Generic, Keyword, Name, Number, Operator, Punctuation, String, Text,
                                Token)
    t = theme(name)
    c = lambda k: t[SYNTAX[k]]
    styles = {
        Token: t["fg"], Text: t["fg"], Comment: "italic " + c("comment"), Comment.Preproc: c("decorator"),
        Keyword: c("keyword"), Keyword.Constant: c("constant"), Keyword.Type: c("type"),
        Operator: c("operator"), Operator.Word: c("keyword"), Punctuation: c("punct"),
        Name: t["fg"], Name.Builtin: c("builtin"), Name.Function: c("function"), Name.Function.Magic: c("builtin"),
        Name.Class: "bold " + c("type"), Name.Namespace: c("type"), Name.Exception: c("type"),
        Name.Decorator: c("decorator"), Name.Tag: c("tag"), Name.Attribute: c("attr"), Name.Constant: c("constant"),
        Name.Variable: t["fg"], Name.Variable.Magic: c("builtin"),
        String: c("string"), String.Escape: c("number"), String.Interpol: c("number"), String.Doc: "italic " + c("comment"),
        Number: c("number"), Generic.Heading: "bold " + t["pink"], Generic.Subheading: "bold " + t["violet"],
        Generic.Deleted: t["red"], Generic.Inserted: t["mint"], Generic.Emph: "italic", Generic.Strong: "bold",
        Generic.Error: t["red"], Generic.Prompt: t["dim"], Error: t["red"],
    }
    return type("Lofi" + name.title(), (Style,), {"background_color": t["bg"], "styles": styles})


def rich_theme(name):
    from rich.theme import Theme
    t = theme(name)
    return Theme({
        "markdown.h1": f"bold {t['pink']}", "markdown.h1.border": t["pink"], "markdown.h2": f"bold {t['violet']}",
        "markdown.h3": f"bold {t['cyan']}", "markdown.h4": f"bold {t['blue']}", "markdown.h5": f"bold {t['mint']}",
        "markdown.h6": f"bold {t['amber']}", "markdown.code": f"{t['amber']} on {t['panel']}",
        "markdown.code_block": f"{t['fg']} on {t['panel']}", "markdown.link": t["cyan"],
        "markdown.link_url": f"underline {t['blue']}", "markdown.item.bullet": f"bold {t['pink']}",
        "markdown.item.number": f"bold {t['amber']}", "markdown.block_quote": f"italic {t['dim']}",
        "markdown.hr": t["line"], "markdown.em": "italic", "markdown.strong": f"bold {t['fg']}",
        "markdown.s": f"strike {t['dim']}", "markdown.table.header": f"bold {t['violet']}",
        "markdown.table.border": t["line"],
    })


def rich_syntax_theme(name):
    from rich.syntax import PygmentsSyntaxTheme
    return PygmentsSyntaxTheme(pygments_style(name))


def vim_scheme(name):
    t = theme(name)
    c = lambda k: t[SYNTAX[k]]
    L = [f"\" generated by cs-vibe from the {t['label']} palette — don't edit, run: cs-vibe install-vim",
         "hi clear", "if exists('syntax_on') | syntax reset | endif", "set background=dark",
         f"let g:colors_name = 'lofi_{name}'"]

    def hi(group, fg=None, bg=None, gui="NONE"):
        L.append(f"hi {group} guifg={fg or 'NONE'} guibg={bg or 'NONE'} gui={gui} cterm={gui}")
    hi("Normal", t["fg"], t["bg"])
    hi("NonText", t["line"], t["bg"]); hi("EndOfBuffer", t["bg"], t["bg"]); hi("SpecialKey", t["line"])
    hi("Comment", c("comment"), gui="italic"); hi("Constant", c("constant")); hi("String", c("string"))
    hi("Character", c("string")); hi("Number", c("number")); hi("Boolean", c("constant")); hi("Float", c("number"))
    hi("Identifier", t["fg"]); hi("Function", c("function"))
    hi("Statement", c("keyword")); hi("Conditional", c("keyword")); hi("Repeat", c("keyword"))
    hi("Label", c("keyword")); hi("Operator", c("operator")); hi("Keyword", c("keyword")); hi("Exception", c("keyword"))
    hi("PreProc", c("decorator")); hi("Include", c("keyword")); hi("Define", c("keyword")); hi("Macro", c("decorator"))
    hi("PreCondit", c("decorator")); hi("Type", c("type")); hi("StorageClass", c("keyword"))
    hi("Structure", c("type")); hi("Typedef", c("type")); hi("Special", c("number")); hi("SpecialChar", c("number"))
    hi("Tag", c("tag")); hi("Delimiter", c("punct")); hi("SpecialComment", c("comment"), gui="italic")
    hi("Debug", c("error")); hi("Underlined", t["cyan"], gui="underline"); hi("Ignore", t["dim"])
    hi("Error", t["red"], t["panel"], "bold"); hi("Todo", t["bg"], t["amber"], "bold")
    hi("LineNr", t["dim"], t["bg"]); hi("CursorLineNr", t["pink"], t["panel"], "bold")
    hi("CursorLine", None, t["panel"]); hi("CursorColumn", None, t["panel"]); hi("ColorColumn", None, t["panel"])
    hi("SignColumn", t["dim"], t["bg"]); hi("FoldColumn", t["dim"], t["bg"]); hi("Folded", t["dim"], t["panel"])
    hi("VertSplit", t["line"], t["bg"]); hi("Visual", None, t["line"]); hi("VisualNOS", None, t["line"])
    hi("Search", t["bg"], t["amber"]); hi("IncSearch", t["bg"], t["pink"], "bold"); hi("CurSearch", t["bg"], t["pink"], "bold")
    hi("MatchParen", t["pink"], t["line"], "bold")
    hi("StatusLine", t["pink"], t["panel"], "bold"); hi("StatusLineNC", t["dim"], t["panel"])
    hi("TabLine", t["dim"], t["panel"]); hi("TabLineSel", t["pink"], t["line"], "bold"); hi("TabLineFill", None, t["panel"])
    hi("Pmenu", t["fg"], t["panel"]); hi("PmenuSel", t["bg"], t["violet"], "bold")
    hi("PmenuSbar", None, t["line"]); hi("PmenuThumb", None, t["violet"])
    hi("WildMenu", t["bg"], t["pink"]); hi("Title", t["pink"], gui="bold"); hi("Directory", t["blue"])
    hi("ErrorMsg", t["red"], gui="bold"); hi("WarningMsg", t["amber"]); hi("MoreMsg", t["mint"]); hi("ModeMsg", t["pink"], gui="bold")
    hi("Question", t["mint"]); hi("SpellBad", t["red"], gui="underline"); hi("SpellCap", t["amber"], gui="underline")
    hi("DiffAdd", t["mint"], mixh(t["bg"], t["mint"], .18)); hi("DiffDelete", t["red"], mixh(t["bg"], t["red"], .18))
    hi("DiffChange", None, mixh(t["bg"], t["amber"], .14)); hi("DiffText", t["amber"], mixh(t["bg"], t["amber"], .3), "bold")
    hi("htmlTagName", c("tag")); hi("htmlArg", c("attr")); hi("htmlSpecialTagName", c("tag"))
    hi("htmlH1", t["pink"], gui="bold"); hi("htmlBold", gui="bold"); hi("htmlItalic", gui="italic")
    hi("markdownH1", t["pink"], gui="bold"); hi("markdownH2", t["violet"], gui="bold"); hi("markdownH3", t["cyan"], gui="bold")
    hi("markdownHeadingDelimiter", t["dim"]); hi("markdownCode", t["amber"]); hi("markdownCodeBlock", t["amber"])
    hi("markdownCodeDelimiter", t["dim"]); hi("markdownLinkText", t["cyan"], gui="underline"); hi("markdownUrl", t["blue"])
    hi("markdownListMarker", t["pink"], gui="bold"); hi("markdownBold", t["fg"], gui="bold"); hi("markdownItalic", t["fg"], gui="italic")
    hi("markdownBlockquote", t["dim"], gui="italic")
    hi("yamlKey", t["violet"]); hi("jsonKeyword", t["violet"]); hi("jsonString", c("string"))
    hi("shVariable", t["cyan"]); hi("shDerefSimple", t["cyan"]); hi("shQuote", c("string"))
    hi("pythonDecorator", c("decorator")); hi("pythonBuiltin", c("builtin")); hi("pythonFunction", c("function"))
    hi("diffAdded", t["mint"]); hi("diffRemoved", t["red"]); hi("diffFile", t["violet"], gui="bold"); hi("diffLine", t["cyan"])
    return "\n".join(L) + "\n"


def install_vim():
    d = os.path.expanduser("~/.config/ftree/vim/colors")
    os.makedirs(d, exist_ok=True)
    for name in THEMES:
        with open(os.path.join(d, f"lofi_{name}.vim"), "w") as f:
            f.write(vim_scheme(name))
    return d


# ---------------------------------------------------------------- pixel canvas (half blocks: 2 pixels per cell)
class Canvas:
    """Pixels are (r,g,b); a cell shows the pixel above (▀ foreground) and below (background).
    flush() writes only the cells that changed since last time, so a frame costs bytes for what moved."""

    def __init__(self, w, h, ox=0, oy=0):
        self.w, self.h, self.ox, self.oy = w, h, ox, oy
        self.px = [[(0, 0, 0)] * w for _ in range(h * 2)]
        self.txt = {}
        self.last = {}

    def fill(self, c):
        for row in self.px:
            row[:] = [c] * self.w
        self.txt.clear()

    def put(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h * 2:
            self.px[y][x] = c

    def get(self, x, y):
        return self.px[y][x] if 0 <= x < self.w and 0 <= y < self.h * 2 else (0, 0, 0)

    def text(self, x, yc, s, fg):
        for i, ch in enumerate(s):
            if 0 <= x + i < self.w and 0 <= yc < self.h:
                self.txt[(x + i, yc)] = (ch, fg)

    def blit(self, rows, x, y, pal, flip=False):
        for j, row in enumerate(rows):
            for i, ch in enumerate(row[::-1] if flip else row):
                if ch != "." and ch in pal:
                    self.put(x + i, y + j, pal[ch])

    def flush(self, out, full=False):
        buf, cur, sgr = [], None, None
        for yc in range(self.h):
            for x in range(self.w):
                top, bot = self.px[2 * yc][x], self.px[2 * yc + 1][x]
                tx = self.txt.get((x, yc))
                cell = (top, bot, tx)
                if not full and self.last.get((x, yc)) == cell:
                    continue
                self.last[(x, yc)] = cell
                if cur != (x, yc):
                    buf.append("\033[%d;%dH" % (self.oy + yc + 1, self.ox + x + 1))
                if tx:
                    want, ch = (tx[1], top), tx[0]
                else:
                    want, ch = (top, bot), "▀"
                if sgr != want:
                    buf.append(fgc(want[0]) + bgc(want[1]))
                    sgr = want
                buf.append(ch)
                cur = (x + 1, yc)
        out.write("".join(buf))
        out.flush()


class Term:
    """Alternate screen, hidden cursor, raw keys on /dev/tty; any key stops a scene."""

    def __init__(self):
        self.tty = open("/dev/tty", "r+b", buffering=0)
        self.fd = self.tty.fileno()

    def __enter__(self):
        import termios, tty
        self.old = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)
        self.out = open(self.fd, "w", encoding="utf-8", closefd=False, buffering=1 << 16)
        self.out.write("\033[?1049h\033[?25l\033[?7l\033[2J")
        self.out.flush()
        return self

    def __exit__(self, *exc):
        import termios
        try:
            self.out.write("\033[0m\033[?7h\033[?25h\033[?1049l")
            self.out.flush()
        finally:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old)
            termios.tcflush(self.fd, termios.TCIFLUSH)

    def size(self):
        try:
            s = os.get_terminal_size(self.fd)
            return s.columns, s.lines
        except OSError:
            return 80, 24

    def key(self, timeout):
        """Bytes typed within timeout seconds (b'' if none)."""
        import select
        if select.select([self.fd], [], [], timeout)[0]:
            return os.read(self.fd, 256)
        return b""


# ---------------------------------------------------------------- pixel art
CAT = {  # 14x12 sitting cat looking at the moon; K body, E eyes
    "a": ["..K...K.......", "..KK.KK.......", "..KKKKK.......", "..KEKEK.......", "..KKKKK.......", "...KKK........",
          "..KKKKK.......", ".KKKKKKK......", ".KKKKKKKK.....", ".KKKKKKKKK...K", ".KKKKKKKKKKKK.", "..KKKKKKKKKK.."],
    "b": ["..K...K.......", "..KK.KK.......", "..KKKKK.......", "..KEKEK.......", "..KKKKK.......", "...KKK........",
          "..KKKKK.......", ".KKKKKKK......", ".KKKKKKKK....K", ".KKKKKKKKK..KK", ".KKKKKKKKKKKK.", "..KKKKKKKKKK.."],
}
MUG = [("AAAAA.."), ("BBBBBBB"), ("BBBBB.B"), ("BBBBBBB"), (".BBBB..")]
PLANT = ["..M.M..", ".MMMMM.", "..MMM..", "...M...", ".PPPPP.", "..PPP.."]
FONT = {  # 5x7 pixel letters for the splash logo
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
}


# Walking cat, side view facing right (flipped for left): 17x11 px, feet on row 10.
CAT_W, CAT_H = 17, 11
CAT_BODY = {0: "............K...K", 1: "............KKKKK", 2: "............KKKEK", 3: "..KKKKKKKKKKKKKKK",
            4: ".KKKKKKKKKKKKKKK.", 5: ".KKKKKKKKKKKKKKK.", 6: "..KKKKKKKKKKKKK.."}
CAT_TAIL = [[(0, 4), (0, 3), (0, 2), (1, 1)], [(0, 4), (0, 3), (1, 2), (2, 1)],
            [(0, 4), (0, 3), (0, 2), (0, 1)], [(0, 4), (0, 3), (1, 2), (1, 1), (2, 0)]]
TAIL_SEQ = (0, 1, 0, 2, 3, 2)
# one foot-offset per phase: foot reaches forward (+1), passes under (0), pushes back (-1), then lifts and swings.
# Three stance frames move the foot back 1 px each, matching the 1 px the body advances per frame, so it
# doesn't slide; the diagonal pairs (front-near + back-far, front-far + back-near) are two phases apart, so
# at least two feet are always down.
STEP_OFF = (1, 0, -1, None)
LEGS = (("BF", 4, 0, "S"), ("FF", 13, 2, "S"), ("BN", 2, 2, "K"), ("FN", 11, 0, "K"))  # name, x, phase lag, shade


def cat_pixels(phase, tail, blink, stand):
    """(x, y, kind) pixels of the walking cat; kinds K body, S far leg, R moonlit back, E eye. Drawn far legs
    first, then the body, then the near legs."""
    bob = 0 if stand else (1 if phase in (1, 3) else 0)  # body rises a pixel while the legs pass under it
    body = []
    for y, row in CAT_BODY.items():
        for x, ch in enumerate(row):
            if ch == "K":
                body.append((x, y - bob, "R" if y == 3 and 3 <= x <= 11 else "K"))
            elif ch == "E":
                body.append((x, y - bob, "K" if blink else "E"))
    body += [(x, y - bob, "K") for x, y in CAT_TAIL[tail]]

    def leg(a, ph, kind):
        top, off, out = 6 if bob else 7, None if stand else STEP_OFF[ph], []
        out += [(a, y, kind) for y in range(top, 9)]
        if off is None and not stand:  # swing: knee bent, paw lifted off the ground
            return out + [(a + 1, 9, kind)]
        off = off or 0
        return out + [(a + (1 if off > 0 else 0), 9, kind), (a + off, 10, kind), (a + off + 1, 10, kind)]
    far = [px for n, a, lag, k in LEGS if k == "S" for px in leg(a, (phase + lag) % 4, k)]
    near = [px for n, a, lag, k in LEGS if k == "K" for px in leg(a, (phase + lag) % 4, k)]
    return far + body + near


class Cat:
    """The sill cat: sits (tail swish, blinks), stands up, strolls to another spot, stands, sits down again.
    Movement is per frame (1 px, one gait phase), so the feet match the ground whatever the frame rate."""

    def __init__(self, x, lo, hi):
        import random
        self.rnd = random.Random()
        self.x, self.lo, self.hi, self.face = x, lo, max(lo, hi), -1
        self.mode, self.until, self.phase, self.frame, self.target = "sit", 5.0, 0, 0, x

    def walking(self):
        return self.mode == "walk"

    def step(self, now):
        self.frame += 1
        if self.mode == "sit" and now >= self.until:
            span = [x for x in range(self.lo, self.hi + 1) if abs(x - self.x) >= 12] or [self.lo, self.hi]
            self.target = self.rnd.choice(span)
            self.face = 1 if self.target > self.x else -1
            self.mode, self.until = "up", now + .7
        elif self.mode == "up" and now >= self.until:
            self.mode, self.phase = "walk", 0
        elif self.mode == "walk":
            self.x += self.face
            self.phase = (self.phase + 1) % 4
            if (self.x - self.target) * self.face >= 0:
                self.x, self.mode, self.until = self.target, "down", now + .9
        elif self.mode == "down" and now >= self.until:
            self.mode, self.until = "sit", now + self.rnd.uniform(7, 16)

    def draw(self, cv, t, ground, now):
        body = mixh(t["panel"], t["violet"], .55 if t["name"] == "dusk" else .45)
        rim, far = mixh(body, t["fg"], .35), mixh(body, t["bg"], .28)
        if self.mode == "sit":
            frame = CAT["a" if int(now * 1.2) % 2 == 0 else "b"]
            blink = int(now) % 7 == 0 and (now % 1) < .25
            flip = self.face > 0
            x0, y0 = self.x + 1, ground - len(frame)
            cv.blit(frame, x0, y0, {"K": body, "E": body if blink else t["amber"]}, flip)
            for i in (2, 6):  # moonlight on the ear tips
                cv.put(x0 + (13 - i if flip else i), y0, rim)
            return
        walk = self.mode == "walk"
        pal = {"K": body, "S": far, "R": rim, "E": t["amber"]}
        for x, y, kind in cat_pixels(self.phase if walk else 1, TAIL_SEQ[(self.frame // 2) % 6] if walk else 0,
                                     False, not walk):
            cv.put(self.x + (x if self.face > 0 else CAT_W - 1 - x), ground - CAT_H + y, pal[kind])


class Scene:
    """A lofi night window: sky, moon (a striped sun in arcade), stars, skyline with flickering windows,
    drifting clouds, rain, a sill with a cat, a steaming mug and a plant."""

    def __init__(self, w, h, t, rain=True):
        import random
        self.w, self.h, self.H, self.t, self.rain = w, h, h * 2, t, rain
        r = random.Random(7)
        top, low = t["bg"], mixh(t["panel"], t["violet"], .28 if t["name"] == "dusk" else .42)
        self.sky = [mixh(top, low, (y / max(self.H - 1, 1)) ** 1.5) for y in range(self.H)]
        self.stars = [(r.randrange(w), r.randrange(max(2, int(self.H * .55))), r.random() * 6.3, .8 + r.random() * 1.6)
                      for _ in range(max(6, w * self.H // 420))]
        self.clouds = [(r.randrange(w), int(self.H * (.10 + .17 * i)) + 2, 9 + r.randrange(7), 2 + r.randrange(2),
                        .6 + r.random() * .7) for i in range(3)]
        self.far, self.near = [], []
        for layer, lst, lo, hi in ((0, self.far, .22, .45), (1, self.near, .12, .32)):
            x = -r.randrange(4)
            while x < w:
                bw = r.randrange(5, 11)
                lst.append((x, bw, int(self.H * r.uniform(lo, hi))))
                x += bw + r.randrange(0, 2)
        self.drops = [[r.randrange(w), r.randrange(self.H), 1 + r.randrange(2)] for _ in range(max(4, w * h // 420))]
        self.cat = Cat(max(3, w - 19), 8, w - CAT_W - 1)
        self.mug_x = max(11, w - 29)
        self.frame = 0

    def moon(self, cv, now):
        t, w, H = self.t, self.w, self.H
        r = max(4, int(min(w, H) * .12))
        cx, cy = int(w * .78), int(H * .24)
        for y in range(cy - 2 * r, cy + 2 * r + 1):
            for x in range(cx - 2 * r, cx + 2 * r + 1):
                d = math.hypot(x - cx, y - cy)
                if d > 2 * r or not (0 <= y < H):
                    continue
                if d <= r:
                    if t["name"] == "arcade":
                        if y > cy + r * .2 and (y - cy) % 4 == 3:
                            continue
                        cv.put(x, y, mix(t["amber"], t["pink"], (y - (cy - r)) / (2 * r)))
                    elif math.hypot(x - (cx + r * .45), y - (cy - r * .25)) > r * .92:
                        cv.put(x, y, mix("#f4ead0", t["amber"], (y - (cy - r)) / (2 * r) * .6))
                else:
                    cv.put(x, y, mix(cv.get(x, y), t["pink"] if t["name"] == "arcade" else t["amber"], .16 * (1 - (d - r) / r)))

    def draw(self, cv, now, show_cat=True):
        t, w, H = self.t, self.w, self.H
        for y in range(H):
            row = rgb(self.sky[y])
            cv.px[y][:] = [row] * w
        for x, y, ph, sp in self.stars:
            b = math.sin(now * sp * .5 + ph)  # 3 levels: a star changes colour only when it crosses one
            cv.put(x, y, mix(cv.get(x, y), t["fg"], .15 if b < -.2 else .4 if b < .55 else .75))
        self.moon(cv, now)
        for cx, cy, rx, ry, sp in self.clouds:
            x0 = int((cx + now * sp * .6) % (w + 2 * rx + 8)) - rx - 4
            for y in range(cy - 2 * ry, cy + ry + 1):
                for x in range(x0 - rx, x0 + rx + 1):
                    if ((x - x0) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1 or \
                            ((x - x0 + rx * .45) / (rx * .55)) ** 2 + ((y - cy + ry * .8) / (ry * 1.3)) ** 2 <= 1:
                        cv.put(x, y, mix(cv.get(x, y), t["violet"], .2))
        ground = H - 3
        for layer, blds, tint in ((0, self.far, .16), (1, self.near, .05)):
            body = mixh(t["bg"], t["violet"], tint) if layer == 0 else mixh(t["bg"], "#000000", .35)
            for bi, (x0, bw, bh) in enumerate(blds):
                for y in range(ground - bh, ground):
                    for x in range(x0, x0 + bw):
                        cv.put(x, y, body)
                if layer == 1:
                    for j in range(0, bh - 3, 3):
                        for i in range(1, bw - 1, 2):
                            epoch = int(now / 9 + (bi * 3 + i + j) % 7)
                            hsh = ((bi * 73856093) ^ (i * 19349663) ^ (j * 83492791) ^ (epoch * 2654435761)) & 0xffff
                            if hsh % 100 < 30:
                                col = (t["amber"], t["pink"], t["cyan"])[hsh % 3 if t["name"] == "arcade" else (0 if hsh % 5 else 1)]
                                cv.put(x0 + i, ground - bh + 2 + j, mix(body, col, .85))
        for y in range(ground, H):  # the sill
            for x in range(w):
                cv.put(x, y, t["panel"] if y > ground else mixh(t["panel"], t["violet"], .5))
        if self.rain:
            for d in self.drops:
                for k in range(2):
                    cv.put(d[0], d[1] - k, mix(cv.get(d[0], d[1] - k), t["cyan"], .5 - .2 * k))
        cv.blit(PLANT, 2, ground - len(PLANT), {"M": t["mint"], "P": mixh(t["orange"], t["bg"], .55)})
        mx = self.mug_x
        cv.blit(MUG, mx, ground - len(MUG), {"A": mixh(t["amber"], t["bg"], .35), "B": mixh(t["pink"], t["bg"], .25)})
        for k in range(3):  # steam
            sy = ground - len(MUG) - 1 - int((now * 2.2 + k * 2) % 6)
            cv.put(mx + 1 + k + int(round(math.sin(now * 2 + k * 2.1))), sy, mix(cv.get(mx + 1 + k, sy), t["fg"], .35 - .05 * ((ground - len(MUG) - sy)) / 1.0))
        if show_cat:
            self.cat.draw(cv, t, ground, now)

    def step(self, now=0.0):
        self.frame += 1
        self.cat.step(now)
        for d in self.drops:
            d[1] += d[2] + 1
            if d[1] >= self.H - 3:
                import random
                d[0], d[1] = random.randrange(self.w), -random.randrange(6)


def run_scene(theme_name, seconds=None):
    """Full-screen lofi scene until a key is pressed (lock-command after idle, or the menu preview)."""
    t = theme(theme_name)
    with Term() as tm:
        size = None
        t0 = time.time()
        while True:
            cur = tm.size()
            if cur != size:
                size = cur
                w, h = size
                cv, sc = Canvas(w, h), Scene(w, h, t)
                tm.out.write("\033[2J")
            now = time.time() - t0
            sc.draw(cv, now)
            cv.text(2, 0, time.strftime("%H:%M"), t["dim"])
            msg = "♪ lofi · any key to wake"
            cv.text((w - len(msg)) // 2, h - 1, msg, t["dim"])
            t1 = time.time()
            cv.flush(tm.out)
            lag = time.time() - t1  # a slow link makes the write block: back off instead of queueing frames
            delay = min(1.5, max(.2 if sc.cat.walking() else .33, lag * 3))
            sc.step(now)
            if tm.key(delay) or (seconds and now > seconds):
                return


LOGO_W = 2 * 5 * 2 + 2


def draw_logo(cv, t, lx, ly, reveal):
    """Big pixel "CS": drop shadow first, then the pink→cyan letters, with a bright edge sweeping right."""
    for layer in (0, 1):
        for gi, ch in enumerate("CS"):
            for j, row in enumerate(FONT[ch]):
                for i, c in enumerate(row):
                    if c != "#":
                        continue
                    for dx in (0, 1):
                        for dy in (0, 1):
                            x, y = lx + gi * 12 + i * 2 + dx, ly + j * 2 + dy
                            if x - lx >= reveal:
                                continue
                            if layer == 0:
                                cv.put(x + 1, y + 1, mixh(t["bg"], t["violet"], .55))
                                continue
                            col = mix(t["pink"], t["cyan"], (x - lx) / LOGO_W)
                            cv.put(x, y, mix(col, "#ffffff", .7) if reveal - (x - lx) < 3 else col)


def run_splash(theme_name):
    """~1 second pixel intro; any key skips. Silent no-op on a small terminal or a non-tty."""
    if not sys.stdout.isatty() or os.environ.get("CS_NO_SPLASH"):
        return
    try:
        tm = Term()
    except OSError:
        return
    t = theme(theme_name)
    W, Hc = tm.size()
    if W < 50 or Hc < 16:
        return
    w, h = min(W - 2, 64), 14
    ox, oy = (W - w) // 2, max(0, (Hc - h) // 2 - 1)
    with tm:
        cv, sc = Canvas(w, h, ox, oy), Scene(w, h, t, rain=False)
        t0, lw = time.time(), LOGO_W
        lx, ly = (w - lw) // 2 - 2, 3
        while True:
            now = time.time() - t0
            sc.draw(cv, now * 1.5)
            draw_logo(cv, t, lx, ly, min(1.0, max(0.0, (now - .15) / .55)) * (lw + 4))
            if now > .8:
                cv.text((w - 15) // 2, h - 3, "claude sessions", t["fg"])
            cv.flush(tm.out)
            if tm.key(.05) or now > 1.35:
                return


# ---------------------------------------------------------------- menu (first run + Alt+T)
SAMPLE = [  # (text, syntax kind) segments
    [("def ", "keyword"), ("greet", "function"), ("(", "punct"), ("name", "variable"), ("):", "punct")],
    [("    ", None), ("# say hi", "comment")],
    [("    ", None), ("return ", "keyword"), ("f\"hi {name}\"", "string"), (" + ", "operator"), ("42", "number")],
    [("class ", "keyword"), ("Cat", "type"), ("(", "punct"), ("Pet", "type"), ("):", "punct"), (" ...", "comment")],
]


def card_lines(name, selected, width):
    import re
    t = theme(name)
    inner = width - 4
    bd = t["pink"] if selected else t["line"]
    rst = "\033[0m"
    pad = lambda s, n: s + " " * max(0, n - len(re.sub(r"\033\[[0-9;]*m", "", s)))
    line = lambda body: f"{fgc(bd)}│{rst}{bgc(t['bg'])} {pad(body, inner)}{bgc(t['bg'])} {rst}{fgc(bd)}│{rst}"
    title = f" {'▶' if selected else ' '} {1 + list(THEMES).index(name)}  {t['label']} "
    lines = [f"{fgc(bd)}╭{title}{'─' * (width - 2 - len(title))}╮{rst}"]
    sw = "".join(f"{fgc(t[k])}██" for k in ("pink", "cyan", "violet", "amber", "mint", "red", "blue", "orange"))
    lines.append(line(sw))
    lines.append(line(f"{fgc(t['dim'])}{t['blurb'][:inner]}"))
    for seg in SAMPLE:
        lines.append(line("".join((fgc(t[SYNTAX[k]]) if k else "") + (("\033[3m" if k == "comment" else "") + s) + "\033[0m" + bgc(t["bg"])
                                  for s, k in seg)))
    lines.append(line(""))
    bar = (f"{fgc(t['violet'])}▐{bgc(t['violet'])}{fgc(t['bg'])} you {bgc(t['bg'])}{fgc(t['violet'])}▌ "
           f"{fgc(t['pink'])}1 api {fgc(t['dim'])}2 web  {fgc(t['pink'])}▃{fgc(t['mint'])}▅{fgc(t['cyan'])}▂{fgc(t['blue'])}▆ "
           f"{fgc(t['bg'])}{bgc(t['pink'])}14:07{bgc(t['bg'])}")
    lines.append(line(bar))
    lines.append(f"{fgc(bd)}╰{'─' * (width - 2)}╯{rst}")
    return lines


def run_menu(session, first=False):
    import re
    """Pick theme, motion and idle scene. Changes apply live; Enter keeps them, Esc puts things back."""
    who = person_from_session(session) if session else who_am_i()
    if not session and who:
        session = "claude-" + who
    pr0 = load_prefs(who)
    pr = dict(pr0)
    rows = ["theme", "mode", "idle", "level"]
    sel = 0

    def live():
        if session:
            save_prefs(who, dict(pr, chosen=True))
            apply_session(session)

    tm = Term()
    with tm:
        while True:
            W, Hc = tm.size()
            cw = max(30, min(38, (W - 5) // 2))
            left, right = (card_lines(n, pr["theme"] == n, cw) for n in THEMES)
            x0 = max(1, (W - (2 * cw + 2)) // 2)
            o = ["\033[H\033[2J"]
            t = theme(pr["theme"])
            title = f"welcome{', ' + who if who else ''} — pick your look" if first else "look & motion"
            o.append(f"\033[2;{x0}H{fgc(t['violet'])}▐{bgc(t['violet'])}{fgc(t['bg'])}\033[1m {title} \033[0m{fgc(t['violet'])}▌\033[0m")
            for i, (a, b) in enumerate(zip(left, right)):
                o.append(f"\033[{4 + i};{x0}H{a}  {b}")
            y = 4 + len(left) + 1

            def choices(opts, cur, fmt):
                return "   ".join((f"{fgc(t['pink'])}\033[1m‹ {fmt(v)} ›\033[0m" if v == cur else f"{fgc(t['dim'])}{fmt(v)}\033[0m") for v in opts)
            lab = lambda i, s: (f"{fgc(t['pink'])}\033[1m▸ {s}\033[0m" if sel == i else f"{fgc(t['fg'])}  {s}\033[0m")
            o.append(f"\033[{y};{x0}H{lab(0, 'Theme      ')}  {choices(list(THEMES), pr['theme'], lambda v: THEMES[v]['label'])}")
            o.append(f"\033[{y + 1};{x0}H{lab(1, 'Motion     ')}  {choices(MODES, pr['mode'], lambda v: v)}"
                     f"   {fgc(t['dim'])}calm = colours only · off = plain\033[0m")
            o.append(f"\033[{y + 2};{x0}H{lab(2, 'Idle scene ')}  {choices(IDLE_CHOICES, pr['idle'], lambda v: 'off' if not v else f'{v} min')}")
            o.append(f"\033[{y + 3};{x0}H{lab(3, 'Mode       ')}  {choices(LEVELS, pr['level'], lambda v: v)}"
                     f"   {fgc(t['dim'])}noob = + claude / ✕ claude buttons · pro = keys only\033[0m")
            hint = "←/→ change · ↑/↓ row · 1 2 theme · s splash · i scene · Enter keep · Esc undo"
            o.append(f"\033[{y + 5};{x0}H{fgc(t['dim'])}{hint[:W - x0 - 1]}\033[0m")
            if first:
                o.append(f"\033[{y + 6};{x0}H{fgc(t['dim'])}change it any time: Alt+T in tmux, or  cs vibe\033[0m")
            tm.out.write("".join(o))
            tm.out.flush()
            raw = tm.key(30)
            if not raw:
                continue
            keys = [b"\x1b"] if raw == b"\x1b" else re.findall(rb"\x1b\[[A-D]|\x1bO[A-D]|\x1b|.", raw, re.S)
            for k in keys:
                k = {b"\x1bOA": b"\x1b[A", b"\x1bOB": b"\x1b[B", b"\x1bOC": b"\x1b[C", b"\x1bOD": b"\x1b[D"}.get(k, k)
                if k == b"\x1b":  # lone Esc: undo
                    if session:
                        save_prefs(who, dict(pr0, chosen=True if first else pr0.get("chosen", False)))
                        apply_session(session)
                    return False
                if k in (b"\r", b"\n"):
                    live() if session else save_prefs(who, dict(pr, chosen=True))
                    return True
                if k in (b"q", b"\x03"):
                    return False
                step = {b"\x1b[C": 1, b"\x1b[D": -1, b"l": 1, b"h": -1}.get(k, 0)
                if k in (b"\x1b[A", b"k"):
                    sel = (sel - 1) % len(rows)
                elif k in (b"\x1b[B", b"j", b"\t"):
                    sel = (sel + 1) % len(rows)
                elif k in (b"1", b"2"):
                    pr["theme"], sel = list(THEMES)[int(k) - 1], 0
                    live()
                elif step:
                    key = rows[sel]
                    opts = {"theme": list(THEMES), "mode": list(MODES), "level": list(LEVELS)}.get(key, list(IDLE_CHOICES))
                    pr[key] = opts[(opts.index(pr[key]) + step) % len(opts)]
                    live()
                elif k in (b"s", b"i"):
                    tm.out.write("\033[?1049l"); tm.out.flush()
                    run_splash(pr["theme"]) if k == b"s" else run_scene(pr["theme"], seconds=8)
                    tm.out.write("\033[?1049h\033[?25l\033[?7l\033[2J")


def ensure(session):
    """cs calls this for every session start: first-time people choose a look, then it is applied."""
    who = person_from_session(session)
    if who and not load_prefs(who)["chosen"] and sys.stdin.isatty() and sys.stdout.isatty():
        try:
            run_menu(session, first=True)
        except OSError:
            pass
        pr = load_prefs(who)
        save_prefs(who, dict(pr, chosen=True))  # Esc on the first run keeps the default and doesn't ask again
    apply_session(session)
