"""Formatting for generated README metrics and the static local HTML report."""

import html

from src.metrics import result_metrics


def reject_mock(results):
    for result in results:
        if result and (result.get("provider") == "mock" or "mock-results" in result.get("source_path", "")):
            raise ValueError("Mock provider data is for offline tests only and cannot enter official result tables.")


def assert_comparable(baseline, mine):
    if not baseline or not mine or baseline.get("status") != "COMPLETE" or mine.get("status") != "COMPLETE":
        return
    for field in ("provider", "model", "temperature", "max_output_tokens", "repeats"):
        if baseline.get(field) != mine.get(field):
            raise ValueError(f"Baseline and mine are not comparable: {field} differs.")
    baseline_questions = [row.get("question") for row in baseline.get("questions", [])]
    mine_questions = [row.get("question") for row in mine.get("questions", [])]
    if baseline_questions != mine_questions:
        raise ValueError("Baseline and mine must use the same question set and order.")


def display(value, digits=2):
    if value is None:
        return "NOT RUN"
    if isinstance(value, str):
        return value
    return f"{value:.{digits}f}"


def metrics_table(results, pricing, scores=None):
    reject_mock(results)
    rows = []
    labels = {"baseline": "Baseline", "mine": "Mine", "retrieval": "+retrieval", "cache": "+cache"}
    for result in results:
        label = labels.get(result.get("version"), result.get("version", "Unknown").title()) if result else "Unknown"
        metrics = result_metrics(result, pricing, scores) if result else None
        if metrics is None:
            cells = ["NOT RUN", "NOT RUN", "NOT RUN", "NOT RUN", "NOT RUN", "NOT SCORED"]
        else:
            cells = [
                display(metrics["avg_input_tokens"], 1), display(metrics["avg_output_tokens"], 1),
                display(metrics["cost_per_1000_inr"], 2) if metrics["cost_per_1000_inr"] is not None else "N/A (model mismatch)", display(metrics["avg_latency_s"], 3),
                str(metrics["truncated_answers"]), str(metrics["good_answers"]) if metrics["good_answers"] is not None else "NOT SCORED",
            ]
        rows.append("| " + " | ".join([label] + cells) + " |")
    return "\n".join([
        "| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (Rs) | Avg latency (s) | Truncated answers | Good answers (out of 15) |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *rows,
    ])


def ablation_table(results, pricing, scores=None):
    reject_mock(results)
    rows = []
    for result in results:
        if not result:
            rows.append("| Missing | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT SCORED | NOT RUN |")
            continue
        metrics = result_metrics(result, pricing, scores)
        if metrics is None:
            label = {"baseline": "Baseline", "retrieval": "+retrieval", "mine": "+retrieval+bypass"}.get(result.get("version"), result.get("version", "unknown"))
            rows.append(f"| {label} | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT RUN | NOT SCORED | NOT RUN |")
        else:
            label = {"baseline": "Baseline", "retrieval": "+retrieval", "mine": "+retrieval+bypass"}.get(result["version"], result["version"])
            rows.append("| {version} | {inp} | {out} | {cost} | {latency} | {truncated} | {good} | {recall} |".format(
                version=label, inp=display(metrics["avg_input_tokens"], 1),
                out=display(metrics["avg_output_tokens"], 1), cost=display(metrics["cost_per_1000_inr"], 2) if metrics["cost_per_1000_inr"] is not None else "N/A (model mismatch)",
                latency=display(metrics["avg_latency_s"], 3), truncated=metrics["truncated_answers"], good=metrics["good_answers"] if metrics["good_answers"] is not None else "not scored",
                recall=display(metrics["retrieval_recall_at_3"], 3),
            ))
    return "\n".join([
        "| Variant | Avg input tokens | Avg output tokens | Est. Rs / 1,000 | Avg latency (s) | Truncated answers | Good / 15 | Recall@3 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|", *rows,
    ])


def html_report(results, pricing, scores=None, offline_recall=None):
    reject_mock(results)
    cards = []
    max_tokens = 1
    computed = []
    for result in results:
        metric = result_metrics(result, pricing, scores) if result else None
        computed.append((result, metric))
        if metric:
            max_tokens = max(max_tokens, metric["avg_input_tokens"] + metric["avg_output_tokens"])
    for result, metric in computed:
        label = html.escape(result.get("version", "unknown") if result else "missing")
        if not metric:
            cards.append(f"<section><h2>{label}</h2><p class=\"pending\">NOT RUN — no complete real-provider result.</p></section>")
            continue
        total = metric["avg_input_tokens"] + metric["avg_output_tokens"]
        width = max(0, min(100, total / max_tokens * 100))
        cards.append(
            f"<section><h2>{label}</h2><p>Average tokens per question: {total:.1f} <small>(input {metric['avg_input_tokens']:.1f} / output {metric['avg_output_tokens']:.1f})</small></p>"
            f"<svg viewBox=\"0 0 100 10\" role=\"img\" aria-label=\"Token use bar for {label}\"><rect width=\"100\" height=\"10\" rx=\"5\" fill=\"#efe3d3\"/><rect width=\"{width:.1f}\" height=\"10\" rx=\"5\" fill=\"#7a4229\"/></svg>"
            f"<dl><dt>Rs / 1,000</dt><dd>{display(metric['cost_per_1000_inr'])}</dd><dt>Latency</dt><dd>{metric['avg_latency_s']:.3f} s</dd><dt>Truncated answers</dt><dd>{metric['truncated_answers']}</dd><dt>Hand score</dt><dd>{metric['good_answers'] if metric['good_answers'] is not None else 'NOT SCORED'}</dd><dt>Recall@3</dt><dd>{display(metric['retrieval_recall_at_3'], 3)}</dd></dl></section>"
        )
    recall_card = f"<section><h2>Offline retrieval quality</h2><p>Recall@3 against expected KB ids: {offline_recall:.1%}</p><small>Computed without an LLM call; expected ids are in eval/expected_kb.json.</small></section>" if offline_recall is not None else ""
    return """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Brew Buddy evaluation</title>
<style>:root{color-scheme:light;--page:#faf6f0;--nude:#efe3d3;--sand:#e0ccb4;--ink:#3b2a20;--muted:#625044;--accent:#7a4229}*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font:16px/1.55 system-ui,sans-serif}main{max-width:980px;margin:auto;padding:32px 20px}h1,h2{font-family:Georgia,serif}section{margin:18px 0;padding:22px;border:1px solid var(--sand);border-radius:18px;background:#fffaf4}small{color:var(--muted)}svg{display:block;width:100%;height:18px}.pending{color:var(--muted)}dl{display:grid;grid-template-columns:1fr auto;gap:6px 18px}dd{margin:0;font-variant-numeric:tabular-nums}dt{color:var(--muted)}.formula{padding:14px;background:var(--nude);border-radius:12px}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}</style>
<main><h1>Brew Buddy evaluation</h1><p>Generated from raw run JSON. No scores are inferred. All-question averages include bypasses; separate LLM-only averages are in raw results.</p>""" + recall_card + "\n".join(cards) + """<p class="formula">Cost per question = (input tokens × input USD/M + output tokens × output USD/M) / 1,000,000 × USD/INR. The cost scale is per 1,000 questions.</p></main></html>"""
