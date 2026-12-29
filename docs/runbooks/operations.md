# Running Jaryan

Commands are for one server; `dc` stands for `docker compose -f deploy/docker-compose.prod.yml`. In Kubernetes use
`kubectl logs`, `kubectl rollout restart` and the database cluster `jaryan-pg`.

## Is it well?

- `dc ps` shows every service as healthy. `/livez` says a process runs, `/readyz` also that the database answers.
- `dc logs --since 10m jaryan-worker`: a loop that failed says so and tries again by itself.
- Not started, with "not fit for production, set: ..." in its log: set the named variables in `deploy/.env`.

Logs hold no request addresses, because those contain search words and the secrets of calendar feeds.

| What people notice | Where to look |
|---|---|
| Nobody can sign in | Core's `/.well-known/openid-configuration` from the web's network |
| No new postings | `dc logs jaryan-sources`, then `dc logs jaryan-normalizer`; sources without a recorded policy are not read |
| No alerts | `dc logs jaryan-alerts`: Core answers, quiet hours and hourly limit are respected |
| Events do not leave, were set aside, or a log line has `ALARM` | [event-relay.md](event-relay.md) |
| Search is behind | the index follows the database within seconds; delete the index and the worker builds it again |

## Backup

Everything Jaryan owns is in PostgreSQL. Files of cards are in Core, the search index is rebuilt from the database.

- Kubernetes: CloudNativePG archives continuously to the store named in `postgres.backups`.
- One server, every night, from a machine with the PostgreSQL 18 client that reaches the database:

```bash
export DATABASE_URL=...  ENCRYPTION_KEY=...  BACKUP_DIR=/var/backups/jaryan
scripts/backup-restore.sh backup && scripts/backup-restore.sh rotate
```

Keep `ENCRYPTION_KEY` somewhere else than the backups. Copy them to another place with `upload`.

## Restore

Try this once a month on an empty database. A backup that was never restored proves nothing.

1. Stop what writes: `dc stop jaryan-web jaryan-api jaryan-worker jaryan-sources jaryan-normalizer jaryan-alerts jaryan-bot`.
2. Make a new, empty database: `createdb jaryan_restored`.
3. `DATABASE_URL=.../jaryan_restored scripts/backup-restore.sh restore <file>`. It is one transaction: it comes back whole or not at all.
4. Compare the counts of `users`, `tracker_items` and `alembic_version` with the old database.
5. Set `POSTGRES_DB=jaryan_restored` in `deploy/.env` and `dc up -d`.

People who had their data deleted after the backup come back with it: delete them again before opening the site.

## Rollback

1. Take a backup.
2. Start the earlier version: check out its tag and `dc up -d --build`, or sync the earlier chart version.
3. The newer database stays as it is as long as the newer migrations only added tables and columns, as 0004 to 0006 do.
   Only if the old version does not work with it: `dc run --rm migrate alembic downgrade <revision>`. That drops the added
   tables with their contents, so the backup comes first.
