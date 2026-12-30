# Starts a Cloudflare Quick Tunnel pointing to local Nginx gateway (:80)
# Logs to gitignored logs\cloudflared.log and prints the live https://*.trycloudflare.com URL
$ErrorActionPreference = "Stop"

$RootDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RootDir

$LogDir = Join-Path $RootDir "logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir "cloudflared.log"
$PidFile = Join-Path $RootDir ".tunnel_pid"

# Stop existing tunnel if any
if (Test-Path $PidFile) {
    $oldPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($oldPid) { Stop-Process -Id ([int]$oldPid) -Force -ErrorAction SilentlyContinue }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}

# Locate cloudflared (PATH first, Program Files, then gitignored scripts\bin\)
$CfExe = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
if (-not $CfExe) {
    foreach ($candidate in @(
        "C:\Program Files (x86)\cloudflared\cloudflared.exe",
        "C:\Program Files\cloudflared\cloudflared.exe",
        (Join-Path $RootDir "scripts\bin\cloudflared.exe")
    )) {
        if (Test-Path $candidate) { $CfExe = $candidate; break }
    }
}
if (-not $CfExe) {
    Write-Error "cloudflared not found. Install via: winget install --id Cloudflare.cloudflared"
}

if (Test-Path $LogFile) { Remove-Item $LogFile -Force }

$proc = Start-Process -FilePath $CfExe `
    -ArgumentList "tunnel", "--url", "http://127.0.0.1:80", "--no-autoupdate" `
    -WindowStyle Hidden `
    -RedirectStandardError $LogFile `
    -PassThru

Set-Content -Path $PidFile -Value $proc.Id -Encoding ASCII

$Deadline = (Get-Date).AddSeconds(30)
$Url = $null
while ((Get-Date) -lt $Deadline) {
    Start-Sleep -Milliseconds 750
    if (Test-Path $LogFile) {
        $text = Get-Content $LogFile -Raw -ErrorAction SilentlyContinue
        if ($text -match 'https://[a-z0-9-]+\.trycloudflare\.com') {
            $Url = $Matches[0]
            break
        }
    }
}

if (-not $Url) {
    Write-Error "Timed out waiting for trycloudflare.com URL. Check logs\cloudflared.log"
}

Write-Host "LIVE PUBLIC TUNNEL URL: $Url" -ForegroundColor Green
Write-Host "NOTE: Temporary Quick Tunnel — stays active while this laptop, Docker Desktop, and cloudflared run." -ForegroundColor Yellow
Write-Host "Stop Tunnel: .\scripts\stop_public_tunnel.ps1" -ForegroundColor Cyan
