# The browser journey

`journey.spec.ts` uses the real product: people sign up on Resana Core, and nothing is replaced. It wants a fresh database.

1. Start Core with Mailpit, then the API, its worker, the sources service and the built site ([guide](../../../docs/rules/build-and-run-guide.md)).
   Set `SOURCE_POLL_MINUTES=600`, so that the collector does not visit the made-up addresses.
2. Fill the database, with `DATABASE_URL` set:
   ```bash
   (cd services/jaryan-sources && uv run python ../jaryan-web/e2e/seed.py sources)
   (cd services/jaryan-normalizer && uv run python ../jaryan-web/e2e/seed.py jobs)
   ```
3. `CORE_URL=... MAILPIT_URL=... pnpm --filter jaryan-web e2e`. `SHOTS=<folder>` keeps pictures.

   The running Core needs `GET /platform/v1/job-search`. Where it lacks it, `core_search.py` stands in for that one call (its first lines say how), with made-up postings.

`STAFF_EMAIL` and `STAFF_PASSWORD` name an account that Core treats as staff (`resana-core make-staff <email>`). Without them the staff test is skipped.
