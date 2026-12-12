"""Check and mechanically normalize the blinded manual scoring sheet."""

import argparse
import csv
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SHEET = os.path.join(ROOT, "eval", "scoring_sheet.csv")
BACKUP = os.path.join(ROOT, "eval", "scoring_sheet.backup.csv")
PREFIX = re.compile(r"^\s*(good|bad)\s+", re.IGNORECASE)


def read_sheet(path):
    with open(path, "rb") as source:
        raw = source.read()
    bom = raw.startswith(b"\xef\xbb\xbf")
    content = raw.decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in content else "\n"
    rows = list(csv.DictReader(content.splitlines(keepends=True)))
    return raw, bom, newline, rows


def write_sheet(path, raw, bom, newline, rows):
    fields = list(rows[0]) if rows else ["question_id", "question", "expected", "answer_label", "answer", "good_or_bad"]
    from io import StringIO
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator=newline)
    writer.writeheader()
    writer.writerows(rows)
    data = buffer.getvalue().encode("utf-8")
    with open(path, "wb") as target:
        target.write((b"\xef\xbb\xbf" if bom else b"") + data)


def row_problems(row):
    label = row.get("answer_label", "")
    mark = row.get("good_or_bad", "")
    prefix = PREFIX.match(label)
    problems = []
    if label not in {"Answer 1", "Answer 2"}:
        problems.append("label is not exactly Answer 1/Answer 2")
    if prefix:
        problems.append("label carries a good/bad prefix")
        normalized = mark.strip().lower()
        if normalized in {"good", "bad"} and normalized != prefix.group(1).lower():
            problems.append("prefix conflicts with good_or_bad")
    if mark.strip().lower() not in {"good", "bad"}:
        problems.append("good_or_bad is not exactly good|bad after trimming/lowercasing")
    if not mark.strip():
        problems.append("blank mark")
    return problems


def check(path):
    _raw, _bom, _newline, rows = read_sheet(path)
    problem_count = 0
    for number, row in enumerate(rows, start=2):
        problems = row_problems(row)
        if problems:
            problem_count += len(problems)
            print(f"line {number}: {row.get('question_id', '')} | {row.get('answer_label', '')} | {'; '.join(problems)}")
    print(f"Rows: {len(rows)}; rows with problems: {sum(bool(row_problems(r)) for r in rows)}; problems: {problem_count}")
    return 1 if problem_count else 0


def normalize(path, blank_all=False):
    backup = os.path.join(os.path.dirname(os.path.abspath(path)), os.path.basename(BACKUP))
    if os.path.exists(backup):
        raise FileExistsError(f"Refusing to normalize: backup already exists at {backup}.")
    raw, bom, newline, rows = read_sheet(path)
    shutil.copy2(path, backup)
    for number, row in enumerate(rows, start=2):
        label = row.get("answer_label", "")
        mark = row.get("good_or_bad", "")
        prefix = PREFIX.match(label)
        if blank_all:
            row["good_or_bad"] = ""
            if prefix:
                row["answer_label"] = label[prefix.end():]
            continue
        normalized = mark.strip().lower()
        if prefix:
            pref = prefix.group(1).lower()
            row["answer_label"] = label[prefix.end():]
            if not normalized:
                row["good_or_bad"] = pref
            elif normalized == pref:
                row["good_or_bad"] = normalized
            elif normalized in {"good", "bad"}:
                row["good_or_bad"] = ""
                print(f"NEEDS YOUR DECISION: line {number}: {row.get('question_id', '')} | {row['answer_label']}")
            else:
                row["good_or_bad"] = normalized
        else:
            row["good_or_bad"] = normalized
    write_sheet(path, raw, bom, newline, rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--normalize", action="store_true")
    modes.add_argument("--blank-all", action="store_true")
    parser.add_argument("sheet", nargs="?", default=DEFAULT_SHEET)
    args = parser.parse_args(argv)
    if args.normalize or args.blank_all:
        try:
            normalize(args.sheet, blank_all=args.blank_all)
        except FileExistsError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        if args.normalize:
            return check(args.sheet)
        print("Cleared all marks and label prefixes.")
        return 0
    return check(args.sheet)


if __name__ == "__main__":
    sys.exit(main())
