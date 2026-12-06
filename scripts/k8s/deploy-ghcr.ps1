param(
    [Parameter(Mandatory = $true)]
    [string]$ImageTag
)

$ErrorActionPreference = 'Stop'
$namespace = 'taskflow'

function Invoke-Kubectl([string[]]$Arguments, [string]$Description) {
    Write-Host "==> $Description"
    & kubectl @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Description failed with exit code $LASTEXITCODE. Check image visibility/pull access and Pod events, then retry."
    }
}

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    throw 'kubectl was not found. Install kubectl and ensure it is on PATH.'
}
if ($ImageTag -cnotmatch '^[0-9a-f]{40}$') {
    throw 'ImageTag must be a full 40-character lowercase Git commit SHA.'
}

$context = (& kubectl config current-context).Trim()
if ($LASTEXITCODE -ne 0 -or $context -ne 'minikube') {
    throw "Current kubectl context is '$context'; switch to the minikube context before continuing."
}

& kubectl get namespace $namespace --ignore-not-found -o name | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not query Kubernetes namespaces.' }
$foundNamespace = & kubectl get namespace $namespace -o name 2>$null
if ($LASTEXITCODE -ne 0 -or $foundNamespace.Trim() -ne "namespace/$namespace") {
    throw "Namespace '$namespace' does not exist. Deploy the TaskFlow Kubernetes base resources first."
}

$authImage = "ghcr.io/sanjaykrishna1712/taskflow-auth:$ImageTag"
$todoImage = "ghcr.io/sanjaykrishna1712/taskflow-todo:$ImageTag"
Invoke-Kubectl @('set', 'image', 'deployment/auth', "auth=$authImage", '--namespace', $namespace) 'Update Auth to its immutable GHCR image'
Invoke-Kubectl @('set', 'image', 'deployment/todo', "todo=$todoImage", '--namespace', $namespace) 'Update Todo to its immutable GHCR image'
Invoke-Kubectl @('rollout', 'status', 'deployment/auth', '--namespace', $namespace, '--timeout=180s') 'Wait for Auth rollout'
Invoke-Kubectl @('rollout', 'status', 'deployment/todo', '--namespace', $namespace, '--timeout=180s') 'Wait for Todo rollout'

Write-Host "Auth and Todo now use GHCR tag $ImageTag in namespace '$namespace'. PostgreSQL was not changed."
