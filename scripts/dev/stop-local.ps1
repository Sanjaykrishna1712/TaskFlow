$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$pidFile = Join-Path $root '.local-postgres/app-pids.json'
if (-not (Test-Path $pidFile)) { Write-Host 'No TaskFlow application process list found.'; exit 0 }
$entries = @(Get-Content -Raw -LiteralPath $pidFile | ConvertFrom-Json)
foreach ($entry in $entries) {
    $process = Get-Process -Id $entry.ProcessId -ErrorAction SilentlyContinue
    $listener = Get-NetTCPConnection -State Listen -LocalPort $entry.Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($process -and $listener -and $listener.OwningProcess -eq $entry.ProcessId) {
        Stop-Process -Id $entry.ProcessId -ErrorAction Stop
        Write-Host "Stopped TaskFlow $($entry.Name) process ($($entry.ProcessId))."
    } elseif ($process) {
        Write-Host "Skipped $($entry.Name) process ($($entry.ProcessId)); it no longer owns port $($entry.Port)."
    }
}
Remove-Item -LiteralPath $pidFile -Force
Write-Host 'PostgreSQL remains running. Stop it separately with: python scripts/dev/local-postgres.py stop'
