# Issue BE-002: Deprecated `utcnow()` and Pydantic V1 `@validator` Usages

## Metadata
- **Issue ID**: BE-002
- **Severity**: Medium
- **Category**: Code Quality & Future Compatibility
- **Component**: `jaryan-sources`, `jaryan-api`, `jaryan-normalizer`
- **Applicable Standards**:
  - `docs/rules/engineering-handbook.md §3` (Python 3.14, Pydantic 2.13)
  - `docs/rules/engineering-handbook.md §6.11` (Code Quality & Modern Standards)

---

## 1. Description & Code Evidence

During test execution on Python 3.14, over 65 deprecation warnings are emitted across services:

### Deprecation A: `datetime.datetime.utcnow()`
In Python 3.12+, `datetime.utcnow()` and `datetime.utcfromtimestamp()` are formally deprecated and scheduled for complete removal in Python 3.16. Naive UTC datetimes cause subtle comparison bugs when mixed with timezone-aware datetimes.
- `services/jaryan-sources/app/handlers/claims.py:184, 185, 196, 289, 323, 331`
- `services/jaryan-sources/app/handlers/optout.py:139, 196`
- `services/jaryan-sources/app/storage/s3.py:89, 117, 122, 125`
- `services/jaryan-api/app/background/reminders.py:75, 131, 154`
- `services/jaryan-normalizer/app/pipeline/outbox.py:69, 75, 101`

### Deprecation B: Pydantic V1 `@validator`
Pydantic V1 style `@validator` is deprecated in Pydantic V2 and emits:
`PydanticDeprecatedSince20: Pydantic V1 style @validator validators are deprecated. You should migrate to Pydantic V2 style @field_validator.`
- `services/jaryan-api/app/handlers/review.py:46`

---

## 2. Impact & Risk Analysis

1. **Future Python 3.16 Fatal Incompatibility**: When the runtime updates to Python 3.16, all instances of `datetime.utcnow()` will raise an `AttributeError`, crashing the crawler, outbox relay, and reminders worker.
2. **Timezone Offset Bugs**: Naive datetimes cause silent errors when computing quiet hours in Iran Standard Time (`Asia/Tehran` / `+03:30`).

---

## 3. Expected Code per Handbook

```python
# Modern Python 3.14 timezone-aware standard:
from datetime import datetime, UTC

# Replace datetime.utcnow() with:
now = datetime.now(UTC)

# Replace Pydantic @validator with:
from pydantic import field_validator

@field_validator('escalation_notes')
@classmethod
def validate_escalation(cls, v: str) -> str:
    ...
```

---

## 4. Remediation Steps

1. **Batch Replace Datetime Calls**: Refactor all occurrences of `datetime.utcnow()` to `datetime.now(UTC)`.
2. **Upgrade Pydantic Decorators**: Replace `@validator` with `@field_validator` across all schemas.
3. **Configure Filterwarnings**: In `pyproject.toml`, enable `filterwarnings = ["error"]` per Handbook §6.3 to prevent future deprecated code from merging.
