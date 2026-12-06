# TaskFlow on Minikube: Auth and Todo

This guide deploys the existing Auth and Todo services into the local `taskflow` namespace. It also creates a PostgreSQL StatefulSet backed by a new Minikube PVC. The React frontend is not deployed in this milestone. The Compose database volume is never mounted, reused, or deleted.

## What Kubernetes manages

- A **Pod** is the smallest scheduled unit. It contains a service container and receives an internal IP that can change when the Pod is replaced.
- A **Deployment** describes the desired number and configuration of interchangeable application Pods. It creates a ReplicaSet to make that desired state true.
- A **ReplicaSet** watches the Pods matching its labels and creates replacements when one is missing. Deleting one Auth Pod should result in a replacement while the Deployment still desires that replica.
- A **StatefulSet** manages stateful Pods with stable names. The PostgreSQL Pod is `db-0`, and it keeps the same claim when that Pod is replaced.
- A **PersistentVolumeClaim (PVC)** is a request for durable storage. `postgres-data-db-0` is provisioned using Minikube's default StorageClass. The manifest does not use `hostPath`.
- A **ClusterIP Service** gives Pods a stable internal address and DNS name. `db:5432` resolves to PostgreSQL inside the `taskflow` namespace. Auth is available as `auth:5001`, and Todo as `todo:5002`. These Services are internal; the database is not exposed through NodePort or LoadBalancer.
- A **ConfigMap** stores non-sensitive settings such as issuer/audience and key-file paths. Kubernetes Secrets hold database credentials and Auth's private key. Todo's public verification key is a ConfigMap.
- A **Job** runs a finite task and records whether it completed. The Auth and Todo Jobs each use their service image and migration credential, and run `alembic upgrade head` once before that service's Deployment is applied.

Secret values are base64-encoded in Kubernetes' API representation. Base64 is an encoding, not encryption. This local Minikube cluster does not configure etcd encryption or an external secret manager; treat the cluster and local `.env` as sensitive. Secret values are not stored in these manifests or printed by the helper.

## Repository layout

```text
deployment/kubernetes/
├── namespace.yaml
├── database/
│   ├── db-configmap.yaml
│   ├── db-service.yaml
│   ├── db-headless-service.yaml
│   └── postgres-statefulset.yaml
├── auth/
│   ├── configmap.yaml
│   ├── deployment.yaml
│   └── service.yaml
├── todo/
│   ├── configmap.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── jobs/
    ├── auth-migration.yaml
    └── todo-migration.yaml

scripts/k8s/
├── create-secrets.ps1
├── deploy.ps1
├── status.ps1
└── smoke-test.ps1
```

## Configuration and Secret handling

The PowerShell helper reads the required variables from the ignored root `.env` (or `.env.docker`, if present) without printing their values. It reads the actual key files at `.local-keys/taskflow-dev-private.pem` and `.local-keys/taskflow-dev-public.pem`. It briefly writes database values into an ACL-restricted temporary directory, creates/updates Kubernetes resources from those files, and removes the temporary directory in a `finally` block.

The resources are deliberately split by access:

- `postgres-bootstrap` is mounted as environment values only in PostgreSQL; it needs the admin password and all four role passwords to initialize the databases.
- `auth-db-runtime` is available only to the Auth Deployment; `auth-db-migration` only to its migration Job.
- `todo-db-runtime` is available only to Todo; `todo-db-migration` only to its migration Job.
- `auth-jwt-signing-key` is mounted read-only by Auth at `/run/keys/taskflow-dev-private.pem`.
- `todo-jwt-verification-key` contains only the public key and is mounted read-only by Todo at `/run/keys/taskflow-dev-public.pem`.

The app Pods use UID/GID 1000, `runAsNonRoot`, a read-only root filesystem, dropped Linux capabilities, `RuntimeDefault` seccomp, no privilege escalation, and no automatically mounted service-account token. A small memory-backed `/tmp` is provided for Gunicorn. Their probes use the existing `/health/live` and database-backed `/health/ready` endpoints. PostgreSQL's probe waits for the initialized `auth_db`, so an accepting temporary init server does not mark the database Pod ready too early.

## Deploy

Run from the repository root in PowerShell. Minikube must be using the existing Docker-driver profile, and Docker must contain `taskflow-auth:dev`, `taskflow-todo:dev`, and `taskflow-postgres:dev`.

```powershell
minikube status
kubectl config current-context
docker image ls taskflow-auth:dev
docker image ls taskflow-todo:dev
docker image ls taskflow-postgres:dev
.\scripts\k8s\deploy.ps1
```

Expected: `minikube` is running, the current context is `minikube`, each image appears locally, and the helper loads the images into Minikube. It then applies the namespace, creates/updates Secrets, starts PostgreSQL, and waits for `db-0` to become Ready. It verifies both `auth_db` and `todo_db` and the four separate runtime/migration roles. Only then does it run the two migration Jobs and apply the Auth and Todo Deployments and Services. The command ends only after both Deployment rollouts and in-Pod readiness calls return successfully.

If the three image tags have already been loaded and have not changed, `.\scripts\k8s\deploy.ps1 -SkipImageLoad` skips the image transfer after verifying those tags are present in Minikube.

The first start has a new 5 GiB PVC. The Postgres image initialization script runs only when PostgreSQL starts with a fresh data directory. If a StatefulSet/Secret change is made after the database has initialized, updating a Secret does not rotate an existing PostgreSQL role password, and initialization scripts do not rerun. Do not delete the PVC as a troubleshooting shortcut; inspect the Pod events/logs and make any credential rotation an explicit database operation.

To inspect the deployed objects and, when available, CPU/memory metrics:

```powershell
.\scripts\k8s\status.ps1
kubectl get pods,services,pvc,jobs -n taskflow -o wide
kubectl get deployments,replicasets,statefulsets -n taskflow
kubectl describe pvc postgres-data-db-0 -n taskflow
```

`kubectl top` needs the metrics-server add-on. `status.ps1` reports if those metrics are not available; that does not mean the application is unhealthy. The manifests request 128 MiB and 100 millicores for each app, and 256 MiB and 150 millicores for PostgreSQL. Limits are 384 MiB/400 millicores per app and 768 MiB/1 CPU for PostgreSQL, leaving room for Kubernetes system Pods in the stated lab-sized cluster.

## Migration Jobs

The migration Jobs use a Python TCP wait loop to reach `db:5432`. That Service publishes endpoints only when the PostgreSQL readiness probe can reach the initialized `auth_db`. Then each Job runs the migration command discovered in its service's Alembic configuration:

```powershell
kubectl logs -n taskflow job/auth-migration
kubectl logs -n taskflow job/todo-migration
```

Expected output includes `Running upgrade ...` and the Job condition `Complete`. The jobs use only their service's migration credential; application Deployments receive only that service's runtime credential. `deploy.ps1` deletes only the previous Job objects before rerunning migrations, then creates them again. The database data is not deleted. A schema migration itself may not be reversible; review future migrations before rerunning against data.

## Access and API smoke check

The requested port-forward commands are:

```powershell
kubectl port-forward -n taskflow svc/auth 5003:5001
kubectl port-forward -n taskflow svc/todo 5004:5002
```

Each command stays attached to its terminal; run the second in another terminal. In this repository's Compose setup, host ports 5003 and 5004 may already be occupied. Keep Compose running and use unused local ports instead:

```powershell
kubectl port-forward -n taskflow svc/auth 5013:5001
kubectl port-forward -n taskflow svc/todo 5014:5002
```

For a complete temporary API check, the helper handles port-forwarding, uses generated in-memory test credentials, checks registration/login/JWT, exercises task create/read/update/delete and cross-user denial, then deletes only its test task and its uniquely named test users:

```powershell
.\scripts\k8s\smoke-test.ps1
```

It defaults to `5013`/`5014` to avoid the Compose port mappings. You can choose different free ports with `-AuthLocalPort` and `-TodoLocalPort`. Expected results are HTTP `201` for registration and task creation, HTTP `200` for login/profile/read/update, HTTP `404` for cross-user access and the deleted task, and HTTP `204` for deletion. JWTs and passwords remain in the script process memory and are not printed.

The Minikube database is new and is not populated from the Compose volume. Its PVC is separate; no Compose database data is copied.

## Scaling and controller recovery

Only after both APIs work, inspect node availability and current resource use before scaling:

```powershell
kubectl describe node minikube
kubectl top node
kubectl top pods -n taskflow
kubectl get deployment,replicaset,pod -n taskflow -o wide
```

If capacity is available, scale Auth to two and wait for both replicas:

```powershell
kubectl scale deployment/auth -n taskflow --replicas=2
kubectl rollout status deployment/auth -n taskflow
kubectl get deployment,replicaset,pod -n taskflow -l app=auth -o wide
```

The Deployment's ReplicaSet owns the Auth Pods. Delete exactly one Auth Pod and observe the ReplicaSet make a replacement:

```powershell
$authPod = kubectl get pods -n taskflow -l app=auth -o jsonpath='{.items[0].metadata.name}'
kubectl delete pod $authPod -n taskflow
kubectl wait -n taskflow --for=condition=Ready pod -l app=auth --timeout=180s
kubectl get deployment,replicaset,pods -n taskflow -l app=auth -o wide
kubectl rollout status deployment/auth -n taskflow
```

The final Ready count should return to two. Scaling Auth is suitable because it is stateless and uses a shared database. Do not scale PostgreSQL by simply raising StatefulSet replicas: independent PostgreSQL Pods do not automatically replicate data, coordinate writes, or elect a primary. PostgreSQL high availability needs a deliberate replication, failover, and backup design.

## Important manifest fields

- `metadata.namespace` keeps each TaskFlow resource scoped to `taskflow`.
- Matching `spec.selector.matchLabels` and Pod-template labels let each controller find exactly its own Pods; Service selectors route to the same labels.
- `replicas: 1` is the starting count. The Deployment controller reconciles it through a ReplicaSet.
- `imagePullPolicy: IfNotPresent` uses the image loaded into Minikube and avoids a registry pull for the local `:dev` tag.
- Container `ports` document the process listener; a ClusterIP Service maps its stable port to the Pod's `targetPort`.
- `envFrom` loads non-sensitive ConfigMap settings. Explicit `valueFrom.secretKeyRef` entries scope each credential to the required workload. Kubernetes expands the later database URL from the previously declared password environment variable.
- `readinessProbe` removes a Pod from Service endpoints until its database check succeeds. `livenessProbe` restarts a stuck process. `startupProbe` gives a new process time before the other two probes begin.
- `resources.requests` affect scheduling; `limits` cap CPU/memory use. The values are intentionally modest for a local cluster.
- `terminationGracePeriodSeconds` gives Gunicorn time to stop in-flight work.
- `volumeClaimTemplates` asks the default StorageClass for a separate durable claim for the stable StatefulSet Pod. The headless Service supplies StatefulSet network identity; the normal `db` ClusterIP Service is the application's connection endpoint.
- `automountServiceAccountToken: false` prevents these workloads from receiving Kubernetes API credentials they do not need.
- `Job.backoffLimit` controls retries; `activeDeadlineSeconds` prevents a stuck migration from running forever; `restartPolicy: Never` keeps each Job attempt visible.

## Troubleshooting

- **`ImagePullBackOff`:** check the exact image tag, rerun `minikube image load <image:tag>`, and retain `IfNotPresent` for the local image.
- **PVC `Pending`:** check `kubectl get storageclass` and `kubectl describe pvc postgres-data-db-0 -n taskflow`. Minikube's `storage-provisioner` and default StorageClass should be available.
- **Database Pod not Ready:** inspect `kubectl describe pod db-0 -n taskflow` and `kubectl logs db-0 -n taskflow`. On a fresh PVC, logs should show the mounted initialization SQL running and both `CREATE DATABASE` operations succeeding.
- **A database or role is missing:** verify the `postgres-bootstrap` Secret names (without printing data) and whether the PVC was already initialized. Initialization SQL runs only for an empty PostgreSQL data directory.
- **Migration Job fails:** inspect `kubectl describe job` and `kubectl logs job/<job-name> -n taskflow`. Check the DB Service, credentials, and migration URL. Rerun with `deploy.ps1`; it replaces the Job object but preserves database data.
- **App Pod `CreateContainerConfigError`:** check that ConfigMaps and the workload-specific Secret names exist with `kubectl get configmaps,secrets -n taskflow` (this lists names only).
- **JWT signing/verification fails:** verify the mounted key paths and that the public key is the pair for the Auth private key. Never print the private key while troubleshooting.
- **Readiness fails but liveness passes:** the Flask process is running, but its own PostgreSQL connection is not ready. Inspect the relevant DB URL host/database and that service's runtime role grants.
- **`kubectl top` fails:** metrics-server may not be enabled in Minikube. Use `kubectl describe node` and Pod requests/limits for scheduling information.
- **Port-forward says the local port is in use:** use `5013` and `5014` or another free pair; the Compose stack may already own `5003` and `5004`.
- **Base64 Secret value appears encoded:** it is not encryption. Never check rendered Secret YAML into source control or share its output.
