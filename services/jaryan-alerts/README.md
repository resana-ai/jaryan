# Jaryan Alerts

Matches new jobs to alerts and hands the messages to Resana Core, within quiet hours, digests and the hourly cap.

- `python -m app.main`: the loops, and probes

## Development

```bash
uv sync --all-packages --all-groups          # once, in the repository root
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test   # an empty database, only for tests
cd services/jaryan-alerts
uv run python -m pytest tests
```

## Configuration

- `DATABASE_URL`: PostgreSQL
- `ENVIRONMENT`: `production` makes the process refuse to start with a missing, example or short secret
- `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`: connections of this process, 5 and 5 more by default
- `CORE_ISSUER`, `CORE_JWKS_URL`, `CORE_API_URL`, `CORE_CLIENT_ID`, `CORE_CLIENT_SECRET`: Resana Core
- `PORT` (8003), `PUBLIC_WEB_URL`
