# ftree-get: your computer's side of ftree on __SUSER__@__SERVER__ (Windows).
#  - D in ftree (or in its previews) saves the file, or a folder as .zip, into your Downloads folder
#  - files you drop onto ftree are uploaded to the folder you pick there, after you confirm here
#  - u / U (or the buttons) in ftree open a file / folder picker here: what you choose is uploaded
#  - Alt+V in cs sends what you copied to your Claude prompt: a picture (screenshot, copied image) or files
#    copied in Explorer (PDF, Word, Markdown, ... up to 200 MB)
# It reaches ftree through the ssh tunnel (LocalForward __PORT__ localhost:__PORT__). It starts at login
# (Startup folder) and keeps waiting for the tunnel.
#   ftree-get.ps1          run (one copy per user)        ftree-get.ps1 -Stop   stop it
# Saves to $env:FTREE_DEST if set, else your Downloads folder. Log: %USERPROFILE%\.ftree\log.txt
# Never uploaded, even when dropped: ssh / gpg / cloud keys and credentials, .env files, browser profiles.
param([switch]$Stop)
$Version = 4
$ClipMaxMB = 200  # Alt+V: more than this in one go is refused (u in ftree has no limit)
$Port = __PORT__
$Token = '__TOKEN__'
$FUser = '__USER__'
$Server = '__SERVER__'
$Base = "http://localhost:$Port"
$Dir = Join-Path $env:USERPROFILE '.ftree'
$PidFile = Join-Path $Dir 'pid'
$Log = Join-Path $Dir 'log.txt'
New-Item -ItemType Directory -Force -Path $Dir | Out-Null

if ($Stop) {
  if (Test-Path -LiteralPath $PidFile) {
    Stop-Process -Id ([int](Get-Content -LiteralPath $PidFile)) -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $PidFile -ErrorAction SilentlyContinue
    'ftree-get stopped'
  } else { 'ftree-get is not running' }
  exit
}
$Mutex = New-Object System.Threading.Mutex($false, "Local\ftree-get-$FUser")
if (-not $Mutex.WaitOne(0)) { exit }
Set-Content -LiteralPath $PidFile -Value $PID

Add-Type -AssemblyName System.Windows.Forms, System.Drawing, System.IO.Compression, System.IO.Compression.FileSystem
[Net.ServicePointManager]::Expect100Continue = $false
function Log($m) { try { Add-Content -LiteralPath $Log -Value ('{0:u} {1}' -f (Get-Date), $m) } catch {} }

$Dest = $env:FTREE_DEST
if (-not $Dest) { try { $Dest = (New-Object -ComObject Shell.Application).NameSpace('shell:Downloads').Self.Path } catch {} }
if (-not $Dest) { $Dest = Join-Path $env:USERPROFILE 'Downloads' }

$Tray = $null
function Notify($title, $text) {
  try {
    if (-not $script:Tray) {
      $script:Tray = New-Object System.Windows.Forms.NotifyIcon
      $script:Tray.Icon = [System.Drawing.SystemIcons]::Information
      $script:Tray.Text = 'ftree-get'
      $script:Tray.Visible = $true
    }
    $script:Tray.ShowBalloonTip(5000, $title, $text, [System.Windows.Forms.ToolTipIcon]::Info)
  } catch {}
}

function Request($method, $url, $headers) {
  $r = [System.Net.HttpWebRequest]::Create($Base + $url)
  $r.Method = $method
  $r.Proxy = $null
  $r.Timeout = 15000
  $r.ReadWriteTimeout = 300000
  $r.Headers.Add('X-Ftree-Token', $Token)
  if ($headers) { foreach ($k in $headers.Keys) { $r.Headers.Add($k, $headers[$k]) } }
  return $r
}

function Report($id, $state, $msg) {  # -> the server's reply
  try {
    $body = 'id=' + [Uri]::EscapeDataString($id) + '&state=' + [Uri]::EscapeDataString($state) +
            '&msg=' + [Uri]::EscapeDataString([string]$msg)
    $bytes = [Text.Encoding]::UTF8.GetBytes($body)
    $r = Request 'POST' '/job' $null
    $r.ContentType = 'application/x-www-form-urlencoded'
    $r.ContentLength = $bytes.Length
    $s = $r.GetRequestStream(); $s.Write($bytes, 0, $bytes.Length); $s.Close()
    $resp = $r.GetResponse()
    $txt = (New-Object IO.StreamReader($resp.GetResponseStream())).ReadToEnd()
    $resp.Close()
    return $txt
  } catch { return '' }
}

function UniqPath($dir, $name) {  # dir\name, or "dir\name (1).ext" ... when taken
  $p = Join-Path $dir $name
  if (-not (Test-Path -LiteralPath $p)) { return $p }
  $stem = [IO.Path]::GetFileNameWithoutExtension($name)
  $ext = [IO.Path]::GetExtension($name)
  if (-not $stem) { $stem = $name; $ext = '' }
  $i = 1
  do { $p = Join-Path $dir ('{0} ({1}){2}' -f $stem, $i, $ext); $i++ } while (Test-Path -LiteralPath $p)
  return $p
}

$BlockedDirs = @('.ssh', '.gnupg', '.aws', '.kube', '.docker', '.azure', '.password-store', 'Keychains',
                 '.mozilla', 'google-chrome', 'chromium', 'BraveSoftware')
function IsBlocked($path) {  # keys, credentials, browser profiles: never uploaded, whatever the server asks for
  $parts = @($path -split '[\\/]' | Where-Object { $_ })
  foreach ($p in $parts) { if ($BlockedDirs -contains $p) { return $true } }
  if ($path -match '[\\/](Google[\\/]Chrome|Microsoft[\\/]Edge|Mozilla[\\/]Firefox)[\\/]') { return $true }
  if ($parts.Count -eq 0) { return $false }
  return [bool]($parts[-1] -match '^(\.env(\..*)?|.*\.env|id_(rsa|ed25519|ecdsa|dsa).*|.*\.(pem|p12|pfx|ppk|kdbx)|\.netrc|_netrc|\.git-credentials|\.pgpass|\.npmrc|\.pypirc)$')
}

function Download($id, $url, $name) {
  $name = $name -replace '[\\/:*?"<>|]', '_'
  if (@('', '.', '..') -contains $name) { $name = 'download' }
  $tmp = $null
  try {
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    $tmp = Join-Path $Dest ".$name.ftree-part"
    $resp = (Request 'GET' $url $null).GetResponse()
    $in = $resp.GetResponseStream()
    $out = [IO.File]::Create($tmp)
    try { $in.CopyTo($out) } finally { $out.Close(); $resp.Close() }
    $final = UniqPath $Dest $name
    [IO.File]::Move($tmp, $final)
    Report $id 'done' $final | Out-Null
    Notify "Downloaded from $Server" (Split-Path $final -Leaf)
  } catch {
    if ($tmp) { Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue }
    Report $id 'error' 'download failed' | Out-Null
    Log "download $name failed: $_"
  }
}

function ZipFolder($src, $zipPath) {  # folder -> zip (entries start with the folder's name), blocked items left out
  $root = (Get-Item -LiteralPath $src).FullName.TrimEnd('\')
  $parent = Split-Path $root -Parent
  $cut = if ($parent.EndsWith('\')) { $parent.Length } else { $parent.Length + 1 }
  $zip = [IO.Compression.ZipFile]::Open($zipPath, [IO.Compression.ZipArchiveMode]::Create)
  try {
    Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object {
      $rel = $_.FullName.Substring($cut)
      if ((IsBlocked $rel) -or ($_.Name -in @('.DS_Store', 'Thumbs.db', 'desktop.ini'))) { return }
      $entry = $rel -replace '\\', '/'
      if ($_.PSIsContainer) {
        if (-not (Get-ChildItem -LiteralPath $_.FullName -Force | Select-Object -First 1)) { [void]$zip.CreateEntry("$entry/") }
      } else {
        [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $_.FullName, $entry, [IO.Compression.CompressionLevel]::Fastest)
      }
    }
  } finally { $zip.Dispose() }
}

function PutFile($id, $kind, $name, $file) {
  $r = Request 'PUT' '/upload' @{ 'X-Ftree-Job' = $id; 'X-Ftree-Kind' = $kind; 'X-Ftree-Name' = [Uri]::EscapeDataString($name) }
  $r.AllowWriteStreamBuffering = $false
  $fs = [IO.File]::OpenRead($file)
  try {
    $r.ContentLength = $fs.Length
    $rs = $r.GetRequestStream(); $fs.CopyTo($rs); $rs.Close()
  } finally { $fs.Close() }
  $r.GetResponse().Close()
}

function Upload($id, $sdest, $paths, [switch]$Picked, [switch]$Quiet) {  # Picked: chosen in the picker here, no second question
  if (-not (Test-Path -LiteralPath $paths[0])) { return }  # dropped on another computer of yours
  if (-not $Picked -and (Report $id 'claim' '') -notmatch '"ok": true') { return }
  $ok = @(); $blocked = @(); $hasDir = $false
  foreach ($p in $paths) {
    $leaf = Split-Path $p -Leaf
    if (IsBlocked $p) { $blocked += $leaf; continue }
    if (Test-Path -LiteralPath $p) {
      $ok += $p
      if (Test-Path -LiteralPath $p -PathType Container) { $hasDir = $true }
    }
  }
  if ($ok.Count -eq 0) {
    $why = if ($blocked) { " (never sent: $($blocked -join ', '))" } else { '' }
    Report $id 'error' "nothing to upload$why" | Out-Null
    return
  }
  $names = @($ok | Select-Object -First 8 | ForEach-Object {
    '   ' + (Split-Path $_ -Leaf) + $(if (Test-Path -LiteralPath $_ -PathType Container) { '\   (folder)' } else { '' }) })
  if ($ok.Count -gt 8) { $names += "   ... and $($ok.Count - 8) more" }
  $msg = "Upload to ${Server}:$sdest`n`n" + ($names -join "`n")
  if ($blocked) { $msg += "`n`nNever sent (keys / credentials): $($blocked -join ', ')" }
  if ($hasDir) { $msg += "`n`nFolders leave out .env files, keys and credentials." }
  $msg += "`n`nOK = upload"
  if ($Picked) { $answer = [System.Windows.Forms.DialogResult]::OK } else {
  $answer = [System.Windows.Forms.MessageBox]::Show($msg, 'ftree', [System.Windows.Forms.MessageBoxButtons]::OKCancel,
    [System.Windows.Forms.MessageBoxIcon]::Question, [System.Windows.Forms.MessageBoxDefaultButton]::Button1,
    [System.Windows.Forms.MessageBoxOptions]::DefaultDesktopOnly) }
  if ($answer -ne [System.Windows.Forms.DialogResult]::OK) { Report $id 'cancelled' '' | Out-Null; return }
  Report $id 'uploading' '' | Out-Null
  $fail = @()
  foreach ($p in $ok) {
    $leaf = Split-Path $p -Leaf
    try {
      if (Test-Path -LiteralPath $p -PathType Container) {
        $zip = Join-Path $env:TEMP ('ftree-' + [guid]::NewGuid().ToString('N') + '.zip')
        try { ZipFolder $p $zip; PutFile $id 'zip' $leaf $zip } finally { Remove-Item -LiteralPath $zip -ErrorAction SilentlyContinue }
      } else { PutFile $id 'file' $leaf $p }
    } catch { $fail += $leaf; Log "upload $p failed: $_" }
  }
  if ($fail) {
    Report $id 'error' "failed: $($fail -join ', ')" | Out-Null
    Notify 'ftree' "Upload failed: $($fail -join ', ')"
  } else {
    $note = if ($blocked) { "never sent: $($blocked -join ', ')" } else { '' }
    Report $id 'done' $note | Out-Null
    if (-not $Quiet) { Notify "Uploaded to $Server" "$($ok.Count) item(s) to $sdest" }
  }
}

function Pick($id, $sdest, $kind) {  # u / U in ftree: the picker opens here
  if ((Report $id 'claim' '') -notmatch '"ok": true') { return }
  $paths = @()
  # an invisible topmost owner window, so the picker comes up in front instead of behind other windows
  $owner = New-Object System.Windows.Forms.Form
  $owner.TopMost = $true; $owner.ShowInTaskbar = $false; $owner.StartPosition = 'Manual'
  $owner.Location = New-Object System.Drawing.Point(-2000, -2000); $owner.Size = New-Object System.Drawing.Size(1, 1)
  try {
    $owner.Show(); $owner.Activate()
    if ($kind -eq 'folder') {
      $d = New-Object System.Windows.Forms.FolderBrowserDialog
      $d.Description = "Upload a folder to ${Server}:$sdest"
      if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { $paths = @($d.SelectedPath) }
    } else {
      $d = New-Object System.Windows.Forms.OpenFileDialog
      $d.Multiselect = $true; $d.Title = "Upload to ${Server}:$sdest"
      if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) { $paths = @($d.FileNames) }
    }
  } catch { Report $id 'error' "file picker failed: $($_.Exception.Message)" | Out-Null; return }
  finally { $owner.Close() }
  if ($paths.Count -eq 0) { Report $id 'cancelled' '' | Out-Null; return }
  Upload $id $sdest $paths -Picked
}

function Clip($id, $sdest) {  # Alt+V in cs: the copied files, or the picture in the clipboard, go up
  if ((Report $id 'claim' '') -notmatch '"ok": true') { return }
  $name = 'clip-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
  $tmp = $null; $src = $null
  $files = @()
  try {
    if ([System.Windows.Forms.Clipboard]::ContainsFileDropList()) {
      $files = @([System.Windows.Forms.Clipboard]::GetFileDropList() | Where-Object { $_ -and (Test-Path -LiteralPath $_) })
    }
    if ($files.Count -gt 0) {
      if (@($files | Where-Object { Test-Path -LiteralPath $_ -PathType Container }).Count -gt 0) {
        Report $id 'error' "folders can't be pasted: use U in ftree" | Out-Null; return
      }
      $mb = [math]::Floor(($files | ForEach-Object { (Get-Item -LiteralPath $_ -Force).Length } | Measure-Object -Sum).Sum / 1MB)
      if ($mb -ge $ClipMaxMB) {
        Report $id 'error' "too big to paste ($mb MB, limit $ClipMaxMB): use u in ftree" | Out-Null; return
      }
    } elseif ([System.Windows.Forms.Clipboard]::ContainsImage()) {
      $img = [System.Windows.Forms.Clipboard]::GetImage()
      $tmp = Join-Path $env:TEMP ('ftree-clip-' + [guid]::NewGuid().ToString('N') + '.png')
      $img.Save($tmp, [System.Drawing.Imaging.ImageFormat]::Png); $img.Dispose()
      $src = $tmp; $name += '.png'
    }
  } catch { Report $id 'error' "clipboard: $($_.Exception.Message)" | Out-Null; return }
  if ($files.Count -gt 0) { Upload $id $sdest $files -Picked -Quiet; return }
  if (-not $src) { Report $id 'error' 'no-image' | Out-Null; return }
  try {
    Report $id 'uploading' '' | Out-Null
    PutFile $id 'file' $name $src
    Report $id 'done' '' | Out-Null
  } catch { Report $id 'error' 'upload failed' | Out-Null; Log "clip upload failed: $_" }
  finally { if ($tmp) { Remove-Item -LiteralPath $tmp -ErrorAction SilentlyContinue } }
}

# ---- follow ftree: one line per thing to do, "ping" lines in between ----
while ($true) {
  try {
    $q = 'u=' + [Uri]::EscapeDataString($FUser) + '&os=Windows&v=' + $Version + '&dest=' + [Uri]::EscapeDataString($Dest)
    $r = Request 'GET' "/agent-events?$q" $null
    $r.ReadWriteTimeout = 40000  # pings come every 5 s: a silent minute means the tunnel is gone
    $resp = $r.GetResponse()
    $reader = New-Object IO.StreamReader($resp.GetResponseStream(), [Text.Encoding]::UTF8)
    while ($null -ne ($line = $reader.ReadLine())) {
      $f = $line -split "`t"
      if ($f[0] -eq 'download' -and $f.Count -ge 4) { Download $f[1] $f[2] $f[3] }
      elseif ($f[0] -eq 'upload' -and $f.Count -ge 4) { Upload $f[1] $f[2] @($f[3..($f.Count - 1)]) }
      elseif ($f[0] -eq 'pick' -and $f.Count -ge 4) { Pick $f[1] $f[2] $f[3] }
      elseif ($f[0] -eq 'clip' -and $f.Count -ge 3) { Clip $f[1] $f[2] }
    }
    $resp.Close()
  } catch {}
  Start-Sleep -Seconds 5
}
