# GitHub Actions CI/CD

This guide describes the repository workflow in `.github/workflows/taskflow-ci-cd.yml`. It checks the frontend and both Flask services, validates Dockerfiles and image builds, checks dependencies and image vulnerabilities, then publishes images to GitHub Container Registry (GHCR) only after all checks pass.

## Beginner vocabulary

- A **workflow** is the YAML file describing the automated process.
- A **trigger** says when GitHub starts it. This workflow runs for pull requests targeting `main`, pushes to `main`, and manual `workflow_dispatch` runs.
- A **job** is one group of work on a runner. Frontend, Auth tests, Todo tests, repository security, and image work are separate jobs; independent checks run in parallel.
- A **step** is one command or reusable action inside a job.
- A **runner** is the temporary GitHub-hosted Ubuntu machine that executes a job. Each job gets its own clean runner.
- **GITHUB_TOKEN** is a short-lived token GitHub creates for the run. The workflow grants `contents: read` generally and grants `packages: write` only to the publish job, which only runs for a main-branch push or an explicitly selected manual publication from `main`. No personal access token is needed.
- **Docker Buildx** is Docker's extended builder. It builds from the real Compose contexts, and its GitHub Actions cache reuses unchanged layers on later runs.
- An **image tag** is a human-readable reference to an image. The full 40-character commit SHA is immutable for the commit that created it. `main` is a convenient moving tag published only on pushes to `main`; use the SHA tag for deployment and rollback.
- **Workflow logs and artifacts** are attached to a run in the repository's Actions tab. Job logs show command output, and Buildx may attach its build record to help explain image build failures. The workflow does not upload test database contents or runtime credentials.

## Checks and isolation

The frontend job uses Node 24, `npm ci`, `npm audit --audit-level=high`, the configured `npm test`, and `npm run build`. The build script runs the configured TypeScript project checks before Vite.

Auth and Todo run separately with Python 3.12 and their pinned `requirements.txt`. Each gets its own temporary PostgreSQL 18 service and `_test_db` database. A per-run password is scoped to that temporary database container. The fixtures generate disposable RSA test keys themselves; local `.env` files and `.local-keys` are not used. Dependency advisories are checked with `pip-audit`.

The image job waits for every check. It validates Dockerfiles using Buildx, builds and scans all four project images for high and critical OS/library vulnerabilities, and publishes only after successful scans. There is no deployment from a GitHub runner to the developer's local Minikube.

Third-party Actions are pinned to full commit SHAs. The selected versions and upstream repositories are:

| Action | Version | Upstream |
|---|---|---|
| `actions/checkout` | v7.0.1 | [actions/checkout](https://github.com/actions/checkout) |
| `actions/setup-node` | v7.0.0 | [actions/setup-node](https://github.com/actions/setup-node) |
| `actions/setup-python` | v7.1.0 | [actions/setup-python](https://github.com/actions/setup-python) |
| `docker/setup-buildx-action` | v3 | [docker/setup-buildx-action](https://github.com/docker/setup-buildx-action) |
| `docker/build-push-action` | v6.18.0 | [docker/build-push-action](https://github.com/docker/build-push-action) |
| `docker/login-action` | v3.5.0 | [docker/login-action](https://github.com/docker/login-action) |
| `aquasecurity/trivy-action` | v0.35.0 safe signed release | [aquasecurity/trivy-action](https://github.com/aquasecurity/trivy-action) |

## Docker build contexts and published names

Compose defines the authoritative build contexts:

| Image | Context | Dockerfile |
|---|---|---|
| `ghcr.io/sanjaykrishna1712/taskflow-auth` | `services/auth-service` | `services/auth-service/Dockerfile` |
| `ghcr.io/sanjaykrishna1712/taskflow-todo` | `services/todo-service` | `services/todo-service/Dockerfile` |
| `ghcr.io/sanjaykrishna1712/taskflow-frontend` | `frontend` | `frontend/Dockerfile` |
| `ghcr.io/sanjaykrishna1712/taskflow-postgres` | `docker/postgres` | `docker/postgres/Dockerfile` |

Each successful publication receives a tag equal to the full Git commit SHA. Pushes to `main` also update a `main` convenience tag. Pull requests build and scan images but do not log into GHCR or publish. A manual run publishes only when started from `main` with **Publish images** explicitly selected.

## Find images and set package visibility

Open the repository on GitHub, then select **Packages** (or the owner's profile → **Packages**) to find the four `taskflow-*` packages. GHCR package visibility is controlled per package. Public packages can be pulled by Minikube without credentials. For private packages, authenticate locally and create a namespace-scoped Kubernetes `imagePullSecret` using a fine-grained token with read-only `read:packages` access. Do not put registry credentials in manifests or this repository; never grant the CI workflow a personal access token.

After GHCR packages are available, if a package is private create a pull secret in namespace `taskflow` and attach it to the Auth and Todo Pod specs (or their ServiceAccount). The current Minikube manifests use local `:dev` images and the local deploy helper. For GHCR releases, use the helper below, which updates only the two Deployments and supplies the immutable SHA tag. PostgreSQL is left untouched.

## Update local Minikube

After the workflow publishes successfully, copy the full commit SHA from the commit page or Actions run and run from the repository root in PowerShell:

```powershell
.\scripts\k8s\deploy-ghcr.ps1 -ImageTag 0123456789abcdef0123456789abcdef01234567
```

The example SHA is a placeholder. The helper checks `kubectl`, requires the current context to be `minikube`, verifies namespace `taskflow`, rejects any tag that is not exactly 40 lowercase hex characters, updates Auth and Todo, and waits for both rollouts. It never changes PostgreSQL or reads/writes Kubernetes Secrets. `kubectl rollout undo deployment/auth -n taskflow` and the equivalent Todo command can roll back to the previous ReplicaSet image if needed.

### Private package pulls

For private packages, prepare a read-only token locally and create a pull secret without putting the token in shell history. First create a temporary Docker configuration directory, log in interactively (Docker prompts without echoing the token), and create the Kubernetes Secret from that config file:

```powershell
$oldDockerConfig = $env:DOCKER_CONFIG
$dockerConfig = Join-Path $env:TEMP 'taskflow-ghcr-login'
New-Item -ItemType Directory -Force -Path $dockerConfig | Out-Null
try {
  $env:DOCKER_CONFIG = $dockerConfig
  docker login ghcr.io --username YOUR_GITHUB_USERNAME
  if ($LASTEXITCODE -ne 0) { throw 'GHCR login failed.' }
  kubectl create secret generic ghcr-pull --namespace taskflow `
    --type=kubernetes.io/dockerconfigjson `
    --from-file=".dockerconfigjson=$(Join-Path $dockerConfig 'config.json')"
  if ($LASTEXITCODE -ne 0) { throw 'Kubernetes image pull Secret creation failed.' }
}
finally {
  $env:DOCKER_CONFIG = $oldDockerConfig
  Remove-Item -LiteralPath $dockerConfig -Recurse -Force
}
```

Set `imagePullSecrets: [{name: ghcr-pull}]` on the Auth and Todo Pod specs, or attach it to a dedicated ServiceAccount. Keep the token private and rotate/remove it when no longer needed. Public package visibility avoids this local pull credential step.

## Troubleshooting

- **Workflow does not start:** confirm the file is on the branch and the PR targets `main`; check repository Actions settings and branch rules.
- **Tests cannot connect to PostgreSQL:** open the failed backend job log and inspect the service health check. The runner connects to that job's `localhost:5432`; databases are isolated between Auth and Todo.
- **Dependency audit fails:** review the advisory details, update the owning service's pinned dependency and lock/configuration as appropriate, then rerun.
- **Image scan fails:** inspect the Trivy findings and update the affected base image or dependency. There is no automatic ignore for fixed HIGH/CRITICAL vulnerabilities.
- **No package appears:** verify the image job succeeded, the run is a push to `main` or an explicitly approved manual publication from `main`, and `packages: write` is available to Actions. No package is published from a pull request.
- **Minikube reports `ImagePullBackOff`:** ensure the package is public or the namespace has a valid `imagePullSecret`, then inspect `kubectl describe pod -n taskflow` events. Do not paste tokens into issue comments or logs.
- **Rollout does not complete:** inspect `kubectl get pods -n taskflow` and `kubectl describe pod -n taskflow`; check GHCR visibility, image tag, and readiness events.

## Local workflow validation

From the repository root, validate the YAML using `actionlint` (if installed), then run the same source checks locally:

```powershell
actionlint .github/workflows/taskflow-ci-cd.yml
Push-Location frontend
try { npm ci; npm audit --audit-level=high; npm test; npm run build } finally { Pop-Location }
Push-Location services/auth-service
try { .venv/Scripts/python.exe -m pip install pip-audit==2.9.0; .venv/Scripts/python.exe -m pip_audit -r requirements.txt --strict; .venv/Scripts/python.exe -m pytest -q } finally { Pop-Location }
Push-Location services/todo-service
try { .venv/Scripts/python.exe -m pip install pip-audit==2.9.0; .venv/Scripts/python.exe -m pip_audit -r requirements.txt --strict; .venv/Scripts/python.exe -m pytest -q } finally { Pop-Location }
docker buildx build --check services/auth-service
docker buildx build --check services/todo-service
docker buildx build --check frontend
docker buildx build --check docker/postgres
```

Backend tests require the local PostgreSQL test databases documented in `LOCAL_DEVELOPMENT.md`. The image builds and scans run in GitHub Actions; a workflow has not run until it appears under the repository's **Actions** tab.
