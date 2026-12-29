# Jaryan Sources

The sources: what may be read (a policy that staff record), the reading itself (RSS, Atom, Greenhouse, Telegram), ownership claims and opt-outs.

- `python -m app.main`: the API and the collector

## Development

```bash
uv sync --all-packages --all-groups          # once, in the repository root
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test   # an empty database, only for tests
cd services/jaryan-sources
uv run python -m pytest tests
```

## Configuration

- `DATABASE_URL`: PostgreSQL
- `ENVIRONMENT`: `production` makes the process refuse to start with a missing, example or short secret
- `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW`: connections of this process, 5 and 5 more by default
- `CORE_ISSUER`, `CORE_JWKS_URL`, `CORE_API_URL`, `CORE_CLIENT_ID`, `CORE_CLIENT_SECRET`: Resana Core
- `PORT` (8001), `ALLOWED_ORIGINS` (a JSON list), `PUBLIC_WEB_URL`, `SOURCE_POLL_MINUTES` (30)
- `S3_ENDPOINT_URL`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_BUCKET_NAME`, `S3_REGION`: raw snapshots, kept 90 days; without the first none are kept
- `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_SESSION`: to read Telegram channels. Off without them. Telegram's terms forbid collecting public channels in bulk (telegram.org/tos/content-licensing), so read them before switching it on. `TELEGRAM_CHANNELS=on` for the web app then offers this kind to staff
- `TELEGRAM_BOT_TOKEN`, `BALE_BOT_TOKEN`: to check the code that proves ownership of a channel
