# AI notes

The raw Codex sessions are in `ai-logs/`. They cover two stages: the 9–10 Dec sessions, where an earlier version of the evaluation harness was built, and the 11 Dec sessions, which reworked it into this repo. Each entry below says which stage it comes from and gives a log line number (the line in the `.jsonl` file) so it can be checked.

## Five places the AI got it wrong or did something sub-optimal

1. **Rate-limit sleep inside the latency timer** *(earlier harness; `ai-logs/12/09/rollout-2026-12-09T21-11-05-*.jsonl`, lines 2408–2576)*
   - What the AI did: put the 60-second free-tier pacing wait inside the timed section of `baseline.answer()`, so the wait was counted as model latency.
   - How I caught it: the latency column looked wrong. Baseline Q4, Q7 and Q10 showed 59.97 s, 59.59 s and 60.4 s while every other question took about 0.5–1 s, i.e. every third call. I suspected the sleep was inside the timer and asked the AI to confirm from the code; it did.
   - What I did: moved pacing into the runner, before `answer()` is called, without changing the timing code in `baseline.py`. Each row now stores the provider's `total_time` and `queue_time`. The saved rows had no per-call timing, so the true latency of the three affected questions could not be recovered. I did not edit those numbers. I asked for a `--remeasure-latency` option that re-runs only those three questions and leaves their answers and token counts untouched. I also added a regression test.

2. **Renamed a CLI option but left a stale reference, and committed without running it** *(earlier harness; same log, lines 1707–1761)*
   - What the AI did: changed `--max-calls` into a cap on successful calls plus a separate attempt cap, but left the old `max_calls` name in use. It committed the change without running the script.
   - How I caught it: `run_full_live.py` crashed at line 193 with `AttributeError: 'Namespace' object has no attribute 'max_calls'`.
   - What I did: had the AI fix it and search the whole file for any other leftover use of the old name. I required an offline run with a fake client (no network, no API calls) that gets past argument parsing and the first loop, plus a test for it, before running anything live.

3. **Said the KB matched the assignment character for character, but three entries still had `?` instead of `–` and `°`** *(11 Dec; `ai-logs/12/11/rollout-2026-12-11T15-25-08-*.jsonl` line 228, and `…T20-43-48-*.jsonl` line 14)*
   - What the AI did: after I asked for an exact comparison of kb-001 to kb-005 against the PDF, it reported that they now matched character for character, including `2–6°C`. In the version I later reviewed, kb-001, kb-002 and kb-004 contained literal `?` characters ("2?6?C", "12?16 hours", "1?2 business days"). I did not establish the cause; it is most likely a non-UTF-8 write on Windows.
   - How I caught it: I did not catch this one myself during the build. A review of the submitted zip compared the file bytes against the assignment text and found the `?` characters. I trusted the AI's "verified" report instead of checking the bytes.
   - What I did: had the five files rewritten as UTF-8 and added a unit test that checks the first five KB texts byte for byte and fails if any KB text has a `?` between digits. Because the KB changed, I treated the earlier results as invalid and re-ran baseline, Mine and ablation.

4. **Order-status rule sent a normal shipping question (Q6) to the "can't view order records" handoff** *(11 Dec; `…T20-43-48-*.jsonl`, lines 14 and 260)*
   - What the AI did: wrote `is_order_status()` so that the word "order" plus any of a list of words such as "when", "where" or "not" counted as an order-status request. "When should my order ship, and how long does delivery take?" matched, so Mine answered a shipping-policy question with a support handoff instead of using kb-004. Its tests only covered the cases it expected to match.
   - How I caught it: not during the build. The earlier scores were Baseline 13/15 and Mine 12/15, and I did not look into why Mine was lower. A later review of the results found that Q6 was Mine's only extra miss and traced it to the router. The AI had no way to flag it because nothing in its tests failed.
   - What I did: tightened the rule so that only personal order-status wording (for example "my order", "hasn't arrived", "order nahi aaya", "order status") is handed off, and shipping-policy wording ("how long", "when should", "ship in", "delivery take") always goes to the model. I added tests for Q6, Q10 and Q11 plus extra edge cases (`test_order_bypass_personal_status_and_shipping_policy_edges`). In the re-run only Q10 and Q11 are bypassed. The old 13/12 marks were discarded and the sheet was reset for re-scoring.

5. **256-token output cap cut off answers in both versions** *(11 Dec; `…T15-25-08-*.jsonl` line 36 and `…T20-43-48-*.jsonl` lines 14 and 260)*
   - What the AI did: the harness it built used a 256-token output limit for both versions. I never specified that number in my prompts, and it was never questioned. Q1 (cold brew recipe plus bean storage) and Q7 (BREW15 offer) hit the cap in all three repeats of both versions, and answers ended mid-sentence (for example "…**St"). Q1 was marked bad in both versions for that reason, not because of retrieval or the model.
   - How I caught it: a review of the raw results showed `output_tokens = 256` on exactly those calls, and the stored answers ended mid-word.
   - What I did: made the cap a setting, `MAX_OUTPUT_TOKENS`, with a default of 400 applied identically to baseline and Mine. Each call now records a `truncated` flag, and the results table has a "Truncated answers" column. After the re-run, truncated calls are 0 of 45 for both versions.

## One decision I made against the AI's suggestion

- The AI suggested: to keep fixing retrieval misses with keyword-triggered rules. It had already added one, a filter for cold-brew ratio queries that only fired when the query contained "cold"/"brew" plus "ratio", and alias patches for the hazelnut miss. Another keyword-triggered filter was the next step on the table (`ai-logs/12/09/rollout-2026-12-09T21-11-05-*.jsonl`, lines 1078–1176).
- I chose: not to add another keyword-triggered filter. I asked for the root cause to be fixed with general measures (domain stopwords found by document frequency, extra weight for topic words, synonyms), and for a separate 12-question paraphrase set (3 Hinglish), developed on the first 6 questions and with the last 6 kept unseen until the final measurement, so retrieval accuracy is not measured only on questions I tuned against. I also asked for a README note that retrieval was tuned after seeing eval failures, so accuracy on the 15 is optimistic.
- Why: "cold", "brew", "coffee" and "daily" appear in nearly every KB entry, so they dominate the scores, and a special case for each failing question hides that and only improves the test set. The trade-off is more work and a less flattering number: I get a lower and more honest retrieval accuracy instead of a quick 100% on questions I had already seen.
