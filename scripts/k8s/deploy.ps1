param(
    [string]$Namespace = 'taskflow',
    [switch]$SkipImageLoad
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$manifestRoot = Join-Path $repoRoot 'deployment\kubernetes'

function Invoke-Checked([string]$File, [string[]]$Arguments, [string]$Description) {
    Write-Host "==> $Description"
    & $File @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Description failed with exit code $LASTEXITCODE." }
}

$minikubeStatus = & minikube status -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or $minikubeStatus.Host -ne 'Running' -or $minikubeStatus.Kubelet -ne 'Running' -or $minikubeStatus.APIServer -ne 'Running') {
    throw 'Minikube is not fully running. Start the existing profile and retry.'
}
$context = (& kubectl config current-context).Trim()
if ($LASTEXITCODE -ne 0 -or $context -ne 'minikube') {
    throw "kubectl context is '$context'; switch to the existing minikube context and retry."
}
Invoke-Checked 'kubectl' @('cluster-info') 'Verify Kubernetes API access'

$images = @('taskflow-auth:dev', 'taskflow-todo:dev', 'taskflow-postgres:dev')
if ($SkipImageLoad) {
    $minikubeImages = & minikube image ls
    if ($LASTEXITCODE -ne 0) { throw 'Could not list images available in Minikube.' }
    foreach ($image in $images) {
        $parts = $image.Split(':')
        $pattern = '(^|/)' + [regex]::Escape($parts[0]) + ':' + [regex]::Escape($parts[1]) + '$'
        if (-not ($minikubeImages | Where-Object { $_ -match $pattern })) {
            throw "Image '$image' is not present in Minikube. Rerun without -SkipImageLoad."
        }
        Write-Host "==> Use already-loaded Minikube image $image"
    }
}
else {
    foreach ($image in $images) {
        & docker image inspect $image --format '{{.Id}}' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Required local image '$image' is missing. Build it before deploying." }
        Invoke-Checked 'minikube' @('image', 'load', $image) "Load $image into Minikube"
    }
}

Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'namespace.yaml')) 'Create or update the taskflow namespace'
Invoke-Checked 'powershell.exe' @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'create-secrets.ps1'), '-Namespace', $Namespace) 'Create or update runtime Kubernetes Secrets'

Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'database')) 'Apply PostgreSQL ConfigMap, Services, and StatefulSet'
Invoke-Checked 'kubectl' @('wait', '--namespace', $Namespace, '--for=condition=Ready', 'pod/db-0', '--timeout=300s') 'Wait for the PostgreSQL StatefulSet Pod'

$databases = & kubectl exec --namespace $Namespace db-0 -- psql -U taskflow_admin -d postgres -tAc "SELECT datname FROM pg_database WHERE datname IN ('auth_db','todo_db') ORDER BY datname;"
if ($LASTEXITCODE -ne 0 -or @($databases).Count -ne 2 -or $databases[0].Trim() -ne 'auth_db' -or $databases[1].Trim() -ne 'todo_db') {
    throw 'PostgreSQL is ready, but the expected auth_db and todo_db databases were not both found.'
}
$roles = & kubectl exec --namespace $Namespace db-0 -- psql -U taskflow_admin -d postgres -tAc "SELECT rolname FROM pg_roles WHERE rolname IN ('auth_app','auth_migrator','todo_app','todo_migrator') ORDER BY rolname;"
if ($LASTEXITCODE -ne 0 -or @($roles).Count -ne 4) {
    throw 'PostgreSQL is ready, but all four service runtime/migration roles were not found.'
}
Write-Host 'Verified both logical databases and all four distinct runtime/migration roles.'

foreach ($job in @('auth-migration', 'todo-migration')) {
    & kubectl delete job $job --namespace $Namespace --ignore-not-found=true --wait=true | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not clear the previous '$job' Job object for a safe rerun." }
}
Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'jobs\auth-migration.yaml')) 'Create the Auth Alembic migration Job'
Invoke-Checked 'kubectl' @('wait', '--namespace', $Namespace, '--for=condition=complete', 'job/auth-migration', '--timeout=300s') 'Wait for Auth migrations to complete'
Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'jobs\todo-migration.yaml')) 'Create the Todo Alembic migration Job'
Invoke-Checked 'kubectl' @('wait', '--namespace', $Namespace, '--for=condition=complete', 'job/todo-migration', '--timeout=300s') 'Wait for Todo migrations to complete'

Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'auth')) 'Apply Auth ConfigMap, Service, and Deployment'
Invoke-Checked 'kubectl' @('apply', '-f', (Join-Path $manifestRoot 'todo')) 'Apply Todo ConfigMap, Service, and Deployment'
Invoke-Checked 'kubectl' @('rollout', 'status', '--namespace', $Namespace, 'deployment/auth', '--timeout=180s') 'Wait for Auth Deployment availability'
Invoke-Checked 'kubectl' @('rollout', 'status', '--namespace', $Namespace, 'deployment/todo', '--timeout=180s') 'Wait for Todo Deployment availability'

foreach ($target in @(
    [pscustomobject]@{ Name = 'auth'; Port = '5001' },
    [pscustomobject]@{ Name = 'todo'; Port = '5002' }
)) {
    $name = $target.Name
    $port = $target.Port
    $result = & kubectl exec --namespace $Namespace "deployment/$name" -- python -c "from urllib.request import urlopen; print(urlopen('http://127.0.0.1:$port/health/ready', timeout=5).status)"
    if ($LASTEXITCODE -ne 0 -or ($result | Select-Object -Last 1).Trim() -ne '200') {
        throw "$name readiness endpoint did not return HTTP 200 inside its Pod."
    }
    Write-Host "$name readiness endpoint: HTTP 200"
}

Write-Host "Deployment complete in namespace '$Namespace'. Use scripts/k8s/status.ps1 to review resources."
