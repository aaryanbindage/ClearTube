# Builds dist\ClearTube.exe (single file). Run from the repo root or anywhere:
#   powershell -ExecutionPolicy Bypass -File network\windows\build.ps1
$ErrorActionPreference = 'Stop'
$net = Split-Path $PSScriptRoot -Parent
$repo = Split-Path $net -Parent
Set-Location $net

if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python -m pip install -q mitmproxy pyinstaller

.\.venv\Scripts\pyinstaller --noconfirm --onefile --console --name ClearTube `
  --icon "$repo\network\windows\ClearTube.ico" `
  --paths $net `
  --add-data "$repo\extension\src;extension\src" `
  --collect-all mitmproxy --collect-all mitmproxy_rs `
  --distpath "$repo\dist" --workpath "$net\build" --specpath "$net\build" `
  windows\cleartube_win.py

Write-Host "Built $repo\dist\ClearTube.exe"
