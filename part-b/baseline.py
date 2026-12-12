"""Starter-style baseline: the complete KB is included in every prompt."""

import json
import os
import sys

from src.kb import load_kb
from src.providers import create_provider
from src.settings import ROOT


SYSTEM_PROMPT = "You are Brew Buddy, the friendly assistant for Daily Brew coffee. Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team. Never give medical advice. KNOWLEDGE BASE: {kb}"


def call_llm_detailed(system, user, provider=None):
    provider = provider or create_provider()
    return provider.generate(system, user)


def call_llm(system, user):
    result = call_llm_detailed(system, user)
    return result["answer"], result["input_tokens"], result["output_tokens"]


def answer(question, provider=None):
    system = SYSTEM_PROMPT.format(kb=load_kb())
    result = call_llm_detailed(system, question, provider)
    return {
        "question": question,
        "answer": result["answer"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "latency_s": result["latency_s"],
        "retry_count": result["retry_count"],
        "usage_source": result["usage_source"],
        "finish_reason": result.get("finish_reason"),
        "provider": result["provider"],
        "model": result["model"],
        "bypassed": False,
        "cache_hit": False,
    }


def main():
    from src.evaluation import run_safely

    questions = os.path.join(ROOT, "eval", "questions.txt")
    output = os.path.join(ROOT, "results_baseline.json")
    results = run_safely("baseline", questions, repeats=None)
    with open(output, "w", encoding="utf-8") as target:
        json.dump(results, target, ensure_ascii=False, indent=2)
    print(f"done: {results['question_count']} questions")


if __name__ == "__main__":
    main()
