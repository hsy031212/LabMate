"""Score the 27 development and regression clips against reviewed outputs."""

import argparse
import json
from pathlib import Path
import re

from .evaluate import (
    RATING_FIELDS, ratio, read_predictions, read_tsv, review_rows, semantic_scores, summarize,
)


GROUPS = {
    "original": [f"{i:02}.wav" for i in range(1, 7)],
    "holdout": [f"h{i:02}.wav" for i in range(1, 7)],
    "D01-07": [f"d{i:02}.wav" for i in range(1, 8)],
    "D08-15": [f"d{i:02}.wav" for i in range(8, 16)],
}
DETAIL_PATTERNS = {"weeks": r"\d+주차$", "quantities": r"\d+(?:개|대)(?:만)?$"}
REFERENCE_FIELDS = ("file", "reference", *RATING_FIELDS)


def score(ratings, predictions):
    refs = [{field: row[field] for field in REFERENCE_FIELDS} for row in ratings]
    batch = {row["file"]: predictions[row["file"]] for row in refs}
    rows = review_rows(refs, batch)
    summary = summarize(rows, batch)
    summary["semantic"] = semantic_scores(rows, ratings)
    for key, pattern in DETAIL_PATTERNS.items():
        bits = [
            int(bit)
            for row in ratings
            for label, bit in zip(row["details"].split("|"), row["details_ok"].split("|"))
            if re.search(pattern, label)
        ]
        summary["semantic"][key] = ratio(sum(bits), len(bits))
    summary["empty_clips"] = [file for file, row in batch.items() if not row["raw_text"]]
    summary["normalization_seconds_total"] = round(sum(
        row["normalization_seconds"] for row in batch.values()
    ), 6)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path)
    parser.add_argument("setting")
    parser.add_argument("--ratings", type=Path, default=Path(__file__).with_name("improvement-ratings.tsv"))
    args = parser.parse_args()
    try:
        ratings = [row for row in read_tsv(args.ratings) if row["setting"] == args.setting]
        by_file = {row["file"]: row for row in ratings}
        files = [file for group in GROUPS.values() for file in group]
        if len(ratings) != len(files) or set(by_file) != set(files):
            raise ValueError("판정 TSV에는 기존 12개와 D 15개의 문항별 판정이 필요합니다.")
        predictions = read_predictions(args.jsonl, ratings)
        groups = {group: [by_file[file] for file in names] for group, names in GROUPS.items()}
        groups["previous"] = groups["original"] + groups["holdout"]
        groups["D"] = groups["D01-07"] + groups["D08-15"]
        groups["all"] = groups["previous"] + groups["D"]
        result = {group: score(rows, predictions) for group, rows in groups.items()}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"평가 오류: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
