# Issue AI-002: Scam Detection & NLU Parsing Limited to Static Heuristics

> **Architecture Note**: This is a per-service AI gap (prompts and agent logic are per-service per `shared-ai-architecture.md` §3), not a Core gap. Each service independently owns its prompts, agent logic, and task-specific classification models.

## Metadata
- **Issue ID**: AI-002
- **Severity**: High
- **Category**: Per-Service AI Architecture & Agent Logic
- **Component**: `services/jaryan-normalizer/app/pipeline/scam_detection.py`, `services/jaryan-bot/app/nlu/parser.py`
- **Applicable Standards**:
  - `docs/rules/shared-ai-architecture.md §1` (Services own their AI lifecycle)
  - `docs/rules/shared-ai-architecture.md §3` (Per-service ownership of prompts & agent logic)
  - `specs/001-jaryan-mvp/spec.md User Story 5` (Operator Reviews Borderline Scam Listings)
  - `specs/001-jaryan-mvp/plan.md Track 7` (AI & Persian NLP Pipeline)

---

## 1. Description & Code Evidence

### Scam Detection Limitation
In `services/jaryan-normalizer/app/pipeline/scam_detection.py` (lines 28–57), scam detection is implemented using only 18 compiled regular expressions:
- Upfront fees: `پرداخت\s*هزینه\s*اولیه`
- Pyramid claims: `درآمد\s*میلیونی\s*تضمینی`
- Telegram only: `ارتباط\s*(فقط|تنها)...`

No machine learning classification model or LiteLLM inference call is invoked for borderline postings.

### Bot NLU Parsing Limitation
In `services/jaryan-bot/app/nlu/parser.py` (lines 40–83), natural language understanding is implemented using static dictionary regex lookups:
```python
# services/jaryan-bot/app/nlu/parser.py:40-83
self.persian_patterns = {
    "start": [r"^/start", r"^شروع", r"^سلام"],
    "help": [r"^/help", r"^راهنما", r"^کمک"],
    "search": [r"^/search\s+(.+)", r"^جستجو\s+(.+)", r"(.+)\s+روزکاری"],
    "alert": [r"^/alert\s+(.+)", r"^هشدار\s+(.+)", r"(.+)\s+اخطار"],
    ...
}
```

---

## 2. Impact & Risk Analysis

1. **High False Negative Rate for Scams**: Real-world fraudulent job listings rarely use exact, predictable phrases like `"پرداخت هزینه اولیه"`. Scammers use euphemisms, zero-width non-joiner manipulation (e.g. `هـزینـه`), or image-based flyers. Pure regex patterns fail to detect sophisticated fraud.
2. **High False Positive Rate for Legitimate Jobs**: Legitimate freelance jobs that offer `"کار در منزل"` or legitimate tech jobs with Telegram support channels are frequently misclassified as scams or borderline listings.
3. **Conversational Bot Failure**: Users typing natural sentences like:
   `"سلام، من دنبال کار برنامه‌نویسی ری‌اکت در اصفهان با حقوق بالای ۳۰ میلیون تومان هستم"`
   fail to trigger the search route because it does not begin with `"جستجو"` or `"/search"`.

---

## 3. Expected Architecture per `shared-ai-architecture.md`

Under `shared-ai-architecture.md` §3, Jaryan is responsible for implementing its own agent logic and calling the shared LiteLLM gateway:

1. **Hybrid Scam Evaluator**:
   - Level 1: Fast regex heuristics (filtering obvious violations in < 2ms).
   - Level 2: For listings with borderline score (0.4–0.7), call LiteLLM using alias `chat-fast` or `classify` to evaluate fraud signals with structured reasoning.
   - Output: `scam_probability: float`, `reasoning: str`, and `identified_red_flags: list[str]`.
2. **Conversational NLU Intent Parser for Bots**:
   - `jaryan-bot` should call LiteLLM (`chat-fast`) to extract structured parameters (`role`, `city`, `seniority`, `min_salary`, `remote`) from free-form user messages across Telegram and Bale when regex matches fail.

---

## 4. Remediation Steps

1. **Wire Level-2 AI Verification**: Update `ScamDetector.process()` in `services/jaryan-normalizer/app/pipeline/scam_detection.py` to invoke LiteLLM (`chat-fast`) for listings scoring between 0.35 and 0.70.
2. **Integrate Structured Extraction in Bot**: Update `services/jaryan-bot/app/nlu/parser.py` to route unrecognized conversational queries to LiteLLM for intent & slot extraction.
3. **Persist AI Rationale in Review Queue**: Ensure the operator review queue (`specs/001-jaryan-mvp/spec.md §US5`) displays the AI explanation alongside regex signals.
4. **Preserve Fallback**: Ensure that when `AI_SIMPLE_FALLBACK=true`, the existing regex logic functions independently without throwing exceptions (SAI-04).
