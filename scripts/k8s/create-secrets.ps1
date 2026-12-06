param(
    [string]$Namespace = 'taskflow'
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envCandidates = @((Join-Path $repoRoot '.env.docker'), (Join-Path $repoRoot '.env'))
$envPath = $envCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $envPath) {
    throw 'Docker credentials file not found. Create the ignored root .env from .env.docker.example first.'
}

$settings = @{}
foreach ($line in [System.IO.File]::ReadAllLines($envPath)) {
    if (-not $line -or $line.StartsWith('#')) { continue }
    $separator = $line.IndexOf('=')
    if ($separator -gt 0) {
        $settings[$line.Substring(0, $separator)] = $line.Substring($separator + 1)
    }
}

$required = @('POSTGRES_ADMIN_PASSWORD', 'AUTH_APP_PASSWORD', 'AUTH_MIGRATOR_PASSWORD', 'TODO_APP_PASSWORD', 'TODO_MIGRATOR_PASSWORD')
foreach ($name in $required) {
    if (-not $settings.ContainsKey($name) -or [string]::IsNullOrWhiteSpace($settings[$name])) {
        throw "Required variable $name is missing from $([IO.Path]::GetFileName($envPath))."
    }
    if ($settings[$name] -notmatch '^[A-Za-z0-9_-]+$') {
        throw "$name must use URL-safe characters because the application builds PostgreSQL URLs from it."
    }
}

$privateKey = Join-Path $repoRoot '.local-keys\taskflow-dev-private.pem'
$publicKey = Join-Path $repoRoot '.local-keys\taskflow-dev-public.pem'
foreach ($path in @($privateKey, $publicKey)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required local key file is missing: $path. Generate local development keys using the documented helper."
    }
}

$namespaceExists = & kubectl get namespace $Namespace --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Could not query Kubernetes. Check the kubectl context.' }
if (-not $namespaceExists) { throw "Namespace '$Namespace' does not exist. Apply deployment/kubernetes/namespace.yaml first." }

$tempDirectory = Join-Path ([IO.Path]::GetTempPath()) ("taskflow-k8s-secret-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempDirectory | Out-Null
try {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl = New-Object System.Security.AccessControl.DirectorySecurity
    $acl.SetAccessRuleProtection($true, $false)
    $inheritance = [System.Security.AccessControl.InheritanceFlags]::ContainerInherit -bor [System.Security.AccessControl.InheritanceFlags]::ObjectInherit
    $rule = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $identity,
        [System.Security.AccessControl.FileSystemRights]::FullControl,
        $inheritance,
        [System.Security.AccessControl.PropagationFlags]::None,
        [System.Security.AccessControl.AccessControlType]::Allow
    )
    $acl.AddAccessRule($rule)
    Set-Acl -LiteralPath $tempDirectory -AclObject $acl

    $secretFiles = [ordered]@{
        'postgres-bootstrap' = @(
            "POSTGRES_PASSWORD=$($settings.POSTGRES_ADMIN_PASSWORD)",
            "PGPASSWORD=$($settings.POSTGRES_ADMIN_PASSWORD)",
            "AUTH_APP_PASSWORD=$($settings.AUTH_APP_PASSWORD)",
            "AUTH_MIGRATOR_PASSWORD=$($settings.AUTH_MIGRATOR_PASSWORD)",
            "TODO_APP_PASSWORD=$($settings.TODO_APP_PASSWORD)",
            "TODO_MIGRATOR_PASSWORD=$($settings.TODO_MIGRATOR_PASSWORD)"
        )
        'auth-db-runtime' = @("AUTH_APP_DB_PASSWORD=$($settings.AUTH_APP_PASSWORD)")
        'auth-db-migration' = @("AUTH_MIGRATION_DB_PASSWORD=$($settings.AUTH_MIGRATOR_PASSWORD)")
        'todo-db-runtime' = @("TODO_APP_DB_PASSWORD=$($settings.TODO_APP_PASSWORD)")
        'todo-db-migration' = @("TODO_MIGRATION_DB_PASSWORD=$($settings.TODO_MIGRATOR_PASSWORD)")
    }

    foreach ($name in $secretFiles.Keys) {
        $envFile = Join-Path $tempDirectory "$name.env"
        [IO.File]::WriteAllLines($envFile, [string[]]$secretFiles[$name], [Text.UTF8Encoding]::new($false))
        $secretManifest = & kubectl create secret generic $name --namespace $Namespace "--from-env-file=$envFile" --dry-run=client -o yaml
        if ($LASTEXITCODE -ne 0) { throw "Could not prepare Kubernetes Secret '$name'." }
        $secretManifest | & kubectl apply -f -
        if ($LASTEXITCODE -ne 0) { throw "Could not apply Kubernetes Secret '$name'." }
    }

    $jwtManifest = & kubectl create secret generic auth-jwt-signing-key --namespace $Namespace "--from-file=taskflow-dev-private.pem=$privateKey" --dry-run=client -o yaml
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Auth signing-key Secret.' }
    $jwtManifest | & kubectl apply -f -
    if ($LASTEXITCODE -ne 0) { throw 'Could not apply the Auth signing-key Secret.' }

    $publicKeyManifest = & kubectl create configmap todo-jwt-verification-key --namespace $Namespace "--from-file=taskflow-dev-public.pem=$publicKey" --dry-run=client -o yaml
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the Todo public-key ConfigMap.' }
    $publicKeyManifest | & kubectl apply -f -
    if ($LASTEXITCODE -ne 0) { throw 'Could not apply the Todo public-key ConfigMap.' }

    Write-Host 'Updated Kubernetes database Secrets, Auth signing-key Secret, and Todo public-key ConfigMap. Secret values were not displayed.'
}
finally {
    $tempFullPath = [IO.Path]::GetFullPath($tempDirectory)
    $tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
    $expectedPrefix = Join-Path $tempBase 'taskflow-k8s-secret-'
    if ($tempFullPath.StartsWith($expectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        Remove-Item -LiteralPath $tempFullPath -Recurse -Force -ErrorAction SilentlyContinue
    }
}
