# payment-service

Independent **payment microservice**: Python / Flask, backed by its own dedicated
**PostgreSQL** database. It is built and deployed independently of the other services.

This repository contains **application source code only**. All Kubernetes manifests
live in the GitOps repo
[`microservices-app-config`](https://github.com/microservices-web-test/microservices-app-config)
under `apps/payment-service/`, and are deployed by Argo CD.

## Endpoints

| Method | Path       | Description                                          |
| ------ | ---------- | ---------------------------------------------------- |
| GET    | `/`        | Queries the DB and returns a success payload         |
| GET    | `/health`  | Liveness/readiness check (no DB dependency)          |
| GET    | `/metrics` | Prometheus metrics (HTTP request counts and latency) |

Example response from `/`:

```json
{ "service": "payment", "status": "success", "message": "Payment API is Live", "db": "connected", "transactions": 3 }
```

## Configuration (environment variables)

| Variable      | Default       |
| ------------- | ------------- |
| `PORT`        | `5000`        |
| `DB_HOST`     | `payment-db`  |
| `DB_PORT`     | `5432`        |
| `DB_USER`     | `payment`     |
| `DB_PASSWORD` | `paymentpass` |
| `DB_NAME`     | `paymentdb`   |

The defaults are for local development only. In the cluster, the DB credentials come
from the `payment-db-credentials` SealedSecret managed in the config repo.

## Run locally

```bash
docker network create microservices-net     # once
docker-compose up -d --build
curl http://localhost:5000/
```

Compose starts Postgres, applies `db/migrations` with Flyway, then starts the app.

## Develop and test

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest -q
```

Database changes: add a new Flyway file `db/migrations/V<n>__<description>.sql`.
Never edit an already-applied migration.

## CI/CD

```
git push → Jenkins CI → test → build → scan → push to Docker Hub
                                              → commit new tag to config repo
                                                         ↓
                                         Argo CD deploys to the cluster
```

**Jenkins (CI only)**, defined in `Jenkinsfile`:

1. Test (ruff + pytest)
2. Build the image
3. Scan with Trivy (skipped if not installed on the agent)
4. Push `nandul2424/microservices-payment-service:<build>-<sha>` (and `latest`) to Docker Hub
5. Commit the new tag and `db/migrations/*.sql` to `apps/payment-service/` in the
   config repo

Jenkins has **no cluster credentials**. Deployment, migrations (Flyway Job) and secrets
are handled by Argo CD from the config repo.

GitHub Actions (`.github/workflows/ci.yml`) runs PR checks: lint, tests, dependency
audit, image build and smoke test, migration check and secret scan.

## Deployed shape (in the config repo)

- `Deployment` (2 replicas) and `ClusterIP` Service `payment-service:5000`
- Dedicated Postgres (`payment-db`) with a PVC
- Flyway migration Job on every sync
- Prometheus `ServiceMonitor` scraping `/metrics`

To change anything about how it runs (replicas, resources, env, secrets), open a pull
request against the config repo, not this one.

