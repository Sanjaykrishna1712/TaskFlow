# TaskFlow testing strategy

## Tools and principles

- Use Pytest for backend unit and API integration tests.
- Use dedicated PostgreSQL test databases; do not rely exclusively on SQLite for integration testing because PostgreSQL behavior, constraints, types, and migrations matter.
- Keep Auth and Todo test configuration and database ownership separate. Tests must not access a developer's or production database.
- Use deterministic fixtures and clean up test data. Never use real user credentials or production secrets.
- Test observable API behavior and security boundaries, not only internal helper functions.

## Auth Service coverage

- Registration accepts valid data and normalizes email consistently.
- Duplicate normalized email returns the documented conflict and creates no second user.
- Password is stored as an Argon2id hash, never plaintext; API responses never contain the hash.
- Login succeeds with correct credentials and returns expected token/user fields.
- Incorrect email and incorrect password produce the same public authentication error.
- JWT includes required claims, uses RS256, and expires after 900 seconds.
- Invalid token signature and expired token are rejected by authenticated Auth endpoints.
- Request shape, field length, email, and password validation return the standard error schema.
- `GET /api/v1/auth/me` returns only the authenticated user's public information.
- Liveness and database-backed readiness endpoints report the expected statuses.

## Todo Service coverage

- All task endpoints reject missing, malformed, and invalid JWTs.
- Reject expired JWTs, wrong issuer, wrong audience, and bad signature.
- Create/read/update/delete tasks with valid input and verify defaults and serialization.
- Reject invalid UUIDs, title length, enum values, date formats, and invalid query parameters.
- Search, filters, sorting, and pagination return the expected scoped and stable results.
- A user cannot list, read, update, or delete another user's task. Foreign-owned and nonexistent IDs return indistinguishable 404 responses.
- `user_id` supplied by a client cannot establish/override ownership.
- Liveness and database-backed readiness endpoints report the expected statuses.
- Verify database check/unique constraints and Alembic migrations against PostgreSQL.

## Integration test database setup

Use separate disposable PostgreSQL databases such as `auth_test_db` and `todo_test_db`, with test-only credentials and no cross-database privileges. Configure database URLs through test environment variables. Create schema using the service's Alembic migrations, run tests, then clean up test data/database according to the local test workflow. CI should provision isolated PostgreSQL instances/databases for the job and never depend on an external developer database.

For Todo JWT tests, generate a test-only RSA key pair and configure Todo with the public key; never use production keys in tests. Include known-good and deliberately invalid tokens for each claim/signature failure case.

## Test layers and completion criteria

- **Unit:** validation, normalization, password verification wrapper, token claim checks, task query/filter behavior.
- **API integration:** Flask test client plus PostgreSQL for routes, persistence, constraints, and authorization.
- **Migration:** fresh database upgrade and supported upgrade path.
- **Frontend integration/end-to-end:** later milestone, covering login and core task flows through the Vite proxy.

A feature is not complete until its success cases, invalid input, authentication failures, and ownership boundaries have coverage. For v1, run each service's Pytest suite from its own directory and run the frontend Vitest suite. The final implementation report records the actual results; this strategy remains the maintenance guide for later changes.
