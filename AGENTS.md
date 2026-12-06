# Development instructions

Before making changes, read `README.md`, `PROJECT_SPEC.md`, `ARCHITECTURE.md`, `API_CONTRACTS.md`, `DATABASE_DESIGN.md`, `LOCAL_DEVELOPMENT.md`, `TESTING_STRATEGY.md`, `ROADMAP.md`, and `DECISIONS.md` as relevant.

## Milestone discipline

- Work only on the milestone requested. Do not start application implementation without explicit approval.
- Explain choices for a beginner learning DevOps; keep changes reviewable and update documentation when decisions change.
- Do not commit, push, deploy, or provision cloud resources unless explicitly requested.

## Current architecture

- Exactly two backend services are in current scope: Auth Service and Todo Service.
- Keep them independently runnable and maintainable. Each owns its API, configuration, database, migrations, and tests.
- Use REST between the frontend and services. Do not introduce a gateway or additional service.
- Do not add messaging, Notification Service, Audit Service, RabbitMQ, or Azure Service Bus at this stage.
- Use one logical PostgreSQL database per service; neither service may access the other's database.
- Todo validates RS256 JWT signature, expiry, issuer, and audience before protected operations. Derive ownership only from verified `sub`.

## Security

- Use email/password authentication and Argon2id password hashing. Never store or expose plaintext passwords or password hashes through APIs.
- Never hardcode or commit passwords, signing keys, tokens, or connection strings. Use environment variables and placeholder-only examples.
- Keep the JWT private key in Auth Service. Todo receives only the public key. Do not expose private keys to the frontend.
- Keep access tokens in frontend memory, not localStorage. Logout clears memory; version 1 has no refresh-token implementation.
- Validate inputs, use safe database operations, least privilege, and generic safe error messages. Never return stack traces or database internals.
- Enforce task ownership server-side. A client-supplied user ID cannot establish authorization.

## Data, API, and testing

- Use Flask, SQLAlchemy, Alembic, and PostgreSQL in backend services; React, TypeScript, Vite, and Tailwind CSS in the frontend.
- Follow `API_CONTRACTS.md`, `DATABASE_DESIGN.md`, and `LOCAL_DEVELOPMENT.md` unless an approved decision changes them.
- Keep models/migrations in the owning service. Use distinct runtime and migration database credentials per service.
- Use Pytest and dedicated PostgreSQL test databases for integration tests; do not rely exclusively on SQLite.
- Cover authentication, JWT validation, CRUD, filters/pagination, invalid input, migrations, and cross-user denial.
- Report only checks actually run. Update project docs when implementation changes the documented behavior.
