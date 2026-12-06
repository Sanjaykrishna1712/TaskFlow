# TaskFlow local development

The v1 local environment is implemented. For full setup/start/test commands, see `README.md`; this document records the service ports, routing, variables, and local safety boundaries.

## Services and ports

| Component | Local address/port |
|---|---|
| React/Vite frontend | `http://localhost:5173` |
| Auth Service | `http://localhost:5001` |
| Todo Service | `http://localhost:5002` |
| Isolated TaskFlow PostgreSQL | `127.0.0.1:5433` |

The pre-existing Windows PostgreSQL service on port 5432 is not modified or stopped. TaskFlow's local cluster data, generated admin credential, service credentials, and RSA keys live under ignored `.local-postgres/`, `.env` files, and `.local-keys/` paths.

## Vite development proxy

- `/api/v1/auth` → `http://127.0.0.1:5001`
- `/api/v1/tasks` → `http://127.0.0.1:5002`

The Vite proxy gives browser code same-origin REST paths during local development. It is not a backend service, API gateway, or authorization boundary. Both Flask services bind independently to loopback.

## PostgreSQL databases and roles

The local PostgreSQL helper uses port 5433 and a data directory under `.local-postgres/data`. The setup script creates:

- Application databases: `auth_db`, `todo_db`.
- Test databases: `auth_test_db`, `todo_test_db`.
- Runtime roles: `auth_app`, `todo_app`.
- Migration roles: `auth_migrator`, `todo_migrator`.
- Test-only roles: `auth_test`, `todo_test`.

Auth and Todo each connect only to their own database. The helper preserves an existing named database and never drops it. PostgreSQL administrator credentials are used only for local database and role setup.

## Environment variables

The service `.env.example` files are placeholder-only. `scripts/dev/setup-postgres.py` creates ignored local service `.env` files with generated database passwords and values. The Flask services load their `.env` in their process working directory.

Auth Service: `AUTH_DATABASE_URL`, `AUTH_MIGRATION_DATABASE_URL`, `AUTH_TEST_DATABASE_URL`, `AUTH_JWT_PRIVATE_KEY_PATH`, `JWT_ISSUER`, `JWT_AUDIENCE`, `AUTH_PORT`.

Todo Service: `TODO_DATABASE_URL`, `TODO_MIGRATION_DATABASE_URL`, `TODO_TEST_DATABASE_URL`, `TODO_JWT_PUBLIC_KEY_PATH`, `JWT_ISSUER`, `JWT_AUDIENCE`, `TODO_PORT`.

Issuer and audience are `taskflow-auth` and `taskflow-api`. Database URLs use `127.0.0.1:5433`. Do not put credentials or keys in frontend environment variables; frontend build variables are public. The Vite app uses relative `/api/v1/...` paths.

## RSA keys

`scripts/dev/generate-rsa-keys.py` creates a 3072-bit local RS256 key pair under ignored `.local-keys/`. Auth receives the private key path; Todo receives the public key path. The script refuses to overwrite existing keys unless explicitly given `--force`. These are local development keys, not production secrets.

## Health checks and tests

Both services expose `GET /health/live` and `GET /health/ready`. Readiness executes `SELECT 1` against that service's database and returns 503 when unavailable. Backend integration tests use the dedicated PostgreSQL test databases and require database URLs ending in `_test_db`; test setup rejects other database names.

Use `scripts/dev/start-local.ps1` to start the isolated database (if needed), apply migrations, and launch the three app processes hidden. It refuses to take over occupied application ports. Logs and PIDs are written to ignored `.local-postgres/logs/` and `.local-postgres/app-pids.json`. `scripts/dev/stop-local.ps1` stops only a process that still owns its recorded app port; it leaves PostgreSQL running.
