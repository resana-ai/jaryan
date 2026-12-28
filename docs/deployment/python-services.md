# Deploying Jaryan

| Component | Image | Starts | Port | Talks to |
|---|---|---|---|---|
| api | `api` | `app.main` | 8000 | PostgreSQL, Core, OpenSearch (optional) |
| worker | `api` | `app.worker` | 9311 | PostgreSQL, Core, Kafka, OpenSearch (optional) |
| sources | `sources` | `app.main` | 8001 | PostgreSQL, Core, the sources, S3 (optional) |
| normalizer | `normalizer` | `app.main` | 8004 | PostgreSQL |
| alerts | `alerts` | `app.main` | 8003 | PostgreSQL, Core |
| bot | `bot` | `app.main` | 8002 | the API, Telegram, Bale |

All share one PostgreSQL database. Work moves between services through its tables, and rows are locked while they are
worked on, so every component may run more than once. Kafka carries only the events for and from other products.

- **Images**: `docker buildx bake`, or `docker build -f deploy/docker/python.Dockerfile --build-arg APP=api .` in the root.
- **Migrations**: one history, in `services/jaryan-api/alembic`: run the `api` image with `alembic upgrade head`. The chart
  does it before each sync, the compose files with `migrate`.
- **Kubernetes**: `deploy/helm/jaryan`. Set `core.issuer` and `core.apiUrl`; until then nobody can sign in. The secret
  store needs the variables that `values.yaml` lists.
- **One server**: see below.
- **Probes**: `/livez` says the process runs, `/readyz` also that the database answers.
- **Production**: the images start with `ENVIRONMENT=production` and stop at once, naming the variables, when a setting is
  missing, not https, a development secret or a debug level.
- **Limits**: 11 MB for a request to the API, 1 MB for sources and bot. A limit per address belongs to the gateway.
- **Settings**: each service's README lists its variables.

Before a source is read, staff must record its policy and activate it (`/v1/ops/sources`). No source ships with Jaryan.

## One server

1. `cp deploy/.env.example deploy/.env` and fill in the required lines.
2. `docker compose -f deploy/docker-compose.prod.yml config --quiet` names a missing variable.
3. `docker compose -f deploy/docker-compose.prod.yml up -d --build`. `migrate` runs once, and nothing starts before it ended well.
4. Put a proxy with TLS in front. Everything listens on 127.0.0.1 only. The longest path wins:

| Path on the site | Goes to | Path there |
|---|---|---|
| `/api/v1/sources/stats` | 9310 | `/v1/sources/stats` |
| `/api/v1/sources`, `/api/v1/ops/sources` | 8001 | without `/api` |
| `/api/auth`, `calendar`, `copilot`, `export`, `files`, `healthz`, `vitals` (each below `/api/`) | 3310 | unchanged |
| `/api` | 9310 | without `/api` |
| `/bot` | 8002 | without `/bot` |
| `/` | 3310 | unchanged |

The proxy sets `X-Forwarded-For`, takes 11 MB at most and limits requests per address.

## Kubernetes, the first time

The migration runs before the sync and needs the secret, the settings and the database, which the same sync would make.
So apply these first, wait until the cluster `jaryan-pg` is healthy, then sync:

```bash
helm template jaryan deploy/helm/jaryan -f my-values.yaml -s templates/serviceaccount.yaml -s templates/configmap.yaml \
  -s templates/externalsecret.yaml -s templates/postgres-cluster.yaml | kubectl apply -f -
```

## Backup, restore and rollback

[The runbook](../runbooks/operations.md) has the steps.
