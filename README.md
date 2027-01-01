# cs — a tmux workspace for Claude Code

`cs` opens a tmux tab per folder: **ftree** (a VS Code-style file tree with previews) on the left,
**Claude Code** on the right. It adds themes, a cheat sheet, attention highlights when Claude waits on
you, and buttons in the top bar.

![cs: file tree on the left, Claude Code on the right, tabs on top](docs/screenshots/workspace.png)

The top bar shows your tabs. ◆ means Claude in that tab is waiting for you, ● means it finished. ftree
colours files by git status (**M** modified, **U** new) and marks folders with a dot when something inside changed.

### Previews and extras

| | |
|---|---|
| ![Markdown preview](docs/screenshots/markdown.png) **Enter on Markdown / HTML**: rendered preview (`e` = source in vim) | ![Picture preview](docs/screenshots/image.png) **Enter on a picture**: shown in the terminal, sharp in kitty / ghostty |
| ![Live log viewer](docs/screenshots/logs.png) **Enter on a log**: live viewer that follows new lines, search, wrap | ![Cheat sheet](docs/screenshots/cheatsheet.png) **Alt+/**: every key on one sheet |
| ![Theme menu](docs/screenshots/themes.png) **Alt+T**: four themes, animations, idle scene, noob / pro buttons | ![Gargantua idle scene: the cat flies out of the black hole on a rainbow](docs/screenshots/scene.png) **Alt+L, or after idle**: pixel scene. In **Gargantua** (`cs vibe set theme space`) a cat in a space suit circles a black hole, falls in and comes back out in style |
| ![The cat kicks the black hole away](docs/screenshots/space-kick.png) It also kicks the hole off the screen... | ![The cat bounces the black hole on its head](docs/screenshots/space-play.png) ...or plays ball with it (`cs vibe scene kick\|play\|fall`) |
| ![Neon Arcade theme](docs/screenshots/arcade.png) **Neon Arcade** theme | Office files and PDFs open as a text view too (sheets as a grid), and audio plays in a browser player tab. |

<sub>The screenshots use a made-up demo project and the Gargantua theme (`cs vibe set theme space`; the default is Lofi Dusk) with the
`space` mod for Claude Code. Retake them with `tools/screenshots.sh`.</sub>

## Local vs server

cs runs in two modes:

| | `--local` (your laptop) | `--server` (shared box people ssh into) |
|---|---|---|
| sessions | one: `claude-<your login>` | one per person, `cs` asks "who are you?" |
| `b` on a page / PDF / office file | opens in your own app | browser tab through the ssh tunnel |
| `D` download | shows the file in Finder / file manager | saves to the laptop (helper or browser tab) |
| drop files onto the tree | **copies** them into the folder | uploads from the laptop (helper) |
| audio | player tab opens in your browser | player tab via the tunnel |
| click a file path in Claude's output | same | selected in the tree + preview (`path:12` = at that line) |
| `y` in the vim preview | your clipboard | your laptop's clipboard (OSC 52) |
| `Alt+V` paste a picture or copied files (PDF, Word, Markdown, …) | picture: Claude Code's own `Ctrl+V`; files: their paths | laptop clipboard → server → Claude |
| `S` / `u` / `U` laptop helper | not needed | install helper / upload pickers |

## Install

```sh
git clone https://github.com/tesla1900/cs.git && cd cs
./install.sh --local                              # macOS / Linux laptop
./install.sh --server --ssh-target user@host      # shared server
```

**Needs:** tmux 3.3+, python3 3.8+, git, vim, less 582+, and [Claude Code](https://docs.anthropic.com/en/docs/claude-code).
**Optional:** ffmpeg (picture previews, odd audio formats), jq (status line).

macOS: `brew install tmux vim less ffmpeg jq`. In iTerm2, set Profiles → Keys → Left Option key to **Esc+** so the
Alt shortcuts work. kitty and ghostty show pictures sharp, other terminals show them as coloured blocks.

The installer:
- copies `bin/*` to `~/.local/bin`, `lib/cs/vibe.py` to `~/.local/lib/cs`, and configs to `~/.config/{cs,ftree}`
- installs `tmux/tmux.conf` as `~/.tmux.conf`. Per-machine tweaks go in `~/.config/cs/tmux.local.conf`, which
  survives updates. On a Mac without `tmux-256color` terminfo the installer writes `screen-256color` there.
- puts `rich` and `pypdf` into `~/.local/lib/ftree-py` for Markdown/HTML/PDF previews
- merges `claude/settings.template.json` into `~/.claude/settings.json`. It adds the `cs-attn` attention hooks,
  the status line, the **usage-dock** mod (ctx / 5h / 7d usage bars above the prompt) and the **copy-buttons** mod
  (click `⧉ copy` under a code block or link in a reply), and keeps your own settings.
- backs up every file it replaces as `<file>.bak-<date>`

It's safe to run again after `git pull`. Switch modes by re-running with the other flag. Local mode is just the
file `~/.config/cs/local`, or `CS_LOCAL=1` in the environment.

## Use

```sh
cs                  # tree | claude in the current folder
cs new [name] [dir] # same, named / elsewhere
cs ls [--all]       # your tabs (all people's on a server)
cs go               # reattach after closing the terminal / reconnecting
cs done [name]      # close a tab
cs mode noob|pro    # noob = [+ claude] [✕ claude] buttons top right; pro = keys only
cs vibe             # look & motion: themes dusk / arcade / xmas / space, animations, idle scene
```

Press **Alt+/** in tmux (or `?` in the tree) for every key. Some of them:

| key | |
|---|---|
| Alt+←↑→↓ | move between panes |
| Alt+[ / Alt+] / Alt+1..9 | previous / next / nth tab |
| Alt+n / Alt+s / Alt+w | new Claude beside / below, close pane |
| Alt+T / Alt+L | theme menu / idle scene |
| Enter (tree) | open: vim popup, rendered Markdown/HTML, office/PDF text view, live log viewer, picture, audio |
| e / b / D (tree) | edit in vim / open in browser or app / download or reveal |
| drag a row onto a folder | move (z undoes); folders in `~/.config/ftree/locked-folders` need "confirm" typed |

## Layout

```
bin/            cs, cs-* (attention, buttons, keys sheet, paste, picker, vibe), ftree + ftree-* (audio/browser
                daemon, docs, image, log, render previews)
lib/cs/vibe.py  themes, palettes, sprites, idle scene: shared by everything
lib/cs/space.py the space theme's scene: black hole + astronaut cat
config/         keys.txt (the Alt+/ sheet), vim preview config + colour schemes
tmux/tmux.conf
share/ftree/agent/   laptop helper (ftree-get) templates, served by ftree-audio in server mode
ftree-setup/    one-step tunnel + helper setup people run on their laptop (server mode)
claude/         settings template, status line, mods/usage-dock, mods/copy-buttons, mods/xmas and mods/space (local plugin marketplace;
                xmas and space are off by default: `claude plugin install space@local-mods`; each shows
                only on its own cs theme)
```

When you add or change a key, add it to `config/cs/keys.txt` in the same change.

Screenshots: `tools/ansi2html.py` turns `tmux capture-pane -e -p` output into a framed HTML terminal (Nerd Font,
gap-free block characters). A headless Chromium screenshot of that page gives the PNG.
