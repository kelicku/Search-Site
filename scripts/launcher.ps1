# Windows launcher, used by Start-Windows.bat / Stop-Windows.bat.
# Usage: launcher.ps1 start|stop
# Everything is automatic: .env with random secrets, free ports, build, health wait, browser.
param([string]$Action = "start")

$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$EnvFile = Join-Path $Root ".env"
$LogFile = Join-Path $Root "error-log.txt"
$Utf8 = New-Object Text.UTF8Encoding $false

function Say($ja, $en) { Write-Host $ja; if ($en) { Write-Host "   $en" -ForegroundColor DarkGray } }
function Step($ja, $en) { Write-Host ""; Write-Host ">> $ja" -ForegroundColor Cyan; if ($en) { Write-Host "   $en" -ForegroundColor DarkGray } }
function Finish($code) { Write-Host ""; Read-Host "Enterキーを押すと閉じます / Press Enter to close" | Out-Null; exit $code }
function Fail($ja, $en) { Write-Host ""; Write-Host "XX $ja" -ForegroundColor Red; if ($en) { Write-Host "   $en" }; Finish 1 }

# ------------------------------------------------------------------ .env helpers
function Read-EnvLines { if (Test-Path $EnvFile) { return ,([IO.File]::ReadAllText($EnvFile, $Utf8) -replace "`r", "" -split "`n") } return ,@() }
function Get-EnvValue($key) {
  $v = $null
  foreach ($l in (Read-EnvLines)) { if ($l -like "$key=*") { $v = $l.Substring($key.Length + 1) } }
  return $v
}
function Set-EnvValue($key, $value) {
  $lines = Read-EnvLines; $found = $false
  for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -like "$key=*") { $lines[$i] = "$key=$value"; $found = $true } }
  $text = ($lines -join "`n").TrimEnd("`n") + "`n"
  if (-not $found) { $text += "$key=$value`n" }
  [IO.File]::WriteAllText($EnvFile, $text, $Utf8)
}
function New-Secret {
  $b = New-Object byte[] 20
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  return -join ($b | ForEach-Object { $_.ToString("x2") })
}

# ------------------------------------------------------------------ port helpers
function Get-BusyPorts {
  [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners() | ForEach-Object { $_.Port }
}
function Get-FreePort([int]$start) {
  $busy = Get-BusyPorts
  for ($p = $start; $p -lt $start + 200; $p++) { if ($busy -notcontains $p) { return $p } }
  return $null
}
function Test-StackRunning($svc) { $out = & docker compose ps --status running -q $svc 2>$null; return [bool]$out }
function Test-Docker { & docker info 2>&1 | Out-Null; return ($LASTEXITCODE -eq 0) }

# ------------------------------------------------------------------ Docker checks
function Check-Docker {
  Step "Docker を確認しています…" "Checking Docker..."
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    # A fresh Docker Desktop install is not on PATH until the next login.
    $bin = Join-Path $env:ProgramFiles "Docker\Docker\resources\bin"
    if (Test-Path (Join-Path $bin "docker.exe")) { $env:Path += ";$bin" }
  }
  if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Fail "Docker がインストールされていません。" "Docker is not installed. 「Docker Desktop」をインストールしてから、もう一度起動してください: https://www.docker.com/products/docker-desktop/"
  }
  if (-not (Test-Docker)) {
    Say "  Docker を起動しています（最大4分）…" "  Starting Docker (up to 4 minutes)..."
    $exe = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (Test-Path $exe) { Start-Process $exe | Out-Null }
    $waited = 0
    while (-not (Test-Docker)) {
      if ($waited -ge 240) { Fail "Docker が起動していません。" "Docker is not running. Docker Desktop を開き、起動が完了してからもう一度お試しください。" }
      Start-Sleep -Seconds 3; $waited += 3; Write-Host -NoNewline "."
    }
    Write-Host ""
  }
  & docker compose version 2>&1 | Out-Null
  if ($LASTEXITCODE -ne 0) { Fail "Docker Compose が見つかりません。" "Docker Compose v2 is missing. 最新の Docker Desktop をインストールしてください。" }
}

# ------------------------------------------------------------------ settings
function Prepare-Env {
  $created = $false
  if (-not (Test-Path $EnvFile)) {
    Step "初回設定ファイル (.env) を作成しています…" "Creating the settings file (.env)..."
    [IO.File]::WriteAllText($EnvFile, [IO.File]::ReadAllText((Join-Path $Root ".env.example"), $Utf8), $Utf8)
    $created = $true
  }
  if (@("", "change-this-admin-token", "change-me") -contains [string](Get-EnvValue "ADMIN_TOKEN")) { Set-EnvValue "ADMIN_TOKEN" (New-Secret) }
  if (@("", "change-this-db-password") -contains [string](Get-EnvValue "POSTGRES_PASSWORD")) {
    # An existing database keeps its original password, so only change it before the first start.
    & docker volume inspect jpdisc_pgdata 2>&1 | Out-Null
    if ($created -or $LASTEXITCODE -ne 0) { Set-EnvValue "POSTGRES_PASSWORD" (New-Secret) }
  }
  foreach ($spec in @(@("FRONTEND_PORT", 3000, "frontend"), @("BACKEND_PORT", 8000, "backend"))) {
    $key = $spec[0]; $default = $spec[1]; $svc = $spec[2]
    $current = Get-EnvValue $key
    if ($current) {
      if ((Test-StackRunning $svc) -or ((Get-BusyPorts) -notcontains [int]$current)) { continue }
      $new = Get-FreePort ([int]$current)
    } else {
      $new = Get-FreePort $default
    }
    if (-not $new) { Fail "空いているポートが見つかりません。" "No free port found." }
    if ($current -and "$new" -ne "$current") { Say "  ポート $current は他のアプリが使用中のため $new を使います。" "  Port $current is in use by another app; using $new." }
    Set-EnvValue $key $new
  }
}

function Save-Logs { & docker compose logs --no-color --tail 300 2>&1 | Out-File -FilePath $LogFile -Encoding utf8 }

# ------------------------------------------------------------------ actions
function Start-App {
  Write-Host "=============================================="
  Write-Host "  国内ECサイト探索システム を起動します"
  Write-Host "  Starting Japanese EC Website Discovery"
  Write-Host "=============================================="
  Check-Docker
  Prepare-Env
  $url = "http://localhost:" + (Get-EnvValue "FRONTEND_PORT")

  Step "アプリを準備しています。初回は10〜15分ほどかかります（2回目以降は数十秒）。" "Building and starting. The first time takes 10-15 minutes; later starts take seconds."
  & docker compose up -d --build
  if ($LASTEXITCODE -ne 0) {
    Save-Logs
    Fail "起動に失敗しました。" "Start failed. 詳細を error-log.txt に保存しました。このファイルを担当者に送ってください (send error-log.txt to support)."
  }

  Step "起動完了を待っています…" "Waiting for the app to respond..."
  $waited = 0
  while ($true) {
    try { Invoke-WebRequest -Uri "$url/api/health" -UseBasicParsing -TimeoutSec 5 | Out-Null; break } catch {}
    if ($waited -ge 300) { Save-Logs; Fail "アプリが応答しません。" "The app does not respond. error-log.txt を担当者に送ってください (send error-log.txt to support)." }
    Start-Sleep -Seconds 3; $waited += 3; Write-Host -NoNewline "."
  }
  Write-Host ""
  Start-Process $url

  Write-Host ""
  Write-Host "=============================================="
  Write-Host "OK 起動しました！ ブラウザで次のアドレスを開いてください:" -ForegroundColor Green
  Write-Host "   Ready! Open this address in your browser:"
  Write-Host ""
  Write-Host "     $url" -ForegroundColor Yellow
  Write-Host ""
  Say "  ソース管理の管理者トークン / Admin token for ソース管理:" (Get-EnvValue "ADMIN_TOKEN")
  Write-Host ""
  Say "  終了するときは「Stop-Windows.bat」をダブルクリックしてください。" "To shut down, double-click Stop-Windows.bat."
  Write-Host "=============================================="
  Finish 0
}

function Stop-App {
  Check-Docker
  Step "停止しています…" "Stopping..."
  & docker compose down
  if ($LASTEXITCODE -ne 0) { Fail "停止できませんでした。" "Could not stop." }
  Say "OK 停止しました。データは保存されています。" "Stopped. Your data is kept."
  Finish 0
}

switch ($Action) {
  "start" { Start-App }
  "stop"  { Stop-App }
  default { Write-Host "usage: launcher.ps1 start|stop"; exit 2 }
}
