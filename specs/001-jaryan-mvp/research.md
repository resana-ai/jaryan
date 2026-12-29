# Research: Jaryan MVP Compliance & Foundation

**Branch**: `feature/001-jaryan-mvp` | **Date**: 2026-10-04 | **Status**: Complete

## Executive Summary

This research addresses the critical findings from the Phase 1 compliance audit of Jaryan against the binding rules (`theme-and-i18n.md`) and engineering standards (`engineering-handbook.md`). The audit revealed that Jaryan's current implementation violates multiple mandatory requirements:

1. **Technology Stack Violation**: Backend services use Go instead of Python 3.14 + FastAPI
2. **Frontend Version Violations**: Next.js 14, React 18, TypeScript 5, Tailwind 3 instead of Next.js 16, React 19, TypeScript 7, Tailwind 4
3. **Theme System Missing**: No implementation of the mandatory 3 theme modes (day/night/dark-blue)
4. **i18n System Missing**: No implementation of mandatory 2 locales (fa/en) with RTL support
5. **Missing Core Functionality**: 70% of MVP features not implemented, no CI/CD, no testing

This research document resolves all technical clarifications needed to rebuild Jaryan compliantly.

---

## Decision 1: Project Structure - UV Workspaces Monorepo

**Decision**: Use Astral `uv` workspaces for the monorepo structure with `libs/` for shared packages and `services/` for individual services.

**Rationale**: 
- `uv` workspaces provide single lockfile across all services (fast dependency resolution)
- Each service can be built into independent Docker images
- Shared code in `libs/` is installed in editable mode automatically
- This is the 2026 state-of-the-art for Python monorepos

**Alternatives Considered**:
- Poetry workspaces: Slower resolution than `uv`, less mature
- Pipenv: Not recommended for multi-service projects
- Multi-file pip: Missing workspace features, harder to maintain

**Structure**:
```
jaryan/
├── pyproject.toml          # Root workspace config
├── uv.lock                 # Unified lockfile
├── libs/
│   ├── jaryan-contracts/   # CloudEvents, DTOs, Enums
│   ├── jaryan-db/          # SQLAlchemy engine, session helpers
│   ├── jaryan-kafka/       # FastStream broker, outbox helpers
│   └── jaryan-core/        # Logging, config, metrics
├── services/
│   ├── jaryan-api/         # FastAPI REST API
│   ├── jaryan-bot/         # Telegram/Bale bot
│   ├── jaryan-sources/     # Ingestion connectors
│   ├── jaryan-alerts/      # Alert matching
│   └── jaryan-normalizer/  # ML pipeline
└── tests/                  # E2E tests
```

**Implementation Files**:
- Root: `pyproject.toml`
- Services: `services/jaryan-api/pyproject.toml`, etc.
- Tests: `tests/conftest.py`

---

## Decision 2: Database Architecture - Schema-Per-Service

**Decision**: Use PostgreSQL with separate schemas (`jaryan_api`, `jaryan_sources`, `jaryan_normalizer`, `jaryan_alerts`, `jaryan_bot`) instead of separate databases.

**Rationale**:
- Shared connection pool and backups
- Easier local development with single PostgreSQL instance
- Service isolation maintained via schema boundaries
- No cross-schema foreign keys - services communicate via Kafka events only

**Alternatives Considered**:
- Separate databases per service: Harder local dev, more overhead
- Single schema: Creates coupling, violates bounded contexts

**Implementation**:
- Schema creation in `services/*/migrations/env.py`
- ORM models use `__table_args__ = {"schema": "jaryan_<service>"}`
- Migrations per service isolated via `include_name` callback

---

## Decision 3: Inter-Service Communication - FastStream with Kafka

**Decision**: Use FastStream for Kafka integration with the transactional outbox pattern.

**Rationale**:
- FastStream provides ASGI-style routing for Kafka
- Native Pydantic validation on events
- Outbox pattern ensures zero message loss
- Idempotent consumers via `processed_events` table

**Alternatives Considered**:
- aiokafka directly: More boilerplate
- Celery: Overkill for event publishing
- HTTP/gRPC: Would require complex service discovery

**Event Pattern**:
```
Public events (jaryan.*): jaryan.job.indexed, jaryan.job.updated, jaryan.job.closed, jaryan.alert.matched
Internal events (jaryan-int.*): jaryan-int.job-normalized, jaryan-int.job-deduped, etc.
```

---

## Decision 4: Frontend Stack - Next.js 16 + React 19 + TypeScript 7 + Tailwind 4

**Decision**: Upgrade jaryan-web to Next.js 16, React 19, TypeScript 7, and Tailwind CSS 4.

**Rationale**:
- engineering-handbook.md §7 specifies these exact versions
- Next.js 16 App Router is the modern standard
- React 19 adds server component improvements
- TypeScript 7 adds better type inference
- Tailwind 4 improves performance and features

**Alternatives Considered**:
- Staying with current versions: Violates engineering standards
- Next.js 15: Not yet the current version
- Astro: Not used in Resana ecosystem

---

## Decision 5: Theme System - CSS Variables with Pre-Hydration Script

**Decision**: Implement three theme modes (day/night/dark-blue) using CSS custom properties with an inline pre-hydration script to prevent FOWT.

**Rationale**:
- theme-and-i18n.md §2 mandates exactly three modes
- CSS variables enable runtime theme switching without reload
- Inline script reads localStorage before hydration prevents FOWT
- Theme stored per user in `UserSettings.theme` and `localStorage`

**Implementation**:
```css
/* app/globals.css */
:root, html[data-theme='day'] {
  --bg: #F6F4EF;
  --surface: #FFFFFF;
  --fg: #0B1020;
  /* ... */
}

html[data-theme='night'] {
  --bg: #0A0A0C;
  --accent: #38BDF8;
  /* ... */
}

html[data-theme='dark-blue'] {
  --bg: #0B1020;
  --accent: #38BDF8;
  /* ... */
}
```

**Pre-Hydration Script**:
```html
<script id="resana-theme-init" suppressHydrationWarning>
  (function() {
    var stored = localStorage.getItem('resana-theme');
    var theme = stored || (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'night' : 'day');
    document.documentElement.setAttribute('data-theme', theme);
  })();
</script>
```

**Alternatives Considered**:
- React context only: Would cause FOWT
- Server-side theme detection without client storage: No persistence
- CSS classes: Less flexible than CSS variables

---

## Decision 6: i18n System - next-intl with [locale] Route Group

**Decision**: Use next-intl with the App Router's `[locale]` dynamic route group.

**Rationale**:
- Next.js 16 standard for i18n
- Automatic language detection via middleware
- Server/client message loading
- Jalali calendar support via `fa-IR-u-ca-persian`

**Implementation**:
```
app/
├── [locale]/
│   ├── (public)/          # Public routes (search, jobs)
│   ├── (auth)/            # Authenticated routes (tracker, saved)
│   ├── (settings)/        # Settings routes
│   ├── layout.tsx         # Locale layout with providers
│   └── page.tsx
├── middleware.ts          # next-intl middleware
└── i18n/
    ├── config.ts
    ├── navigation.ts
    └── request.ts
```

**Alternatives Considered**:
- react-i18next: More complex, not Next.js standard
- next-intl v2: Not compatible with Next.js 16
- Custom solution: Would violate no-literal-string rule

---

## Decision 7: @resana/ui Integration

**Decision**: Integrate @resana/ui for theme and i18n components (ThemeProvider, LocaleProvider, ThemeSwitcher, LocaleSwitcher).

**Rationale**:
- theme-and-i18n.md §6 mandates using @resana/ui components
- Prevents reinventing theme switcher with accessibility issues
- Provides consistent design tokens across Resana products
- Includes ThemeSwitcher (accessible segmented control) and LocaleSwitcher

**Alternatives Considered**:
- Building custom switchers: Would duplicate @resana/ui functionality
- Partial adoption: Violates rule that "No product reimplements"

---

## Decision 8: Testing Strategy - Matrix Testing

**Decision**: Implement 12-way test matrix (3 themes × 2 locales × 2 viewports) with Playwright visual snapshots and axe accessibility checks.

**Rationale**:
- theme-and-i18n.md §7 CI gates mandate this testing matrix
- Ensures theme/i18n consistency across all configurations
- Accessibility compliance verified via axe-core

**Implementation**:
```typescript
// tests/matrix.spec.ts
const themes = ['day', 'night', 'dark-blue'];
const locales = ['fa', 'en'];
const viewports = [{name: 'mobile', w: 375, h: 667}, {name: 'desktop', w: 1280, h: 800}];

// Run for all 12 combinations with snapshots and axe checks
```

**Alternatives Considered**:
- Fewer test combinations: Would not meet CI gate requirements
- Manual testing only: Would not be repeatable

---

## Decision 9: CI/CD Pipeline - GitHub Actions with 9 Gates

**Decision**: Implement CI/CD with GitHub Actions enforcing the 9 CI gates from theme-and-i18n.md §7.

**Rationale**:
- theme-and-i18n.md §7 mandates these gates to block merges
- engineering-handbook.md §15 requires CI/CD with specific gates
- Gates: no-raw-color, no-literal-string, no-physical-spacing, locale-key-parity, contrast, RTL snapshot, theme snapshot, focus-visible, no-FOWT

**Implementation**:
```yaml
# .github/workflows/ci.yml
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - run: npx @resana/ui-lint --no-raw-color
      - run: npx @resana/ui-lint --no-literal-string
      - run: npx @resana/ui-lint --no-physical-spacing
  test:
    runs-on: ubuntu-latest
    steps:
      - run: playwright test --reporter=line
      - run: npx axe-playwright
  contract:
    runs-on: ubuntu-latest
    steps:
      - run: schemathesis check
```

**Alternatives Considered**:
- Other CI platforms: GitHub Actions is Resana standard
- Fewer gates: Would not meet compliance requirements

---

## Decision 10: Localization Patterns - Jalali Calendar and Persian Digits

**Decision**: Use Jalali calendar for Persian locale, Persian digits in UI, Latin digits in code/URLs/IDs.

**Rationale**:
- theme-and-i18n.md §3.1 mandates Jalali in fa, Gregorian in en
- Persian digits (۰۱۲۳۴۵۶۷۸۹) for Persian UI numbers
- Latin digits for code, URLs, IDs, API values

**Implementation**:
```typescript
// Persian date display
new Intl.DateTimeFormat('fa-IR-u-ca-persian', {
  year: 'numeric', month: 'long', day: 'numeric'
}).format(date);

// Persian number display
new Intl.NumberFormat('fa-IR-u-nu-arabext').format(12345); // "۱۲,۳۴۵"

// Latin in API (stored as RFC 3339 UTC)
"2026-10-04T10:00:00Z"
```

**Alternatives Considered**:
- Gregorian in Persian: Would violate user expectations
- Persian digits in code: Would break API compatibility

---

## Decision 11: Physical vs Logical CSS Properties

**Decision**: Enforce logical CSS properties only (`ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`) with lint rule blocking physical properties (`ml-*`, `mr-*`, `pl-*`, `pr-*`, `left-*`, `right-*`).

**Rationale**:
- theme-and-i18n.md §3.1 rule 3 mandates logical properties
- Ensures RTL/LTR layouts work correctly
- Prevents LTR-only layouts that break in Persian

**Implementation**:
```css
/* ✅ Logical properties */
margin-inline-start: 1rem;   /* ms-4 in Tailwind */
padding-inline-end: 1rem;    /* pe-4 in Tailwind */

/* ❌ Physical properties (blocked by lint) */
margin-left: 1rem;           /* ml-4 */
padding-right: 1rem;         /* pr-4 */
```

**Alternatives Considered**:
- Using physical properties: Would break RTL layouts
- Manual review: Would be error-prone

---

## Decision 12: Directional Icon Mirroring

**Decision**: Use `rtl:scale-x-100` or `rtl:-scale-x-100` for directional icons to mirror in RTL.

**Rationale**:
- theme-and-i18n.md §3.1 rule 4 requires directional icons to mirror
- Brand marks, checkmarks, spinners should NOT be mirrored
- Only arrows, chevrons, back buttons need mirroring

**Implementation**:
```tsx
<ChevronRight className="rtl:-scale-x-100" />  {/* Back arrow mirrors */}
<Logo className="" />                          {/* Brand mark never mirrors */}
<Check className="" />                         {/* Checkmark never mirrors */}
```

**Alternatives Considered**:
- Separate RTL/LTR icon variants: Would increase bundle size
- Manual CSS for each icon: Error-prone

---

## Decision 13: Mixed Content Isolation

**Decision**: Wrap Latin words in Persian text with `<bdi>` or `unicode-bidi: isolate`.

**Rationale**:
- theme-and-i18n.md §3.1 rule 7 requires mixed content isolation
- Prevents Latin text from breaking RTL line direction
- Essential for code, URLs, technical terms

**Implementation**:
```tsx
<p>مهم‌ترین فایل <bdi className="font-mono">app/page.tsx</bdi> است.</p>
```

**Alternatives Considered**:
- Not isolating: Would cause layout issues in Persian
- Manual unicode-bidi: Would require wrapper elements everywhere

---

## Decision 14: Backend Rewrite from Go to Python 3.14 + FastAPI

**Decision**: Rewrite all backend services (jaryan-api, jaryan-bot, jaryan-sources, jaryan-alerts) from Go to Python 3.14 + FastAPI.

**Rationale**:
- engineering-handbook.md §6 explicitly states: "backend همه‌ی سرویس‌ها Python 3.14 + FastAPI است"
- engineering handbook takes precedence over product docs (go version in jaryan.md)
- Consistency across all Resana products

**Service Mapping**:
| Service | Current | Target | Description |
|---------|---------|--------|-------------|
| jaryan-api | Go | Python+FastAPI | REST API, search, MCP host |
| jaryan-bot | Go | Python+FastAPI | Telegram/Bale webhook handler |
| jaryan-sources | Go | Python+FastAPI | RSS/ATS/Telegram connectors |
| jaryan-alerts | Go | Python+FastAPI | Alert matching, delivery |
| jaryan-normalizer | Python | Python+FastAPI | ML pipeline, dedup (already correct) |

**Alternatives Considered**:
- Keep Go: Would violate engineering standards
- Partial rewrite: Would create inconsistency

---

## Decision 15: Database Migration Tool - Alembic

**Decision**: Use Alembic for database migrations with separate migration directories per service.

**Rationale**:
- engineering-handbook.md §6 specifies Alembic for SQLAlchemy 2.1
- Service-specific migrations enable independent deployment
- Versioned migrations track schema evolution

**Implementation**:
```
services/jaryan-api/alembic.ini
services/jaryan-api/migrations/
  ├── env.py
  ├── script.py.mako
  └── versions/
services/jaryan-normalizer/migrations/
  └── ...
```

**Alternatives Considered**:
- migrate: Less popular for Python
- raw SQL scripts: No versioning
- Prisma: Not compatible with SQLAlchemy 2.1

---

## Decision 16: Testing Framework - pytest + Vitest + Playwright + Schemathesis

**Decision**: Use pytest for backend, Vitest for frontend, Playwright for E2E, Schemathesis for contract testing.

**Rationale**:
- engineering-handbook.md §9 specifies pytest and Playwright
- Vitest is standard for Next.js testing
- Schemathesis validates OpenAPI contracts
- Testcontainers for integration tests

**Coverage Requirements**:
- Overall: ≥85%
- Domain/Python: ≥95%

**Alternatives Considered**:
- Jest: Not Next.js standard
- unittest: Less feature-rich than pytest
- Cypress: Less capable than Playwright

---

## Decision 17: Docker & Kubernetes - Multi-Stage Build, Helm Chart

**Decision**: Implement multi-stage Dockerfiles and Helm chart based on `resana-service` library chart.

**Rationale**:
- engineering-handbook.md §10 requires multi-stage, non-root, multi-arch Dockerfiles
- engineering-handbook.md §11 requires Helm chart based on `resana-service`
- Multi-stage builds minimize image size

**Implementation**:
```dockerfile
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS builder
# ... build stage ...

FROM python:3.12-slim-bookworm
# ... runtime stage ...
```

**Alternatives Considered**:
- Single-stage build: Would create large images
- Custom Kubernetes manifests: Would duplicate resana-service chart

---

## Decision 18: API Contract - OpenAPI 3.1 with RFC 9457 Errors

**Decision**: Define API contracts using OpenAPI 3.1 specification with RFC 9457 error format.

**Rationale**:
- engineering-handbook.md §8 mandates OpenAPI 3.1
- RFC 9457 provides standardized error format
- Schemathesis can validate implementation against spec

**Error Format**:
```json
{
  "type": "https://jaryan.resana.ai/errors/entitlement-required",
  "title": "Entitlement Required",
  "status": 403,
  "detail": "User lacks required entitlement for this feature",
  "instance": "/v1/me/alerts"
}
```

**Alternatives Considered**:
- GraphQL: Not standard for Resana backend services
- REST without OpenAPI: Would lack contract validation

---

## Decision 19: Event Schema - CloudEvents 1.0

**Decision**: Use CloudEvents 1.0 specification for all events with thin payloads.

**Rationale**:
- engineering-handbook.md §9 specifies CloudEvents on Kafka
- Thin payloads (IDs only) reduce network overhead
- Idempotent consumers via `processed_events` table

**Event Structure**:
```typescript
interface CloudEvent<T> {
  specversion: '1.0';
  id: string;
  source: string;
  type: string;
  time: Date;
  datacontenttype: 'application/json';
  data: T;  // Only IDs and enums, never PII
}
```

**Alternatives Considered**:
- Custom event format: Would require custom tooling
- ActivityPub: Not Resana standard

---

## Decision 20: Observability - OpenTelemetry with Structured JSON Logs

**Decision**: Implement OpenTelemetry with structured JSON logging, no PII in logs.

**Rationale**:
- engineering-handbook.md §10 specifies OpenTelemetry
- Structured JSON logs for machine readability
- No PII in logs per privacy requirements

**Alternatives Considered**:
- Console logs: Not production-ready
- Unstructured logs: Hard to query

---

## Files to Create

### Backend Services (Python 3.14 + FastAPI)
| Service | Directory | Files |
|---------|-----------|-------|
| jaryan-api | `services/jaryan-api/` | `app/main.py`, `app/api/`, `app/models/`, `app/schemas/`, `alembic/` |
| jaryan-bot | `services/jaryan-bot/` | `app/main.py`, `app/handlers/`, `app/bot/` |
| jaryan-sources | `services/jaryan-sources/` | `app/main.py`, `app/connectors/`, `app/policies/` |
| jaryan-alerts | `services/jaryan-alerts/` | `app/main.py`, `app/matcher/`, `app/delivery/` |
| jaryan-normalizer | `services/jaryan-normalizer/` | `app/pipeline/`, `app/models/` (existing) |

### Shared Libraries (UV Workspaces)
| Library | Directory | Purpose |
|---------|-----------|---------|
| jaryan-contracts | `libs/jaryan-contracts/` | CloudEvents, DTOs, Enums |
| jaryan-db | `libs/jaryan-db/` | SQLAlchemy, session helpers |
| jaryan-kafka | `libs/jaryan-kafka/` | FastStream, outbox helpers |
| jaryan-core | `libs/jaryan-core/` | Logging, config, metrics |

### Frontend (Next.js 16)
| Component | Directory | Purpose |
|-----------|-----------|---------|
| Root Layout | `services/jaryan-web/app/layout.tsx` | Locale layout with ThemeProvider |
| Theme Provider | `services/jaryan-web/components/providers/ThemeProvider.tsx` | Theme context |
| Locale Layout | `services/jaryan-web/app/[locale]/layout.tsx` | Per-locale layout |
| Theme Switcher | `services/jaryan-web/components/ThemeSwitcher.tsx` | Day/Night/Dark-Blue switcher |
| Locale Switcher | `services/jaryan-web/components/LocaleSwitcher.tsx` | Fa/En switcher |

### Documentation
| File | Directory | Purpose |
|------|-----------|---------|
| plan.md | `specs/001-jaryan-mvp/` | This implementation plan |
| research.md | `specs/001-jaryan-mvp/` | This research document |
| data-model.md | `specs/001-jaryan-mvp/` | Entity definitions |
| contracts/ | `specs/001-jaryan-mvp/` | OpenAPI, events, MCP |
| quickstart.md | `specs/001-jaryan-mvp/` | Validation scenarios |
| tasks.md | `specs/001-jaryan-mvp/` | Atomic tasks (from speckit-tasks) |

---

## Next Steps

1. Execute `/speckit-tasks` to generate atomic tasks.md from this plan
2. Implement tasks in topological order
3. After implementation, run `/speckit-checklist` to verify against spec
4. Run comprehensive test suite before marking complete

---

**Version**: 1.0.0 | **Date**: 2026-10-04 | **Status**: Complete