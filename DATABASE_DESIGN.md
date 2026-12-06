# TaskFlow database design

## Ownership and databases

Use PostgreSQL with two separate logical databases on the local PostgreSQL server:

- `auth_db`, owned exclusively by Auth Service.
- `todo_db`, owned exclusively by Todo Service.

Each service owns its SQLAlchemy models and Alembic migration environment/history. Do not create cross-database foreign keys or let one service query another service's tables. The UUID in `tasks.user_id` is an ownership reference from the verified JWT subject, not a relational foreign key to `auth_db.users`.

## Auth schema

### `users`

| Column | PostgreSQL type | Rules |
|---|---|---|
| `id` | `UUID` | Primary key; generated UUID |
| `name` | `VARCHAR(100)` | Not null; trimmed non-empty |
| `email` | `VARCHAR(254)` | Not null; stored trimmed/lowercase; unique |
| `password_hash` | `TEXT` | Not null; Argon2id encoded hash only |
| `created_at` | `TIMESTAMPTZ` | Not null; UTC timestamp |
| `updated_at` | `TIMESTAMPTZ` | Not null; UTC timestamp, updated on change |

Constraints/indexes: primary key on `id`; unique constraint/index on normalized `email`; check `length(name) BETWEEN 1 AND 100`; check email is non-empty. Email syntax and normalization are also checked by the service. No password hashes are exposed through the API.

## Todo schema

### `tasks`

| Column | PostgreSQL type | Rules |
|---|---|---|
| `id` | `UUID` | Primary key; generated UUID |
| `user_id` | `UUID` | Not null; owner UUID from validated JWT subject; no cross-database FK |
| `title` | `VARCHAR(120)` | Not null; trimmed, 1–120 characters |
| `description` | `TEXT` | Nullable |
| `status` | `VARCHAR(20)` | Not null; `TODO`, `IN_PROGRESS`, `COMPLETED`; default `TODO` |
| `priority` | `VARCHAR(10)` | Not null; `LOW`, `MEDIUM`, `HIGH`; default `MEDIUM` |
| `due_date` | `DATE` | Nullable; calendar date, no time zone |
| `created_at` | `TIMESTAMPTZ` | Not null; UTC timestamp |
| `updated_at` | `TIMESTAMPTZ` | Not null; UTC timestamp, updated on change |

Constraints/indexes: primary key on `id`; check non-empty title and title length; check status and priority values. Add composite indexes beginning with `user_id` for common access patterns, including `(user_id, created_at, id)`, `(user_id, status)`, `(user_id, priority)`, and `(user_id, due_date)`. Search indexing strategy may be revised after query behavior and data volume are measured. All reads/updates/deletes filter by both task ID and authenticated `user_id`.

## Database roles and credentials

Create separate application and migration credentials for each database:

- `auth_app`: runtime access limited to required operations in `auth_db`; no access to `todo_db`.
- `auth_migrator`: schema/migration privileges in `auth_db`; used only for migrations.
- `todo_app`: runtime access limited to required operations in `todo_db`; no access to `auth_db`.
- `todo_migrator`: schema/migration privileges in `todo_db`; used only for migrations.

Use a local PostgreSQL administrator only to create databases and roles, not for application traffic. Supply connection settings through environment variables. Real passwords and connection strings belong in ignored local environment files or a future secret manager, never in Git.

## Migration ownership and workflow

Keep model definitions and Alembic configuration within each service. A service's migration history changes only its own database. Review migrations, test upgrade paths against PostgreSQL, and avoid manual schema changes. Test credentials should be distinct from developer and production credentials.
