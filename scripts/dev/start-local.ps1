$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$localState = Join-Path $root '.local-postgres'
$logDir = Join-Path $localState 'logs'
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

Push-Location $root
try {
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    & $python 'scripts/dev/local-postgres.py' start
    if ($LASTEXITCODE -ne 0) { throw 'Could not start the isolated local PostgreSQL instance.' }

    $authPython = Join-Path $root 'services/auth-service/.venv/Scripts/python.exe'
    $todoPython = Join-Path $root 'services/todo-service/.venv/Scripts/python.exe'
    $node = (Get-Command node.exe -ErrorAction Stop).Source
    if (-not (Test-Path (Join-Path $root 'frontend/node_modules/vite/bin/vite.js'))) {
        throw 'Install frontend dependencies first with npm install --include=dev. See README.md.'
    }
    if (-not (Test-Path $authPython) -or -not (Test-Path $todoPython)) {
        throw 'Create both service virtual environments and install requirements first. See README.md.'
    }
    $privateKey = Join-Path $root '.local-keys/taskflow-dev-private.pem'
    $publicKey = Join-Path $root '.local-keys/taskflow-dev-public.pem'
    if ((Test-Path $privateKey) -xor (Test-Path $publicKey)) {
        throw 'Only one local RSA key file exists. Restore the matching pair or remove both files before regenerating.'
    }
    if (-not (Test-Path $privateKey) -and -not (Test-Path $publicKey)) {
        & $authPython 'scripts/dev/generate-rsa-keys.py'
        if ($LASTEXITCODE -ne 0) { throw 'Could not create development RSA keys.' }
    }
    & $authPython 'scripts/dev/setup-postgres.py'
    if ($LASTEXITCODE -ne 0) { throw 'Could not create local databases and roles.' }

    foreach ($service in @('auth-service', 'todo-service')) {
        $servicePath = Join-Path $root "services/$service"
        $servicePython = if ($service -eq 'auth-service') { $authPython } else { $todoPython }
        Push-Location $servicePath
        try {
            & $servicePython -m alembic upgrade head
            if ($LASTEXITCODE -ne 0) { throw "Migration failed for $service." }
        } finally { Pop-Location }
    }

    $targets = @(
        @{ Name='auth'; Port=5001; File=$authPython; Args=@('-m','flask','--app','wsgi','run','--host','127.0.0.1','--port','5001'); Cwd=(Join-Path $root 'services/auth-service') },
        @{ Name='todo'; Port=5002; File=$todoPython; Args=@('-m','flask','--app','wsgi','run','--host','127.0.0.1','--port','5002'); Cwd=(Join-Path $root 'services/todo-service') },
        @{ Name='frontend'; Port=5173; File=$node; Args=@('node_modules/vite/bin/vite.js','--host','127.0.0.1'); Cwd=(Join-Path $root 'frontend') }
    )
    foreach ($target in $targets) {
        $listener = Get-NetTCPConnection -State Listen -LocalPort $target.Port -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($listener) { throw "Port $($target.Port) is already in use. Stop the existing process manually and retry; no process was stopped." }
    }
    $started = @()
    foreach ($target in $targets) {
        $stdout = Join-Path $logDir "$($target.Name).out.log"
        $stderr = Join-Path $logDir "$($target.Name).err.log"
        $process = Start-Process -FilePath $target.File -ArgumentList $target.Args -WorkingDirectory $target.Cwd -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru
        $started += [PSCustomObject]@{ Name=$target.Name; ProcessId=$process.Id; Port=$target.Port }
    }
    $started | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $localState 'app-pids.json')

    $deadline = (Get-Date).AddSeconds(30)
    do {
        Start-Sleep -Milliseconds 500
        $ready = $true
        foreach ($entry in @(@{Port=5001;Path='/health/ready'},@{Port=5002;Path='/health/ready'})) {
            try { Invoke-RestMethod "http://127.0.0.1:$($entry.Port)$($entry.Path)" -TimeoutSec 2 | Out-Null }
            catch { $ready = $false }
        }
        try { Invoke-WebRequest 'http://127.0.0.1:5173' -TimeoutSec 2 -UseBasicParsing | Out-Null }
        catch { $ready = $false }
        if ((Get-Date) -gt $deadline) { throw "Services did not become ready. Review logs in $logDir" }
    } while (-not $ready)
    Write-Host 'TaskFlow services are running:'
    Write-Host '  Frontend:    http://localhost:5173'
    Write-Host '  Auth API:    http://localhost:5001'
    Write-Host '  Todo API:    http://localhost:5002'
    Write-Host 'Use scripts/dev/stop-local.ps1 to stop only the processes started by this script.'
} finally { Pop-Location }
