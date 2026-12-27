# ADR 004: uv Workspace Monorepo Structure

**Date**: 2026-10-04  
**Status**: Accepted  
**Decision Type**: Architecture  
**Owning Team**: Backend Infrastructure

---

## Context

The Jaryan project consists of multiple Python backend services that share common dependencies and code patterns. A monorepo structure is needed to simplify dependency management, testing, and deployment while maintaining service independence.

### Requirements

1. **Shared Dependencies**: Common packages for logging, validation, errors
2. **Independent Services**: Each service can be deployed separately
3. **Fast Builds**: Minimal rebuild time on changes
4. **Consistent Versions**: Single source of truth for dependency versions
5. **Migration Ready**: Easy to migrate services to new dependency versions

### Challenges

1. **Dependency Management**: Avoiding version conflicts between services
2. **Build Time**: Keeping build times reasonable with multiple services
3. **Testing**: Running tests for changed services only
4. **Workspace Setup**: Easy onboarding for new developers

---

## Decision

**Decision**: Use `uv` as the monorepo tool with `pyproject.toml` workspace configuration

### Architecture Overview

```
jaryan/
├── pyproject.toml          # uv workspace configuration
├── uv.lock                 # Locked dependency versions
├── services/
│   ├── jaryan-api/         # FastAPI backend
│   │   ├── pyproject.toml  # Service dependencies
│   │   └── app/
│   ├── jaryan-bot/         # Telegram/Bale bot
│   │   ├── pyproject.toml
│   │   └── app/
│   ├── jaryan-sources/     # Source management
│   │   ├── pyproject.toml
│   │   └── app/
│   ├── jaryan-alerts/      # Alert processing
│   │   ├── pyproject.toml
│   │   └── app/
│   └── jaryan-normalizer/  # Job normalization
│       ├── pyproject.toml
│       └── app/
├── shared/
│   ├── schemas/            # Shared Pydantic models
│   ├── utils/              # Shared utilities
│   └── migrations/         # Alembic migrations
└── docs/
```

### Workspace Configuration

Root `pyproject.toml`:

```toml
[workspace]
members = [
  "services/jaryan-api",
  "services/jaryan-bot",
  "services/jaryan-sources",
  "services/jaryan-alerts",
  "services/jaryan-normalizer"
]

[workspace.dependencies]
# Shared dependencies
python-dotenv = "1.0.0"
pydantic = { version = "2.13.0", extras = ["email"] }
pydantic-settings = "2.7.0"
fastapi = "0.142.0"
sqlalchemy = { version = "2.1.0", extras = ["asyncio"] }
alembic = "1.13.0"
asyncpg = "0.29.0"
uvicorn = "0.34.0"

# Testing
pytest = "8.0.0"
pytest-asyncio = "0.24.0"
httpx = "0.27.0"

# Dev tools
black = "24.0.0"
ruff = "0.6.0"
mypy = "1.11.0"
```

### Service pyproject.toml

Each service has a minimal `pyproject.toml`:

```toml
[project]
name = "jaryan-api"
version = "0.1.0"
description = "Jaryan API Service"
requires-python = ">=3.14"
dependencies = [
  "jaryan-normalizer",
  "jaryan-sources",
  "fastapi[standard]",
  "sqlalchemy[asyncio]",
  "alembic",
  "pydantic-settings",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.metadata]
allow-direct-references = true

[tool.hatch.build.targets.wheel]
packages = ["app"]
```

---

## Implementation Details

### Dependency Management

```bash
# Add dependency to all services
uv add --workspace fastapi

# Add dependency to specific service
uv add --project services/jaryan-api fastapi

# Update all dependencies
uv sync

# Update specific service
uv sync --package jaryan-api
```

### Running Services

```bash
# Run jaryan-api
uv run --package jaryan-api app.main

# Run jaryan-bot
uv run --package jaryan-bot app.main

# Run all services
uv run --package jaryan-api app.main &
uv run --package jaryan-bot app.main &
```

### Running Tests

```bash
# Run all tests
uv run pytest

# Run tests for specific service
uv run --package jaryan-api pytest

# Run tests with coverage
uv run pytest --cov=app --cov-report=html
```

### Type Checking

```bash
# Run mypy on all services
uv run --package jaryan-api mypy app
uv run --package jaryan-bot mypy app
```

---

## Consequences

### Positive

1. **Fast Dependency Resolution**: `uv` is significantly faster than pip/pip-tools
2. **Single Lock File**: `uv.lock` ensures reproducible builds
3. **Shared Dependencies**: Centralized management of common packages
4. **Isolated Environments**: Each service has its own virtualenv
5. **Easy Migration**: Update dependencies workspace-wide or per-service

### Negative

1. **uv Learning Curve**: Team needs to learn new tool
2. **Tooling Changes**: Update existing scripts and CI
3. **Workspace Overhead**: Slightly more complex project structure

---

## Migration from pip

### Before (pip + virtualenv)

```bash
# Create virtualenv
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install fastapi
pip install pydantic

# Freeze dependencies
pip freeze > requirements.txt
```

### After (uv workspace)

```bash
# Install uv (if not installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Sync dependencies
uv sync

# Add new dependency
uv add fastapi
```

---

## Development Workflow

### Onboarding New Developers

```bash
# 1. Install uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Clone and sync
git clone https://github.com/resana-org/jaryan.git
cd jaryan
uv sync

# 3. Run tests
uv run pytest

# 4. Run service
uv run --package jaryan-api app.main
```

### Daily Development

```bash
# Sync dependencies (if changed)
uv sync

# Run tests
uv run pytest

# Type check
uv run --package jaryan-api mypy app

# Lint
uv run --package jaryan-api ruff check app

# Format
uv run --package jaryan-api black app
```

### Deployment

```bash
# Build wheel for service
uv build --package jaryan-api

# Deploy to Kubernetes
kubectl apply -f deploy/k8s/jaryan-api.yaml
```

---

## Testing Strategy

### Unit Tests

- Each service has its own test suite
- Tests use pytest-asyncio for async code
- Mock dependencies using pytest-mock

### Integration Tests

- Shared test utilities in `shared/`
- Test cross-service communication
- Use Docker Compose for test infrastructure

### CI Pipeline

```yaml
# .github/workflows/ci.yml
name: CI

on: [pull_request]

jobs:
  test-api:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/uv/setup-action@v3
      - run: uv sync --package jaryan-api
      - run: uv run --package jaryan-api pytest
```

---

## References

- [uv Documentation](https://docs.astral.sh/uv/)
- [Python 3.14 Release Notes](https://docs.python.org/3/whatsnew/3.14.html)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Pydantic v2 Documentation](https://docs.pydantic.dev/latest/)
- [Astral uv GitHub](https://github.com/astral-sh/uv)