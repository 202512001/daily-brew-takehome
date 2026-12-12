"""Honest aggregate metrics shared by the README, HTML report, and tests."""

import json
import os

from src.kb import ROOT


def load_pricing(filename=None):
    filename = filename or os.path.join(ROOT, "config", "pricing.json")
    with open(filename, encoding="utf-8") as source:
        return json.load(source)


def cost_per_thousand(input_tokens, output_tokens, pricing):
    usd_per_question = (
        input_tokens * pricing["input_usd_per_m"]
        + output_tokens * pricing["output_usd_per_m"]
    ) / 1_000_000
    return usd_per_question * pricing["usd_inr"] * 1000


def result_metrics(result, pricing=None, scores=None):
    if not result or result.get("status") != "COMPLETE":
        return None
    calls = [call for row in result.get("questions", []) for call in row.get("calls", [])]
    if not calls:
        return None
    llm_calls = [call for call in calls if not call.get("bypassed") and not call.get("cache_hit")]
    average = lambda field, rows: sum(row.get(field, 0) for row in rows) / len(rows) if rows else 0.0
    cost = None
    if pricing and result.get("model") == pricing.get("model"):
        cost = cost_per_thousand(average("input_tokens", calls), average("output_tokens", calls), pricing)
    version = result.get("version")
    good = scores.get(version) if scores else None
    return {
        "question_count": result.get("question_count", len(result.get("questions", []))),
        "avg_input_tokens": average("input_tokens", calls),
        "avg_output_tokens": average("output_tokens", calls),
        "cost_per_1000_inr": cost,
        "cost_note": None if cost is not None else "no matching pricing for this run model",
        "avg_latency_s": average("latency_s", calls),
        "good_answers": good,
        "avg_llm_input_tokens": average("input_tokens", llm_calls),
        "avg_llm_output_tokens": average("output_tokens", llm_calls),
        "avg_llm_latency_s": average("latency_s", llm_calls),
        "llm_answered_questions": sum(not row.get("bypassed") for row in result.get("questions", [])),
        "retrieval_recall_at_3": result.get("retrieval_recall_at_3"),
        "answers_differ": sum(bool(row.get("answers_differ")) for row in result.get("questions", [])),
        "truncated_answers": sum(bool(call.get(
            "truncated",
            call.get("output_tokens", 0) >= result.get("max_output_tokens", 400)
            or call.get("finish_reason") == "length",
        )) for call in calls),
        "retry_count": result.get("retry_count", 0),
        "usage_sources": sorted({call.get("usage_source", "unknown") for call in calls}),
    }


def load_result(path):
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as source:
        return json.load(source)


def load_scores(filename=None):
    filename = filename or os.path.join(ROOT, "eval", "scores.json")
    if not os.path.isfile(filename):
        return {}
    with open(filename, encoding="utf-8") as source:
        return json.load(source).get("good_answers", {})
