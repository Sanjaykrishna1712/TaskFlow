# TaskFlow project specification

## Purpose and current scope

TaskFlow is a personal Todo application and DevOps learning project. Current product scope is one web frontend plus exactly two backend services, Auth and Todo. Version 1 is implemented locally; this document remains the agreed product and quality specification.

## Users and authentication

- Users register and log in using email and password.
- Auth Service normalizes email by trimming and lowercasing, enforces uniqueness, hashes passwords with Argon2id, and issues RS256 JWT access tokens.
- User IDs are UUIDs. Tokens expire after 15 minutes and carry `sub`, `iss`, `aud`, `iat`, `exp`, and `jti` claims.
- Todo validates signature, expiry, issuer, and audience before every protected operation.
- Version 1 has no refresh tokens. The frontend keeps the access token in memory; logout clears it; expiry requires login again.
- Auth REST contracts are defined in `API_CONTRACTS.md`.

## Tasks

- Authenticated users can create, list, read, update, and delete their own tasks.
- Task fields: UUID `id`, UUID `user_id`, title (1–120 characters), optional description, status, priority, nullable DATE due date, and UTC `created_at`/`updated_at` timestamps.
- Status values: `TODO`, `IN_PROGRESS`, `COMPLETED`; default `TODO`.
- Priority values: `LOW`, `MEDIUM`, `HIGH`; default `MEDIUM`.
- Lists support status/priority filtering, text search, inclusive due-date bounds, pagination, sort, and order.
- Ownership always comes from validated JWT subject. Do not accept client `user_id` as authority. Missing and foreign-owned tasks both return 404.
- Exact request/response formats and validation are in `API_CONTRACTS.md`.

## Non-functional requirements

- Services are independently runnable. Each owns a separate logical PostgreSQL database, credentials, SQLAlchemy models, and Alembic history.
- Use REST APIs. The frontend is maintained independently and uses a Vite development proxy locally.
- Use environment variables for credentials and configuration; never commit secrets.
- Use Pytest and API integration tests with dedicated PostgreSQL test databases.
- Protect internal errors and hashes; return the documented common JSON error schema.
- No numeric performance/availability SLO, RTO, or RPO has been selected.
- Both services expose `GET /health/live` and database-backed `GET /health/ready` endpoints.

## Current technology

Frontend: React, TypeScript, Vite, Tailwind CSS. Backend: Python, Flask, REST, SQLAlchemy, Alembic, JWT. Database: PostgreSQL. Password hashing: Argon2id. JWT: RS256. Tests: Pytest with PostgreSQL integration tests.

## Explicitly deferred

No Notification or Audit service, messaging broker, Azure Service Bus, event-driven architecture, API gateway, attachments, categories, or dashboards in current scope. Future DevOps learning topics (containers, CI/CD, Kubernetes, Terraform/Ansible, Azure, observability, GitOps, security scanning, backup/recovery and multi-region exercises) are later roadmap activities, not current application integrations.
