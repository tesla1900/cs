<# : ftree-setup.cmd - this top part is for cmd; PowerShell reads it as a comment
@echo off
setlocal
set "FTREE_SETUP=%~f0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "iex ([IO.File]::ReadAllText($env:FTREE_SETUP))"
set "RC=%ERRORLEVEL%"
echo.
pause
exit /b %RC%
#>
# ftree tunnel setup, run on YOUR Windows computer: double-click this file, or from cmd / PowerShell /
# Windows Terminal run   .\ftree-setup.cmd   (Git Bash, WSL, Linux, macOS: sh ftree-setup.sh)
# You must already be able to ssh into the server. Nothing secret is in this file: the real installer
# comes over your own ssh login, then
#  1. %USERPROFILE%\.ssh\config: your entry for the server gets "LocalForward 8790 localhost:8790"
#     (backup first), or a new "Host <server login>" entry is added. PuTTY: set the tunnel by hand, shown at the end
#  2. the ftree-get helper is installed and starts at login (D in ftree saves to Downloads, drag-drop uploads)
# Run it again any time; it only adds what is missing.
& {
$ErrorActionPreference = 'Continue'
$TargetDefault = '__CS_SSH_TARGET__'  # filled in by install.sh --server --ssh-target user@host
if ($TargetDefault -like '__*') { $TargetDefault = '' }
function Fail($msg) { Write-Host "X  $msg" -ForegroundColor Red; exit 1 }

Write-Host 'ftree tunnel setup'
Write-Host ''
$ssh = Get-Command ssh.exe -ErrorAction SilentlyContinue
$plink = Get-Command plink.exe -ErrorAction SilentlyContinue
if (-not $ssh -and -not $plink) {
  Fail ("no ssh found. Install the OpenSSH client: Settings > System > Optional features > Add > 'OpenSSH Client'" +
        " (or as admin: Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0), then run this again.")
}
if ($ssh) { $exe = $ssh.Source; $pre = @('-o', 'ClearAllForwardings=yes') } else { $exe = $plink.Source; $pre = @('-batch') }

$Target = Read-Host "How do you ssh into the server? [$TargetDefault] (or your alias$(if (-not $ssh) { ' / PuTTY session name' }))"
$Target = ($Target -replace '^\s*ssh\s+', '').Trim()
if (-not $Target) { $Target = $TargetDefault }
if ($Target -notmatch '^[A-Za-z0-9@._:-]+$') { Fail "`"$Target`" doesn't look like user@host or an alias" }
# the address your ssh really goes to (alias -> HostName), so the installer finds your existing entry
$HostName = ''
if ($ssh) { $HostName = (& $exe -G $Target 2>$null | Where-Object { $_ -match '^hostname ' } | Select-Object -First 1) -replace '^hostname ', '' }
if (-not $HostName) { $HostName = ($Target -split '@')[-1] }
if ($HostName -notmatch '^[A-Za-z0-9._:-]+$') { Fail "can't work out the server address from `"$Target`"" }

Write-Host "Connecting to $Target ..."
$out = @(& $exe @pre $Target 'cat ~/.config/cs/users 2>/dev/null; echo ftree-ok')
if ($LASTEXITCODE -ne 0 -or -not ($out -contains 'ftree-ok')) {
  Fail "ssh $Target failed. Check that it works by itself first:  ssh $Target"
}
$names = @($out | Where-Object { $_ -ne 'ftree-ok' -and $_ -match '^[A-Za-z0-9._-]+$' })

Write-Host ''
if ($names.Count) {
  Write-Host 'Your name in cs (the name you pick when cs asks "who are you?"):'
  for ($i = 0; $i -lt $names.Count; $i++) { Write-Host ('  {0,2}) {1}' -f ($i + 1), $names[$i]) }
  $pick = (Read-Host 'Number or name').Trim()
  if ($pick -match '^\d+$' -and [int]$pick -ge 1 -and [int]$pick -le $names.Count) { $Name = $names[[int]$pick - 1] } else { $Name = $pick }
} else {
  $Name = (Read-Host 'Your name in cs (the name you pick when cs asks "who are you?")').Trim()
}
if ($Name -notmatch '^[A-Za-z0-9._-]+$') { Fail "name must be letters, digits, . _ - (got `"$Name`")" }

$inst = @(& $exe @pre $Target "FTREE_SERVER_HOST='$HostName' ~/.local/bin/ftree-audio --installer ps1 '$Name'")
if ($LASTEXITCODE -ne 0) { Fail "couldn't fetch the installer from the server" }
$inst = $inst -join "`n"
if ($inst -notmatch 'Installs ftree-get') { Fail 'the server sent something unexpected (is ftree on it up to date?)' }

Write-Host ''
Invoke-Expression $inst
Write-Host ''
if (-not $ssh) {
  Write-Host "PuTTY: open your session > Connection > SSH > Tunnels: source port 8790, destination localhost:8790, Add, then save the session."
}
Write-Host 'Done. Close your ssh window (if one is open) and connect again: the tunnel comes with it.'
}
