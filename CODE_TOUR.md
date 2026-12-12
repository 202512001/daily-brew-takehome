# Code tour for a fresher

## Part B: Brew Buddy

Run all commands after `cd part-b`. Python 3.10+ and its standard library are enough.

### Files

- `baseline.py`: starter baseline. Loads every sorted KB text into the original prompt, calls one selected REST provider, returns text, usage tokens, and measured latency, then writes `results_baseline.json`.
- `run_eval.py`: runs baseline, retrieval-only, mine (retrieval plus order bypass), or the three one-repeat ablations. Main results stay in `results_baseline.json` / `results_mine.json`; ablations use separate `results_ablation_*.json` files so their one-repeat numbers cannot overwrite the main three-repeat comparison. Writes raw result JSON even when a run is `NOT RUN`.
- `chat.py`: interactive demo; flags show retrieved entries, usage fields, and paid-rate answer estimates. Baseline input in its cost comparison is a labeled character-count estimate, not a second API call.
- `kb/kb-*.json`: exactly three keys per record; the first five match the assignment. `src/aliases.json` holds separate English/Hinglish search expansions.
- `src/kb.py`: validates and formats KB files; keeps baseline content sorted.
- `src/retrieval.py`: simple BM25 implementation, alias expansion, pinned medical safety entry, and recall@k.
- `src/routing.py`: catches plain English/Hinglish order status. It deliberately excludes angry messages so the model can answer empathetically.
- `src/assistant.py`: substitutes only retrieved KB text into the baseline prompt; also provides normalized in-memory cache behavior.
- `src/providers.py`: urllib REST adapters for Gemini, Groq, and Ollama; usage extraction, labelled estimate fallback, request throttling, retries, timeout, and call budget.
- `src/settings.py`: reads `.env` without printing its values.
- `src/regions.py`: overlays regional KB text patches by entry ID on the shared base KB.
- `src/evaluation.py`: runs configurable repeats, records answer variation, retries, per-answer usage, bypasses, and cache statistics.
- `src/metrics.py` and `src/report.py`: compute formulas and format official non-mock metrics.
- `eval/questions.txt`, `expected.md`, `expected_kb.json`: exactly 15 headline questions, human answer criteria, and expected retrieval IDs.
- `eval/extra_questions.txt`: injection, Arabic, and near-duplicate cache cases, excluded from the headline.
- `results_*.json`: raw per-question/repeat output and measurements. `results_ablation_*.json` keeps one-repeat ablations separate from the main three-repeat baseline/mine files; `NOT RUN` records unavailable providers without fabricated answers.
- `eval/report.html`: generated standalone report with inline SVG/CSS and no network dependencies. `eval/scoring_sheet.csv` and ignored `eval/.scoring_key.json` appear only after complete real baseline/mine runs.
- `scripts/make_scoring_sheet.py`, `scripts/tally.py`: randomize two versions with labels only, then unblind manual good/bad scores. The key file is ignored by Git.
- `scripts/generate_report.py`: updates only marked README blocks and writes static inline SVG/CSS `eval/report.html`.
- `config/pricing.json`, `config/regions.json`: dated published-price inputs and illustrative-only UAE expansion shape.
- `.env.example`: placeholders only. Keep `.env` and scoring key local.
- `tests/test_core.py`: offline checks for parsing, BM25, aliases, health pins, routing, cost, report refusal, scoring-sheet blindness, starter prompt, and secret scan.
- `tests/mock_provider.py`: deterministic fake responses used only in offline tests; the test writes its mock fixture under a temporary `mock-results/` directory.

### Ten likely interview questions

1. **Why BM25?** It is a readable lexical ranker that can run locally without a vector database or embedding calls.
2. **Why top 3?** It is a compromise between context reduction and the expected KB IDs; recall@3 is measured separately.
3. **How do Hinglish queries work?** Explicit aliases expand common phrases into English search terms and can pin known KB IDs.
4. **How is medical safety enforced?** Health terms always add `kb-003`, within the top-three context budget.
5. **Why bypass order status?** The KB requires an order number and support handoff, so the fixed message avoids a model call.
6. **Why not bypass angry customers?** User selected empathy over zero-token savings for angry requests; it costs tokens and quality still needs hand scoring.
7. **Why include both all-answer and LLM-only averages?** The headline includes zero-token bypasses, while the second view makes model-only costs visible.
8. **How are usage figures obtained?** Read provider usage fields; if missing, record a character-based estimate with `usage_source=estimate`.
9. **How do you prevent unblinded scoring?** The CSV has Answer 1/Answer 2 labels; the mapping lives in an ignored separate key file.
10. **Why are good-answer scores not filled?** Model evaluations are complete, but quality scores must come from the candidate's blind manual review; the report leaves them `NOT SCORED` until then.

## Files

- `AGENTS.md`: project purpose, structure, conventions, and commands for future coding tools.
- `.gitignore`: excludes local machine files, secrets, and generated test output.
- `part-a/package.json`: tells Node to treat the small browser modules as ES modules; it adds no dependencies or build command.
- `README.md`: run steps, checks, and next steps.
- `AI_NOTES.md`, `ai-notes-draft.md`: honest AI-mistake tracking; no fake session logs are included.
- `decisions-draft.md`: records small design choices made while building.
- `RELEASE.md`: preview, QA, publish, rollback, and monitoring plan.
- `SHOPIFY_NOTES.md`: maps this prototype to Shopify sections and metafields.
- `ai-logs/`: empty location for the user's real exported session logs.
- `part-a/index.html`: semantic page skeleton. Product text is inserted at runtime; a tiny inline protocol check shows the local-server help before a browser blocks the ES module on `file://`.
- `part-a/src/styles.css`: theme-token palette, responsive product layout, cards, motion, focus, and touch styles. It deliberately keeps the page light.
- `part-a/src/validate.js`: checks product data shape, the six theme colors, brand phrases, product-specific bottle/purchase labels, and safe values.
- `part-a/src/price.js`: calculates savings, formatted money, and offer prices.
- `part-a/src/reviews.js`: calculates average rating and star counts.
- `part-a/src/banner.js`: selects and schedules offers, persists dismissal, copies codes, and formats countdowns.
- `part-a/src/render.js`: loads a product by slug, creates the page with DOM APIs, handles fallback states, adds progressive motion, and emits JSON-LD.
- `part-a/data/products/*.json`: product content, theme colors, marquee phrases, bottle label, and purchase-unit labels.
- `part-a/data/offers.json`: active, expired, and future offer examples.
- `part-a/scripts/validate-products.mjs`: validates every product JSON file in one command.
- `part-a/tests/*.test.mjs`: Node built-in tests for content, calculations, escaping, and offer boundaries.
- `part-a/screenshots/before-redesign/`: original visual reference captures.
- `part-a/screenshots/after-redesign/`: final captures for both products and offer states, plus two saved review passes.

## Functions and why they exist

- `validateProduct(product)`: returns validation errors so bad content is caught before display.
- `escapeHtml(value)`: encodes markup characters for a safe JSON-LD string. Visible UI text uses `textContent`/text nodes instead.
- `formatMoney(amount, currency)`: formats rupees with the Indian grouping convention.
- `calculateSavings(price)`: derives savings and percentage from current price and MRP.
- `calculateOfferPrice(price, offer)`: estimates a discounted amount or per-pack price for supported offer types.
- `summarizeReviews(reviews)`: calculates average and the count for each star rating.
- `getActiveOffer(offers, now, productSlug)`: pure date/product/priority selection, easy to test without a browser.
- `readDismissed(id)` and `markDismissed(id)`: remember a dismissed offer while safely handling disabled browser storage.
- `scheduleNextBoundary(offers, now, onChange)`: schedules a banner refresh at the next start/end time and clamps long timers.
- `countdownText(endsAt, now)`: returns a countdown only when fewer than 48 hours remain.
- `renderBanner(...)`: creates the accessible offer banner and schedules the next live date change.
- `element(tag, className, text)`: creates a regular DOM element and sets visible copy with `textContent`.
- `svgNode(tag, attributes, text)`: creates inline SVG elements without HTML strings.
- `wrapLabel(text)`: wraps a product name into readable label lines.
- `makeBottleSvg(slide, product, index)`: draws the tinted bottle, liquid, label, highlights, bubbles, shadow, and grain.
- Product JSON fields `bottleLabel`, `purchaseLabel`, and `purchaseUnit` supply the bottle volume text, purchase summary, and per-unit offer wording for each product.
- `makeDetailSvg(kind, product, title)`: draws the supporting coffee-bean and pour illustrations.
- `makeGallerySlide(slide, index, product)`: builds one accessible, swipeable gallery slide.
- `makeBenefitIcon(index, accent)`: draws a thin-line SVG icon for each benefit card.
- `makeMarquee(phrases)`: repeats product phrases for the moving brand strip; reduced motion shows a static wrapped list.
- `renderReviews(reviews, target, theme)`: calculates rating bars and builds review cards with initials avatars; it only shows a verified badge when JSON says `verified: true`.
- `renderStructuredData(product, summary, offers, now)`: adds Product/Offer/AggregateRating JSON-LD.
- `renderSwitcher(activeSlug, product)`: links to the two examples and includes a newly requested product when opened by slug.
- `makeQuantityControl(onChange)`: creates the UI-only plus/minus control shared by the purchase panel and sticky bar.
- `addRevealEnhancement(container)`: adds small scroll-entry motion only when supported and motion is allowed; it never hides content.
- `renderPage(product, offers)`: assembles the hero, benefit cards, marquee, serving timeline, FAQs, reviews, and purchase controls.
- `start()`: checks the product slug, fetches and validates JSON, and shows the existing friendly fallback if loading fails.
- `escapeHtml(value)`: a small encoding helper covered by the safety test; runtime UI text uses `textContent`, and JSON-LD separately escapes `<` before insertion.
- `contrastRatio(foreground, background)`: test helper that calculates WCAG relative luminance and checks each palette text/accent against its surfaces.

## Ten likely interview questions

1. **Why use JSON?** It separates product content from the reusable page template.
2. **Why does `file://` fail?** Browsers restrict local file fetches; a tiny local HTTP server provides a same-origin URL.
3. **How is the discount kept honest?** Both rupee savings and percentage are calculated from current price and MRP.
4. **Why avoid `innerHTML`?** Product data is text and should not become executable markup.
5. **How are offer edges handled?** Start is inclusive, end is exclusive, matching the interval `[startsAt, endsAt)`.
6. **How does an offer update without refresh?** A timer schedules a re-check at the next start/end boundary.
7. **Why have a validator script?** New product files can be checked before they reach the browser.
8. **Why keep cart as a demo?** The assignment asks for UI only; a real cart needs a store integration and agreed behavior.
9. **How do reviews get summarized?** Average and star counts are derived directly from the six review records.
10. **How would this move to Shopify?** Use a product template/section and metafields or metaobjects, with Shopify's product object as price source.

