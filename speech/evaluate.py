"""Score a batch of STT JSONL and collect human ratings for meaning."""

import argparse
import csv
import json
from pathlib import Path
import re
from statistics import median
import unicodedata


REFERENCE_FILE = Path(__file__).with_name("holdout.tsv")
RATING_FIELDS = ("intent", "parts", "details")
DETAIL_PATTERNS = {"weeks": r"\d+주차$", "quantities": r"\d+(?:개|대)(?:만)?$"}
REVIEW_COLUMNS = (
    "file", "reference", "raw_text", "normalized_text", *RATING_FIELDS,
    *(f"{field}_ok" for field in RATING_FIELDS), "correction_error", "sentence_error",
)


def characters(text):
    return "".join(
        ch for ch in unicodedata.normalize("NFC", text)
        if not ch.isspace() and not unicodedata.category(ch).startswith("P")
    )


def edit_distance(reference, prediction):
    previous = list(range(len(prediction) + 1))
    for i, expected in enumerate(reference, 1):
        current = [i]
        for j, actual in enumerate(prediction, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j - 1] + (expected != actual)))
        previous = current
    return previous[-1]


def read_tsv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def read_predictions(path, references):
    predictions = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        file = Path(row["file"]).name
        if file in predictions or row["confirmed"]:
            raise ValueError(f"{file}: 중복 전사 또는 사용자 확인이 포함된 전사입니다.")
        predictions[file] = row
    expected = {row["file"] for row in references}
    if expected != predictions.keys():
        missing = ", ".join(sorted(expected - predictions.keys())) or "없음"
        extra = ", ".join(sorted(predictions.keys() - expected)) or "없음"
        raise ValueError(f"평가 파일 목록이 다릅니다. 누락 {missing}, 초과 {extra}")
    return predictions


def review_rows(references, predictions):
    return [{
        **row,
        "raw_text": predictions[row["file"]]["raw_text"],
        "normalized_text": predictions[row["file"]]["normalized_text"],
    } for row in references]


def semantic_scores(rows, ratings):
    by_file = {row["file"]: row for row in ratings}
    if len(ratings) != len(rows) or set(by_file) != {row["file"] for row in rows}:
        raise ValueError("평가표의 파일 목록이 전사 결과와 다릅니다.")
    totals = {field: [0, 0] for field in RATING_FIELDS}
    detail_totals = {name: [0, 0] for name in DETAIL_PATTERNS}
    for row in rows:
        grade = by_file[row["file"]]
        if any(grade[key] != value for key, value in row.items()):
            raise ValueError(f"{row['file']}: 평가표가 현재 기준 문장 또는 전사와 다릅니다.")
        for field, total in totals.items():
            labels = row[field].split("|") if row[field] else []
            value = grade[f"{field}_ok"].strip()
            bits = value.split("|") if value else []
            if len(bits) != len(labels) or any(bit not in ("0", "1") for bit in bits):
                raise ValueError(f"{row['file']}: {field}_ok에 항목마다 0 또는 1을 입력하세요.")
            total[0] += sum(int(bit) for bit in bits)
            total[1] += len(labels)
            if field == "details":
                for label, bit in zip(labels, bits):
                    for name, pattern in DETAIL_PATTERNS.items():
                        if re.search(pattern, label):
                            detail_totals[name][0] += int(bit)
                            detail_totals[name][1] += 1
    return {
        "core": ratio(sum(v[0] for v in totals.values()), sum(v[1] for v in totals.values())),
        "intent": ratio(*totals["intent"]),
        "parts": ratio(*totals["parts"]),
        **{name: ratio(*total) for name, total in detail_totals.items()},
    }


def ratio(numerator, denominator):
    return {
        "numerator": numerator,
        "denominator": denominator,
        "percent": round(100 * numerator / denominator, 2) if denominator else None,
    }


def sentence_scores(ratings):
    """Count sentences with every rated item preserved and no added semantic error."""
    passed = sum(
        not any("0" in row[f"{field}_ok"].strip().split("|") for field in RATING_FIELDS)
        and not (row.get("sentence_error") or "").strip()
        for row in ratings
    )
    return ratio(passed, len(ratings))


def summarize(rows, predictions):
    reference_chars = [characters(row["reference"]) for row in rows]
    denominator = sum(map(len, reference_chars))
    result = {}
    for field in ("raw_text", "normalized_text"):
        edits = sum(edit_distance(ref, characters(row[field]))
                    for ref, row in zip(reference_chars, rows))
        result[f"cer_{field}"] = ratio(edits, denominator)
    times = {file: row["transcribe_seconds"] for file, row in predictions.items()}
    latency = {
        file: row["transcribe_seconds"] + row.get("normalization_seconds", 0)
        for file, row in predictions.items()
    }
    result.update(
        clips=len(rows),
        transcribe_seconds_by_file=times,
        transcribe_seconds_total=round(sum(times.values()), 6),
        transcribe_seconds_median=round(median(times.values()), 6),
        latency_seconds_by_file=latency,
        latency_seconds_total=round(sum(latency.values()), 6),
        latency_seconds_median=round(median(latency.values()), 6),
        normalization_changed_files=[
            row["file"] for row in rows if row["raw_text"] != row["normalized_text"]
        ],
        load_seconds=next(iter(predictions.values()))["load_seconds"],
        audio_seconds_total=round(sum(row["audio_seconds"] for row in predictions.values()), 6),
        peak_rss_mib=max(row["peak_rss_mib"] for row in predictions.values()),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jsonl", type=Path, help="speech --json 출력")
    parser.add_argument("--count", type=int, default=6, help="앞에서부터 평가할 녹음 개수")
    parser.add_argument("--references", type=Path, default=REFERENCE_FILE)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--review-out", type=Path, help="새 수동 판정 TSV 저장")
    action.add_argument("--ratings", type=Path, help="판정 칸을 채운 TSV")
    args = parser.parse_args()

    try:
        references = read_tsv(args.references)
        if not 6 <= args.count <= min(12, len(references)):
            raise ValueError("--count는 기준 문장 범위 안의 6~12여야 합니다.")
        predictions = read_predictions(args.jsonl, references[:args.count])
        rows = review_rows(references[:args.count], predictions)
        result = summarize(rows, predictions)
        if args.review_out:
            with args.review_out.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=REVIEW_COLUMNS, delimiter="\t")
                writer.writeheader()
                writer.writerows(rows)
        if args.ratings:
            ratings = read_tsv(args.ratings)
            result["semantic"] = semantic_scores(rows, ratings)
            result["sentence_success"] = sentence_scores(ratings)
            result["sentence_errors"] = {
                row["file"]: row["sentence_error"].strip()
                for row in ratings if (row.get("sentence_error") or "").strip()
            }
            result["false_corrections"] = {
                row["file"]: row["correction_error"].strip()
                for row in ratings if (row.get("correction_error") or "").strip()
            }
            if set(result["false_corrections"]) - set(result["normalization_changed_files"]):
                raise ValueError("오보정은 정규화 전후에 출력이 바뀐 문항에만 기록하세요.")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f"평가 오류: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
