# Jaryan Bot

The Telegram and Bale webhooks. The bot searches; alerts, saved jobs and the tracker need an account and are linked to the site.

- `python -m app.main`: `POST /webhook/telegram` and `POST /webhook/bale/{secret}`

## Development

```bash
uv sync --all-packages --all-groups          # once, in the repository root
export JARYAN_TEST_DATABASE_URL=postgresql://jaryan:password@localhost:5432/jaryan_test   # an empty database, only for tests
cd services/jaryan-bot
uv run python -m pytest tests
```

## Configuration

- `PORT` (8002), `JARYAN_API_URL`, `PUBLIC_WEB_URL`
- `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, `BALE_BOT_TOKEN`, `BALE_WEBHOOK_SECRET`: a platform without its secret is off
