# TaskFlow decisions

This document records current accepted design decisions. Future product or infrastructure changes require a relevant milestone and a documented scope/architecture update.

## Accepted decisions

### D-001 — Exactly two backend services

- **Status:** Accepted
- **Decision:** Current application has Auth Service and Todo Service only.
- **Reason:** Start with a simple Todo application and keep the system approachable.
- **Consequences:** No Notification/Audit service, gateway, or other backend service is created in current scope.

### D-002 — Independent ownership

- **Status:** Accepted
- **Decision:** Services run independently and each owns one logical PostgreSQL database, credentials, SQLAlchemy models, and Alembic migrations.
- **Reason:** Preserve independent maintenance and data boundaries.
- **Consequences:** Local databases may share a PostgreSQL server; no cross-database foreign keys or table access.

### D-003 — Authentication and token design

- **Status:** Accepted
- **Decision:** Login uses normalized email/password; user IDs are UUID; passwords use Argon2id. Auth signs RS256 access JWTs with a private key; Todo verifies using the public key. Tokens live 15 minutes and contain `sub`, `iss`, `aud`, `iat`, `exp`, and `jti`. Todo validates signature, expiry, issuer, audience, and required claims. No refresh tokens in version 1. The frontend stores tokens in memory; logout clears memory; expired sessions require login again.
- **Reason:** Public-key signing lets Todo validate tokens without access to Auth's signing secret. A short token lifetime limits the period a copied token remains usable.
- **Consequences:** In-memory tokens disappear on reload and require login again; XSS can still access active in-memory tokens. Clearing the token locally does not revoke a stolen token before expiry. Future refresh-token work must design rotation, revocation/reuse detection, secure cookie/CSRF behavior, and logout semantics.

### D-004 — REST contracts and ownership

- **Status:** Accepted
- **Decision:** Versioned REST APIs use `/api/v1/auth/...` and `/api/v1/tasks...`. Todo takes ownership only from verified JWT `sub`; foreign and missing task IDs both return 404.
- **Reason:** REST is sufficient for the two-service application; uniform 404 avoids confirming another user's resource exists.
- **Consequences:** Contract details and shared error schema are specified in `API_CONTRACTS.md`.

### D-005 — Database and role design

- **Status:** Accepted
- **Decision:** Use `auth_db` and `todo_db`, with service-specific application and migration credentials. No cross-database foreign key.
- **Reason:** Enforces data ownership at both design and credential layers.
- **Consequences:** `tasks.user_id` is an ownership UUID, not a database-enforced link to Auth users.

### D-006 — Local routing and ports

- **Status:** Accepted
- **Decision:** Vite on 5173 proxies `/api/v1/auth` to Auth on 5001 and `/api/v1/tasks` to Todo on 5002. TaskFlow uses an isolated PostgreSQL cluster on 5433; the existing service on 5432 is left untouched.
- **Reason:** Same-origin API paths simplify local browser requests while keeping both services independently runnable.
- **Consequences:** Vite proxy is development-only, not a service or production gateway.

### D-007 — Standard API errors and testing

- **Status:** Accepted
- **Decision:** Both services return `{error:{code,message,details}}` with documented HTTP statuses. Use Pytest and dedicated PostgreSQL test databases for integration tests; SQLite alone is insufficient.
- **Reason:** Consistent client behavior and PostgreSQL-specific confidence.
- **Consequences:** Test environment must isolate databases and use test-only RSA keys.

### D-008 — Milestones 0 and 1 are documentation-only

- **Status:** Accepted
- **Decision:** Milestones 0 and 1 close the foundation/design in documentation only. Application implementation belongs to the explicitly approved v1 implementation scope.
- **Reason:** Implementation should follow an explicit approval and closed design.
- **Consequences:** These historical milestone boundaries do not restrict implementation already approved for v1.

### D-009 — Keep v1 local and limited to the approved stack

- **Status:** Accepted for v1
- **Decision:** Implement the React frontend, Auth Service, Todo Service, PostgreSQL databases, Alembic migrations, and tests only. No gateway, messaging, additional services, containers, CI/CD, Kubernetes, or Azure resources in v1.
- **Reason:** The complete v1 brief explicitly excludes those components.
- **Consequences:** DevOps infrastructure topics remain for a later milestone after the local application works.

## Remaining questions

- Production support matrix beyond the tested local versions and package managers.
- Whether registration requires email verification and the detailed scope of user management.
- Production RSA key rotation/distribution procedure.
- Exact title search matching/performance expectations and whether `description` has a length cap.
- Production ingress/CORS, deployment topology, SLOs, budget, and RTO/RPO.

These do not block the v1 local application; resolve relevant items before the milestone that depends on them.
