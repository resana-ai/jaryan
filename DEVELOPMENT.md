# Developing Jaryan

[Product overview](README.md) · [Installation](docs/guide/en/deployment.md) · [API and tool inventory](docs/guide/en/interfaces.md)

## Try a complete search

<details open>
<summary><strong>Turn a search into an alert</strong></summary>

1. Open [Jobs](http://localhost:3310/en/jobs) and narrow the results by role and location. Try a Persian phrase and inspect which parts became filters. The parser reports words it could not map.
2. Compare the original posting, employer and compensation before adding it to [Saved](http://localhost:3310/en/saved).
3. Preview a matching rule, then choose whether to keep it in [Alerts](http://localhost:3310/en/alerts). Set quiet hours and a delivery schedule. Actual channel delivery requires a configured Core transport.

</details>

<details>
<summary><strong>Track an interview and compare an offer</strong></summary>

Open [Tracker](http://localhost:3310/en/tracker), record the application and set a reminder for the next contact. Update the interview date and export a calendar file for a one-time copy.

To follow changes, open [Account](http://localhost:3310/en/account), select **Make the address** and add the private address as a subscription in your calendar app. Anyone who has the address can read those events. **New address** replaces the earlier one, so remember to refresh the subscription. **Switch off** blocks future reads. Already downloaded events may remain in your calendar until you remove them.

In [Account](http://localhost:3310/en/account), connect the products you want to use. With a registered integration, Jooya submissions, Vaght interviews and Sohbat practice can reach the board. The offer handoff to Separ starts with your own card. Review what you choose to share. The board also supports CSV import and export and reports response rates by source, résumé version and week.

</details>

<details>
<summary><strong>Review a source before collecting postings</strong></summary>

The [source service](services/jaryan-sources/README.md) records publisher policies, ownership claims and opt-outs. Start with a feed you own or have permission to use. Check its policy and access limits before enabling collection. A source’s removal request can close its openings. The [normalizer](services/jaryan-normalizer/README.md) standardizes Persian text, groups duplicates and applies risk and expiry rules. Check the original listing before sharing personal information.

</details>

## Where the openings come from

```mermaid
flowchart LR
    Feeds["Permitted feeds"] --> Sources["Sources · 8001"]
    Sources --> Raw[(Raw postings)]
    Raw --> Normal["Normalizer"]
    Normal --> Jobs[(Searchable jobs)]
    Jobs --> API["Jaryan API · 9310"]
    Jobs --> Alerts["Alert matcher"]
    Alerts --> Queue[(Outbox)]
    API --> Queue
    Queue --> Worker["Event worker"]
    Worker -->|Broker when configured| Core["Resana Core"]
    Core -->|Sign-in| Web["Jaryan web · 3310"]
    Web --> API
    Web --> Sources
    Core -->|Authorized assistant tools| API
    API --> Board[(Saved jobs and tracker)]
```

The diagram groups data by use. These tables live in Jaryan’s PostgreSQL database. Without `OPENSEARCH_URL` the service searches PostgreSQL. Without `KAFKA_BOOTSTRAP` events wait in the outbox. External job search through Core uses its configured providers. Those results are separate from the source collection pipeline.

### Components

1. [`services/jaryan-api`](services/jaryan-api) serves search, saved jobs, alerts, the tracker and staff review. It exposes agent tools at `/mcp/` and includes the migrations, reminder worker and event handlers.
2. [`services/jaryan-sources`](services/jaryan-sources) checks feed policies and `robots.txt`. Publishers can verify ownership using a channel code, DNS entry, file or domain email. Opting out closes the affected listings.
3. [`services/jaryan-normalizer`](services/jaryan-normalizer) extracts and standardizes Persian text, groups duplicates, flags suspicious listings and expires old postings.
4. [`services/jaryan-alerts`](services/jaryan-alerts) matches new jobs to alerts and hands messages to Core. Quiet hours, digest settings and an hourly limit govern delivery.
5. [`services/jaryan-bot`](services/jaryan-bot) supports search from Telegram and Bale.
6. [`services/jaryan-web`](services/jaryan-web) provides the Persian and English Next.js site. Its server handles sign-in and calls the services.
7. [`services/jaryan-extension`](services/jaryan-extension) opens the tracker's form with the current posting.

### Rules and AI

Search filters, deduplication and suggested next steps run on rules. Try `POST /v1/jobs/read-sentence` to preview filters without saving a search. For agent tasks, Career Copilot can ask the signed-in user's questions through the [MCP tool registry](specs/001-jaryan-mvp/contracts/mcp-tools.json). The [permission guide](docs/agent-actions.md) identifies read-only and state-changing actions. The person's account page retains control over settings, account deletion and product connections.

Set `JARYAN_AI_ENABLED=false` on the API, workers and web to disable Copilot and block transcription and model calls from this deployment. Compose passes this setting to the services. Restart each replica after changing it. Jaryan’s board and matching rules work without inference. People can still export or delete their records. The setting defaults to enabled and leaves Core sign-in and independent Core agents unchanged.

## Install

Use [Resana Core's product registration](deploy/resana/product.yaml) for sign-in. The development issuer is `http://localhost:8080`. The web client is `jaryan-web` and the registered callback is `http://localhost:3310/api/auth/callback`. Only backend processes need the private `jaryan-api` service credential. A fresh database has no postings until an approved source supplies them.

<details>
<summary><strong>Start with Docker Compose beside Core</strong></summary>

Set `CORE_CLIENT_SECRET` for this installation and provide a random `SESSION_SECRET` of 32 or more characters. Core's PostgreSQL normally occupies host port 5432. Change only Jaryan’s published database port, leaving the container port unchanged.

```bash
export JARYAN_POSTGRES_PORT=5433
docker compose --profile app up -d --build api sources web
docker compose ps
```

The [Compose file](compose.yaml) runs migrations before the API. Requests originating in containers use `http://host.docker.internal:8080` to reach the host's Core, while browsers use the public issuer. The normalizer, alerts, bot and event worker are additional services in the app profile. Enable them once their sources and destinations are configured. Use `docker compose --profile app down` to stop the stack.

</details>

<details open>
<summary><strong>Run from source with Python 3.14, uv, Node 24 and pnpm 12</strong></summary>

Start in the repository root with `DATABASE_URL` set to an isolated PostgreSQL database using the asyncpg driver. Make `pg_trgm` available and supply `CORE_CLIENT_SECRET` in backend shells. Keep this credential out of the web process.

```bash
uv sync --all-packages --frozen --python 3.14
pnpm install --frozen-lockfile
source .venv/bin/activate
export ENVIRONMENT=development
export CORE_ISSUER=http://localhost:8080 CORE_API_URL=http://localhost:8080
export CORE_CLIENT_ID=jaryan-api
export PUBLIC_API_URL=http://localhost:9310 PUBLIC_WEB_URL=http://localhost:3310
(cd services/jaryan-api && python -m alembic upgrade head)
(cd services/jaryan-api && python -m app.main)
```

In another backend shell with the same settings, start the source directory. Each service has its own `app` module. Run these commands from the root.

```bash
source .venv/bin/activate
(cd services/jaryan-sources && python -m app.main)
```

For the web shell, copy [the web environment example](services/jaryan-web/.env.example) and set a separate `SESSION_SECRET`. Use the registered application port when starting Next.js.

```bash
cp -n services/jaryan-web/.env.example services/jaryan-web/.env.local
pnpm --filter jaryan-web dev --port 3310
```

Open [the site](http://localhost:3310) and [the public jobs API](http://localhost:9310/v1/jobs). See the [build and run guide](docs/rules/build-and-run-guide.md) for other service commands.

</details>

## Verification and operations

In a disposable environment with an empty `JARYAN_TEST_DATABASE_URL`, run the [service test suites](docs/rules/build-and-run-guide.md#7-tests) and the web checks.

```bash
(cd services/jaryan-api && uv run python -m pytest tests)
pnpm --filter jaryan-web typecheck
pnpm lint
pnpm test
pnpm test:extension
pnpm build
```

- [Event contracts](specs/001-jaryan-mvp/contracts/events.md), [bot commands](specs/001-jaryan-mvp/contracts/bot-commands.md) and [AI design notes](docs/rules/shared-ai-architecture.md)
- [Helm chart](deploy/helm/jaryan/), [image pinning](deploy/helm/jaryan/IMAGE-PINS.md), [deployment guides](docs/deployment/) and [operator runbooks](docs/runbooks/)
- [Brand files](brand/) and [design system](docs/rules/design-system-complete.md)

## License

The service and its brand assets are proprietary to Resana AI. The Kalameh and Didar logotypes require appropriate font licenses. Each source retains its own usage conditions.
