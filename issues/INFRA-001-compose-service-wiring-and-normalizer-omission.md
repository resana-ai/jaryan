# Issue INFRA-001: Application Containers Missing from Local Docker Compose Stack

## Metadata
- **Issue ID**: INFRA-001
- **Severity**: High
- **Category**: DevOps / Local Developer Experience
- **Component**: Root `compose.yaml`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §1.4` (Must Have: compose.yaml for full local run)
  - `docs/rules/engineering-handbook.md §10.5` (compose.yaml — The Whole Product on a Laptop)

---

## 1. Description & Code Evidence

In the root `compose.yaml`, only backing datastores and third-party containers are declared:
- `postgres` (PostgreSQL 18)
- `valkey` (Redis 9)
- `redpanda` (Kafka 26.2)
- `opensearch` (OpenSearch 2.11)
- `qdrant` (Qdrant 1.7)
- `minio` (MinIO S3)

None of the project's application microservices (`jaryan-api`, `jaryan-web`, `jaryan-normalizer`, `jaryan-alerts`, `jaryan-sources`, `jaryan-bot`) are defined in `compose.yaml`.

---

## 2. Impact & Risk Analysis

1. **Violation of Handbook Golden Rule #4**: Handbook §1.4 explicitly mandates:
   > *"compose.yaml for full local run: `make dev` brings up everything: product apps, data, mock OIDC, Core Platform API mock, and observability stack."*
2. **High Friction for Onboarding Developers**: Developers cannot spin up the entire platform with `docker compose up`. Instead, they must manually open 6 separate terminal tabs and execute commands in different directories.
3. **E2E Testing in CI Hurdles**: Automated Playwright E2E and Schemathesis contract suites cannot launch against an integrated compose stack without custom scripting.

---

## 3. Expected Architecture per Handbook (§10.5)

The `compose.yaml` file must include definitions for all product components with hot-reload volume binds or `develop.watch` configurations:
- `api` (`deploy/docker/python.Dockerfile`, args: `{ APP: jaryan-api }`)
- `normalizer` (`deploy/docker/python.Dockerfile`, args: `{ APP: jaryan-normalizer }`)
- `alerts` (`deploy/docker/python.Dockerfile`, args: `{ APP: jaryan-alerts }`)
- `sources` (`deploy/docker/python.Dockerfile`, args: `{ APP: jaryan-sources }`)
- `bot` (`deploy/docker/python.Dockerfile`, args: `{ APP: jaryan-bot }`)
- `web` (`deploy/docker/next.Dockerfile`, args: `{ APP: jaryan-web }`)
- `mock-core` / `mock-oidc` (Mocking Resana Core and OIDC auth)

---

## 4. Remediation Steps

1. **Expand `compose.yaml`**: Add service blocks for `api`, `normalizer`, `alerts`, `sources`, `bot`, and `web` inheriting from a common YAML anchor `x-python`.
2. **Add Mock Core Services**: Mount `prism` or mock OIDC container to simulate Core `/platform/v1` locally.
3. **Verify `make dev`**: Ensure `docker compose up -d --wait` brings up all 6 applications in healthy status.
