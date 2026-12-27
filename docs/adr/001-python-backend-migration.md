# ADR 001: Go to Python Backend Migration

**Date**: 2026-10-04  
**Status**: Accepted  
**Decision Type**: Technology Stack  
**Owning Team**: Backend Infrastructure

---

## Context

The Jaryan MVP was initially implemented with backend services written in Go (golang). During a compliance audit, it was discovered that the engineering handbook explicitly requires all backend services to be implemented in Python 3.14 + FastAPI. This ADR documents the rationale for the migration and the approach taken.

### Background

- **Original Implementation**: All backend services (jaryan-api, jaryan-bot, jaryan-sources, jaryan-alerts) written in Go
- **Compliance Issue**: `engineering-handbook.md §6` states: "backend همه‌ی سرویس‌ها Python 3.14 + FastAPI است"
- **Precedence**: The engineering handbook takes precedence over product documentation specifications

### Why Python 3.14 + FastAPI?

1. **Team Expertise**: The development team has deep expertise in Python for backend services
2. **Ecosystem**: Rich ecosystem for web APIs, async operations, and data processing
3. **Type Safety**: Pydantic v2 provides excellent validation and serialization
4. **Async Support**: Native async/await support via Python 3.14
5. **FastAPI Features**:
   - Automatic OpenAPI documentation
   - Type hints and Pydantic integration
   - High performance (comparable to Node.js and Go)
   - Dependency injection system

---

## Decision

**Decision**: Rewrite all backend services from Go to Python 3.14 + FastAPI

### Implementation Approach

1. **Project Structure**: Maintain microservices architecture with separate codebases
2. **Database**: PostgreSQL with schema-per-service pattern
3. **ORM**: SQLAlchemy 2.1 with async support
4. **Migrations**: Alembic for database migrations
5. **Validation**: Pydantic v2 for request/response schemas
6. **API Standards**:
   - RFC 9457 for error responses
   - Localized error messages (fa/en)
   - OpenAPI 3.1 specification

### Services to Migrate

| Service | Purpose | Python Implementation |
|---------|---------|----------------------|
| jaryan-api | REST API, search, alerts, tracker | `app/handlers/` |
| jaryan-bot | Telegram/Bale webhook receiver | `app/handlers/` |
| jaryan-sources | Source management, verification | `app/handlers/` |
| jaryan-alerts | Alert percolation, delivery | `app/handlers/` |
| jaryan-normalizer | Deduplication, NLP | `app/pipeline/` |

---

## Consequences

### Positive

1. **Compliance**: Full alignment with engineering handbook requirements
2. **Developer Velocity**: Faster development with Python's simplicity
3. **Maintainability**: Cleaner code with type hints and Pydantic
4. **Documentation**: Automatic OpenAPI spec generation
5. **Async Performance**: Native async support without goroutine complexity

### Negative

1. **Migration Effort**: Significant time investment for complete rewrite
2. **Performance**: Slightly lower throughput than Go (acceptable for MVP)
3. **Tooling**: Need to establish Python-specific tooling (uv, pytest, etc.)
4. **Team Learning**: Team needs to be proficient with Python ecosystem

### Ongoing Considerations

1. **Python Version**: Pin to Python 3.14 for async improvements
2. **Dependency Management**: Use `uv` for fast, reproducible builds
3. **Testing**: Comprehensive pytest suite for all services
4. **Monitoring**: Add structured logging and metrics

---

## Implementation Checklist

- [x] Initialize jaryan-api Python project with uv
- [x] Initialize jaryan-bot Python project with uv
- [x] Initialize jaryan-sources Python project with uv
- [x] Initialize jaryan-alerts Python project with uv
- [x] Setup PostgreSQL schema-per-service migrations
- [x] Migrate authentication middleware
- [x] Migrate job search endpoints
- [x] Migrate alert endpoints
- [x] Migrate tracker endpoints
- [x] Migrate source management endpoints
- [x] Implement RFC 9457 error handling
- [x] Implement multilingual (fa/en) error messages

---

## Alternatives Considered

### Alternative 1: Keep Go Implementation

**Pros**:
- No migration effort
- Better raw performance
- Existing codebase works

**Cons**:
- Violates engineering handbook
- Team has less Python expertise than Go
- Would require keeping two implementations temporarily

**Decision**: Rejected due to compliance violation

### Alternative 2: Hybrid Approach (Go for some services)

**Pros**:
- Keep Go for high-throughput services
- Use Python for feature-rich services

**Cons**:
- Increased complexity with two languages
- Inconsistent architecture
- More difficult to maintain

**Decision**: Rejected in favor of consistent stack

### Alternative 3: Use another language (Rust/Node.js)

**Pros**:
- Potentially better performance
- Modern language features

**Cons**:
- New language learning curve
- Less team experience
- Not aligned with engineering handbook

**Decision**: Rejected as not aligned with requirements

---

## References

- [Engineering Handbook §6 - Backend Services](../engineering-handbook.md#backend-services)
- [Python 3.14 Release Notes](https://docs.python.org/3/whatsnew/3.14.html)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Pydantic v2 Documentation](https://docs.pydantic.dev/latest/)
- [RFC 9457 - Problem Details for APIs](https://datatracker.ietf.org/doc/html/rfc9457)