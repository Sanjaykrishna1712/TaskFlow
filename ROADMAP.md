# TaskFlow roadmap

Milestones are completed in order. The current product stays at two backend services unless the project scope is explicitly revised.

## Milestone 0 — Project foundation (complete)

- Establish project overview, requirements, two-service architecture, and initial roadmap.
- **Exit:** foundation documentation reviewed.

## Milestone 1 — Design closure (complete)

- Finalize Auth and Todo REST contracts, shared errors, database schema/ownership, local ports/proxy, JWT security design, and PostgreSQL-backed testing strategy.
- Record decisions and security implications.
- **Exit:** `API_CONTRACTS.md`, `DATABASE_DESIGN.md`, `TESTING_STRATEGY.md`, and `LOCAL_DEVELOPMENT.md` are reviewed and design questions required by implementation are closed.
- No application source, dependencies, migrations, or deployment files are part of this milestone.

## Milestone 2 — Local application foundation (complete)

- Establish independently runnable frontend, Auth Service, and Todo Service project structures.
- Configure local PostgreSQL databases/roles from `DATABASE_DESIGN.md` and environment variables from `LOCAL_DEVELOPMENT.md`.
- Add SQLAlchemy/Alembic setup independently in each service and PostgreSQL test database setup for Pytest.
- Configure Vite proxy for the two API prefixes.
- **Exit:** each component starts independently; database migrations and an initial PostgreSQL-backed test run from documented commands.
- **Delivered:** separate service environments, ignored local secrets/keys/database state, migrations, dedicated PostgreSQL test databases, and Vite development proxy.

## Milestone 3 — Auth Service (complete)

- Implement registration, email normalization/uniqueness, Argon2id hashing, login, JWT signing and `GET /me` per contract.
- Keep RSA private key out of source control and document safe local development-key generation.
- Test input validation, conflict behavior, password hash safety, login responses, and token claims/expiry.
- **Exit:** Auth API integration tests pass against PostgreSQL.

## Milestone 4 — Todo Service security and CRUD (complete)

- Implement RS256 validation using Auth public key; verify signature, expiry, issuer, audience, and required claims.
- Implement task CRUD and enforce owner filtering from verified `sub` on every query.
- Add constraints, indexes, and migrations; return 404 for absent and foreign-owned IDs.
- **Exit:** Todo integration tests pass, including invalid tokens and cross-user denial.

## Milestone 5 — Task query behavior and frontend flows (complete)

- Implement filters/search, date bounds, sort/order, and pagination according to the contract.
- Connect frontend registration/login and task workflows through the Vite proxy; keep token in memory.
- Review user experience, accessibility, and end-to-end flows.
- **Exit:** current product requirements work locally and have appropriate test coverage.

## Milestone 6 — Containers and CI (in progress)

**Local container packaging is complete and running.** Auth, Todo, frontend, and PostgreSQL images are built; the local Compose stack runs successfully. GitHub Actions CI/CD files are implemented; the workflow must run successfully in the repository before this milestone is complete.

- Learn Docker images, networking, volumes, and Compose after local services work.
- Run frontend and independent PostgreSQL-backed backend checks on GitHub-hosted runners.
- Build and scan all four actual project images; publish successful images to GHCR on pushes to `main` or explicitly approved manual publication.
- Use immutable commit-SHA tags for Minikube Auth/Todo updates; do not connect GitHub-hosted runners to the developer's local cluster.
- **Exit:** repeatable local and CI validation, successful GHCR publication, and a documented Minikube update procedure without secrets in images.

## Milestone 7 — Azure and infrastructure as code (future)

- Learn Azure identity, networking, subscriptions, resource groups, least privilege, and cost control.
- Learn Terraform and Ansible with distinct responsibilities.
- Plan VNet/subnets, ACR, AKS, Azure Database for PostgreSQL, Key Vault/managed identity, and Azure Monitor/Log Analytics.
- **Exit:** reviewed non-production design before any resource provisioning.

## Milestone 8 — Kubernetes and GitOps (in progress)

**Kubernetes Milestone 1 is deploying Auth and Todo to the existing local Minikube cluster.** The deployment uses a new PostgreSQL PVC and does not reuse or delete the Compose volume. The frontend remains out of Kubernetes scope for this step. GitOps, Helm, and production rollout strategies remain future work.

- Deploy PostgreSQL as a one-replica StatefulSet with a PVC and internal ClusterIP Service.
- Apply separate Auth and Todo migration Jobs before starting their Deployments.
- Use ConfigMaps for non-sensitive settings and scoped Secrets for credentials and the signing key.
- Verify health, API behavior, ownership denial, and ReplicaSet recovery during scaling.
- **Exit:** both APIs work in Minikube against their own persistent PostgreSQL databases, and recovery behavior is observed.

## Milestone 9 — Observability and DevSecOps (future)

- Learn Azure Monitor/Log Analytics, OpenTelemetry, Prometheus/Grafana, Loki, alerting, and incident response.
- Add security scanning and troubleshoot representative failures.
- **Exit:** operators can detect and diagnose documented failure scenarios.

## Milestone 10 — Data protection and resilience (future)

- Practice PostgreSQL backup/restore, point-in-time recovery, high availability, and disaster recovery.
- Define and test RTO/RPO; learn autoscaling and failure recovery.
- **Exit:** recovery exercises are repeatable, measured, and documented.

## Milestone 11 — Multi-region and optional expansion (future)

- Study cross-region network/data design, failover, consistency, cost, and disaster recovery.
- Run Azure Event Grid/Event Hubs as optional learning labs.
- Consider Notification/Audit, RabbitMQ, Service Bus, or event-driven architecture only after a separate scope decision.
- **Exit:** learning labs and product changes remain clearly distinguished.

## Scope discipline

Implement one milestone at a time. State prerequisites, changes, security implications, tests, and exit criteria. Version 1 is complete locally; do not start the future container/CI milestone until separately requested.
