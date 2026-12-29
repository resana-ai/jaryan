# Issue BE-001: Legacy Go Code Artifacts and `go.mod` in Ingestion Service

## Metadata
- **Issue ID**: BE-001
- **Severity**: High
- **Category**: Backend Architecture & Code Standards
- **Component**: `services/jaryan-sources`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md Preamble` ("the backend of all services is Python 3.14 + FastAPI")
  - `docs/rules/engineering-handbook.md §6.1` (Principles: Python 3.14 and FastAPI)
  - `specs/001-jaryan-mvp/plan.md Track 2` (Legacy Cleanup)

---

## 1. Description & Code Evidence

Despite the Engineering Handbook explicitly overriding any legacy Go specifications and mandating Python 3.14 + FastAPI for all services across Resana, the `services/jaryan-sources` service still contains legacy Go modules:

1. `services/jaryan-sources/go.mod`
2. `services/jaryan-sources/cmd/crawler/main.go`
3. `services/jaryan-sources/internal/connectors/telegram.go`
4. `services/jaryan-sources/internal/connectors/rss.go`
5. `services/jaryan-sources/internal/connectors/ats.go`
6. `services/jaryan-sources/internal/policy/robots.go`
7. `services/jaryan-sources/internal/policy/optout.go`
8. `services/jaryan-sources/internal/storage/s3.go`
9. `tests/integration/pipeline_test.go`

At the same time, `services/jaryan-sources/app/` contains a fully functional, complete Python implementation of the same functionality (`connectors/`, `policy/`, `storage/`, `handlers/`).

---

## 2. Impact & Risk Analysis

1. **Developer Confusion & Maintenance Drift**: Having two parallel implementations in different languages in the same service causes confusion over which is authoritative.
2. **Docker Build Contamination**: Build contexts and Docker caches are bloated by unused Go toolchains and files.
3. **Breach of the Engineering Handbook**: Violates the core ecosystem standard establishing Python 3.14 as the unified language across all 17 products.

---

## 3. Expected Architecture per Handbook

Every backend service is strictly a Python 3.14 package managed by `uv` within the monorepo workspace.

---

## 4. Remediation Steps

1. **Delete Legacy Go Folders**: Remove `services/jaryan-sources/cmd/`, `services/jaryan-sources/internal/`, and `services/jaryan-sources/go.mod`.
2. **Delete Go Test**: Remove `tests/integration/pipeline_test.go` (the Python test in `tests/integration/` covers the same behavior).
3. **Verify Python Connectors**: Ensure all Python connectors in `services/jaryan-sources/app/connectors/` have 100% feature parity with the legacy code.
