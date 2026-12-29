# Issue AI-001: SAI-01 + SAI-02: No LiteLLM client; embeddings are a 4D keyword mock

## Metadata
- **Issue ID**: AI-001 (SAI-01, SAI-02)
- **Severity**: Critical
- **Category**: Shared AI Architecture & Anti-Patterns
- **Component**: `services/jaryan-normalizer/app/pipeline/deduplicator.py`
- **Applicable Standards**:
  - `docs/rules/shared-ai-architecture.md §1` (Direct LiteLLM OpenAI-compatible client)
  - `docs/rules/shared-ai-architecture.md §4` (Client Conventions: LITELLM_BASE_URL, LITELLM_API_KEY, aliases)
  - `docs/rules/shared-ai-architecture.md §8` (Anti-patterns SAI-01, SAI-02)
  - `specs/001-jaryan-mvp/plan.md Track 7` (AI & Persian NLP Pipeline)

---

## 1. Description & Code Evidence

The Jaryan service does not instantiate an OpenAI-compatible client configured with `LITELLM_BASE_URL` and `LITELLM_API_KEY`. 

Instead, in `services/jaryan-normalizer/app/pipeline/deduplicator.py` (lines 103–142), semantic embedding generation is completely stubbed with a toy in-memory simulator producing hardcoded 4-dimensional mock vectors:

```python
# services/jaryan-normalizer/app/pipeline/deduplicator.py:103-142
class EmbeddingSimulator:
    """
    Simplified embedding-based similarity detector.

    For MVP, uses keyword-based similarity since full embeddings
    require external models.
    """

    def __init__(self):
        # Predefined skill embeddings (simplified)
        self.skill_vectors = {
            "python": [1.0, 0.0, 0.0, 0.0],
            "java": [0.0, 1.0, 0.0, 0.0],
            "javascript": [0.0, 0.0, 1.0, 0.0],
            "react": [0.0, 0.0, 0.5, 0.5],
            "node": [0.0, 0.0, 0.5, 0.5],
            "django": [0.5, 0.0, 0.0, 0.5],
            "flask": [0.5, 0.0, 0.0, 0.5],
        }

    def embed_title(self, title: str) -> List[float]:
        """Create simple embedding for job title"""
        title_lower = title.lower()
        embedding = [0.0] * 4
        for skill, vector in self.skill_vectors.items():
            if skill in title_lower:
                for i in range(len(embedding)):
                    embedding[i] += vector[i]
        norm = sum(x**2 for x in embedding) ** 0.5
        if norm > 0:
            embedding = [x / norm for x in embedding]
        return embedding
```

The service neither consumes `LITELLM_BASE_URL` nor calls the standard LiteLLM `embed-default` alias, violating both **SAI-01** (client missing standard virtual key configuration) and **SAI-02** (failure to invoke canonical aliases).

---

## 2. Impact & Risk Analysis

1. **Failure of Semantic Deduplication**: Any real Persian job ad (e.g. "برنامه‌نویس ارشد پایتون و جنگو") that does not match ASCII lowercase English substrings produces an all-zero vector `[0.0, 0.0, 0.0, 0.0]`.
2. **Qdrant Storage Incompatibility**: Vector storage expects dense semantic embeddings; inserting mock 4D arrays breaks similarity clustering and results in dimension errors.
3. **Architectural Non-Compliance**: The service operates in a disconnected silo rather than leveraging the unified LiteLLM gateway.

---

## 3. Expected Architecture per `shared-ai-architecture.md`

`jaryan-normalizer` must instantiate an OpenAI-compatible client (`openai.AsyncOpenAI` or `httpx.AsyncClient`) initialized from `LITELLM_BASE_URL` and `LITELLM_API_KEY`:

```python
from openai import AsyncOpenAI
import os

client = AsyncOpenAI(
    base_url=os.environ["LITELLM_BASE_URL"],
    api_key=os.environ["LITELLM_API_KEY"],
    timeout=float(os.getenv("LITELLM_TIMEOUT_SECONDS", "8.0")),
    max_retries=int(os.getenv("LITELLM_MAX_RETRIES", "3")),
)

async def embed_job_text(text: str) -> list[float]:
    response = await client.embeddings.create(
        model="embed-default",  # Canonical alias per Decision Log D3
        input=text
    )
    return response.data[0].embedding
```

---

## 4. Remediation Steps

1. **Instantiate OpenAI-Compatible Client**: Wire `AsyncOpenAI` in `jaryan-normalizer` using `LITELLM_BASE_URL` and `LITELLM_API_KEY`.
2. **Call `embed-default` Alias**: Update `Deduplicator` to call the `embed-default` alias (per Decision Log D3) instead of `EmbeddingSimulator`.
3. **Remove `EmbeddingSimulator`**: Eliminate the mock 4D keyword simulator from `services/jaryan-normalizer/app/pipeline/deduplicator.py`.
4. **Honour `AI_SIMPLE_FALLBACK`**: If LiteLLM fails after retries, gracefully fall back to title + company hash equality matching (SAI-04).
