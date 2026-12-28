# Resana Jaryan Build, Run & AI Architecture Guide

<p align="center">
  <img src="../../brand/jaryan-banner.svg" alt="Resana Jaryan Banner" width="100%">
</p>

<h1 align="center">Jaryan Service Build, Run & AI Guide</h1>

<p align="center">
  <b>Engineering Guide for Building, Configuring, and Running the Jaryan Service</b><br>
  <i>Job Aggregation, Deduplication, Alerts, Search, and Tracker in the Resana Ecosystem</i>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.14-FF9A4D?style=flat-square&logo=python&logoColor=white&labelColor=0B1020">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.142-38BDF8?style=flat-square&logo=fastapi&logoColor=white&labelColor=0B1020">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-16-8B5CF6?style=flat-square&logo=nextdotjs&logoColor=white&labelColor=0B1020">
  <img alt="React" src="https://img.shields.io/badge/React-19-38BDF8?style=flat-square&logo=react&logoColor=white&labelColor=0B1020">
  <img alt="Kubernetes" src="https://img.shields.io/badge/Kubernetes-1.37-38BDF8?style=flat-square&logo=kubernetes&logoColor=white&labelColor=0B1020">
  <img alt="Helm" src="https://img.shields.io/badge/Helm-4-8B5CF6?style=flat-square&logo=helm&logoColor=white&labelColor=0B1020">
  <img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-18-FF5C47?style=flat-square&logo=postgresql&logoColor=white&labelColor=0B1020">
  <img alt="OpenSearch" src="https://img.shields.io/badge/OpenSearch-2.18-FF9A4D?style=flat-square&logo=opensearch&logoColor=white&labelColor=0B1020">
</p>

---

## 1. Overview

**Jaryan (جریان)** is the unified job aggregation, deduplication, and career tracking microservice in the **Resana** ecosystem.

Every day, job opportunities across Iran are fragmented across company career pages, ATS feeds, recruitment boards, and community channels. Jaryan continuously ingests, sanitizes, dedupes, and indexes these postings into a single structured stream while respecting publisher boundaries, copyright, and guaranteed 24-hour opt-out deletion.

This guide provides the complete instructions for building, running, testing, and deploying Jaryan across development and Kubernetes environments.

---

## 2. Shared AI Architecture

This service uses the shared LiteLLM gateway. See [shared-ai-architecture.md](shared-ai-architecture.md) in this directory for the architecture that is common to all Resana services.

### Jaryan today

No Jaryan service calls a model. Extraction, deduplication, scam checks and the bot's parser are rules, which is what
`AI_SIMPLE_FALLBACK` describes for the others. The open work is in `issues/AI-001`, `AI-002`, `AI-004` and `AI-005`.

---

## 3. Architecture

```
 feeds, channels ─> jaryan-sources ─> raw postings ─> jaryan-normalizer ─> jobs ─> jaryan-alerts ─> Resana Core (messages)
                                                                            │
                                            web, agents, bot ─> jaryan-api ─┘
                                                                jaryan-api worker <─> Kafka (events of and for other products)
```

The services share one PostgreSQL database and hand work over through its tables. What each does, and its settings, is in
its README: [api](../../services/jaryan-api/README.md), [sources](../../services/jaryan-sources/README.md),
[normalizer](../../services/jaryan-normalizer/README.md), [alerts](../../services/jaryan-alerts/README.md),
[bot](../../services/jaryan-bot/README.md). `services/jaryan-web` is the Next.js site.

Sign-in, notifications, entitlements and data requests belong to Resana Core. Jaryan keeps no passwords and sends no
messages of its own.

---

## 4. Prerequisites & Environment Setup

### 4.1 System Requirements

| Tool | Version Requirement | Purpose |
|---|---|---|
| **Python** | `>= 3.14.0` | Backend runtime |
| **uv** | `>= 0.12.0` | Python workspace and dependency manager |
| **Node.js** | `>= 24.0.0 LTS` | Frontend runtime |
| **pnpm** | `>= 12.0.0` | Frontend package manager |
| **Docker Engine** | `>= 27.0.0` with Buildx | Multi-stage image builds and containerization |
| **Docker Compose** | `>= 2.30.0` | Multi-container local orchestration |
| **Helm** | `>= 4.0.0` | Kubernetes deployment package management |
| **OpenSearch** | `2.18.0` (or `2.11+`) | Full-text Persian BM25 search (optional: without it search runs on PostgreSQL) |
| **PostgreSQL** | `18.0` | Primary relational database with CloudNativePG |

### 4.2 Environment

```bash
export JARYAN_POSTGRES_PORT=5433
export DATABASE_URL=postgresql+asyncpg://jaryan:password@localhost:5433/jaryan
export CORE_ISSUER=http://localhost:8080 CORE_API_URL=http://localhost:8080   # a running Resana Core
export CORE_CLIENT_ID=jaryan-api CORE_CLIENT_SECRET=...                       # from Core, when the product is registered
export KAFKA_BOOTSTRAP=localhost:9092                                         # optional
```

There is no mock sign-in. Without Core the public search works, and everything else answers 401 or 503.

---

## 5. Run it

```bash
uv sync --all-packages --all-groups
docker compose up -d postgres redpanda
(cd services/jaryan-api && uv run alembic upgrade head)

# each in its own terminal
(cd services/jaryan-api && uv run python -m app.main)          # http://localhost:9310, MCP at /mcp/
(cd services/jaryan-api && uv run python -m app.worker)
(cd services/jaryan-sources && uv run python -m app.main)      # http://localhost:8001
(cd services/jaryan-normalizer && uv run python -m app.main)
(cd services/jaryan-alerts && uv run python -m app.main)
(cd services/jaryan-bot && uv run python -m app.main)          # needs JARYAN_API_URL

pnpm install
cp services/jaryan-web/.env.example services/jaryan-web/.env.local
pnpm --filter jaryan-web dev --port 3310
```

The browser extension is built with `JARYAN_WEB_URL=http://localhost:3310 pnpm --filter jaryan-extension build`; load
`services/jaryan-extension/dist` as an unpacked extension.

## 6. Or all of it in containers

```bash
CORE_CLIENT_SECRET=... docker compose --profile app up -d --build
```

---

## 7. Tests

They need an empty PostgreSQL database that they may wipe.

```bash
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test
uv run python -m pytest                                          # contracts, chart, and one posting end to end
for s in api normalizer sources alerts bot; do (cd services/jaryan-$s && uv run python -m pytest tests); done
uv run ruff check . && uv run ruff format --check .
uv run python scripts/write-contracts.py                         # after a change to the API or the MCP tools
pnpm --filter jaryan-web api:types                               # and then the types of the site
pnpm build && pnpm --filter jaryan-web typecheck && pnpm lint && pnpm test && pnpm test:extension
```

`services/jaryan-web/e2e` is a browser journey over the whole product. It needs the running services, a Resana Core with
Mailpit, and the made-up postings of `e2e/seed.py`; `e2e/README.md` has the steps.

---

## 8. Kubernetes & Production GitOps Deployment

### 8.1 Helm Umbrella Architecture

Jaryan's production Helm chart (`deploy/helm/jaryan`) inherits the standard enterprise foundation from `resana-service`:

```text
deploy/helm/jaryan/
├── Chart.yaml              # Chart metadata and resana-service library dependency
├── values.yaml             # Production defaults & replica configurations
├── values.schema.json      # Strict JSONSchema schema validation for Helm inputs
└── templates/
    ├── deployment.yaml     # Per-component deployments (api, normalizer, alerts, bot, web)
    ├── service.yaml        # ClusterIP service definitions
    ├── httproute.yaml      # Gateway API Envoy Gateway routing rules
    ├── hpa.yaml            # Horizontal Pod Autoscaling on CPU/Memory
    ├── scaledobject.yaml   # KEDA event-driven autoscaling based on Kafka consumer lag
    ├── pdb.yaml            # PodDisruptionBudget ensuring zero downtime
    ├── networkpolicy.yaml  # Default-deny ingress/egress isolation
    ├── externalsecret.yaml # ExternalSecrets Operator pulling from HashiCorp Vault
    ├── configmap.yaml      # Non-sensitive runtime variables
    ├── cronjobs.yaml       # Scheduled background maintenance tasks
    ├── migrate-job.yaml    # database migration, a Sync hook in wave -1
    └── postgres-cluster.yaml # CloudNativePG 3-instance PostgreSQL cluster
```

### 8.2 Routes

`templates/httproute.yaml` is the truth. `/api/auth`, `/api/calendar`, `/api/copilot`, `/api/export`, `/api/healthz` and
`/api/vitals` belong to the site. The rest of `/api` goes to the API without its prefix, except `/api/v1/sources` and
`/api/v1/ops/sources`, which go to the sources service; `/api/v1/sources/stats` stays with the API. `/bot` goes to the
bot, everything else to the site.

### 8.3 Scaling

By CPU. The workers take their work from PostgreSQL, so there is no Kafka lag to scale on.

### 8.4 GitOps Promotion & Progressive Canary Rollout

1. **Promotion PR**: GitHub Actions CI builds signed multi-arch OCI images, pushes to `ghcr.io/resana-ai/jaryan/*`, and opens a promotion PR in `resana-ai/gitops` updating `envs/production/products/jaryan.yaml`.
2. **Argo CD Sync**: Argo CD detects the commit and synchronizes: first the database, secrets and settings (wave -2), then the migration Job (`jaryan-migrate`, wave -1), then the services.
3. **Argo Rollouts**: Canary deployment rolls out:
   - 10% traffic for 5 minutes (verifying error rate < 0.01 and latency p95 < 300ms).
   - 50% traffic for 10 minutes.
   - 100% full promotion upon passing all SLO analysis metrics.
