# Local demo in one step (see docs/runbooks/demo.md). Synthetic data only.
#   & .\scripts\demo.ps1          start PostgreSQL if needed, then the demo server
#   & .\scripts\demo.ps1 -Reset   also rebuild the demo databases first
param([switch]$Reset)

$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$local = Join-Path $env:USERPROFILE ".nakuru-local"
$pgCtl = Join-Path $local "pgsql\bin\pg_ctl.exe"
$data = Join-Path $local "data"

& $pgCtl -D $data status *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Starting PostgreSQL..."
    & $pgCtl -D $data -l (Join-Path $local "pg.log") -w start
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL did not start; see $local\pg.log" }
}

$python = Join-Path $repo ".venv\Scripts\python.exe"
if ($Reset) {
    Write-Host "Rebuilding the demo databases (about a minute)..."
    $env:NAKURU_PROCESS = "owner"
    & $python manage.py seed_demo --reset --settings=config.settings.demo
    if ($LASTEXITCODE -ne 0) { throw "seed_demo failed" }
}

$env:NAKURU_PROCESS = "web"
Write-Host "Demo running: open http://127.0.0.1:8000/demo/phones/  (Ctrl+C stops it)"
& $python manage.py runserver 127.0.0.1:8000 --settings=config.settings.demo
