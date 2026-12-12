"""Interactive local demo for the retrieved Brew Buddy assistant."""

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import baseline
from src.assistant import answer
from src.kb import format_entries
from src.providers import BudgetGuard, create_provider, estimate_tokens
from src.retrieval import default_retriever
from src.settings import integer
from src.metrics import cost_per_thousand, load_pricing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--show-retrieval", action="store_true")
    parser.add_argument("--show-tokens", action="store_true")
    parser.add_argument("--show-cost", action="store_true")
    parser.add_argument("--yes", action="store_true", help="Allow more than MAX_CALLS in this chat session.")
    args = parser.parse_args()
    provider = create_provider(BudgetGuard(integer("MAX_CALLS", 100), args.yes))
    retriever = default_retriever()
    pricing = load_pricing()
    print("Brew Buddy ready. Type /quit to exit.")
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if question.lower() in {"/quit", "/exit"}:
            break
        if not question:
            continue
        result = answer(question, provider=provider, mode="mine", retriever=retriever)
        print(f"Brew Buddy: {result['answer']}")
        if args.show_retrieval:
            entries = retriever.retrieve(question, k=3)
            print("Retrieved:")
            print(format_entries(entries) if entries else "No lexical matches; no KB entry was added.")
        if args.show_tokens:
            print(f"Tokens: in={result['input_tokens']} out={result['output_tokens']} (usage={result['usage_source']})")
        if args.show_cost:
            if result["bypassed"]:
                print("Cost: this order handoff used 0 model tokens (Rs 0).")
            elif result["model"] != pricing["model"]:
                print(f"Cost comparison unavailable: pricing is for {pricing['model']}, run used {result['model']}.")
            else:
                mine = cost_per_thousand(result["input_tokens"], result["output_tokens"], pricing) / 1000
                all_entries = baseline.load_kb()
                baseline_input = estimate_tokens(baseline.SYSTEM_PROMPT.format(kb=all_entries) + question)
                old = cost_per_thousand(baseline_input, result["output_tokens"], pricing) / 1000
                print(f"Estimated paid-rate cost: Mine Rs {mine:.6f}; baseline Rs {old:.6f} (baseline input is a character-based estimate; output held constant).")


if __name__ == "__main__":
    main()
