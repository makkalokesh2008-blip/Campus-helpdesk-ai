# KL University Campus Helpdesk — One-Click Local Launcher
# Starts all 5 FastAPI microservices (:8000-:8004) + Vite UI (:5173)
$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RootDir

$PythonExe = Join-Path $RootDir ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Virtual environment not found at $PythonExe"
}

$PidFile = Join-Path $RootDir ".local_pids.json"
Write-Host "Ensuring ports 8000-8004 and 5173 are clear..." -ForegroundColor Yellow
& (Join-Path $PSScriptRoot "stop_all_local.ps1")

# Pre-flight: check MongoDB Atlas & Ollama without echoing any secrets
Write-Host ""
Write-Host "=== Pre-Flight Checks ===" -ForegroundColor Cyan
& $PythonExe -c "
import os, certifi, urllib.request, json
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('.env', override=False)
uri = os.getenv('MONGODB_URI', '')
if uri:
    try:
        c = MongoClient(uri, serverSelectionTimeoutMS=6000, tlsCAFile=certifi.where())
        c.admin.command('ping')
        print('MongoDB Atlas : CONNECTED')
    except Exception as e:
        print('MongoDB Atlas : WARN -', type(e).__name__)
else:
    print('MongoDB Atlas : NOT CONFIGURED (using fallback if enabled)')
try:
    with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2) as r:
        models = [m.get('name') for m in json.loads(r.read()).get('models', [])]
        print('Ollama Local  : ONLINE ->', models)
except Exception:
    print('Ollama Local  : OFFLINE (fallback adapter active)')
"

$LogDir = Join-Path $RootDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$Services = @(
    @{ Name = "module_jwt"; Port = 8000; App = "module_jwt.main:app" },
    @{ Name = "module_1";   Port = 8001; App = "module_1.backend.main:app" },
    @{ Name = "module_2";   Port = 8002; App = "module_2.main:app" },
    @{ Name = "module_3";   Port = 8003; App = "module_3.main:app" },
    @{ Name = "module_4";   Port = 8004; App = "module_4.main:app" }
)

$TrackedPids = @()

foreach ($svc in $Services) {
    $outLog = Join-Path $LogDir "$($svc.Name).out.log"
    $errLog = Join-Path $LogDir "$($svc.Name).err.log"
    $proc = Start-Process -FilePath $PythonExe `
        -ArgumentList "-m", "uvicorn", $svc.App, "--host", "127.0.0.1", "--port", "$($svc.Port)" `
        -WorkingDirectory $RootDir `
        -WindowStyle Hidden `
        -RedirectStandardOutput $outLog `
        -RedirectStandardError $errLog `
        -PassThru
    $TrackedPids += @{ name = $svc.Name; port = $svc.Port; pid = $proc.Id }
}

# Start Vite Frontend (:5173)
$FrontendDir = Join-Path $RootDir "module_1\frontend"
$feOut = Join-Path $LogDir "frontend.out.log"
$feErr = Join-Path $LogDir "frontend.err.log"
$feProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $FrontendDir `
    -WindowStyle Hidden `
    -RedirectStandardOutput $feOut `
    -RedirectStandardError $feErr `
    -PassThru
$TrackedPids += @{ name = "frontend"; port = 5173; pid = $feProc.Id }

$TrackedPids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

# Poll /health up to 35s
Write-Host ""
Write-Host "Waiting for all 5 backend /health checks + Vite (:5173)..." -ForegroundColor Cyan
$Deadline = (Get-Date).AddSeconds(35)
$Ready = @{}
while ((Get-Date) -lt $Deadline) {
    foreach ($svc in $Services) {
        if (-not $Ready.ContainsKey($svc.Name)) {
            try {
                $r = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$($svc.Port)/health" -TimeoutSec 2
                if ($r.StatusCode -eq 200) { $Ready[$svc.Name] = $r.Content }
            } catch {}
        }
    }
    if (-not $Ready.ContainsKey("frontend")) {
        try {
            $rf = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:5173/" -TimeoutSec 2
            if ($rf.StatusCode -eq 200) { $Ready["frontend"] = "OK" }
        } catch {}
    }
    if ($Ready.Count -eq 6) { break }
    Start-Sleep -Milliseconds 900
}

Write-Host ""
Write-Host "=== Service Readiness ===" -ForegroundColor Cyan
foreach ($svc in $Services) {
    $ok = $Ready.ContainsKey($svc.Name)
    $status = if ($ok) { "READY  (http://127.0.0.1:$($svc.Port))" } else { "FAILED (check logs\$($svc.Name).err.log)" }
    $color = if ($ok) { "Green" } else { "Red" }
    Write-Host ("  {0,-12} : {1}" -f $svc.Name, $status) -ForegroundColor $color
}
$feOk = $Ready.ContainsKey("frontend")
Write-Host ("  {0,-12} : {1}" -f "frontend", $(if ($feOk) { "READY  (http://localhost:5173)" } else { "STARTING..." })) -ForegroundColor $(if ($feOk) { "Green" } else { "Yellow" })

Write-Host ""
Write-Host "=== Local Demo Accounts (No Secrets) ===" -ForegroundColor Cyan
Write-Host "  Admin          : admin@campus.edu        (ADMIN_SEED_PASSWORD)"
Write-Host "  Warden HostelA : warden.a@campus.edu     (WARDEN_SEED_PASSWORD)"
Write-Host "  Warden HostelB : warden.b@campus.edu     (WARDEN_SEED_PASSWORD)"
Write-Host "  Warden HostelC : warden.c@campus.edu     (WARDEN_SEED_PASSWORD)"
Write-Host "  Central Mess   : warden.mess@campus.edu  (WARDEN_SEED_PASSWORD)"
Write-Host "  Campus Desk    : admin@campus.edu        (Campus-Common & Governance)"
Write-Host "  Student (A)    : lokesh@campus.edu       (DEMO_USER_PASSWORD)"
Write-Host "  Student (B)    : dhathri@klu.in          (registered Hostel-B student)"
Write-Host ""
Write-Host "Open Portal : http://localhost:5173" -ForegroundColor Green
Write-Host "Stop All    : .\scripts\stop_all_local.ps1" -ForegroundColor Yellow
