$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
python -B (Join-Path $PSScriptRoot "check.py")
exit $LASTEXITCODE
