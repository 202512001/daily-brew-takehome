# Project context

This repository contains Part A of a take-home assignment: a dependency-free product page prototype, and Part B's Brew Buddy assistant in `/part-b`.

## Part B: Brew Buddy

- Keep Part B self-contained under `/part-b`; run it after `cd part-b` using Python 3.10+ and the standard library only. No packages, SDKs, build tools, or network calls except explicit provider requests.
- The JSON files in `part-b/kb/` contain exactly `id`, `topic`, and `text`. Search aliases belong in `part-b/src/aliases.json`, never in KB records. Keep the supplied first five KB entries exact; keep decaf, vegan, and store-location facts out because they are unknown.
- `baseline.py` is the whole-KB baseline. The improved assistant imports its unchanged system prompt. Keep baseline and mine on the same provider/model, temperature 0, and output-token limit; use provider-reported usage and clearly label estimates.
- `.env` is local and ignored. Never ask for or print a key; commit `.env.example` only. Use provider free tiers or local Ollama. Do not use paid keys or let mock data reach official results.
- Run `python -m unittest`, `python run_eval.py --version ablation`, and `python scripts/generate_report.py` from `part-b`. The first run uses one repeat per ablation; main comparisons default to `REPEATS=3`.
- Preserve raw run JSON. Never infer hand scores; only manually completed scoring sheets count. Keep extra/cache questions out of the 15-question headline. Keep `NOT RUN` honest when no provider can be reached.
- Apply `MAX_CALLS`, requests-per-minute throttling, timeout, and bounded 429/5xx backoff. `--yes` is required to exceed the configured call budget.
- The UAE region values are illustrative placeholders only; do not present them as launch facts.

## Structure and conventions

- Keep Part A in `/part-a`; use plain HTML, CSS, JavaScript ES modules, and JSON.
- Product copy and merchandising data belong in `/part-a/data/products/*.json`; offer schedules belong in `/part-a/data/offers.json`.
- Render JSON as text with DOM APIs. Never use `innerHTML` with product or offer data.
- Keep functions small and use native browser APIs. No frameworks, build step, runtime network calls, external assets, or dependencies.
- Keep content factual within the supplied assignment knowledge base; do not make medical claims.
- Do not add secrets or fake AI logs. Record only real AI mistakes in `ai-notes-draft.md`.

## Run and verify

From `/part-a`, run `python3 -m http.server`, then open `http://localhost:8000`. Run checks from the repository root with `node --test part-a/tests/*.test.mjs` and `node part-a/scripts/validate-products.mjs`.

## Do not

- Add a cart backend, account flow, analytics, third-party API, or paid service.
- Claim browser or visual checks that were not performed.
- Change the product template to accommodate a single product; use the JSON data and theme fields.
- Create AI session logs; the user will export those separately.
