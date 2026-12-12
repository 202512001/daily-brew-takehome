"""Unblind only after every response has been manually marked good or bad."""

import csv
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def tally(csv_path=None, key_path=None, output_path=None, scorer=None):
    if not scorer or not scorer.strip():
        raise ValueError("Provide --scorer with the name of the person who completed the sheet.")
    csv_path = csv_path or os.path.join(ROOT, "eval", "scoring_sheet.csv")
    key_path = key_path or os.path.join(ROOT, "eval", ".scoring_key.json")
    output_path = output_path or os.path.join(ROOT, "eval", "scores.json")
    with open(csv_path, newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if row.get("answer_label") not in {"Answer 1", "Answer 2"}:
                raise ValueError(f"Invalid answer_label for {row.get('question_id')}: run scripts/check_sheet.py to inspect the sheet.")
    with open(key_path, encoding="utf-8") as source:
        key = json.load(source)
    counts = {"baseline": 0, "mine": 0}
    total = {"baseline": 0, "mine": 0}
    with open(csv_path, newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            score = row["good_or_bad"].strip().lower()
            if score not in {"good", "bad"}:
                raise ValueError(f"Mark every row good or bad before tallying ({row['question_id']} {row['answer_label']}).")
            version = key[row["question_id"]][row["answer_label"]]
            total[version] += 1
            counts[version] += score == "good"
    if total != {"baseline": 15, "mine": 15}:
        raise ValueError("Expected exactly 15 scored answers per version.")
    summary = {"good_answers": counts, "total_answers": total, "source": f"manual scoring by {scorer.strip()}"}
    with open(output_path, "w", encoding="utf-8") as target:
        json.dump(summary, target, indent=2)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tally a manually completed scoring sheet.")
    parser.add_argument("--scorer", required=True, help="name of the person who manually scored the sheet")
    args = parser.parse_args()
    try:
        summary = tally(scorer=args.scorer)
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(str(exc))
    print(json.dumps(summary, indent=2))
