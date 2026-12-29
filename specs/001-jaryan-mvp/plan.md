# Implementation Plan: Jaryan MVP Market-Ready & Gap Remediation

**Branch**: `001-jaryan-mvp` | **Date**: 2026-10-15 | **Spec**: [specs/001-jaryan-mvp/spec.md](./spec.md)

**Input**: Comprehensive technical and compliance evaluation revealing architectural gaps, in-memory mock data stores, disconnected microservices, stubbed AI/ML pipelines, frontend dependency version violations, and unexecuted test suites.

## Summary

Following the full implementation evaluation of Phases 1–14, Jaryan is currently in an architectural prototype state. This plan defines the **Market-Ready Remediation Plan** to transition Jaryan from a prototype with mock fallbacks into a fully functional, production-ready, and compliant job aggregation platform.

The primary remediation tracks are:
1. **Frontend Stack & Dependency Compliance**: Upgrade `services/jaryan-web/package.json` to Next.js 16, React 19, TypeScript 7, and Tailwind CSS 4 per `engineering-handbook.md §7`.
2. **Legacy Cleanup**: Eliminate remaining legacy Go code artifacts (`cmd/`, `internal/`, `go.mod`, `go.sum`) in `services/jaryan-api` and `services/jaryan-bot`.
3. **Database Persistence Layer**: Replace in-memory dictionaries (`_alerts`, `_tracker_items`, `_saved_jobs`, `_jobs_db`) with asynchronous SQLAlchemy 2.1 models and Alembic migrations across all service schemas.
4. **Search & Ingestion Engine Wiring**: Mount the `/v1/jobs` router in `jaryan-api`, wire `JobSearchBuilder` directly to the OpenSearch index, and connect click-out anti-fraud tracking.
5. **Missing Service Entrypoints**: Implement `app/main.py` and Lifespan workers for `jaryan-bot` and `jaryan-normalizer`.
6. **Microservice Connectivity**: Connect `jaryan-alerts` to Resana Core Comms (with domestic network fallbacks), wire S3/MinIO for raw crawl snapshots, and establish FastStream Kafka event pub/sub.
7. **AI & Persian NLP Pipeline**: Replace mock 4D vectors and 3 static regexes with realistic tokenization, MinHash, Persian character normalizers, and structured post extraction.
8. **Frontend Integration & Mock Removal**: Align `jaryan-web` endpoints with backend routes and remove hardcoded `SAMPLE_VERIFIED_JOBS` / `localStorage` fallbacks in production mode.
9. **Real Test Verification**: Implement real pytest unit test suites, configure and run Schemathesis contract validation, fix UTF-8 encoding in CloudEvents validator, and execute axe-core and Playwright E2E suites.
10. **Infrastructure Hardening**: Create `deploy/docker-compose.prod.yml` with security contexts and resource constraints.

## Technical Context

**Language/Version**: Python 3.14 for all backend services; Next.js 16, React 19, TypeScript 7 for frontend
**Primary Dependencies**:
- Backend: FastAPI 0.142, Pydantic 2.13, SQLAlchemy 2.1 (asyncpg), Alembic, uv, FastStream (Kafka), OpenSearch-py, aioboto3, Telethon
- Frontend: Next.js 16, React 19, TypeScript 7, Tailwind CSS 4, @resana/ui
**Storage**:
- PostgreSQL 18 with schemas: `jaryan_api`, `jaryan_sources`, `jaryan_normalizer`, `jaryan_alerts`
- OpenSearch 2.11 for Persian BM25 search and percolator alert matching
- MinIO / S3 for immutable raw posting snapshots (90-day retention)
- Valkey / Redis 9 for session cache, token bucket rate limits, and click anti-fraud
**Event Bus**: Kafka / Redpanda 26.2 with CloudEvents v1.0
**Target Platform**: Kubernetes 1.37 clusters via Helm umbrella chart

## Constitution Check

*GATE: Evaluation against Resana Constitution (`.specify/memory/constitution.md`)*

- **✅ I. Independent Product Identity**: Standalone domain `jaryan.resana.ai`, distinct DB schemas (`jaryan_*`), isolated repository structure.
- **✅ II. Legal Compliance & Source Attribution**: Mandatory canonical links, priority redirection (career page > partner board > remote board > channel), and 24-hour opt-out hard deletion.
- **✅ III. Privacy & User Control**: Searches, saved jobs, and alerts private by default. In-app capture never enters public search without consent. Full GDPR-style 72h export/delete.
- **✅ IV. Quality Over Quantity**: Deduplication (MinHash + embedding similarity), scam scoring (rules + ML classifier), and human review queue for borderline listings (0.4–0.7).
- **✅ V. Fast, Lightweight, Mobile-First**: Mobile page budget < 150KB in lite mode, p95 search latency < 300ms, Persian font subsets, pre-hydration theme/locale scripts.
- **✅ VI. Transparency & Source Credit**: Attribution displayed on all job cards; direct "Apply at source" routing; channel claim dashboard.
- **✅ VII. Idempotency & Fault Tolerance**: Idempotency-Key headers on stateful APIs, Kafka consumer deduplication (`processed_events` table), Outbox pattern for event publishing.

**GATE STATUS**: ✅ PASS.

## Project Structure

```text
services/
├── jaryan-api/                 # Python 3.14 + FastAPI 0.142
│   ├── app/
│   │   ├── main.py             # App lifecycle, middleware, router aggregation
│   │   ├── api/                # Route definitions (/v1/jobs, /v1/me, /v1/ops)
│   │   ├── core/               # Config, DB async engine, deps, errors, health
│   │   ├── models/             # SQLAlchemy async models (CanonicalJob, Tracker, Alert, etc.)
│   │   ├── schemas/            # Pydantic v2 validation models
│   │   ├── handlers/           # Handler implementations (alerts, tracker, review, saved)
│   │   ├── search/             # OpenSearch query builder & percolator client
│   │   └── background/         # Scheduled reminder workers
│   ├── alembic/                # Schema migrations for jaryan_api
│   └── tests/                  # Pytest unit & integration tests
├── jaryan-bot/                 # Python 3.14 + FastAPI 0.142
│   ├── app/
│   │   ├── main.py             # FastAPI app for Telegram & Bale webhooks
│   │   ├── handlers/           # /start, /search, /alert, /settings, /optout
│   │   └── nlu/                # Persian/English command & entity parsing
│   └── tests/                  # Pytest bot command tests
├── jaryan-sources/             # Python 3.14 + FastAPI 0.142
│   ├── app/
│   │   ├── main.py             # Source management & claim API
│   │   ├── connectors/         # MTProto Telegram, ATS RSS/JSON-LD connectors
│   │   ├── policy/             # SourcePolicy gate, robots.txt, rate limits
│   │   ├── storage/            # S3/MinIO snapshot client
│   │   └── handlers/           # Claims, opt-out, source verification
│   └── tests/
├── jaryan-normalizer/          # Python 3.14 + FastAPI 0.142
│   ├── app/
│   │   ├── main.py             # Normalizer worker process & API
│   │   ├── pipeline/           # Extractor, normalizer, deduplicator, scam detection, outbox
│   │   └── models/             # Normalizer database models
│   └── tests/
├── jaryan-alerts/              # Python 3.14 + FastAPI 0.142
│   ├── app/
│   │   ├── main.py             # Matcher worker & dispatch service
│   │   ├── percolator/         # OpenSearch percolator query matching
│   │   └── delivery/           # Resana Comms integration & multi-channel templates
│   └── tests/
├── jaryan-web/                 # Next.js 16 + React 19 + TypeScript 7 + Tailwind 4
│   ├── app/[locale]/           # Dynamic localized App Router (fa/en)
│   ├── components/             # UI components using @resana/ui tokens
│   ├── hooks/                  # API data fetching hooks
│   ├── lib/api/                # API client with type safety & error handling
│   ├── messages/               # fa.json and en.json key parity
│   └── tests/                  # A11y, theme, and i18n tests
└── jaryan-extension/           # Manifest V3 browser extension

deploy/
├── docker/                     # Optimized Dockerfiles for Python & Next.js
├── docker-compose.prod.yml     # Production Compose with resource limits
├── helm/jaryan/                # Helm umbrella chart
└── k8s/                        # Kubernetes manifests & overlays

tests/
├── contract/                   # Schemathesis OpenAPI contract tests
├── cloudevents/                # CloudEvents schema validation
├── e2e/                        # Playwright user journeys
└── performance/                # k6 search & ingest benchmarks
```

## Remediation Roadmap

1. **Phase 1: Environment & Dependency Alignment**
   - Clean out Go files from `jaryan-api` and `jaryan-bot`.
   - Update `jaryan-web/package.json` to Next.js 16, React 19, TS 7, Tailwind 4.
2. **Phase 2: Database Models & Alembic Migrations**
   - Define complete SQLAlchemy 2.1 async models for all schemas (`jaryan_api`, `jaryan_sources`, `jaryan_alerts`, `jaryan_normalizer`).
   - Wire async DB sessions into all handler functions.
3. **Phase 3: Search & API Completion**
   - Register `/v1/jobs` router with search and get-by-id endpoints.
   - Connect `JobSearchBuilder` with OpenSearch async client.
   - Integrate click-out tracking and anti-fraud recording in PostgreSQL/Redis.
4. **Phase 4: Ingestion & Normalizer Workers**
   - Implement `jaryan-normalizer/app/main.py` with Kafka consumer and Outbox event producer.
   - Wire S3 snapshot storage in `jaryan-sources`.
   - Upgrade deduplication and scam detection logic.
5. **Phase 5: Alerts & Comms Integration**
   - Connect `jaryan-alerts` to Resana Comms client with retries and domestic fallback.
   - Wire OpenSearch percolator index registration and matching worker.
6. **Phase 6: Bot Service Execution**
   - Create `jaryan-bot/app/main.py` entrypoint.
   - Wire Telegram and Bale webhook endpoints with session and NLU filter extraction.
7. **Phase 7: Frontend Hook Alignment**
   - Fix endpoint URLs in `jaryan-web/lib/api/client.ts`.
   - Remove `SAMPLE_VERIFIED_JOBS` fallback in live search.
   - Wire saved jobs and tracker directly to API endpoints.
8. **Phase 8: Test Suite Execution & Hardening**
   - Create unit tests for every Python service (`pytest`).
   - Run Schemathesis contract tests against running API.
   - Fix CloudEvents test UTF-8 encoding.
   - Add `deploy/docker-compose.prod.yml`.