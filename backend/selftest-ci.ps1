# Runs the packaged exe's self-test on the CI machine and reports each result as a GitHub annotation.
param([switch]$WithJob)

$args_ = @("--self-test")
if ($WithJob) { $args_ += "--with-job" }
$lines = & .\dist\JPStoreDiscovery.exe @args_ 2>&1 | ForEach-Object { "$_" }
$code = $LASTEXITCODE
$lines | ForEach-Object { Write-Host $_ }

function Escape([string]$t) { $t.Replace('%', '%25').Replace("`r", '').Replace("`n", '%0A') }

$results = ($lines | Where-Object { $_ -match '^\[(PASS|FAIL)\]|SELF-TEST' }) -join "`n"
if ($results) {
  $kind = if ($code -eq 0) { "notice" } else { "error" }
  Write-Host "::$kind title=Self-test$(if ($WithJob) { ' (with job)' })::$(Escape $results)"
}
if ($code -ne 0) {
  $log = Join-Path $env:JPDISC_DATA_DIR "logs\app.log"
  $tail = if (Test-Path $log) { (Get-Content $log -Tail 40) -join "`n" } else { "(no app.log) output:`n" + (($lines | Select-Object -Last 40) -join "`n") }
  Write-Host "::error title=App log (last lines)::$(Escape $tail)"
  exit 1
}
