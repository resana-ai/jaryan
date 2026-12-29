# Quickstart: Jaryan MVP Validation

**Branch**: `feature/001-jaryan-mvp` | **Date**: 2026-10-04 | **Version**: 1.0.0

---

## Prerequisites

### Development Environment
- Python 3.14 installed
- Node.js 20+ installed
- PostgreSQL 18 running locally
- Kafka 7.6+ running locally (or use Docker Compose)
- uv (Astral package manager) installed

### Services to Run
```bash
# Infrastructure (Docker Compose)
docker-compose up -d postgres kafka redis

# Backend services (in separate terminals)
cd services/jaryan-api
uv run alembic upgrade head
uv run uvicorn app.main:app --reload

cd ../jaryan-sources
uv run uvicorn app.main:app --reload

cd ../jaryan-normalizer
uv run uvicorn app.main:app --reload

cd ../jaryan-alerts
uv run uvicorn app.main:app --reload

cd ../jaryan-bot
uv run uvicorn app.main:app --reload

# Frontend (in separate terminal)
pnpm install
pnpm dev
```

---

## Validation Scenarios

### Scenario 1: Public Job Search (No Auth Required)

**Endpoint**: `POST /v1/jobs/search`

```bash
curl -X POST http://localhost:8000/v1/jobs/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "برنامه نویس Python",
    "filters": {
      "location_city": ["تهران"],
      "is_remote": false
    },
    "sort": "date_desc",
    "page_size": 5
  }'
```

**Expected Response**:
```json
{
  "jobs": [
    {
      "id": "uuid",
      "title": "Senior Python Developer",
      "employer": {"name": "Persian Technology"},
      "location_city": "تهران",
      "is_remote": false,
      "seniority_level": "senior",
      "source_count": 3,
      "scam_score": 0.05
    }
  ],
  "total": 47,
  "page": 1,
  "page_size": 5
}
```

**Pass Criteria**: Returns 20 jobs, total count accurate, no authentication required.

---

### Scenario 2: Job Details with Source Attribution

**Endpoint**: `GET /v1/jobs/{job_id}`

```bash
curl http://localhost:8000/v1/jobs/a3f5e7d9-1b2c-4d5e-6f7a-8b9c0d1e2f3a
```

**Expected Response**:
```json
{
  "id": "uuid",
  "title": "Senior Python Developer",
  "description": "<p>شرکت تکنولوژی پرشین...</p>",
  "sources": [
    {
      "source_name": "Python Iran Telegram",
      "source_type": "telegram_channel",
      "external_url": "https://t.me/pythoniran/12345",
      "is_primary": true
    },
    {
      "source_name": "Career Page",
      "source_type": "career_page",
      "external_url": "https://example.com/careers/job123",
      "is_primary": false
    }
  ]
}
```

**Pass Criteria**: All sources listed, canonical URL identified, no contact info exposed.

---

### Scenario 3: Alert Creation and Delivery

**Endpoint**: `POST /v1/me/alerts`

```bash
curl -X POST http://localhost:8000/v1/me/alerts \
  -H "Authorization: Bearer <oidc_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Python jobs in Tehran",
    "query": {
      "title_keywords": ["Python"],
      "location_city": ["تهران"],
      "is_remote": false
    },
    "frequency": "instant",
    "channels": ["telegram"]
  }'
```

**Expected Response**: 201 Created with alert ID.

**Pass Criteria**: Alert created, percolator query registered, will trigger within 5 minutes of matching job.

---

### Scenario 4: Tracker Item Management

**Endpoints**:
```bash
# Create tracker item
curl -X POST http://localhost:8000/v1/me/tracker \
  -H "Authorization: Bearer <oidc_token>" \
  -d '{
    "job_id": "a3f5e7d9-1b2c-4d5e-6f7a-8b9c0d1e2f3a",
    "status": "applied",
    "applied_at": "2026-10-04",
    "notes": "Applied through company career page"
  }'

# List tracker items
curl http://localhost:8000/v1/me/tracker \
  -H "Authorization: Bearer <oidc_token>"
```

**Expected Response**: 201 Created, then 200 with list of tracker items.

**Pass Criteria**: Tracker item created, stage transitions logged in history.

---

### Scenario 5: User Data Export (GDPR)

**Endpoint**: `GET /v1/me/export.json`

```bash
curl http://localhost:8000/v1/me/export.json \
  -H "Authorization: Bearer <oidc_token>"
```

**Expected Response**: Complete user data including alerts, saved jobs, tracker items, click events.

**Pass Criteria**: Returns all user data, anonymized click data (30-day retention), JSON format.

---

### Scenario 6: Bot Command - Natural Language Alert Creation

**Test Scenario** (via mock Telegram update):
```python
# Simulate user message: "یه هشدار برای مشاغل Python دورکاری بساز"
{
  "message": {
    "text": "یه هشدار برای مشاغل Python دورکاری بساز",
    "chat": {"id": 12345, "type": "private"},
    "from": {"id": 111, "is_bot": False, "first_name": "Mohammad"}
  }
}
```

**Expected Behavior**:
1. NLU extracts: `keywords=["Python"]`, `is_remote=True`
2. Bot shows confirmation with extracted filters
3. User confirms → Creates alert via API

**Pass Criteria**: Natural language parsed correctly, confirmation shown, alert created.

---

### Scenario 7: Theme Switching (Frontend)

**Test Steps**:
1. Open `http://localhost:3000/fa`
2. Verify `data-theme="day"` on `<html>` element
3. Click theme switcher → select "night"
4. Verify `data-theme="night"` immediately
5. Refresh page → verify theme persists

**Pass Criteria**: No flash of wrong theme, theme persists across reloads, all 3 modes work.

---

### Scenario 8: RTL/LTR Localization

**Test Steps**:
1. Open `/fa` → Verify `dir="rtl"` on `<html>`
2. Open `/en` → Verify `dir="ltr"` on `<html>`
3. Verify logical properties used (`ms-*`, `me-*` instead of `ml-*`, `mr-*`)
4. Verify Persian digits in `/fa` (`۱۲۳۴۵`), Latin in `/en` (`12345`)

**Pass Criteria**: Correct direction per locale, RTL layouts work correctly, no physical spacing properties.

---

## Contract Tests

### OpenAPI Validation (Schemathesis)
```bash
# Validate jaryan-api against OpenAPI spec
schemathesis run https://jaryan.resana.ai/v1/openapi.yaml \
  --base-url=http://localhost:8000 \
  --checks=all \
  --max-response-time=1000
```

**Pass Criteria**: No failures, all endpoints validated.

---

### Event Schema Validation
```bash
# Validate events match CloudEvents 1.0 schema
pytest tests/integration/events/test_job_indexed.py
pytest tests/integration/events/test_alert_matched.py
```

**Pass Criteria**: All event payloads validated against JSON Schema.

---

### MCP Tool Schema Validation
```bash
# Verify MCP tools match defined schema
pytest tests/integration/mcp/test_tools.py
```

**Pass Criteria**: All 7 MCP tools validate, output schemas correct.

---

## Accessibility Testing (axe-core)

```bash
# Run axe accessibility checks on key pages
npx axe --url=http://localhost:3000/fa/jobs/slug --preset=wcag22aa
npx axe --url=http://localhost:3000/en/jobs/slug --preset=wcag22aa
```

**Pass Criteria**: No WCAG 2.2 AA violations.

---

## Performance Tests (k6)

```bash
# Load test search endpoint
k6 run tests/load/search.js --vus 10 --duration 1m

# Expected: p95 < 300ms, error rate < 1%
```

---

## Theme/i18n Matrix Tests

**Required Tests** (3 themes × 2 locales × 2 viewports = 12 combinations):

| Theme | Locale | Viewport | Test |
|-------|--------|----------|------|
| day | fa | mobile | Visual snapshot + axe |
| day | fa | desktop | Visual snapshot + axe |
| day | en | mobile | Visual snapshot + axe |
| day | en | desktop | Visual snapshot + axe |
| night | fa | mobile | Visual snapshot + axe |
| night | fa | desktop | Visual snapshot + axe |
| night | en | mobile | Visual snapshot + axe |
| night | en | desktop | Visual snapshot + axe |
| dark-blue | fa | mobile | Visual snapshot + axe |
| dark-blue | fa | desktop | Visual snapshot + axe |
| dark-blue | en | mobile | Visual snapshot + axe |
| dark-blue | en | desktop | Visual snapshot + axe |

**Pass Criteria**: All 12 snapshots pass, no accessibility violations in any configuration.

---

## Data Lifecycle Tests

### Alert Deduplication
```sql
-- Test: Same job not sent twice to same user
SELECT COUNT(*) FROM jaryan_api.alert_deliveries
WHERE user_id = '...' AND job_id = '...';
-- Expected: 1 (not 2)
```

### Tracker Item Versioning
```sql
-- Test: Optimistic locking prevents overwrites
UPDATE jaryan_api.tracker_items
SET stage = 'interview', version = version + 1
WHERE id = '...' AND version = 1;
-- Expected: 1 row updated (not more)
```

### Data Export Deletion
```bash
# DELETE /v1/me
curl -X DELETE http://localhost:8000/v1/me \
  -H "Authorization: Bearer <oidc_token>"

# Verify user data removed (except Core identity)
SELECT COUNT(*) FROM jaryan_api.alerts WHERE user_id = '...';
-- Expected: 0
```

---

## Error Code Validation (RFC 9457)

```bash
# Test entitlement-required error
curl -X POST http://localhost:8000/v1/me/alerts \
  -H "Authorization: Bearer <oidc_token>" \
  -d '{
    "name": "Plus-only alert",
    "query": {...},
    "channels": ["in_app"]
  }'

# Expected response
{
  "type": "https://jaryan.resana.ai/errors/entitlement-required",
  "title": "Entitlement Required",
  "status": 403,
  "detail": "Upgrade to Jaryan Plus for this feature"
}
```

**Pass Criteria**: RFC 9457 format, correct type URI, 403 status.

---

## Rate Limiting Validation

```bash
# Test public search rate limit (30/min/IP)
for i in $(seq 1 35); do
  curl -s -o /dev/null -w "%{http_code}" \
    http://localhost:8000/v1/jobs/search \
    -X POST -H "Content-Type: application/json" -d '{"query":"test"}'
  echo ""
done

# Expected: 30× 200, then 4× 429
```

**Pass Criteria**: Rate limit headers present (`X-RateLimit-*`), correct throttling behavior.

---

## Conclusion

After running all validation scenarios:

1. **Pass**: Feature is ready for MVP
2. **Fail**: Fix issue and re-run specific test
3. **Skip**: Document reason and create follow-up task

**Minimum Passing**: All Scenario 1-5 must pass. Scenario 6-8 are important but may be partially implemented in first release.