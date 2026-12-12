"""Generate README result tables and a self-contained SVG/CSS HTML report."""

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.metrics import load_pricing, load_result, load_scores
from src.report import ablation_table, assert_comparable, html_report, metrics_table
from src.retrieval import default_retriever, recall_at_k


def update_marked_block(text, marker, replacement):
    start = f"<!-- {marker}_START -->"
    end = f"<!-- {marker}_END -->"
    if start not in text or end not in text:
        raise ValueError(f"README is missing the {marker} generation markers")
    before, rest = text.split(start, 1)
    _old, after = rest.split(end, 1)
    return before + start + "\n" + replacement + "\n" + end + after


def main():
    pricing = load_pricing()
    results = {name: load_result(os.path.join(ROOT, f"results_{name}.json")) for name in ("baseline", "retrieval", "mine", "cache_extra")}
    ablation_results = {name: load_result(os.path.join(ROOT, f"results_ablation_{name}.json")) for name in ("baseline", "retrieval", "mine")}
    if not ablation_results["baseline"]:
        ablation_results["baseline"] = results["baseline"]
    if not ablation_results["retrieval"]:
        ablation_results["retrieval"] = results["retrieval"]
    if not ablation_results["mine"]:
        ablation_results["mine"] = results["mine"]
    scores = load_scores()
    score_source = _score_source()
    if results["baseline"] and results["baseline"].get("provider") == "mock" or results["mine"] and results["mine"].get("provider") == "mock":
        raise SystemExit("Refusing to put mock provider results in the official README table.")
    try:
        assert_comparable(results["baseline"], results["mine"])
    except ValueError as exc:
        raise SystemExit(str(exc))
    main_table = metrics_table([results["baseline"], results["mine"]], pricing, scores)
    scoring_note = _scoring_note(score_source)
    if scoring_note:
        main_table += "\n\n" + scoring_note
    ablation = ablation_table([ablation_results["baseline"], ablation_results["retrieval"], ablation_results["mine"]], pricing, scores)
    try:
        assert_comparable(ablation_results["baseline"], ablation_results["retrieval"])
        assert_comparable(ablation_results["retrieval"], ablation_results["mine"])
    except ValueError as exc:
        raise SystemExit(str(exc))
    with open(os.path.join(ROOT, "eval", "expected_kb.json"), encoding="utf-8") as source:
        expected_ids = json.load(source)
    recall = recall_at_k(default_retriever(), expected_ids, 3)
    llm_only = _llm_only_table([results["baseline"], results["mine"]], pricing)
    completed_calls = [call for result in (results["baseline"], results["mine"]) if result and result.get("status") == "COMPLETE"
                       for row in result.get("questions", []) for call in row.get("calls", [])]
    sources = {call.get("usage_source", "unknown") for call in completed_calls}
    if not completed_calls:
        usage_text = "NOT RUN — no completed provider call usage to summarize."
    elif "estimate" in sources:
        usage_text = "Token counts include the labeled character-based estimate fallback for some calls; inspect each raw call's `usage_source` field. Gemini thinking tokens are added to output usage."
    else:
        usage_text = "All measured token counts came from the provider usage fields recorded in the raw Groq results."
    cache_result = results["cache_extra"]
    if cache_result and cache_result.get("provider") == "mock":
        raise SystemExit("Refusing to report mock cache measurements.")
    if cache_result and cache_result.get("status") == "COMPLETE":
        lookups = cache_result.get("cache_lookups", 0)
        cache_text = f"Extra stress set: {cache_result.get('cache_hits', 0)} hits / {lookups} lookups ({(cache_result.get('cache_hits', 0) / lookups if lookups else 0):.1%}). Headline 15-question table is unchanged."
    else:
        cache_text = "NOT RUN — no complete real-provider cache result for eval/extra_questions.txt."
    if all(results.get(name) and results[name].get("status") == "COMPLETE" for name in ("baseline", "mine")):
        from src.metrics import result_metrics
        baseline_metrics = result_metrics(results["baseline"], pricing)
        mine_metrics = result_metrics(results["mine"], pricing)
        variation_text = (f"Questions with different repeated answers: baseline {baseline_metrics['answers_differ']}/{baseline_metrics['question_count']}; mine {mine_metrics['answers_differ']}/{mine_metrics['question_count']}. See raw JSON per-question flags.")
    else:
        variation_text = "NOT RUN — answer variation requires completed repeated model runs."
    readme_path = os.path.join(ROOT, "..", "README.md")
    with open(readme_path, encoding="utf-8") as source:
        readme = source.read()
    readme = update_marked_block(readme, "BREW_BUDDY_MAIN_TABLE", main_table)
    readme = update_marked_block(readme, "BREW_BUDDY_ABLATION_TABLE", ablation)
    readme = update_marked_block(readme, "BREW_BUDDY_LLM_ONLY", llm_only)
    readme = update_marked_block(readme, "BREW_BUDDY_USAGE_NOTE", usage_text)
    readme = update_marked_block(readme, "BREW_BUDDY_RECALL", f"Retrieval recall@3: **{recall:.1%}** against expected KB ids; calculated offline from the 15-question set.")
    readme = update_marked_block(readme, "BREW_BUDDY_CACHE", cache_text)
    readme = update_marked_block(readme, "BREW_BUDDY_VARIATION", variation_text)
    readme = update_marked_block(readme, "BREW_BUDDY_ANOMALY", _anomaly_text(results))
    if pricing.get("verified"):
        price_note = (f"Pricing inputs verified on {pricing['checked_on']}: {pricing['model']} at ${pricing['input_usd_per_m']:.4g} input / ${pricing['output_usd_per_m']:.4g} output per million tokens; "
                      f"USD/INR {pricing['usd_inr']:.4f}. Update when rates change.")
    else:
        price_note = (f"**PRICES NOT YET VERIFIED** (checked {pricing.get('checked_on', 'date unknown')}): {pricing['model']} at ${pricing['input_usd_per_m']:.4g} input / ${pricing['output_usd_per_m']:.4g} output per million; "
                      f"USD/INR {pricing['usd_inr']:.4f}. Cost cells are provisional until rates and FX are checked.")
    readme = update_marked_block(readme, "BREW_BUDDY_PRICING_NOTE", price_note)
    with open(readme_path, "w", encoding="utf-8") as target:
        target.write(readme)
    html = html_report([results["baseline"], results["mine"], ablation_results["retrieval"]], pricing, scores, recall)
    with open(os.path.join(ROOT, "eval", "report.html"), "w", encoding="utf-8") as target:
        target.write(html)
    print("generated README result tables and eval/report.html")


def _llm_only_table(results, pricing):
    rows = []
    for result in results:
        label = result.get("version", "unknown") if result else "missing"
        if not result or result.get("status") != "COMPLETE":
            rows.append(f"| {label} | NOT RUN | NOT RUN | NOT RUN |")
            continue
        from src.metrics import result_metrics
        metric = result_metrics(result, pricing, load_scores())
        rows.append(f"| {label} | {metric['avg_llm_input_tokens']:.1f} | {metric['avg_llm_output_tokens']:.1f} | {metric['avg_llm_latency_s']:.3f} |")
    return "\n".join(["| Version | Avg LLM input tokens | Avg LLM output tokens | Avg LLM latency (s) |", "|---|---:|---:|---:|", *rows])


def _score_source():
    path = os.path.join(ROOT, "eval", "scores.json")
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as source:
        return json.load(source).get("source", "")


def _scoring_note(source):
    if not source or source == "NOT SCORED":
        return ""
    return f"Scoring: {source}; blinded A/B sheet; marks given against eval/expected.md."


def _anomaly_text(results):
    lines = []
    for version in ("baseline", "retrieval", "mine"):
        result = results.get(version)
        if not result:
            continue
        for number, question in enumerate(result.get("questions", []), start=1):
            values = sorted({call.get("input_tokens") for call in question.get("calls", []) if isinstance(call.get("input_tokens"), (int, float))})
            if len(values) >= 2 and min(values) > 0 and max(values) / min(values) >= 1.5:
                lines.append(f"- {version}, question {number}: distinct input_token values {', '.join(str(v) for v in values)}.")
    if not lines:
        return "No repeated-question input-token anomalies meeting the 1.5x threshold were found in the raw JSON. Averages include the values as recorded."
    return "Provider usage anomalies (max/min input tokens across repeats >= 1.5):\n\n" + "\n".join(lines) + "\n\nAverages include these values as recorded."


if __name__ == "__main__":
    main()
