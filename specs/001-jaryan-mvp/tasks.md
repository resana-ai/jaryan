---
description: "Task list for Jaryan MVP Market-Ready & Gap Remediation"
---

# Tasks: Jaryan MVP - Market-Ready Remediation Plan

**Input**: Findings from full-stack implementation audit against `specs/001-jaryan-mvp/spec.md`, `engineering-handbook.md`, and `theme-and-i18n.md`.

---

## Phase 1: Environment, Dependencies & Legacy Cleanup

**Purpose**: Align project dependencies with binding engineering standards and remove legacy Go artifacts.

- [x] T101 [P] Remove obsolete Go source files (`cmd/`, `internal/`, `go.mod`, `go.sum`) from `services/jaryan-api/`
- [x] T102 [P] Remove obsolete Go source files (`cmd/`, `internal/`, `go.mod`, `go.sum`) from `services/jaryan-bot/`
- [x] T103 [P] Upgrade `services/jaryan-web/package.json` to Next.js 16, React 19, TypeScript 7, and Tailwind CSS 4 per `engineering-handbook.md §7`
- [x] T104 [P] Update root `uv.lock` and pyproject dependencies to ensure clean Python 3.14 workspace synchronization
- [x] T105 [P] Fix UTF-8 encoding in `tests/cloudevents/validate-schemas.py` to prevent Windows console `cp1252` crash

---

## Phase 2: Database Persistence & Schema Wiring (Blocking Prerequisites)

**Purpose**: Replace in-memory dictionaries across services with persistent PostgreSQL tables and SQLAlchemy 2.1 async models.

- [x] T106 [P] Define comprehensive SQLAlchemy 2.1 async models (`CanonicalJob`, `JobSource`, `Employer`, `Alert`, `TrackerItem`, `SavedJob`, `Reminder`, `UserSettings`, `OutboxEvent`) in `services/jaryan-api/app/models/`
- [x] T107 [P] Create and verify Alembic migrations for `jaryan_api` schema in `services/jaryan-api/alembic/versions/`
- [x] T108 [P] Create and verify Alembic migrations for `jaryan_sources` schema in `services/jaryan-sources/alembic/versions/`
- [x] T109 [P] Create and verify Alembic migrations for `jaryan_normalizer` schema in `services/jaryan-normalizer/alembic/versions/`
- [x] T110 [P] Create and verify Alembic migrations for `jaryan_alerts` schema in `services/jaryan-alerts/alembic/versions/`
- [x] T111 Refactor `services/jaryan-api/app/handlers/alerts.py` to use SQLAlchemy async sessions instead of in-memory lists
- [x] T112 Refactor `services/jaryan-api/app/handlers/tracker.py` to use SQLAlchemy async sessions instead of `_tracker_items` dict
- [x] T113 Refactor `services/jaryan-api/app/handlers/saved.py` to use SQLAlchemy async sessions instead of `_saved_jobs` dict
- [x] T114 Refactor `services/jaryan-api/app/handlers/settings.py` to persist user theme/locale preferences to PostgreSQL

---

## Phase 3: Search Engine & Core API Router Integration (User Story 2: P1) 🎯 MVP

**Purpose**: Make job search, source attribution, and click-out tracking fully functional and connected to OpenSearch and PostgreSQL.

- [x] T115 [P] [US2] Implement `/v1/jobs/search` and `/v1/jobs/{id}` handlers in `services/jaryan-api/app/handlers/jobs.py` querying OpenSearch and PostgreSQL
- [x] T116 [US2] Register `jobs.router` and `clickout.router` into `services/jaryan-api/app/handlers/__init__.py` and `app/main.py`
- [x] T117 [US2] Wire `JobSearchBuilder` in `services/jaryan-api/app/search/builder.py` to live OpenSearch async client with connection pooling
- [x] T118 [US2] Implement click-out tracking with IP rate-limiting (anti-fraud) and source priority redirection in `services/jaryan-api/app/handlers/clickout.py`
- [x] T119 [P] [US2] Implement OpenSearch index initialization and Persian mapping script in `services/jaryan-api/app/search/init_index.py`

---

## Phase 4: Service Entrypoints & Data Ingestion Pipeline (User Story 1: P1) 🎯 MVP

**Purpose**: Create missing service entrypoints and establish the data ingestion & normalization pipeline.

- [x] T120 [P] [US1] Create FastAPI application entrypoint with health probes and lifecycle handlers in `services/jaryan-bot/app/main.py`
- [x] T121 [P] [US1] Create FastAPI and Kafka consumer worker entrypoint in `services/jaryan-normalizer/app/main.py`
- [x] T122 [US1] Wire `services/jaryan-sources/app/storage/s3.py` to MinIO/S3 for raw crawl snapshot storage with 90-day lifecycle metadata
- [x] T123 [US1] Implement structured extraction and Persian normalization pipeline in `services/jaryan-normalizer/app/pipeline/extractor.py`
- [x] T124 [US1] Implement MinHash tokenization and semantic similarity in `services/jaryan-normalizer/app/pipeline/deduplicator.py`
- [x] T125 [US1] Enhance scam score heuristic engine with expanded rule sets and operator queue routing in `services/jaryan-normalizer/app/pipeline/scam_detection.py`
- [x] T126 [US1] Implement transactional outbox relay in `services/jaryan-normalizer/app/pipeline/outbox.py` for publishing `jaryan.job.indexed` events

---

## Phase 5: Alerts Percolation & Comms Notification (User Story 1: P1) 🎯 MVP

**Purpose**: Connect alert percolation and multi-channel notification dispatching.

- [x] T127 [P] [US1] Wire `AlertMatchingWorker` in `services/jaryan-alerts/app/percolator/matcher.py` to OpenSearch percolator queries
- [x] T128 [US1] Implement real HTTP client in `services/jaryan-alerts/app/delivery/notifier.py` connecting to Resana Core Comms with fallback logging
- [x] T129 [US1] Wire quiet hours evaluation, hourly rate-cap (default 10), and per-user deduplication in alert matcher

---

## Phase 6: Telegram/Bale Bot NLU & Channel Management (User Stories 1 & 4)

**Purpose**: Connect the bot webhook handlers with session management, natural language alert parsing, and channel claims.

- [x] T130 [P] [US1] Connect Telegram & Bale webhook receivers in `services/jaryan-bot/app/handlers/webhook.py` to command dispatcher
- [x] T131 [US1] Enhance NLU command parser in `services/jaryan-bot/app/nlu/parser.py` for extracting structured alert parameters (city, salary, skills)
- [x] T132 [P] [US4] Implement channel ownership verification (bot admin check, description code) in `services/jaryan-sources/app/handlers/claims.py`
- [x] T133 [US4] Implement 24-hour opt-out hard deletion worker in `services/jaryan-sources/app/handlers/optout.py` publishing `jaryan.job.closed`

---

## Phase 7: Application Tracker & Background Reminders (User Story 3: P2)

**Purpose**: Complete database-backed Kanban tracker and automated follow-up reminders.

- [x] T134 [P] [US3] Implement optimistic concurrency versioning for tracker cards in `services/jaryan-api/app/handlers/tracker.py`
- [x] T135 [US3] Implement persistent reminder scheduling and background worker in `services/jaryan-api/app/background/reminders.py`
- [x] T136 [US3] Wire interview reminders (24h and 2h before event) via Resana Comms dispatch

---

## Phase 8: Frontend API Integration & Mock Removal

**Purpose**: Connect `jaryan-web` to live backend endpoints and eliminate mock fallbacks in production.

- [x] T137 [P] Harmonize endpoint URLs and request payloads between `services/jaryan-web/lib/api/client.ts` and `jaryan-api` routes
- [x] T138 Remove `SAMPLE_VERIFIED_JOBS` and browser `localStorage` bypass in `services/jaryan-web/app/[locale]/jobs/search/page.tsx`
- [x] T139 Wire tracker Kanban board in `services/jaryan-web/app/[locale]/tracker/page.tsx` directly to `/v1/me/tracker` API
- [x] T140 Wire saved jobs bookmarking directly to `/v1/me/saved` API endpoints

---

## Phase 9: Real Testing Suite & Contract Validation

**Purpose**: Execute authentic unit, contract, accessibility, and E2E validation.

- [x] T141 [P] Author pytest unit tests for `services/jaryan-api/tests/` covering alerts, tracker, saved jobs, and search
- [x] T142 [P] Author pytest unit tests for `services/jaryan-normalizer/tests/` covering extractor, deduplicator, and scam detector
- [x] T143 [P] Author pytest unit tests for `services/jaryan-alerts/tests/` covering percolator matching and quiet hours
- [x] T144 [P] Author pytest unit tests for `services/jaryan-sources/tests/` covering SourcePolicy gates and opt-out SLAs
- [x] T145 Execute OpenAPI Schemathesis contract validation in `tests/validate-contract.py` and output genuine report
- [x] T146 Execute CloudEvents validation test in `tests/cloudevents/validate-schemas.py` and verify green output
- [x] T147 Execute 12-way matrix and axe-core accessibility tests in `tests/a11y/test-accessibility.py`

---

## Phase 10: Production Readiness & Infrastructure Hardening

**Purpose**: Harden container definitions and local production simulation profiles.

- [x] T148 [P] Implement `deploy/docker-compose.prod.yml` with security contexts, non-root users, and explicit resource constraints
- [x] T149 [P] Verify Helm umbrella chart templates (`deploy/helm/jaryan`) against Kubernetes 1.37 schema validation
- [x] T150 [P] Verify automated database backup and restore script (`backup-restore.sh`) with PostgreSQL 18 container

---

## Execution Dependencies

```mermaid
flowchart TD
    Phase1[Phase 1: Environment & Cleanup] --> Phase2[Phase 2: Database Persistence]
    Phase2 --> Phase3[Phase 3: Search & API Integration]
    Phase2 --> Phase4[Phase 4: Service Entrypoints & Ingest]
    Phase3 --> Phase5[Phase 5: Alerts & Comms]
    Phase4 --> Phase5
    Phase4 --> Phase6[Phase 6: Bot & Channels]
    Phase2 --> Phase7[Phase 7: Tracker & Reminders]
    Phase3 --> Phase8[Phase 8: Frontend API Integration]
    Phase7 --> Phase8
    Phase5 --> Phase9[Phase 9: Real Test Suite]
    Phase6 --> Phase9
    Phase8 --> Phase9
    Phase9 --> Phase10[Phase 10: Prod Infrastructure]
```