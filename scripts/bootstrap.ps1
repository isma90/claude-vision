# claude-vision bootstrap (Windows). Idempotent.
$ErrorActionPreference = "Stop"

$PluginRoot = if ($env:CLAUDE_PLUGIN_ROOT) { $env:CLAUDE_PLUGIN_ROOT } else { Split-Path -Parent $PSScriptRoot }
$DataDir    = if ($env:CLAUDE_PLUGIN_DATA) { $env:CLAUDE_PLUGIN_DATA } else { Join-Path $env:USERPROFILE ".claude\plugin-data\claude-vision" }
$Marker     = Join-Path $DataDir ".bootstrap_done"
$VenvDir    = Join-Path $DataDir "venv"
$LogFile    = Join-Path $DataDir "bootstrap.log"
$ReqHashFile= Join-Path $DataDir ".requirements.sha256"

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

function Log($msg) {
  $line = "[claude-vision bootstrap] $msg"
  Write-Host $line
  Add-Content -Path $LogFile -Value $line
}

# Fast path
$reqPath = Join-Path $PluginRoot "requirements.txt"
$currentHash = (Get-FileHash -Algorithm SHA256 $reqPath).Hash
if ((Test-Path $Marker) -and (Test-Path $VenvDir) -and (Test-Path $ReqHashFile) -and ((Get-Content $ReqHashFile) -eq $currentHash)) {
  exit 0
}

Log "Starting bootstrap (Windows)"

# --- ffmpeg ---
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
  Log "ffmpeg not found, attempting auto-install"
  if (Get-Command winget -ErrorAction SilentlyContinue) {
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements 2>&1 | Add-Content $LogFile
  } elseif (Get-Command choco -ErrorAction SilentlyContinue) {
    choco install ffmpeg -y 2>&1 | Add-Content $LogFile
  } else {
    Log "Neither winget nor choco available. Install ffmpeg from https://ffmpeg.org or rely on OpenCV fallback."
  }
} else {
  Log "ffmpeg found at $((Get-Command ffmpeg).Source)"
}

# --- Python venv ---
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { $python = Get-Command py -ErrorAction SilentlyContinue }
if (-not $python) {
  Log "ERROR: Python not found. Install Python 3.10+ from python.org."
  exit 1
}

if (-not (Test-Path $VenvDir)) {
  Log "Creating venv at $VenvDir"
  & $python.Source -m venv $VenvDir
}

$venvPip    = Join-Path $VenvDir "Scripts\pip.exe"
$venvPython = Join-Path $VenvDir "Scripts\python.exe"

# Force public PyPI to avoid corporate pip configs (Azure DevOps, Artifactory, etc.)
# requiring interactive auth in a hook context where there's no TTY.
$PipOpts = @("--quiet", "--no-input", "--disable-pip-version-check", "--index-url", "https://pypi.org/simple/")

& $venvPython -m pip install @PipOpts --upgrade pip 2>&1 | Add-Content $LogFile
if ($LASTEXITCODE -ne 0) { Log "WARN: pip self-upgrade failed; continuing with bundled pip" }

Log "Installing requirements"
& $venvPip install @PipOpts -r $reqPath 2>&1 | Add-Content $LogFile
if ($LASTEXITCODE -ne 0) {
  Log "ERROR: pip install failed. See $LogFile."
  Get-Content $LogFile -Tail 20 | Write-Error
  exit 1
}

Set-Content -Path $ReqHashFile -Value $currentHash
Set-Content -Path $Marker -Value (Get-Date -Format o)
Log "Bootstrap complete"
