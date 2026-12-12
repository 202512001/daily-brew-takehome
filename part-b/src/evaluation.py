"""Shared runner that records raw per-repeat calls without scoring model quality."""

import json
import os

import baseline
from src.assistant import AnswerCache, answer as assistant_answer
from src.kb import ROOT, format_entries
from src.providers import BudgetGuard, ProviderError, create_provider, output_token_limit
from src.retrieval import default_retriever, recall_at_k
from src.settings import integer, setting


QUESTION_FILE = os.path.join(ROOT, "eval", "questions.txt")


def read_questions(filename=QUESTION_FILE):
    with open(filename, encoding="utf-8") as source:
        return [line.strip() for line in source if line.strip()]


def load_expected_ids():
    filename = os.path.join(ROOT, "eval", "expected_kb.json")
    with open(filename, encoding="utf-8") as source:
        return json.load(source)


def run_version(version, question_file=QUESTION_FILE, repeats=None, allow_over=False, provider=None, use_cache=False):
    questions = read_questions(question_file)
    repeats = repeats if repeats is not None else integer("REPEATS", 3)
    max_calls = integer("MAX_CALLS", 100)
    needs_provider = version != "mine" or any(not _will_bypass(question, version) for question in questions)
    if provider is None and needs_provider:
        guard = BudgetGuard(max_calls, allow_over)
        provider = create_provider(guard)
    else:
        guard = getattr(provider, "guard", None)
    request_start = guard.calls if guard else 0

    estimated_calls = sum(repeats for question in questions if not _will_bypass(question, version))
    if provider is not None and questions:
        estimated_calls += 1  # One warm-up request is budgeted but excluded from all averages.
    if estimated_calls > max_calls and not allow_over:
        raise ProviderError(f"This run may use {estimated_calls} calls, above MAX_CALLS={max_calls}; pass --yes to continue")

    cache = AnswerCache() if use_cache else None
    retriever = default_retriever()
    warmup = None
    if provider is not None and questions:
        warmup_question = questions[0]
        if version == "baseline":
            from src.kb import load_kb
            warmup_system = baseline.SYSTEM_PROMPT.format(kb=load_kb())
        else:
            warmup_entries = retriever.retrieve(warmup_question, k=3)
            warmup_kb = format_entries(warmup_entries) if warmup_entries else "No relevant knowledge base entries were found."
            warmup_system = baseline.SYSTEM_PROMPT.format(kb=warmup_kb)
        warmup_call = provider.generate(warmup_system, warmup_question)
        warmup = {"performed": True, "input_tokens": warmup_call["input_tokens"], "output_tokens": warmup_call["output_tokens"],
                  "finish_reason": warmup_call.get("finish_reason"),
                  "truncated": warmup_call.get("truncated", warmup_call["output_tokens"] >= output_token_limit() or warmup_call.get("finish_reason") == "length"),
                  "excluded_from_averages": True}
    question_results = []
    failure_reason = None
    for question in questions:
        calls = []
        for _ in range(repeats):
            try:
                if version == "baseline":
                    result = baseline.answer(question, provider=provider)
                else:
                    mode = "cache" if use_cache else version
                    result = assistant_answer(question, provider=provider, mode=mode, retriever=retriever, cache=cache)
            except (ProviderError, ValueError, OSError) as exc:
                failure_reason = str(exc)
                break
            result.setdefault("finish_reason", None)
            result.setdefault("truncated", result["output_tokens"] >= output_token_limit() or result["finish_reason"] == "length")
            calls.append(result)
        question_results.append({
            "question": question,
            "calls": calls,
            "answers_differ": len({call["answer"] for call in calls}) > 1,
            "mean_input_tokens": _mean(call["input_tokens"] for call in calls),
            "mean_output_tokens": _mean(call["output_tokens"] for call in calls),
            "mean_latency_s": _mean(call["latency_s"] for call in calls),
            "bypassed": bool(calls) and all(call["bypassed"] for call in calls),
        })
        if failure_reason:
            break

    provider_name = setting("LLM_PROVIDER") or (getattr(provider, "name", None) if provider else None)
    model = setting("LLM_MODEL") or (getattr(provider, "model", None) if provider else None)
    try:
        recall = recall_at_k(retriever, load_expected_ids(), k=3) if version != "baseline" else None
    except (OSError, ValueError, json.JSONDecodeError):
        recall = None
    return {
        "schema_version": 1,
        "status": "PARTIAL" if failure_reason else "COMPLETE",
        "reason": failure_reason,
        "version": "cache" if use_cache else version,
        "questions_file": os.path.relpath(question_file, ROOT),
        "question_count": len(questions),
        "repeats": repeats,
        "provider": provider_name,
        "model": model,
        "temperature": 0,
        "max_output_tokens": output_token_limit(),
        "usage_note": "Provider usage fields are used when present; usage_source=estimate is an explicitly labelled fallback.",
        "retry_count": sum(call["retry_count"] for row in question_results for call in row["calls"]),
        "request_count": (guard.calls - request_start) if guard else None,
        "warmup": warmup,
        "retrieval_recall_at_3": recall,
        "cache_hits": cache.hits if cache else 0,
        "cache_lookups": cache.lookups if cache else 0,
        "questions": question_results,
    }


def run_safely(version, question_file=QUESTION_FILE, repeats=None, allow_over=False, use_cache=False, provider=None):
    try:
        result = run_version(version, question_file, repeats, allow_over, provider=provider, use_cache=use_cache)
        return result
    except (ProviderError, ValueError, OSError) as exc:
        try:
            question_count = len(read_questions(question_file))
        except OSError:
            question_count = 0
        return {
            "schema_version": 1, "status": "NOT RUN", "version": version,
            "reason": str(exc), "question_count": question_count,
            "questions": [], "repeats": repeats or integer("REPEATS", 3),
            "provider": setting("LLM_PROVIDER"), "model": setting("LLM_MODEL"),
            "temperature": 0, "max_output_tokens": output_token_limit(),
        }


def _will_bypass(question, version):
    if version != "mine":
        return False
    from src.routing import should_bypass_order
    return should_bypass_order(question)


def _mean(values):
    values = list(values)
    return sum(values) / len(values) if values else 0.0
