"""Create a blind randomized review sheet; never generate or guess the scores."""

import argparse
import csv
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from src.evaluation import read_questions
from src.metrics import load_result


def build_sheet(baseline_path, mine_path, expected_path, csv_path, key_path):
    baseline = load_result(baseline_path)
    mine = load_result(mine_path)
    if not baseline or not mine or baseline.get("status") != "COMPLETE" or mine.get("status") != "COMPLETE":
        raise ValueError("Scoring sheet needs complete real baseline and mine runs; mock and NOT RUN data are not accepted.")
    for path, result in ((baseline_path, baseline), (mine_path, mine)):
        if (result.get("provider") == "mock" or "mock-results" in result.get("source_path", "")
                or "mock-results" in os.path.normpath(path).split(os.sep)):
            raise ValueError("Mock provider results cannot be used for human scoring.")
    if baseline.get("model") != mine.get("model") or baseline.get("provider") != mine.get("provider"):
        raise ValueError("Baseline and mine must use the same provider and model.")
    for field in ("temperature", "max_output_tokens", "repeats"):
        if baseline.get(field) != mine.get(field):
            raise ValueError(f"Baseline and mine must use the same {field}.")
    with open(expected_path, encoding="utf-8") as source:
        expected_lines = [line.strip() for line in source if line.strip()]
    questions = read_questions(os.path.join(ROOT, "eval", "questions.txt"))
    if len(questions) != 15 or len(expected_lines) != 15:
        raise ValueError("The headline scoring set must contain exactly 15 questions and 15 expected-answer lines.")
    rows_by_version = {}
    for result in (baseline, mine):
        if len(result.get("questions", [])) != 15:
            raise ValueError("Each completed result must contain all 15 headline questions.")
        rows_by_version[result["version"]] = {row["question"]: row for row in result["questions"]}
    if set(rows_by_version) != {"baseline", "mine"}:
        raise ValueError("The scoring sheet needs baseline and mine results.")
    rows, key = [], {}
    rng = random.SystemRandom()
    for index, question in enumerate(questions, start=1):
        pair = [("baseline", rows_by_version["baseline"][question]["calls"][0]["answer"]),
                ("mine", rows_by_version["mine"][question]["calls"][0]["answer"])]
        rng.shuffle(pair)
        key[f"q{index:02d}"] = {}
        for label_index, (version, answer) in enumerate(pair, start=1):
            label = f"Answer {label_index}"
            key[f"q{index:02d}"][label] = version
            rows.append({
                "question_id": f"q{index:02d}", "question": question,
                "expected": expected_lines[index - 1], "answer_label": label,
                "answer": answer, "good_or_bad": "",
            })
    rng.shuffle(rows)
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=["question_id", "question", "expected", "answer_label", "answer", "good_or_bad"])
        writer.writeheader()
        writer.writerows(rows)
    with open(key_path, "w", encoding="utf-8") as target:
        json.dump(key, target, ensure_ascii=False, indent=2)
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", default=os.path.join(ROOT, "results_baseline.json"))
    parser.add_argument("--mine", default=os.path.join(ROOT, "results_mine.json"))
    args = parser.parse_args()
    try:
        count = build_sheet(args.baseline, args.mine, os.path.join(ROOT, "eval", "expected.md"), os.path.join(ROOT, "eval", "scoring_sheet.csv"), os.path.join(ROOT, "eval", ".scoring_key.json"))
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc))
    print(f"created {count} blinded answer rows")


if __name__ == "__main__":
    main()
