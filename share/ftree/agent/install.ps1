# Installs ftree-get (ftree's helper for your computer) for __SUSER__@__SERVER__, Windows.
# Run in PowerShell on YOUR computer while the ssh tunnel is up:  irm "http://localhost:__PORT__/agent.ps1?..." | iex
#  1. writes %USERPROFILE%\.ftree\ftree-get.ps1 and starts it at login (Startup folder)
#  2. ~/.ssh/config: adds the tunnel to the existing entry for this server (backup first),
#     or adds a "Host <server login>" entry if there is none
#  3. starts the helper
& {
$Port = __PORT__
$Server = '__SERVER__'
$SUser = '__SUSER__'
$FUser = '__USER__'

# ---- 1. the helper ----
$dir = Join-Path $env:USERPROFILE '.ftree'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$helper = Join-Path $dir 'ftree-get.ps1'
if (Test-Path -LiteralPath $helper) {
  try { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $helper -Stop | Out-Null } catch {}
}
$code = @'
__HELPER__
'@
[IO.File]::WriteAllText($helper, $code, (New-Object Text.UTF8Encoding $true))
Write-Host "OK  helper installed: $helper"
$startup = [Environment]::GetFolderPath('Startup')
$vbs = Join-Path $startup 'ftree-get.vbs'
$cmd = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $helper + '"'
[IO.File]::WriteAllText($vbs, 'CreateObject("WScript.Shell").Run "' + $cmd.Replace('"', '""') + '", 0, False', [Text.Encoding]::Default)
Write-Host "OK  starts at login: $vbs"

# ---- 2. ~/.ssh/config ----
$sshDir = Join-Path $env:USERPROFILE '.ssh'
New-Item -ItemType Directory -Force -Path $sshDir | Out-Null
$conf = Join-Path $sshDir 'config'
$lines = @()
if (Test-Path -LiteralPath $conf) { $lines = @([IO.File]::ReadAllLines($conf)) }
# the first Host entry whose HostName (or Host pattern) is this server
$start = -1; $alias = ''; $hasLF = $false
$inHost = $false; $bStart = -1; $hit = $false; $lf = $false; $bAlias = ''
for ($i = 0; $i -le $lines.Count; $i++) {
  $l = if ($i -lt $lines.Count) { $lines[$i].Trim() } else { 'Host ftree-end-of-file' }
  if ($l -notmatch '^([^\s=#]+)\s*(?:=|\s)\s*(.*)$') { continue }
  $key = $matches[1].ToLower(); $val = $matches[2].Trim().Replace('"', '')
  if ($key -eq 'host' -or $key -eq 'match') {
    if ($inHost -and $hit) { $start = $bStart; $alias = $bAlias; $hasLF = $lf; break }
    $inHost = ($key -eq 'host'); $bStart = $i; $hit = $false; $lf = $false; $bAlias = ''
    if ($inHost) {
      foreach ($p in ($val -split '\s+')) {
        if ($p -eq $Server) { $hit = $true }
        if (-not $bAlias -and $p -notmatch '[*?!]') { $bAlias = $p }
      }
    }
    continue
  }
  if ($inHost -and $key -eq 'hostname' -and $val -eq $Server) { $hit = $true }
  if ($inHost -and $key -eq 'localforward' -and $val -match "^((localhost|127\.0\.0\.1):)?$Port\s") { $lf = $true }
}
$fwd = "    LocalForward $Port localhost:$Port"
$utf8 = New-Object Text.UTF8Encoding $false  # Windows ssh can't read a config that starts with a BOM
$backup = "$conf.bak-ftree-" + (Get-Date -Format 'yyyyMMdd-HHmmss')
if ($start -ge 0) {
  if (-not $alias) { $alias = $Server }
  if ($hasLF) { Write-Host "OK  ~/.ssh/config: `"Host $alias`" already has the tunnel" }
  else {
    Copy-Item -LiteralPath $conf -Destination $backup
    $rest = if ($start + 1 -lt $lines.Count) { @($lines[($start + 1)..($lines.Count - 1)]) } else { @() }
    [IO.File]::WriteAllLines($conf, [string[]](@($lines[0..$start]) + $fwd + $rest), $utf8)
    Write-Host "OK  ~/.ssh/config: added to your existing `"Host $alias`" entry (line $($start + 1)):"
    Write-Host $fwd
    Write-Host "    (backup: $backup)"
  }
} else {
  $alias = $SUser  # the server's login name as the alias ("ssh <login>")
  if ($lines | Where-Object { $_ -match ('^\s*host[\s=](.*\s)?' + [regex]::Escape($SUser) + '(\s|$)') }) { $alias = "$SUser-ftree" }
  if ($lines.Count) { Copy-Item -LiteralPath $conf -Destination $backup; Write-Host "    (backup: $backup)" }
  # the address too, so "ssh $SUser@$Server" (what people type today) also brings the tunnel
  $block = @('', "Host $alias $Server", "    HostName $Server", "    User $SUser", $fwd)
  [IO.File]::WriteAllLines($conf, [string[]](@($lines) + $block), $utf8)
  Write-Host "OK  ~/.ssh/config: no entry for $Server yet, added:"
  $block | ForEach-Object { Write-Host "    $_" }
}

# ---- 3. start it ----
Start-Process powershell.exe -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$helper`"")
for ($i = 0; $i -lt 16; $i++) {
  Start-Sleep -Milliseconds 500
  try {
    $st = (Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://localhost:$Port/status").Content
    if ($st -match "`"agents`": \{[^}]*`"$FUser`"") {
      Write-Host 'OK  helper connected: D in ftree now saves to your Downloads folder, and you can drop files onto ftree'
      Write-Host "    From now on connect with:  ssh $alias   (it brings the tunnel)"
      return
    }
  } catch {}
}
Write-Host "OK  helper started; it connects once the tunnel is up. Reconnect with:  ssh $alias"
Write-Host '    PuTTY instead of ssh? Connection > SSH > Tunnels: source port __PORT__, destination localhost:__PORT__'
}
