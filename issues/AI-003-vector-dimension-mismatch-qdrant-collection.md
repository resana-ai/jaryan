# Issue AI-003: Vector Dimension Mismatch: Qdrant 384D vs Extractor 4D

> **Architecture Note**: Final vector dimension depends on Decision Log D1 (`embed-default` alias output configured in LiteLLM / 9router per `shared-ai-architecture.md` §7). When D1 is finalized, Qdrant collection configuration and embedding generation must match that exact dimension.

## Metadata
- **Issue ID**: AI-003
- **Severity**: Critical
- **Category**: Vector Storage & Embedding Pipeline
- **Component**: `services/jaryan-normalizer/app/pipeline/vector_init.py` & `deduplicator.py`
- **Applicable Standards**:
  - `docs/rules/shared-ai-architecture.md §4` (LiteLLM aliases: embed-default)
  - `docs/rules/shared-ai-architecture.md §7` (Decision Log D1: model sizes & alias mappings)
  - `specs/001-jaryan-mvp/plan.md Track 7` (AI & Persian NLP Pipeline)

---

## 1. Description & Code Evidence

There is a hard incompatibility between the vector storage definition and the vector generation code:

### Evidence A: Qdrant Collection Initialization (`vector_init.py`)
```python
# services/jaryan-normalizer/app/pipeline/vector_init.py:12-16
client.create_collection(
    collection_name=collection_name,
    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
)
```
The Qdrant collection `jaryan_jobs` strictly expects vectors of dimension **384**.

### Evidence B: Embedding Simulator Output (`deduplicator.py`)
```python
# services/jaryan-normalizer/app/pipeline/deduplicator.py:128
embedding = [0.0] * 4  # Produces 4-dimensional vectors!
```
The mock vector generator produces arrays of length **4**.

---

## 2. Impact & Risk Analysis

1. **Immediate Crash on Vector Upsert**: If the normalizer attempts to index a processed job into Qdrant using the output of `deduplicator.embed_title()`, Qdrant rejects the payload with an unhandled 400 Bad Request:
   `"Wrong input: Vector dimension error: expected 384, got 4"`
2. **Crash on Similarity Search**: Attempting to query Qdrant for deduplication clusters with a 4D vector raises `RpcError / ResponseHandlingException`.
3. **Pipeline Stoppage**: The Kafka ingestion consumer will fail permanently or dead-letter every incoming job posting.

---

## 3. Expected Architecture per `shared-ai-architecture.md`

1. The service must call LiteLLM with `model="embed-default"`.
2. The Qdrant collection vector size must match the output dimension of the `embed-default` alias configured in LiteLLM (pending finalization under Decision Log D1).
3. Metric: Cosine similarity (`Distance.COSINE`).

---

## 4. Remediation Steps

1. **Adopt LiteLLM `embed-default`**: Replace `EmbeddingSimulator` with LiteLLM's `embed-default` embedding endpoint.
2. **Align Qdrant Collection Configuration**: Once Decision Log D1 confirms the embedding dimension of `embed-default` (e.g. 384 for MiniLM/BGE-small, or 1024 for BGE-M3), update `vector_init.py` to match that exact size.
3. **Add Automated Dimension Assertion**: Implement an automated test verifying `len(await embed_job(text)) == QDRANT_VECTOR_DIM`.
