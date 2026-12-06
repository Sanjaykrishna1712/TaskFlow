param(
    [string]$Namespace = 'taskflow',
    [int]$AuthLocalPort = 5013,
    [int]$TodoLocalPort = 5014
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$authForward = $null
$todoForward = $null
Add-Type -AssemblyName System.Net.Http
$http = [System.Net.Http.HttpClient]::new()
$runId = [guid]::NewGuid().ToString('N')
$emailA = "k8s-smoke-a-$runId@example.test"
$emailB = "k8s-smoke-b-$runId@example.test"
$taskId = $null
$userAId = $null
$userBId = $null
$tempDirectory = Join-Path ([IO.Path]::GetTempPath()) ("taskflow-k8s-portforward-" + $runId)
New-Item -ItemType Directory -Path $tempDirectory | Out-Null

function Start-PortForward([string]$Service, [int]$LocalPort, [int]$RemotePort, [string]$LogName) {
    $kubectlPath = (Get-Command kubectl -ErrorAction Stop).Source
    $stdout = Join-Path $tempDirectory "$LogName.out.log"
    $stderr = Join-Path $tempDirectory "$LogName.err.log"
    return Start-Process -FilePath $kubectlPath `
        -ArgumentList @('port-forward', '--address=127.0.0.1', "--namespace=$Namespace", "service/$Service", "${LocalPort}:${RemotePort}") `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
}

function Wait-ForPort([int]$Port, [System.Diagnostics.Process]$Process) {
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
        if ($Process.HasExited) { throw "kubectl port-forward exited unexpectedly (code $($Process.ExitCode))." }
        $client = [System.Net.Sockets.TcpClient]::new()
        try {
            $client.Connect('127.0.0.1', $Port)
            return
        }
        catch {
            Start-Sleep -Milliseconds 500
        }
        finally {
            $client.Dispose()
        }
    }
    throw "Timed out waiting for local port ${Port}-forward to become available."
}

function Invoke-Api([string]$Method, [string]$Uri, $Body = $null, [string]$Token = $null) {
    $request = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::new($Method), $Uri)
    if ($null -ne $Body) {
        $json = ConvertTo-Json -InputObject $Body -Depth 10 -Compress
        $request.Content = [System.Net.Http.StringContent]::new($json, [Text.Encoding]::UTF8, 'application/json')
    }
    if ($Token) {
        $request.Headers.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $Token)
    }
    $response = $http.SendAsync($request).GetAwaiter().GetResult()
    $content = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
    $parsed = $null
    if ($content) { $parsed = ConvertFrom-Json -InputObject $content }
    $result = [pscustomobject]@{ Status = [int]$response.StatusCode; Body = $parsed }
    $response.Dispose()
    $request.Dispose()
    return $result
}

function Assert-Status([string]$Description, $Result, [int]$Expected) {
    if ($Result.Status -ne $Expected) {
        throw "$Description expected HTTP $Expected, received HTTP $($Result.Status)."
    }
    Write-Host "$Description : HTTP $Expected"
}

try {
    foreach ($port in @($AuthLocalPort, $TodoLocalPort)) {
        $probe = [System.Net.Sockets.TcpClient]::new()
        try {
            $probe.Connect('127.0.0.1', $port)
            throw "Local port $port is already occupied. Use unused ports (the Docker Compose stack commonly uses 5003 and 5004)."
        }
        catch [System.Net.Sockets.SocketException] {
            # An unused port is expected.
        }
        finally { $probe.Dispose() }
    }

    $authForward = Start-PortForward 'auth' $AuthLocalPort 5001 'auth'
    $todoForward = Start-PortForward 'todo' $TodoLocalPort 5002 'todo'
    Wait-ForPort $AuthLocalPort $authForward
    Wait-ForPort $TodoLocalPort $todoForward

    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $passwordBytes = New-Object byte[] 24
    $rng.GetBytes($passwordBytes)
    $rng.Dispose()
    $testPassword = [Convert]::ToBase64String($passwordBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')

    $registerA = Invoke-Api 'POST' "http://127.0.0.1:$AuthLocalPort/api/v1/auth/register" @{ name = 'Kubernetes smoke user A'; email = $emailA; password = $testPassword }
    Assert-Status 'Register test account A' $registerA 201
    $userAId = $registerA.Body.user.id
    $registerB = Invoke-Api 'POST' "http://127.0.0.1:$AuthLocalPort/api/v1/auth/register" @{ name = 'Kubernetes smoke user B'; email = $emailB; password = $testPassword }
    Assert-Status 'Register test account B' $registerB 201
    $userBId = $registerB.Body.user.id

    $loginA = Invoke-Api 'POST' "http://127.0.0.1:$AuthLocalPort/api/v1/auth/login" @{ email = $emailA; password = $testPassword }
    Assert-Status 'Log in test account A and issue a JWT' $loginA 200
    $loginB = Invoke-Api 'POST' "http://127.0.0.1:$AuthLocalPort/api/v1/auth/login" @{ email = $emailB; password = $testPassword }
    Assert-Status 'Log in test account B and issue a JWT' $loginB 200
    $tokenA = $loginA.Body.access_token
    $tokenB = $loginB.Body.access_token

    $me = Invoke-Api 'GET' "http://127.0.0.1:$AuthLocalPort/api/v1/auth/me" $null $tokenA
    Assert-Status 'Read authenticated Auth profile' $me 200
    if ($me.Body.user.id -ne $userAId) { throw 'Auth /me returned an unexpected account.' }

    $created = Invoke-Api 'POST' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks" @{ title = "Minikube smoke $runId"; description = 'Temporary API verification task'; priority = 'HIGH' } $tokenA
    Assert-Status 'Create Todo with Auth JWT' $created 201
    $taskId = $created.Body.id
    if ($created.Body.user_id -ne $userAId) { throw 'Todo ownership did not match the verified JWT subject.' }

    $read = Invoke-Api 'GET' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks/$taskId" $null $tokenA
    Assert-Status 'Read Todo as its owner' $read 200
    $updated = Invoke-Api 'PATCH' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks/$taskId" @{ status = 'COMPLETED'; description = 'Updated by Kubernetes smoke check' } $tokenA
    Assert-Status 'Update Todo as its owner' $updated 200
    if ($updated.Body.status -ne 'COMPLETED') { throw 'Todo update did not persist the requested status.' }

    $foreignRead = Invoke-Api 'GET' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks/$taskId" $null $tokenB
    Assert-Status 'Deny cross-user Todo read' $foreignRead 404

    $deleted = Invoke-Api 'DELETE' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks/$taskId" $null $tokenA
    Assert-Status 'Delete Todo as its owner' $deleted 204
    $missing = Invoke-Api 'GET' "http://127.0.0.1:$TodoLocalPort/api/v1/tasks/$taskId" $null $tokenA
    Assert-Status 'Confirm deleted Todo is absent' $missing 404
    $taskId = $null

    Write-Host 'All requested registration, login/JWT, profile, Todo CRUD, and cross-user checks passed.'
}
finally {
    if ($taskId) {
        & kubectl exec --namespace $Namespace db-0 -- psql -U taskflow_admin -d todo_db -v ON_ERROR_STOP=1 -c "DELETE FROM tasks WHERE id = '$taskId';" | Out-Null
    }
    if ($userAId -or $userBId) {
        $emails = @($emailA, $emailB) -join "','"
        & kubectl exec --namespace $Namespace db-0 -- psql -U taskflow_admin -d auth_db -v ON_ERROR_STOP=1 -c "DELETE FROM users WHERE email IN ('$emails');" | Out-Null
    }
    if ($authForward -and -not $authForward.HasExited) { Stop-Process -Id $authForward.Id -Force -ErrorAction SilentlyContinue }
    if ($todoForward -and -not $todoForward.HasExited) { Stop-Process -Id $todoForward.Id -Force -ErrorAction SilentlyContinue }
    $http.Dispose()
    $tempFullPath = [IO.Path]::GetFullPath($tempDirectory)
    $expectedPrefix = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) 'taskflow-k8s-portforward-'
    if ($tempFullPath.StartsWith($expectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $tempFullPath -Recurse -Force -ErrorAction SilentlyContinue
    }
}
