# Daily Brew take-home (Part A + Part B)

This repository contains a dependency-free Daily Brew product page (Part A) and Brew Buddy, a standard-library-only Python assistant and evaluation harness (Part B).

## Headline result

| | Baseline | Mine | Change |
|---|---:|---:|---:|
| Tokens per question (input + output) | 918.8 | 384.2 | −58% |
| Estimated cost per 1,000 questions | ₹18.89 | ₹11.38 | −40% |
| Average latency | 0.905 s | 0.666 s | −26% |
| Good answers (my hand scoring, out of 15) | 14 | 15 | +1 |

Cost per 1,000 questions = (avg input tokens × $0.15 + avg output tokens × $0.60) ÷ 1,000,000 × 92.7148 (USD→INR) × 1,000. This is an estimate at Groq's standard rates; my actual spend was ₹0 on the free tier. These numbers are copied from the generated table below.

## For reviewers

- `AI_NOTES.md`: AI mistakes and my decision against the AI
- `ai-logs/`: raw Codex sessions
- `DECISIONS.md`, `CODE_TOUR.md`, `RELEASE.md`

## Results

<!-- BREW_BUDDY_MAIN_TABLE_START -->
| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (Rs) | Avg latency (s) | Truncated answers | Good answers (out of 15) |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 772.3 | 146.5 | 18.89 | 0.905 | 0 | 14 |
| Mine | 239.4 | 144.8 | 11.38 | 0.666 | 0 | 15 |

Scoring: manual scoring by Shruti; blinded A/B sheet; marks given against eval/expected.md.
<!-- BREW_BUDDY_MAIN_TABLE_END -->

The table reports average tokens, estimated cost, latency, truncated answers, and hand scores when present. Run results are generated from raw JSON; do not edit the table by hand.

<!-- BREW_BUDDY_PRICING_NOTE_START -->
Pricing inputs verified on 2026-12-11: openai/gpt-oss-120b at $0.15 input / $0.6 output per million tokens; USD/INR 92.7148. Update when rates change.
<!-- BREW_BUDDY_PRICING_NOTE_END -->

### Ablation

<!-- BREW_BUDDY_ABLATION_TABLE_START -->
| Variant | Avg input tokens | Avg output tokens | Est. Rs / 1,000 | Avg latency (s) | Truncated answers | Good / 15 | Recall@3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 772.3 | 150.9 | 19.13 | 0.898 | 0 | 14 | NOT RUN |
| +retrieval | 285.6 | 159.8 | 12.86 | 0.864 | 0 | not scored | 1.000 |
| +retrieval+bypass | 250.5 | 149.8 | 11.82 | 0.815 | 0 | 15 | 1.000 |
<!-- BREW_BUDDY_ABLATION_TABLE_END -->

<!-- BREW_BUDDY_RECALL_START -->
Retrieval recall@3: **100.0%** against expected KB ids; calculated offline from the 15-question set.
<!-- BREW_BUDDY_RECALL_END -->

<!-- BREW_BUDDY_VARIATION_START -->
Questions with different repeated answers: baseline 9/15; mine 5/15. See raw JSON per-question flags.
<!-- BREW_BUDDY_VARIATION_END -->

<!-- BREW_BUDDY_CACHE_START -->
Extra stress set: 3 hits / 6 lookups (50.0%). Headline 15-question table is unchanged.
<!-- BREW_BUDDY_CACHE_END -->

### LLM-only comparison

<!-- BREW_BUDDY_LLM_ONLY_START -->
| Version | Avg LLM input tokens | Avg LLM output tokens | Avg LLM latency (s) |
|---|---:|---:|---:|
| baseline | 772.3 | 146.5 | 0.905 |
| mine | 276.2 | 167.1 | 0.769 |
<!-- BREW_BUDDY_LLM_ONLY_END -->

<!-- BREW_BUDDY_USAGE_NOTE_START -->
All measured token counts came from the provider usage fields recorded in the raw Groq results.
<!-- BREW_BUDDY_USAGE_NOTE_END -->

<!-- BREW_BUDDY_ANOMALY_START -->
Provider usage anomalies (max/min input tokens across repeats >= 1.5):

- mine, question 4: distinct input_token values 261, 517.

Averages include these values as recorded.
<!-- BREW_BUDDY_ANOMALY_END -->

## Run in 5 minutes

### Part A

1. Open a terminal in `part-a` and run `python -m http.server` (or `python3 -m http.server`).
2. Open `http://localhost:8000`; add `?product=hazelnut-cold-brew` to view the second product.

The page uses native HTML, CSS, JavaScript modules, and local JSON data. Opening `index.html` as a `file://` URL prevents browser JSON fetches.

### Part B

1. In `part-b`, copy `.env.example` to `.env` with `Copy-Item .env.example .env` in PowerShell or `cp .env.example .env` in a POSIX shell. Set `LLM_PROVIDER=groq`, `LLM_MODEL=openai/gpt-oss-120b`, and `GROQ_API_KEY` to your own free Groq key; never commit the key. `python -m unittest` needs no key. Without a key, the committed raw results and `part-b/eval/report.html` still show the recorded results.
#### Web demo (optional)

Terminal 1: `cd part-a; python -m http.server` (http://localhost:8000). Terminal 2: `cd part-b; python web_server.py` (http://localhost:8001).

2. Run `python run_eval.py --version baseline` and `python run_eval.py --version mine`.
3. Run `python scripts/generate_report.py` to refresh this README's generated blocks and `eval/report.html`.
4. Run `python scripts/make_scoring_sheet.py`; hand-score the resulting sheet before tallying it.

The default output cap is `MAX_OUTPUT_TOKENS=400`. Set `REPEATS=3` for comparable repeated runs. Keep provider, model, temperature, output cap, and question order aligned between versions. Raw `results_*.json` files are the source for evaluation numbers.

## Part A: product page

One responsive template renders both products from JSON, including palette, price, FAQs, gallery, and reviews. Product offers and their date schedules also live in JSON. The page has no package install step or runtime network requests.

Run checks from the repository root:

```sh
node --test part-a/tests/*.test.mjs
node part-a/scripts/validate-products.mjs
```

## Part B: Brew Buddy

The baseline sends the whole knowledge base with each question. Mine retrieves up to three relevant entries and hands personal order-status requests to support without an LLM call. The provider adapters use the standard library and record provider usage when available; fallback token estimates are labeled.

### Why I chose retrieval + order bypass

The supplied KB is small but has unrelated topics. BM25 retrieval keeps the relevant entries in context, lowers prompt input, and remains inspectable through retrieved KB ids. The order handoff avoids implying that Brew Buddy can inspect private order records. Angry or complaint messages stay with the assistant so it can respond with empathy.

The earlier Mine run incorrectly treated Q6, the shipping and delivery timing question, as a personal order-status request. The updated router recognizes shipping-policy wording and sends Q6 to the model, while Q10 and Q11 still receive the support handoff. The old run files remain unchanged and record the earlier behavior.

### Findings and limits

The earlier recorded runs used a 256-token cap and some answers reached that cap. The generated results table counts those answers from recorded output usage; new calls record a `truncated` flag using the configured cap or a provider `length` finish reason. Current runs use the 400-token default unless overridden.

The main and ablation raw results contain unexplained per-question input-token differences even where their recorded provider, model, temperature, cap, and question set match. They lack prompt hashes and prompt snapshots, so the cause cannot be established. Rerun baseline, Mine, and ablation together before relying on precise cross-run comparisons.  the scoring sheet is generated with blank marks.

The aliases and pinned ids in `part-b/src/aliases.json` were written after seeing the 15 test questions, so 100% recall@3 was measured on tuned questions and is optimistic. `eval/extra_questions.txt` is a small robustness/cache set, not a held-out accuracy test.

Provider usage anomalies are listed in the generated block above. Prompts are deterministic, yet a few calls report about 2x the input tokens of the same prompt's other repeats. The averages include these values as recorded.

An earlier set of marks (Baseline 13/15, Mine 12/15) was produced by an AI reviewer against eval/expected.md; it was discarded after the router fix, the output-cap change and the KB correction. Current marks are the manual marks named in scores.json.

### Regional configuration

For a Dubai rollout, `part-b/config/regions.json` keeps the shared knowledge base and applies per-country overrides by KB entry id, so regional details can be added without copying the full KB. The UAE values are illustrative placeholders and require confirmed facts and reviewed Arabic before launch.

### Release plan

See [RELEASE.md](RELEASE.md) for the release plan.

## With another week
With another week I would: grow the test set beyond 15 questions, including a held-out paraphrase set written before any tuning, and add an LLM judge next to my hand scoring; compare my keyword retrieval with embedding retrieval on recall and cost; connect the order handoff to a real order lookup; have the Dubai/Arabic wording reviewed by local reviewers; and for Part A, test on real phones and a screen reader, confirm the cart contract, and trial the page in an unpublished Shopify theme.
