#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

case "${1:-}" in
  dev)
    directory=tmp/stt/lab-dev
    references=speech/vocab-dev.tsv
    prefix=d
    count=15
    ;;
  dev-a)
    directory=tmp/stt/lab-dev-a
    references=speech/vocab-dev-a.tsv
    prefix=a
    count=12
    ;;
  final)
    directory=tmp/stt/lab-final
    references="$directory/references.tsv"
    prefix=f
    count=12
    ;;
  final-a|final-c)
    directory="tmp/stt/lab-final/${1#final-}"
    references=tmp/stt/lab-final/references.tsv
    prefix=f
    count=12
    ;;
  *)
    printf '사용법: bash speech/record_batch.sh {dev|dev-a|final|final-a|final-c} [ALSA 장치]\n' >&2
    exit 2
    ;;
esac

if [[ ! -s "$references" ]]; then
  printf '기준 문장 파일을 찾을 수 없습니다. %s\n' "$references" >&2
  exit 1
fi
if [[ ! -x .venv/bin/python ]]; then
  printf '이 worktree의 .venv/bin/python을 찾을 수 없습니다.\n' >&2
  exit 1
fi

mapfile -t rows < "$references"
if [[ "${rows[0]}" != $'file\treference\tintent\tparts\tdetails' || "${#rows[@]}" -ne $((count + 1)) ]]; then
  printf '기준 TSV에 헤더와 문장 %d개가 필요합니다. %s\n' "$count" "$references" >&2
  exit 1
fi
for ((index = 1; index <= count; index++)); do
  IFS=$'\t' read -r file reference rest <<< "${rows[index]}"
  printf -v expected '%s%02d.wav' "$prefix" "$index"
  if [[ "$file" != "$expected" || -z "$reference" ]]; then
    printf '기준 TSV의 파일명 또는 문장 오류. %s의 %d행\n' "$references" "$((index + 1))" >&2
    exit 1
  fi
  files[index]="$file"
  prompts[index]="$reference"
done

mic="${2:-plughw:2,0}"
mkdir -p -- "$directory"
for ((index = 1; index <= count; index++)); do
  file="${files[index]}"
  target="$directory/$file"
  if [[ -s "$target" ]]; then
    printf '이미 녹음됨: %s\n' "$file"
    continue
  fi
  printf '\n[%s] %s\n' "$file" "${prompts[index]}"
  .venv/bin/python -m speech --record "$target" --mic "$mic" --max-seconds 10
done
printf '\n녹음 목록 처리 완료: %s (%d개)\n' "$directory" "$count"
