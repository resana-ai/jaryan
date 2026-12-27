# Jaryan API

The REST API under `/v1`, the MCP server at `/mcp/`, the migrations of the whole database, and the worker.

- `python -m app.main`: the API
- `python -m app.worker`: publishes the outbox, consumes events, sends reminders, keeps the search index

## Development

```bash
uv sync --all-packages --all-groups          # once, in the repository root
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test   # an empty database, only for tests
cd services/jaryan-api
uv run python -m pytest tests
```

## Configuration

- `DATABASE_URL`: PostgreSQL
- `ENVIRONMENT`: `production` makes the process refuse to start with a missing, example or short secret
- `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`: connections of this process, 5 and 5 more by default
- `CORE_ISSUER`, `CORE_JWKS_URL`, `CORE_API_URL`, `CORE_CLIENT_ID`, `CORE_CLIENT_SECRET`: Resana Core
- `PORT` (9310; the worker 9311), `ROOT_PATH`
- `PUBLIC_API_URL`, `PUBLIC_WEB_URL`, `ALLOWED_ORIGINS` (a JSON list)
- `KAFKA_BOOTSTRAP`: without it events wait in the outbox and none are consumed
- `OPENSEARCH_URL`: without it search runs on PostgreSQL
