# TaskFlow architecture

## Current design

The product has a React/TypeScript/Vite/Tailwind frontend and exactly two independently runnable Python Flask backend services. They communicate with the frontend over REST. There is no gateway, messaging, or additional backend service in current scope.

```text
Browser → Vite frontend (local :5173)
             ├─ /api/v1/auth → Auth Service (:5001) → auth_db
             └─ /api/v1/tasks → Todo Service (:5002) → todo_db
                   Bearer JWT; verify RS256 and scope tasks by sub
TaskFlow's isolated local PostgreSQL (:5433; two logical databases)
```

## Auth Service

Owns user registration/management, normalized email, Argon2id password hashes, login, JWT signing, its SQLAlchemy models, Alembic history, and `auth_db`. It signs access tokens with an RSA private key that remains only in Auth Service.

## Todo Service

Owns task CRUD, filtering/search, task SQLAlchemy models, Alembic history, and `todo_db`. For each protected endpoint it verifies the JWT with the trusted RSA public key, accepts only RS256, checks expiry, issuer, and audience, and uses the verified `sub` UUID as the owner filter. Missing and foreign-owned task IDs return the same 404 behavior. It never queries Auth database tables.

## JWT design

Auth creates RS256 access tokens containing `sub` (user UUID), `iss`, `aud`, `iat`, `exp`, and unique `jti`. The token lifetime is 900 seconds. Issuer/audience configuration is provisionally `taskflow-auth` and `taskflow-api`. Todo has only the public key; private signing material is never sent to the frontend or Todo Service. Both services must reject algorithm substitution and invalid claims without revealing detailed cryptographic failure reasons.

The frontend stores access token only in memory. This avoids persistence across browser restarts and reduces exposure to token theft from persistent browser storage, but an XSS attack can still read/use an in-memory token while the page is active. Version 1 has no refresh token: logout clears the frontend copy, but cannot revoke a stolen JWT; the JWT remains usable until its short expiry. A later refresh-token design should use rotation, server-side revocation/reuse detection, secure HttpOnly/SameSite cookie handling where appropriate, CSRF defenses, and explicit logout/session invalidation. That is future scope, not version 1.

## REST and local routing

API routes are documented in `API_CONTRACTS.md`. Each Flask service can run alone with its own environment and database. Locally, Vite proxies `/api/v1/auth` to port 5001 and `/api/v1/tasks` to port 5002. This is a frontend development proxy only, not a backend gateway or authorization layer. Production ingress/CORS are future deployment design topics.

## Database ownership

Use `auth_db` and `todo_db` as separate logical PostgreSQL databases. Each has service-specific runtime and migration credentials. The services own their SQLAlchemy models and Alembic migrations. `tasks.user_id` stores the UUID from the verified JWT subject; no cross-database foreign key exists. See `DATABASE_DESIGN.md` for types, constraints, indexes, and roles.

## Testing and operations

Use Pytest and dedicated PostgreSQL test databases. Test token signature/expiry/issuer/audience failures and prove users cannot access other users' tasks. See `TESTING_STRATEGY.md`. Environment variables hold local configuration; placeholder-only examples are safe to commit.

## Future learning, not current integrations

Docker/Compose, CI/CD, Kubernetes/Helm/AKS, Terraform, Ansible, Azure managed services, observability, GitOps, DevSecOps, backups, recovery, and multi-region architecture are staged learning topics. Notification/Audit services, RabbitMQ, Service Bus, and event-driven architecture are optional future product expansion, requiring a scope decision.
