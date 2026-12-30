# Stops all local microservices & Vite started by start_all_local.ps1
$ErrorActionPreference = "SilentlyContinue"
$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$PidFile = Join-Path $RootDir ".local_pids.json"

if (Test-Path $PidFile) {
    $entries = Get-Content -Raw -Path $PidFile | ConvertFrom-Json
    foreach ($item in $entries) {
        if ($item.pid) {
            Stop-Process -Id $item.pid -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $($item.name) (PID $($item.pid), port $($item.port))" -ForegroundColor Yellow
        }
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# Fallback port sweep for uvicorn/node children orphaned on 8000-8004 or 5173
foreach ($p in @(8000, 8001, 8002, 8003, 8004, 5173)) {
    $conns = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    foreach ($c in $conns) {
        if ($c.OwningProcess -and $c.OwningProcess -gt 4) {
            Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
}
Write-Host "All local Campus Helpdesk services stopped." -ForegroundColor Green
