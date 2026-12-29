# Issue AI-005: SAI-05: Missing prompts/ eval suite

## Metadata
- **Issue ID**: AI-005 (SAI-05)
- **Severity**: Medium
- **Category**: Per-Service AI Quality & CI/CD
- **Component**: Root `prompts/` and `services/jaryan-normalizer/app/prompts`
- **Applicable Standards**:
  - `docs/rules/shared-ai-architecture.md §1` (Services own their AI lifecycle: prompts, eval suites)
  - `docs/rules/shared-ai-architecture.md §3` (Eval suite is per-service: prompts/, golden.jsonl, eval.py)
  - `docs/rules/shared-ai-architecture.md §8` (Anti-pattern SAI-05: Service missing prompts/ evaluation suite)
  - `docs/rules/engineering-handbook.md §9.8` (AI Eval)

---

## 1. Description & Code Evidence

According to **`shared-ai-architecture.md` §1 & §3**, there is no shared prompt registry or central eval harness; each service independently owns its prompts, evaluation datasets, and CI eval scripts.

Anti-pattern **SAI-05** defines:
> *"Service missing `prompts/` evaluation suite: Add versioned prompt files, `golden.jsonl`, and `eval.py`."*

In the Jaryan repository:
- The root `prompts/` directory does not exist.
- `services/jaryan-normalizer/app/prompts` is an empty package containing only an empty `__init__.py`.
- No `golden.jsonl` benchmark datasets exist for job extraction, canonical title normalization, or scam classification.
- No automated regression evaluation runs during CI.

---

## 2. Impact & Risk Analysis

1. **Unmonitored Model & Prompt Drift**: Changes to prompt templates or model alias targets cannot be evaluated for regressions against ground-truth Persian job postings.
2. **Missing CI Quality Gate**: Pull requests that alter extraction logic or classification parameters risk introducing silent regressions into production without automated verification.
3. **Breach of Anti-Pattern SAI-05**: Directly violates Resana's shared AI standard requiring every service to maintain an independent task-level eval suite.

---

## 3. Expected Architecture per `shared-ai-architecture.md`

Jaryan must maintain a task-level `prompts/` hierarchy directly within its repository:

```text
prompts/
├── job-extract/
│   ├── prompt.md            # Versioned prompt template
│   ├── golden.jsonl         # 100+ annotated synthetic/consented Persian postings
│   └── eval.py              # Evaluates precision, recall, and F1 of extracted fields
└── scam-detect/
    ├── prompt.md            # Versioned prompt for borderline scam evaluation
    ├── golden.jsonl         # 50 verified scams + 50 verified legitimate postings
    └── eval.py              # Evaluates false-positive rate (< 2%) and accuracy (>= 90%)
```

Each `eval.py` must be executable in CI (`uv run python prompts/<task>/eval.py`) and assert that evaluation metrics exceed predefined thresholds before code can be merged to `main`.

---

## 4. Remediation Steps

1. **Create Root `prompts/` Hierarchy**: Scaffold `prompts/job-extract/` and `prompts/scam-detect/`.
2. **Author Versioned Prompts**: Store prompt templates in `prompt.md` files.
3. **Assemble Golden Datasets**: Populate `golden.jsonl` files with labeled test cases.
4. **Implement Task Evaluation Scripts**: Create `eval.py` scripts for each task that invoke LiteLLM (`chat-fast` or `classify`) and compute metrics.
5. **Wire into CI**: Add an `eval` job to `.github/workflows/ci.yml` that runs the eval suite on PRs affecting `prompts/` or AI pipelines.
