# Jaryan Normalizer

Turns raw postings into jobs: Persian text clean-up, extraction, deduplication, scam rules, expiry. All of it is rules; no model is called.

- `python -m app.main`: the loops, and probes

## Development

```bash
uv sync --all-packages --all-groups          # once, in the repository root
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test   # an empty database, only for tests
cd services/jaryan-normalizer
uv run python -m pytest tests
```

## Configuration

- `DATABASE_URL`: PostgreSQL
- `ENVIRONMENT`: `production` makes the process refuse to start with a missing, example or short secret
- `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`: connections of this process, 5 and 5 more by default
- `PORT` (8004), `JOB_EXPIRE_DAYS` (45)
