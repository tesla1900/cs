ftree tunnel setup (for people who can already ssh into the server)

Windows (cmd, PowerShell, Windows Terminal):
  double-click ftree-setup.cmd
  or in a terminal, in the folder you saved it to:   .\ftree-setup.cmd
  If Windows warns "Windows protected your PC": More info > Run anyway.

Linux, macOS, WSL, Git Bash (any shell: bash, zsh, fish ...):
  sh ftree-setup.sh

It asks two things: how you ssh in (user@host, or your ssh alias; Enter = the default shown)
and your cs name (pick the number). Then it adds the 8790 tunnel to your ssh config (backup first)
and installs the ftree-get helper. After that, just reconnect with ssh as usual
Safe to run again; it only adds what is missing.
