# Decisions draft

- Keep the product switcher as a simple link between two JSON-backed pages so it works without a cart, framework, or build tool.
- Use a fixed `?now=` date for repeatable previews. Live timers apply to the real clock; simulated previews stay fixed and are clearly labeled.
- Part B retrieval: use top 3 (better expected-answer coverage while staying small), no lexical score cutoff (a zero-match question receives no arbitrary entries), and always pin the health-safety KB item for health/medicine questions.
- Part B order routing: bypass only plain order-status questions with a fixed order-number handoff. Keep angry order messages on the LLM route for empathy; this spends tokens but lets the answer acknowledge frustration. User selected this trade-off.

