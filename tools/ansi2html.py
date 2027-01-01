#!/usr/bin/env python3
"""ansi2html.py CAPTURE.ansi OUT.html COLS ROWS TITLE FONT_DIR [BG] — tmux capture-pane -e output -> framed terminal HTML."""
import html, sys, unicodedata

src, out, COLS, ROWS, TITLE = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
FONT_DIR = sys.argv[6]
DEF_FG, DEF_BG = "#d3d6ee", sys.argv[7] if len(sys.argv) > 7 else "#1b1c2e"
CW, CH, FS = 9, 19, 15  # cell px, font px

BASE16 = ["#1b1c2e", "#e5788f", "#8fdcb4", "#e8c07d", "#86a8f0", "#e892c4", "#7fd6e6", "#d3d6ee",
          "#7a7ea3", "#e5788f", "#8fdcb4", "#e8c07d", "#86a8f0", "#e892c4", "#7fd6e6", "#ffffff"]


def c256(n):
    if n < 16:
        return BASE16[n]
    if n < 232:
        n -= 16
        lv = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (lv[n // 36], lv[(n // 6) % 6], lv[n % 6])
    g = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (g, g, g)


def parse(text):
    rows = []
    st = {"fg": None, "bg": None, "b": False, "d": False, "i": False, "u": False, "r": False}  # tmux carries colours on to the next line
    for line in text.split("\n")[:ROWS]:
        cells = []
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "\x1b" and i + 1 < len(line) and line[i + 1] == "[":
                j = i + 2
                while j < len(line) and not ("@" <= line[j] <= "~"):
                    j += 1
                if j < len(line) and line[j] == "m":
                    ps = [int(p) if p.isdigit() else 0 for p in line[i + 2:j].replace(":", ";").split(";")] or [0]
                    k = 0
                    while k < len(ps):
                        p = ps[k]
                        if p == 0:
                            st = {"fg": None, "bg": None, "b": False, "d": False, "i": False, "u": False, "r": False}
                        elif p == 1: st["b"] = True
                        elif p == 2: st["d"] = True
                        elif p == 3: st["i"] = True
                        elif p == 4: st["u"] = True
                        elif p == 7: st["r"] = True
                        elif p == 22: st["b"] = st["d"] = False
                        elif p == 23: st["i"] = False
                        elif p == 24: st["u"] = False
                        elif p == 27: st["r"] = False
                        elif 30 <= p <= 37: st["fg"] = BASE16[p - 30]
                        elif 90 <= p <= 97: st["fg"] = BASE16[p - 90 + 8]
                        elif 40 <= p <= 47: st["bg"] = BASE16[p - 40]
                        elif 100 <= p <= 107: st["bg"] = BASE16[p - 100 + 8]
                        elif p == 39: st["fg"] = None
                        elif p == 49: st["bg"] = None
                        elif p in (38, 48) and k + 1 < len(ps):
                            key = "fg" if p == 38 else "bg"
                            if ps[k + 1] == 5 and k + 2 < len(ps):
                                st[key] = c256(ps[k + 2]); k += 2
                            elif ps[k + 1] == 2 and k + 4 < len(ps):
                                st[key] = "#%02x%02x%02x" % tuple(ps[k + 2:k + 5]); k += 4
                        k += 1
                i = j + 1
                continue
            if ch == "\x1b":  # other escapes (OSC 8 links): skip to ST
                j = line.find("\x1b\\", i + 1)
                i = j + 2 if j >= 0 else len(line)
                continue
            w = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else (0 if unicodedata.combining(ch) else 1)
            if w == 0 and cells:
                cells[-1] = (cells[-1][0] + ch,) + cells[-1][1:]
            else:
                cells.append((ch, dict(st), w))
                if w == 2:
                    cells.append(("", dict(st), 0))
            i += 1
        rows.append(cells)
    while len(rows) < ROWS:
        rows.append([])
    return rows


BLOCK_LOW = {"▁": 1, "▂": 2, "▃": 3, "▄": 4, "▅": 5, "▆": 6, "▇": 7, "█": 8}


def cell_html(ch, st, w):
    fg, bg = st["fg"] or DEF_FG, st["bg"] or DEF_BG
    if st["r"]:
        fg, bg = bg, fg
    if st["d"]:
        fg = fg + "aa"
    width = CW * (2 if w == 2 else 1)
    style = f"width:{width}px;background:{bg};"
    if ch in BLOCK_LOW:
        pct = BLOCK_LOW[ch] * 12.5
        style += f"background:linear-gradient(to top,{fg} {pct}%,{bg} {pct}%);"
        ch = ""
    elif ch == "▀":
        style += f"background:linear-gradient({fg} 50%,{bg} 50%);"; ch = ""
    elif ch == "▌":
        style += f"background:linear-gradient(to right,{fg} 50%,{bg} 50%);"; ch = ""
    elif ch == "▐":
        style += f"background:linear-gradient(to right,{bg} 50%,{fg} 50%);"; ch = ""
    else:
        style += f"color:{fg};"
        if st["b"]: style += "font-weight:700;"
        if st["i"]: style += "font-style:italic;"
        if st["u"]: style += "text-decoration:underline;"
    return f'<span style="{style}">{html.escape(ch) if ch.strip() else "&nbsp;"}</span>'


# not in JetBrains Mono Nerd Font: its nearest look-alikes
rows = parse(open(src, encoding="utf-8", errors="replace").read().replace("⧉", "\uf0c5").replace("⏵", "▶"))
body = []
for cells in rows:
    parts, used = [], 0
    for ch, st, w in cells:
        if w == 0:
            continue
        if used + w > COLS:
            break
        parts.append(cell_html(ch, st, w)); used += w
    if used < COLS:
        parts.append(f'<span style="width:{(COLS - used) * CW}px;background:{DEF_BG}">&nbsp;</span>')
    body.append('<div class="r">' + "".join(parts) + "</div>")

W, H = COLS * CW, ROWS * CH
doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: T; src: url("file://{FONT_DIR}/JetBrainsMonoNerdFontMono-Regular.ttf"); font-weight: 400; }}
@font-face {{ font-family: T; src: url("file://{FONT_DIR}/JetBrainsMonoNerdFontMono-Bold.ttf"); font-weight: 700; }}
html, body {{ margin: 0; background: transparent; }}
.win {{ margin: 28px; display: inline-block; border-radius: 12px; overflow: hidden; background: {DEF_BG};
       box-shadow: 0 18px 50px rgba(0,0,0,.45), 0 0 0 1px rgba(255,255,255,.07); }}
.bar {{ height: 34px; display: flex; align-items: center; padding: 0 14px; background: #14152a;
        font: 13px -apple-system, "DejaVu Sans", sans-serif; color: #7a7ea3; position: relative; }}
.dot {{ width: 12px; height: 12px; border-radius: 50%; margin-right: 8px; }}
.title {{ position: absolute; left: 0; right: 0; text-align: center; pointer-events: none; }}
.term {{ padding: 10px 12px 12px; width: {W}px; height: {H}px; }}
.r {{ height: {CH}px; white-space: pre; display: flex; }}
.r span {{ display: inline-block; height: {CH}px; line-height: {CH}px; font-family: T, "DejaVu Sans Mono", "Noto Color Emoji", monospace;
          font-size: {FS}px; overflow: visible; text-align: left; flex: none; }}
</style></head><body><div class="win"><div class="bar">
<span class="dot" style="background:#e5788f"></span><span class="dot" style="background:#e8c07d"></span>
<span class="dot" style="background:#8fdcb4"></span><span class="title">{html.escape(TITLE)}</span></div>
<div class="term">{''.join(body)}</div></div></body></html>"""
open(out, "w").write(doc)
print(W + 24 + 56, H + 34 + 22 + 56)
