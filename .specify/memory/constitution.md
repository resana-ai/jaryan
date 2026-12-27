<!--
Sync Impact Report (temporary - remove before commit):
Version: 1.0.0 (initial constitution)
Modified Principles: N/A (new document)
Added Sections: All sections new
Removed Sections: None
Follow-up TODOs: None
-->
## before anything
Read docs in this path: resana-pack\docs
High priority is engineering-handbook.md

# Jaryan Constitution

## Core Principles

### I. Independent Product Identity (NON-NEGOTIABLE)

Jaryan is a standalone product that must work independently while integrating with Resana Core. Every feature must provide value to job seekers even if no other Resana product is active. The product maintains its own:
- Brand identity (جریان - "Stay in the flow of all opportunities")
- Domain (`jaryan.resana.ai`)
- Independent repositories and deployment pipeline
- Separate database schema and namespace (`jaryan`)

**Why**: Jaryan serves users who may never use other Resana products. It must be a complete job aggregation and tracking solution on its own.

**How to apply**: Before implementing any feature, ask: "Does this work if only Jaryan and Core exist?" If the answer is no, redesign the feature to be self-contained with optional enhancements from other products.

### II. Legal Compliance & Source Attribution (NON-NEGOTIABLE)

All job postings must be collected only through legally compliant paths. Every source must pass through policy gates before data collection begins. Every job listing must clearly attribute its sources with proper links.

**Allowed collection methods**:
- Official APIs with proper authentication
- Partnership agreements with explicit permission
- Public feeds respecting robots.txt and rate limits
- Public Telegram/Bale channels via MTProto (read-only, no scraping)
- Bot admin access when channel owner grants it

**Forbidden**:
- Scraping sites that prohibit it (e.g., LinkedIn)
- Reading private groups or personal messages
- Collecting member lists from channels
- Bypassing access restrictions or rate limits

**Why**: Legal compliance is non-negotiable. One violation could shut down the entire service and harm Resana's reputation.

**How to apply**: Every new source connector must document its compliance path in `SourcePolicy`. Every connector run checks policy gates before proceeding. Operators can opt-out any source within 24 hours.

### III. Privacy & User Control (NON-NEGOTIABLE)

User data belongs to the user. Personal job searches, saved jobs, tracker items, and alerts are private by default. Integration with other products (profile matching, application sync) requires explicit opt-in consent that users can revoke at any time.

**Data principles**:
- Search history, saved jobs, and tracker are private to the user
- Job postings from extension captures NEVER enter public index
- User activity (clicks, views) is anonymized after 30 days
- Contact information from job postings is never displayed publicly
- Complete data export and deletion available on demand

**Why**: Trust is foundational. Job seeking is sensitive, and users must feel safe exploring opportunities without their current employer discovering their activity.

**How to apply**: Design every feature with privacy-by-default. When adding integrations with other products, use Core's `consent` module for explicit grants. Never assume permission.

### IV. Quality Over Quantity

Better to show 100 verified jobs than 1,000 mixed with scams. Every job passes through quality scoring and fraud detection. Suspicious listings are flagged or hidden. Duplicate detection prevents the same job from cluttering results.

**Quality gates**:
- Scam detection using rules + ML classifier (threshold ≥ 0.7 = hidden)
- Duplicate detection via MinHash + embedding + pairwise classifier
- Source trust scoring based on historical quality
- Manual review queue for borderline cases
- Weekly sampling for quality drift monitoring

**Why**: Job seekers waste time on fake jobs and duplicate listings. Quality curation is Jaryan's competitive advantage over raw aggregation.

**How to apply**: Every new job goes through the normalizer pipeline with quality scoring. Monitor false positive rates weekly. When in doubt about a quality decision, favor hiding over showing.

### V. Fast, Lightweight, Mobile-First

Jaryan serves users on slow mobile connections in Iran with inconsistent internet access. The web experience must be fast, the bot must be responsive, and the extension must work offline.

**Performance targets**:
- Search results page < 150 KB on lite mode
- p95 search latency < 200 ms
- Bot response < 2 seconds
- All assets from domestic CDN
- PWA with offline cache for saved jobs and tracker

**Why**: Users check job alerts on their phones during commutes. If the page is slow or blocked, they'll miss opportunities.

**How to apply**: Every frontend change measures bundle size. Backend APIs have p95 latency budgets. Test on throttled connections. Prefer domestic services over external dependencies that may be filtered.

### VI. Transparency & Source Credit

Every job listing clearly shows all sources where it was found. Users always know where a job came from and can verify it at the source. Source owners can claim their channels, see traffic stats, and opt-out within 24 hours if desired.

**Attribution requirements**:
- Every job card shows source count and list
- "Apply at source" always goes to canonical source URL
- Source pages display source name, link, and active jobs
- Click-out tracking attributes traffic back to sources
- Opt-out requests processed within 24 hours

**Why**: Ethical aggregation respects content creators. Proper attribution builds trust with source owners and enables partnership revenue models.

**How to apply**: Never show a job without source attribution. Track click-outs to demonstrate value to partners. Make opt-out easy and fast.

### VII. Idempotency & Fault Tolerance

Every external action (API calls, webhook deliveries, job indexing) must be idempotent. Failed operations retry with exponential backoff. The system gracefully degrades when dependencies are unavailable.

**Reliability patterns**:
- Kafka consumers use `processed_events` table for deduplication
- Outbox pattern for transactional event publishing
- Idempotency keys on all state-changing API calls
- Circuit breakers on external integrations
- Fallback behavior when AI services are unavailable

**Why**: In a distributed system spanning multiple products, transient failures are inevitable. Idempotency prevents duplicate jobs, alerts, and tracker items.

**How to apply**: Every Kafka consumer checks `processed_events` before processing. Every API POST accepts `Idempotency-Key`. Document fallback behavior for AI-dependent features.

## Technical Architecture

### Service Boundaries

Jaryan consists of 7 services within the `jaryan` namespace:

1. **jaryan-sources** (Go): Connector framework for all job sources with policy gates and rate limiting
2. **jaryan-normalizer** (Python): Parse raw postings, extract structured data, normalize fields, deduplicate, score quality
3. **jaryan-api** (Go): REST API, search, alerts, tracker, MCP host, partner API
4. **jaryan-alerts** (Go): Alert matching via percolation, instant and digest delivery
5. **jaryan-bot** (Go): Telegram/Bale bot with commands and inline search
6. **jaryan-web** (Next.js): Web interface, PWA, SEO-optimized job pages
7. **jaryan-extension** (TypeScript): Browser extension for capturing jobs from any site

Each service owns its database schema. Services communicate via Kafka events and internal topics (prefixed `jaryan-int.`). No service reads another service's database directly.

### Data Ownership

- **jaryan-normalizer** owns: `Job`, `JobSource`, `Employer`, `DedupConstraint`
- **jaryan-api** owns: User data (`Alert`, `SavedJob`, `TrackerItem`, `UserSettings`, etc.), OpenSearch index
- **jaryan-sources** owns: `Source`, `SourcePolicy`, `RawPosting`, S3 snapshots
- **jaryan-alerts** owns: Nothing (stateless worker using Redis for deduplication)

### Integration with Core

Jaryan depends on Resana Core for:
- Authentication (OIDC "Sign in with Resana")
- Platform APIs: `ai`, `documents`, `skills`, `matching`, `comms`, `billing`, `consent`, `audit`
- User and organization management
- Payment processing for Jaryan Plus

Optional integrations with other products (requires user consent):
- **Core applications**: Sync "Apply with Resana" to tracker
- **Jooya applications**: Auto-create tracker cards for agent applications
- **Vitrin**: Reference resume versions in tracker cards
- **Shafaf**: Show salary benchmarks next to jobs without salary
- **Separ**: "Review offer" button in tracker offer stage

### Event Contracts

Jaryan publishes 4 public events (all in CloudEvents format):

1. `jaryan.job.indexed`: New job entered the index
2. `jaryan.job.updated`: Job fields changed or reposted
3. `jaryan.job.closed`: Job expired or source removed it
4. `jaryan.alert.matched`: Alert matched a job (for analytics)

Event payload contains only IDs and enums. Consumers call `POST /v1/jobs/batch-get` with service credentials to fetch full job data (respecting source policies).

Internal topics (`jaryan-int.*`) are not part of the public contract.

## Development Workflow

### Adding a New Source Type

1. Define `SourcePolicy` with access mode, rate limits, allowed fields, and ToS review
2. Implement `Connector` interface in `jaryan-sources`
3. Add policy gate checks before every run
4. Document compliance path (API docs, partnership agreement, robots.txt)
5. Test with mock data before connecting to real source
6. Add to operator dashboard for monitoring

### Extending the Normalizer Pipeline

1. Changes to field extraction or normalization affect all active jobs
2. Test changes on a sample of 1,000 jobs before deploying
3. For taxonomy changes (skills, titles), listen to `core.taxonomy.released` and reprocess affected jobs in batches
4. Monitor quality metrics (scam false positive rate, duplicate precision/recall) weekly
5. Version RuleSets for scam/discrimination detection; eval on golden set before publishing

### Adding a New API Endpoint

1. Define in OpenAPI spec first
2. Check scope requirements (read vs write)
3. Implement with rate limiting and idempotency
4. Add integration test
5. Update MCP server if tool-callable
6. Document in product README

### Handling User Data Requests

- **Export**: `GET /v1/me/export.json` returns all user data in JSON
- **Deletion**: `DELETE /v1/me` removes all Jaryan data; Resana account remains in Core
- **DSR from non-users**: Operators can redact personal data from job postings via `TakedownRequest` (72-hour SLA)

## Quality Gates

### Before Deployment

- [ ] All tests pass (unit + integration)
- [ ] No increase in p95 latency beyond budget
- [ ] No new external dependencies without review
- [ ] Secrets in Vault, not in code or env vars
- [ ] Changes to public events documented in CHANGELOG
- [ ] Database migrations are reversible

### Before Production Release

- [ ] Canary deployment to 10% traffic for 1 hour
- [ ] Monitor error rate, latency, and quality metrics
- [ ] Rollback plan documented and tested
- [ ] On-call engineer briefed on changes

### Weekly Quality Review

- [ ] Sample 200 random jobs for manual labeling
- [ ] Calculate scam detection false positive/negative rates
- [ ] Check duplicate precision/recall
- [ ] Review operator queue SLA compliance
- [ ] Monitor source health dashboard

## Security & Compliance

### Data Classification

- **Public**: Job postings index (respecting source policy display rules)
- **Personal**: User searches, alerts, saved jobs, tracker, channel connections
- **Confidential**: Source API keys, partnership agreements, operator tools
- **Restricted**: Raw snapshots (deleted after 90 days per source retention policy)

### Access Control

- **Users**: Own their personal data; no access to other users' data
- **Source owners**: See their source stats and jobs; can remove individual jobs or opt-out entirely
- **Partners**: Read-only access to jobs with `redistribution_allowed = true`
- **Operators**: Review queue, source management, policy approval, corrections
- **Service accounts**: Scoped credentials for inter-service communication

### Rate Limiting

- Public search API: 60 req/min per IP (anonymous), 120 req/min (authenticated)
- Alert creation: 10/hour per user
- Bot commands: 20/min per chat
- Extension captures: 100/day per user
- Partner API: Per-client rate limit (default 10 req/sec)

### Secrets Management

- All credentials in Vault
- API keys hashed before storage
- Rotation procedure documented for each credential type
- Channel `chat_id` encrypted at rest

## Governance

This constitution defines the non-negotiable principles and architecture of Jaryan. It supersedes informal practices and Slack decisions.

### Amendment Process

1. Propose change in written form with rationale
2. Discuss impact with team (affects ongoing work? breaking changes?)
3. Version bump: MAJOR for backward-incompatible principle changes, MINOR for new sections/principles, PATCH for clarifications
4. Update constitution with new version and amendment date
5. Communicate changes to all contributors

### Compliance Review

- Every PR must verify compliance with this constitution
- Weekly quality review checks principle adherence
- Operators escalate repeated violations to team lead
- Constitution review every 6 months or when adding major features

### Conflict Resolution

When this constitution conflicts with:
- **User requests**: Constitution wins (but may trigger amendment discussion)
- **Core platform changes**: Adapt Jaryan to work within constraints or propose Core changes
- **Performance vs. quality trade-offs**: Favor quality (Principle IV)
- **Speed vs. compliance trade-offs**: Favor compliance (Principles II, III)

### Runtime Guidance

For implementation decisions not covered here, refer to:
- we are in this path now: `jaryan/.specify/memory/constitution.md`
- Product specification: `docs/talent/jaryan.md`
- API documentation: OpenAPI specs in `jaryan-api`
- Core integration guide: `docs/core/README.md`

**Version**: 1.0.0 | **Ratified**: 2026-10-02 | **Last Amended**: 2026-10-02
