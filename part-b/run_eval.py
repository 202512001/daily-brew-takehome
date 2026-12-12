"""Run baseline, retrieval, or complete one-repeat ablations from part-b/."""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from src.evaluation import run_safely
from src.providers import BudgetGuard, ProviderError, create_provider
from src.settings import integer


def save_result(name, result):
    filename = os.path.join(ROOT, f"results_{name}.json")
    with open(filename, "w", encoding="utf-8") as target:
        json.dump(result, target, ensure_ascii=False, indent=2)
    return filename


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=("baseline", "retrieval", "mine", "ablation", "cache"), default="mine")
    parser.add_argument("--repeats", type=int, help="Defaults to REPEATS=3; ablation defaults to one repeat.")
    parser.add_argument("--yes", action="store_true", help="Allow the run to exceed MAX_CALLS.")
    parser.add_argument("--extra", action="store_true", help="Use eval/extra_questions.txt; intended for cache measurement.")
    args = parser.parse_args()
    question_file = os.path.join(ROOT, "eval", "extra_questions.txt" if args.extra else "questions.txt")
    if args.version == "ablation":
        try:
            shared_provider = create_provider(BudgetGuard(integer("MAX_CALLS", 100), args.yes))
        except (ProviderError, ValueError):
            shared_provider = None
        for version in ("baseline", "retrieval", "mine"):
            result = run_safely(version, question_file, args.repeats or 1, args.yes, provider=shared_provider)
            output_name = f"ablation_{version}"
            print(f"{version}: {result['status']}; saved {save_result(output_name, result)}")
        return
    repeats = args.repeats if args.repeats is not None else (1 if args.extra else None)
    result = run_safely("mine" if args.version == "cache" else args.version, question_file, repeats, args.yes, use_cache=args.version == "cache")
    output_name = "cache_extra" if args.version == "cache" and args.extra else args.version
    print(f"{result['status']}; saved {save_result(output_name, result)}")


if __name__ == "__main__":
    main()
