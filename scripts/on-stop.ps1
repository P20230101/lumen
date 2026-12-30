$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$CheckScript = Join-Path $Root "scripts\check.ps1"
$StateDir = Join-Path $env:TEMP "lumen_stop_hook"
New-Item -ItemType Directory -Force -Path $StateDir | Out-Null
$CountFile = Join-Path $StateDir "retry_count.txt"

$retries = 0
if (Test-Path -LiteralPath $CountFile) {
  $raw = (Get-Content -LiteralPath $CountFile -Raw -ErrorAction SilentlyContinue).Trim()
  if ($raw -match '^\d+$') { $retries = [int]$raw }
}

& powershell -NoProfile -ExecutionPolicy Bypass -File $CheckScript
if ($LASTEXITCODE -eq 0) {
  Remove-Item -LiteralPath $CountFile -Force -ErrorAction SilentlyContinue
  exit 0
}

$retries++
Set-Content -LiteralPath $CountFile -Value $retries -Encoding ASCII
if ($retries -ge 3) {
  [Console]::Error.WriteLine("[on-stop] Gate failed $retries times consecutively. Stopping retry loop for manual triage.")
  Remove-Item -LiteralPath $CountFile -Force -ErrorAction SilentlyContinue
  exit 1
}

[Console]::Error.WriteLine("[on-stop] Gate failed (attempt $retries/3). Fix reported issues and re-run check.ps1.")
exit 2
