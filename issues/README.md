Cross-cutting AI anti-patterns: see docs/rules/shared-ai-architecture.md §8 (SAI-01..07). This folder contains only service-specific findings.

# Jaryan Project Issues & Architectural Audit Registry

This directory contains organized technical issues, compliance gaps, and architectural defects identified during comprehensive repository inspection against the **Resana Engineering Handbook** (`docs/rules/engineering-handbook.md`), the **Resana Shared AI Architecture** (`docs/rules/shared-ai-architecture.md`), and the **Jaryan Build, Run & AI Guide** (`docs/rules/build-and-run-guide.md`).

---

## Issue Summary Matrix

| Issue ID | Severity | Category | Component | Title | Status |
|---|:---:|---|---|---|:---:|
| [**AI-001**](./AI-001-missing-shared-core-ai-client-and-stubbed-embeddings.md) | **Critical** | Shared AI | `jaryan-normalizer` | SAI-01 + SAI-02: No LiteLLM client; embeddings are a 4D keyword mock | Partly fixed: the simulator is gone and deduplication is a real MinHash; no model client yet |
| [**AI-002**](./AI-002-scam-detection-and-nlp-heuristic-limits.md) | **High** | Shared AI | `normalizer` / `bot` | Scam Detection & NLU Parsing Limited to Static Heuristics (Per-Service Gap) | Open: rules only |
| [**AI-003**](./AI-003-vector-dimension-mismatch-qdrant-collection.md) | **Critical** | Shared AI | `normalizer` / `qdrant` | Vector Dimension Mismatch: Qdrant 384D vs Extractor 4D (Pending D1) | Closed: Qdrant and the vectors are gone |
| [**AI-004**](./AI-004-sanction-and-filtering-mitigation-for-ai-services.md) | **High** | Shared AI | `normalizer` / `bot` | SAI-04: No AI simple-mode fallback for LiteLLM outage | Open: nothing calls a model yet |
| [**AI-005**](./AI-005-missing-prompts-eval-suite.md) | **Medium** | Shared AI | `prompts/` | SAI-05: Missing prompts/ eval suite | Open |
| [**BE-001**](./BE-001-legacy-go-code-and-go-mod-in-jaryan-sources.md) | **High** | Backend | `jaryan-sources` | Legacy Go Code Artifacts and `go.mod` in Ingestion Service | Fixed: the Go code is gone |
| [**BE-002**](./BE-002-python-314-datetime-utcnow-and-pydantic-v1-deprecations.md) | **Medium** | Backend | Multiple Services | Deprecated `utcnow()` and Pydantic V1 `@validator` Usages | Fixed |
| [**BE-003**](./BE-003-uv-virtualenv-windows-trampoline-script-execution.md) | **Medium** | Backend / Tooling | Workspace Root | `uv run` Virtualenv Trampoline Path Failure on Windows | Open |
| [**BE-004**](./BE-004-normalizer-kafka-consumer-stub.md) | **High** | Backend | `jaryan-normalizer` | Normalizer Background Kafka Consumer is a No-Op Sleep Stub | Fixed: the normalizer takes raw postings from the database |
| [**FE-001**](./FE-001-frontend-dependency-version-and-package-misalignments.md) | **Medium** | Frontend | `jaryan-web` | Next.js 16 Version & Icon/Animation Library Misalignments | Open |
| [**INFRA-001**](./INFRA-001-compose-service-wiring-and-normalizer-omission.md) | **High** | DevOps / Compose | `compose.yaml` | Application Containers Missing from Local Docker Compose Stack | Fixed for the Python services (`--profile app`); the web is not in it |
| [**INFRA-002**](./INFRA-002-helm-subchart-dependency-unpacked-state.md) | **Medium** | Kubernetes | `deploy/helm` | Helm Umbrella Subchart Dependency Verification on Domestic Networks | Open |

---

## Classification Guidelines

- **Critical**: System cannot run in production or encounters fatal runtime exceptions (e.g., dimension mismatch crashing Qdrant indexing, non-functional core AI embedding).
- **High**: Major architectural violation of the Engineering Handbook, stubbed background workers preventing end-to-end data processing, or legacy foreign code in Python repos.
- **Medium**: Code deprecations, dependency version drift, tooling compatibility hurdles, or missing evaluation gates.
- **Low**: Non-breaking documentation inconsistencies or cosmetic code formatting warnings.
