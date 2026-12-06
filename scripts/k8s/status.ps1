param(
    [string]$Namespace = 'taskflow'
)

$ErrorActionPreference = 'Stop'

Write-Host "==> Kubernetes workloads and Services in namespace $Namespace"
& kubectl get statefulsets,deployments,replicasets,pods,services,persistentvolumeclaims,jobs -n $Namespace -o wide
if ($LASTEXITCODE -ne 0) { throw 'Could not list the TaskFlow Kubernetes resources.' }

Write-Host '==> Secret and ConfigMap names only (values are not displayed)'
& kubectl get secrets,configmaps -n $Namespace
if ($LASTEXITCODE -ne 0) { throw 'Could not list the TaskFlow Secret and ConfigMap names.' }

Write-Host '==> Resource usage (requires the metrics-server add-on)'
& kubectl top nodes
if ($LASTEXITCODE -ne 0) { Write-Warning 'Node metrics are unavailable; the metrics-server add-on may not be enabled.' }
& kubectl top pods -n $Namespace
if ($LASTEXITCODE -ne 0) { Write-Warning 'Pod metrics are unavailable; the metrics-server add-on may not be enabled.' }
