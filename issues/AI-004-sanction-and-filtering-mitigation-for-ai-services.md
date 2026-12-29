# Issue AI-004: SAI-04: No AI simple-mode fallback for LiteLLM outage

## Metadata
- **Issue ID**: AI-004 (SAI-04)
- **Severity**: High
- **Category**: Resilience & Anti-Patterns
- **Component**: Cross-Service AI Call Sites (`jaryan-normalizer`, `jaryan-bot`)
- **Applicable Standards**:
  - `docs/rules/shared-ai-architecture.md §4` (Rule 4: Mandatory Fallback Path for Every Call Site)
  - `docs/rules/shared-ai-architecture.md §5` (LITELLM_TIMEOUT_SECONDS, AI_SIMPLE_FALLBACK)
  - `docs/rules/shared-ai-architecture.md §8` (Anti-pattern SAI-04: Service lacks fallback logic)

---

## 1. Description & Code Evidence

Under the Resana Shared AI Architecture (`shared-ai-architecture.md`), network egress, model routing, and upstream provider resilience are handled centrally by the **LiteLLM / 9router** substrate (tracked under Decision Log D2). 

Each individual service is strictly responsible for:
1. Wiring and respecting `LITELLM_TIMEOUT_SECONDS` on client instances.
2. Honoring `AI_SIMPLE_FALLBACK=true` when the AI gateway is unavailable or timing out.
3. Providing a clear, deterministic non-AI execution path.

In Jaryan's current codebase:
- `services/jaryan-normalizer` does not read or respect `LITELLM_TIMEOUT_SECONDS` or `AI_SIMPLE_FALLBACK`.
- There is no formal fallback circuit breaker in the ingestion pipeline: if an AI call fails, the entire pipeline crashes or hangs instead of switching to simple mode.
- The non-AI path is not codified or tested as an explicit fallback state.

Any failure to wire timeouts, honor `AI_SIMPLE_FALLBACK`, or provide a graceful non-AI path constitutes anti-pattern **SAI-04**.

---

## 2. Impact & Risk Analysis

1. **Pipeline Blocking During Network Outages**: If the LiteLLM gateway experiences latency spikes or network partitions, ingestion workers will hang indefinitely, leading to massive Kafka consumer lag and stalled job indexing.
2. **Brittle User Experience**: Telegram and Bale bots will fail to respond to users if LiteLLM is momentarily unreachable, rather than falling back to deterministic regex matching.
3. **Breach of Anti-Pattern SAI-04**: Failing to implement client-side timeout guards and simple-mode degradation directly violates core resilience standards.

---

## 3. Expected Architecture per `shared-ai-architecture.md`

Every AI call site in Jaryan must be wrapped in a fallback block that checks `AI_SIMPLE_FALLBACK`:

```python
import os
import logging
from openai import AsyncOpenAI, APITimeoutError, APIConnectionError

logger = logging.getLogger(__name__)

SIMPLE_FALLBACK = os.getenv("AI_SIMPLE_FALLBACK", "true").lower() == "true"

async def evaluate_scam(job_text: str) -> dict:
    if not SIMPLE_FALLBACK:
        try:
            return await call_litellm_scam_model(job_text)
        except (APITimeoutError, APIConnectionError) as exc:
            logger.warning("LiteLLM unavailable, falling back to simple mode: %s", exc)
    
    # Simple-mode fallback path:
    return run_regex_scam_heuristics(job_text)
```

The documented non-AI simple-mode path for Jaryan:
- **Scam detection**: Fall back to the 18 deterministic regex patterns in `scam_detection.py`.
- **Deduplication**: Fall back to canonical URL matching and exact normalized title + company hash equality (skip vector clustering).
- **Bot NLU**: Fall back to exact regex command matching in `parser.py`.

---

## 4. Remediation Steps

1. **Wire Environment Variables**: Load `LITELLM_TIMEOUT_SECONDS` (default `8.0`), `LITELLM_MAX_RETRIES` (default `3`), and `AI_SIMPLE_FALLBACK` (default `true`) into application settings.
2. **Implement Fallback Handlers**: Wrap all AI invocation points in `jaryan-normalizer` and `jaryan-bot` with catch blocks for connection and timeout errors, immediately degrading to the non-AI path when `AI_SIMPLE_FALLBACK=true`.
3. **Add Fallback Test Suite**: Write unit tests asserting that when `AI_SIMPLE_FALLBACK=true` and LiteLLM is unreachable, the pipeline completes successfully via the heuristic path without raising unhandled exceptions.
