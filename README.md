# TaskFlow

TaskFlow v1 is a responsive Todo web application backed by exactly two independently runnable Flask services. It is also a staged DevOps learning project: first build and understand the application, then add delivery and operations practices in later milestones.

## Application

- **Frontend:** React 19.3, TypeScript 6, Vite 8, Tailwind CSS 4, React Router, Axios.
- **Auth Service:** Flask 3.1, SQLAlchemy 2.0, Alembic, PostgreSQL, Argon2id password hashing, RS256 JWT access tokens.
- **Todo Service:** Flask 3.1, SQLAlchemy 2.0, Alembic, PostgreSQL, RS256 token verification.
- **Tests:** Pytest with separate PostgreSQL integration databases; Vitest and React Testing Library for the UI.

All direct dependencies are pinned; `frontend/package-lock.json` pins the JavaScript dependency tree. Auth owns `auth_db`; Todo owns `todo_db`. Todo validates JWTs and always derives task ownership from the verified subject claim. It never accesses the Auth database.

Users can register and log in, create/read/update/delete their tasks, set priority/status/due date, search/filter, sort, and paginate. The browser keeps the 15-minute access token in memory only. There are no refresh tokens in v1.

## Repository structure

```text
.
├── frontend/                         # React app, Vite proxy, Vitest tests
├── services/
│   ├── auth-service/                  # Flask API, Auth models, migrations, Pytest
│   └── todo-service/                  # Flask API, Todo models, migrations, Pytest
├── scripts/dev/                      # Local PostgreSQL, keys, roles, start/smoke helpers
├── API_CONTRACTS.md
├── DATABASE_DESIGN.md
├── LOCAL_DEVELOPMENT.md
├── TESTING_STRATEGY.md
├── ARCHITECTURE.md
├── PROJECT_SPEC.md
├── ROADMAP.md
├── DECISIONS.md
└── AGENTS.md
```

## Prerequisites

Verified in the current Windows environment:

- Python 3.12.3
- Node.js 24.13.1 and npm 11.8.0
- PostgreSQL 18 binaries (the local helper expects `initdb`, `pg_ctl`, and `pg_isready`; it can find the standard Windows install directory or use PATH)

The application ports are frontend `5173`, Auth `5001`, Todo `5002`, and TaskFlow's isolated local PostgreSQL `5433`. The existing PostgreSQL service on port `5432` is left untouched because its admin credentials were unavailable to this setup.

## First-time local setup (Windows PowerShell)

Run these commands from the repository root. They create separate Python environments, install pinned dependencies, start an isolated PostgreSQL cluster, create the four databases/roles, generate a local RSA key pair, and apply each service's migrations.

```powershell
python -m venv services/auth-service/.venv
python -m venv services/todo-service/.venv
services/auth-service/.venv/Scripts/python.exe -m pip install -r services/auth-service/requirements.txt
services/todo-service/.venv/Scripts/python.exe -m pip install -r services/todo-service/requirements.txt

python scripts/dev/local-postgres.py start
services/auth-service/.venv/Scripts/python.exe scripts/dev/setup-postgres.py
services/auth-service/.venv/Scripts/python.exe scripts/dev/generate-rsa-keys.py

Push-Location services/auth-service
try { ./.venv/Scripts/python.exe -m alembic upgrade head } finally { Pop-Location }
Push-Location services/todo-service
try { ./.venv/Scripts/python.exe -m alembic upgrade head } finally { Pop-Location }

Push-Location frontend
try { npm.cmd --cache ..\.npm-cache install --include=dev } finally { Pop-Location }
```

`local-postgres.py` creates its data under `.local-postgres/` on port 5433 and does not touch the existing service. `setup-postgres.py` creates `auth_db`, `todo_db`, `auth_test_db`, and `todo_test_db`, with separate app/migration roles and test-only roles. It generates credentials into ignored local files and service `.env` files. The RSA private key is in ignored `.local-keys/`; Auth reads the private key, while Todo reads only the public key. Never commit either directory or copy the private key into Todo/frontend configuration.

Equivalent Bash setup:

```bash
python3 -m venv services/auth-service/.venv
python3 -m venv services/todo-service/.venv
services/auth-service/.venv/bin/python -m pip install -r services/auth-service/requirements.txt
services/todo-service/.venv/bin/python -m pip install -r services/todo-service/requirements.txt
python3 scripts/dev/local-postgres.py start
services/auth-service/.venv/bin/python scripts/dev/setup-postgres.py
services/auth-service/.venv/bin/python scripts/dev/generate-rsa-keys.py
(cd services/auth-service && .venv/bin/python -m alembic upgrade head)
(cd services/todo-service && .venv/bin/python -m alembic upgrade head)
(cd frontend && npm --cache ../.npm-cache install --include=dev)
```

## Start and stop

After setup, the Windows helper starts PostgreSQL (if needed), reapplies migrations, and launches only the three application processes in hidden windows. It refuses to take over an occupied app port and writes logs/PIDs to ignored `.local-postgres/`.

```powershell
.\scripts\dev\start-local.ps1
```

Open <http://localhost:5173>. Stop the app processes started by the helper with:

```powershell
.\scripts\dev\stop-local.ps1
```

PostgreSQL is intentionally left running; stop only the isolated TaskFlow cluster when you want:

```powershell
python scripts/dev/local-postgres.py stop
```

To start components in separate terminals instead, use:

```powershell
Push-Location services/auth-service
try { ./.venv/Scripts/python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5001 } finally { Pop-Location }
Push-Location services/todo-service
try { ./.venv/Scripts/python.exe -m flask --app wsgi run --host 127.0.0.1 --port 5002 } finally { Pop-Location }
Push-Location frontend
try { npm.cmd run dev } finally { Pop-Location }
```

Vite proxies `/api/v1/auth` to Auth and `/api/v1/tasks` to Todo. It is a development proxy, not a gateway or security boundary.

## Tests and build

```powershell
Push-Location services/auth-service
try { ./.venv/Scripts/python.exe -m pytest -q } finally { Pop-Location }
Push-Location services/todo-service
try { ./.venv/Scripts/python.exe -m pytest -q } finally { Pop-Location }
Push-Location frontend
try { npm.cmd test; npm.cmd run build } finally { Pop-Location }
```

## Docker learning: local application images (Milestone 6)

Dockerfiles now package Auth, Todo, and the frontend. PostgreSQL uses the official `postgres:18` image with a small initialization script for the two separately owned databases and their least-privilege runtime/migration roles. Compose connects these four components on a private Docker network. The frontend image runs Vite in development mode; its existing proxy remains a development proxy, not a gateway.

Create a local Docker environment file from the placeholder example and replace each value with a unique URL-safe password. The Docker stack publishes Auth on host port `5003`, Todo on `5004`, frontend on `5173`, and PostgreSQL on `5434`. The backend and database ports avoid the existing local services on `5001`, `5002`, and `5433`:

```powershell
Copy-Item .env.docker.example .env
```

Build all four images without starting containers:

```powershell
docker compose build
```

The Auth and Todo Dockerfiles use official Python 3.12 Alpine images in a multi-stage build. A dependency-only stage installs pinned runtime requirements; the final image copies those packages and service code, leaving pip, test-only `pytest`, and build-stage files behind. The final backend image upgrades Alpine packages from the base image's configured repositories during the build, so available OS security fixes are included before image scanning. CI passes a per-run build argument to refresh this upgrade layer each run while still caching the unchanged Python dependency layer. Keep each `requirements-runtime.txt` synchronized with the non-test packages in that service's `requirements.txt`. Both services run as unprivileged users and start their existing `wsgi:app` with Gunicorn. Their health checks call `/health/live`. The frontend uses a multi-stage Node 24 Alpine image and installs only dependencies needed by the Vite development proxy; test tools such as Vitest and jsdom stay out of the final image. Its runtime starts Vite directly with Node, so npm and its bundled packages are not carried into the final image. The frontend Docker build context also excludes test configuration and test source. The database image extends official PostgreSQL 18, refreshes Debian packages for available security fixes, and replaces the image's Go-based `gosu` binary with one built using a patched Go toolchain. A CI build argument refreshes the package-upgrade layer on each run. The database image also adds the initialization SQL for its two logical databases and role setup. A named volume keeps database data beyond the life of a container.

The service Dockerfiles copy requirements before application files so source-only edits can reuse the dependency installation layer. Each `.dockerignore` removes local environments, test or build output, environment files, and signing keys from its build context. Auth's private key and Todo's public key are mounted read-only at runtime from `.local-keys`; no key is copied into an image. Database passwords are supplied through ignored root `.env`; the `.env.docker.example` file contains placeholders only. Migrations are not run during image builds or automatically at startup. After preparing local RSA keys and building, apply each service's migrations explicitly with `docker compose run --rm auth alembic upgrade head` and `docker compose run --rm todo alembic upgrade head` before a later stack-start exercise.

Dockerfile instruction guide (the two Python service files follow the same pattern):

- `FROM` selects the service's runtime base image: Python 3.12 Alpine, Node 24 Alpine, or official PostgreSQL 18.
- `ENV` in Python images prevents bytecode files and makes logs unbuffered.
- `WORKDIR` selects the working directory inside the image.
- `COPY` stages dependency manifests first, then application files. Multi-stage builds keep installers and development/test dependencies out of the final runtime images. `RUN` installs dependencies or creates a restricted service account.
- `USER` ensures each Flask application runs without root privileges.
- `EXPOSE` documents a container port; Compose publishes selected ports to loopback on the host.
- `HEALTHCHECK` calls the existing backend liveness endpoint. PostgreSQL uses `pg_isready` in Compose.
- `CMD` starts Gunicorn for Flask or Vite directly with Node for the frontend. Flask's development server is not used in the service images. The frontend's npm package manager is needed only in the dependency build stage, not at runtime.

`.dockerignore` files are applied before Docker sends a build context. This reduces the context and prevents local secrets, virtual environments, generated files, and tests from entering the respective images. The Dockerfiles include application migrations but do not execute them while building.

Backend tests require the dedicated `auth_test_db` and `todo_test_db` URLs from the local `.env` files. A guard rejects test database URLs that do not end in `_test_db`. Integration tests use PostgreSQL, not SQLite as a substitute. `scripts/dev/smoke-test.py` exercises registration, login, task create/read/update/search/delete, and cross-user 404 behavior through the running Vite proxy; it removes its uniquely generated test users and tasks afterward.

## APIs

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/tasks`
- `GET /api/v1/tasks` (filters, search, sorting, pagination)
- `GET /api/v1/tasks/{task_id}`
- `PATCH /api/v1/tasks/{task_id}`
- `DELETE /api/v1/tasks/{task_id}`
- `GET /health/live` and `GET /health/ready` on each backend service

See [API_CONTRACTS.md](API_CONTRACTS.md) for request bodies, status codes, response examples, and validation behavior.

## Troubleshooting

- **Port 5433 is busy:** stop only the process using 5433 or change `PGPORT` and update the generated local URLs. The helper does not stop any server for you.
- **App port already occupied:** inspect the process using 5001, 5002, or 5173; the starter refuses to kill or replace it.
- **Database authentication fails:** run `python scripts/dev/local-postgres.py status`, then rerun `setup-postgres.py` with the Auth virtual environment. Local passwords are stored in ignored `.local-postgres/credentials.json` and service `.env` files.
- **Readiness returns 503:** confirm PostgreSQL is running and the relevant service `.env` points to its own database and correct role.
- **JWT rejected:** ensure Todo's public-key path points to the public key paired with Auth's private key and issuer/audience match (`taskflow-auth` / `taskflow-api`).
- **Frontend API request fails:** start both Flask services and confirm Vite's proxy config uses ports 5001 and 5002.
- **Migration mismatch:** run `alembic current` and `alembic upgrade head` from the owning service directory; never use `create_all` as a migration substitute.

## Current and future scope

Current v1 has only Auth and Todo services. Docker packages these existing services, frontend, and PostgreSQL for local learning; this does not change application architecture. The Kubernetes learning exercise deploys those existing backends and PostgreSQL only. GitHub Actions validates and publishes images without changing application architecture. There is no API gateway, message broker, Notification/Audit service, or Azure resource in scope. The later learning roadmap is in [ROADMAP.md](ROADMAP.md). Future cloud and DevOps topics do not become application dependencies without a separate scope decision.

## Kubernetes learning: Minikube Auth and Todo

The Kubernetes Milestone 1 manifests, safe Secret helper, deployment/status scripts, port-forwarding guidance, and troubleshooting notes are in [the Kubernetes deployment guide](docs/kubernetes/taskflow-deployment.md). This local exercise deploys only the two existing backend services and a new PostgreSQL StatefulSet/PVC; it does not deploy the frontend or reuse the Compose database volume.

## GitHub Actions CI/CD

The pinned GitHub Actions workflow at `.github/workflows/taskflow-ci-cd.yml` runs frontend checks, isolated PostgreSQL-backed Auth and Todo tests, dependency and tracked-secret checks, Dockerfile validation, and builds/scans the four Compose images. It runs for pull requests targeting `main`, pushes to `main`, and manual dispatch. Pull requests never publish. Successful pushes to `main` publish immutable commit-SHA images to GHCR and also update the convenience `main` tag. Manual publication requires dispatching from `main` and explicitly enabling the publish input. The workflow uses the short-lived `GITHUB_TOKEN`; it does not require a personal access token.

Published packages are `ghcr.io/sanjaykrishna1712/taskflow-auth`, `taskflow-todo`, `taskflow-frontend`, and `taskflow-postgres`. Review [the beginner GitHub Actions guide](docs/devops/github-actions.md) for package visibility, local Minikube updates, private package pulls, workflow logs, and troubleshooting. To update only the Auth and Todo Deployments in local Minikube with a published immutable SHA tag, run:

```powershell
.\scripts\k8s\deploy-ghcr.ps1 -ImageTag 0123456789abcdef0123456789abcdef01234567
```

This workflow publishes images only; GitHub-hosted runners do not connect to local Minikube and do not deploy to Azure.
