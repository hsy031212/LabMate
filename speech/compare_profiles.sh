#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

python=.venv/bin/python
mode="${1:-}"
case "$mode" in
  dev-a)
    root=tmp/stt/lab-dev-a
    refs=speech/vocab-dev-a.tsv
    speakers=(a)
    prefix=a
    profiles=(S1 S2 S3)
    ;;
  final)
    root=tmp/stt/lab-final
    refs="$root/references.tsv"
    speakers=(a c)
    prefix=f
    case "${2:-}" in
      S1) profiles=(S1) ;;
      S2|S3) profiles=(S1 "$2") ;;
      *) printf '확정 설정 S1, S2, S3 중 하나를 입력하세요.\n' >&2; exit 2 ;;
    esac
    ;;
  score)
    run="${2:?평가 경로를 입력하세요.}"
    if [[ ! -f "$run/ready" ]]; then
      printf '전사가 완료된 평가 경로를 입력하세요. %s\n' "$run" >&2
      exit 1
    fi
    sha256sum -c "$run/inputs.sha256"
    scored=$(mktemp -d "$run/scored.XXXXXX")
    for transcript in "$run"/{a,c}/S*.jsonl; do
      [[ -f "$transcript" ]] || continue
      stem="${transcript%.jsonl}"
      key="${stem#"$run"/}"
      mkdir -p "$scored/${key%/*}"
      "$python" -m speech.evaluate "$stem.jsonl" --count 12 --references "$run/references.tsv" \
        --ratings "$stem-review.tsv" > "$scored/$key.json"
    done
    "$python" - "$scored" <<'PY'
import json
from pathlib import Path
from statistics import median
import sys

from speech.evaluate import ratio

scored = Path(sys.argv[1])
for result_a in (scored / "a").glob("S*.json"):
    result_c = scored / "c" / result_a.name
    if not result_c.is_file():
        continue
    pair = [json.loads(path.read_text()) for path in (result_a, result_c)]

    def pooled(rows):
        return ratio(sum(row["numerator"] for row in rows), sum(row["denominator"] for row in rows))

    transcription = [value for row in pair for value in row["transcribe_seconds_by_file"].values()]
    latency = [value for row in pair for value in row["latency_seconds_by_file"].values()]
    summary = {
        "clips": sum(row["clips"] for row in pair),
        "semantic": {
            key: pooled([row["semantic"][key] for row in pair]) for key in pair[0]["semantic"]
        },
        "sentence_success": pooled([row["sentence_success"] for row in pair]),
        "cer": pooled([row["cer_normalized_text"] for row in pair]),
        "transcribe_seconds_total": round(sum(transcription), 6),
        "transcribe_seconds_median": round(median(transcription), 6),
        "latency_seconds_total": round(sum(latency), 6),
        "latency_seconds_median": round(median(latency), 6),
        "peak_rss_mib": max(row["peak_rss_mib"] for row in pair),
        "false_corrections": {
            f"{speaker}/{file}": note
            for speaker, row in zip(("a", "c"), pair)
            for file, note in row["false_corrections"].items()
        },
        "sentence_errors": {
            f"{speaker}/{file}": note
            for speaker, row in zip(("a", "c"), pair)
            for file, note in row["sentence_errors"].items()
        },
    }
    (scored / f"combined-{result_a.name}").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
PY
    printf '채점 결과 %s\n' "$scored"
    exit 0
    ;;
  *)
    printf '사용법: bash speech/compare_profiles.sh {dev-a|final S1/S2/S3|score 평가경로}\n' >&2
    exit 2
    ;;
esac

input_files=()
for speaker in "${speakers[@]}"; do
  clips="$root"
  [[ "$mode" == final ]] && clips="$root/$speaker"
  input_files+=("$clips"/"$prefix"{01..12}.wav)
done
for file in "$refs" "${input_files[@]}"; do
  if [[ ! -s "$file" ]]; then
    printf '평가 입력 누락 %s\n' "$file" >&2
    exit 1
  fi
done

run=$(mktemp -d "$root/profiles.XXXXXX")
cp -- "$refs" "$run/references.tsv"
sha256sum models/whisper/base.pt "$refs" "$run/references.tsv" "${input_files[@]}" > "$run/inputs.sha256"
git rev-parse HEAD > "$run/revision.txt"
printf '평가 경로 %s\n' "$run"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2

for speaker in "${speakers[@]}"; do
  clips="$root"
  [[ "$mode" == final ]] && clips="$root/$speaker"
  files=("$clips"/"$prefix"{01..12}.wav)
  mkdir "$run/$speaker"
  for profile in "${profiles[@]}"; do
    stem="$run/$speaker/$profile"
    case "$profile" in
      S1) flags=(--no-initial-prompt --no-normalize) ;;
      S2) flags=(--no-normalize) ;;
      S3) flags=() ;;
    esac
    if [[ "$mode" == dev-a && "$profile" == S3 ]]; then
      # S2 and S3 share the same prompt and raw output. Measure only the mapping here.
      "$python" - "$run/$speaker/S2.jsonl" > "$stem.jsonl" <<'PY'
import json
from pathlib import Path
import sys
from time import perf_counter

from speech.vocabulary import normalize_transcript

for line in Path(sys.argv[1]).read_text().splitlines():
    row = json.loads(line)
    started = perf_counter()
    text = normalize_transcript(row["raw_text"])
    row["normalization_seconds"] = round(perf_counter() - started, 6)
    row["normalized_text"] = row["text"] = text
    print(json.dumps(row, ensure_ascii=False))
PY
    else
      nice -n 10 "$python" -m speech.benchmark "${flags[@]}" "${files[@]}" \
        > "$stem.jsonl" 2> "$stem.log"
    fi
    "$python" -m speech.evaluate "$stem.jsonl" --count 12 --references "$run/references.tsv" \
      --review-out "$stem-review.tsv" > "$stem-automatic.json"
  done
done
sha256sum -c "$run/inputs.sha256"
touch "$run/ready"
