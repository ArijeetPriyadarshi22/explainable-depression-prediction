"""Summarize approved final study CSVs without emitting row-level data."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from common_utils import is_missing, numeric_rating
from phase1_analysis import PHASE1_CONDITION_ORDER, PHASE1_RATING_COLUMNS
from phase2_analysis import PHASE2_RATING_COLUMNS, PHASE2_SYSTEM_ORDER


def summarize(path, participant, condition, ratings, allowed):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {participant, condition, *ratings}.issubset(reader.fieldnames or ()):
            raise ValueError("Approved CSV is missing required columns")
        rows = list(reader)
    conditions = Counter()
    results = {column: dict(valid=0, missing=0, invalid=0) for column in ratings}
    participants = set()
    for row in rows:
        label = (row[condition] or "").strip()
        conditions[label if label in allowed else ("unknown" if label else "missing")] += 1
        if not is_missing(row[participant]):
            participants.add(row[participant].strip())
        for column in ratings:
            value = row[column]
            status = "missing" if is_missing(value) else "valid" if numeric_rating(row, column) in range(1, 6) else "invalid"
            results[column][status] += 1
    return dict(evaluations=len(rows), participants=len(participants),
                conditions=dict(conditions), ratings=results,
                valid_scores=sum(result["valid"] for result in results.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase1", required=True, type=Path)
    parser.add_argument("--phase2", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps({
        "inclusion": "All data rows in approved final extracts. Valid item scores are integers 1–5.",
        "phase1": summarize(args.phase1, "user_id", "selected_use_case_name", PHASE1_RATING_COLUMNS, PHASE1_CONDITION_ORDER),
        "phase2": summarize(args.phase2, "participant_id", "explanation_system", PHASE2_RATING_COLUMNS, PHASE2_SYSTEM_ORDER),
    }, indent=2))


if __name__ == "__main__":
    main()
