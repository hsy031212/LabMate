"""LabMate Korean Whisper command-line entry point."""

import argparse
import json
from pathlib import Path
import resource
from select import select
import sys
from time import monotonic, perf_counter, sleep

from . import SpeechError
from .audio import Recorder, SAMPLE_BYTES, SAMPLE_RATE, read_audio, write_wav
from .stt import DEVICES, MODELS, WhisperSTT
from .vocabulary import LABMATE_PROMPT, normalize_components, normalize_transcript


STOP_TAIL_SECONDS = 0.25


def record_ptt(device: str, max_seconds: int) -> bytes:
    if not sys.stdin.isatty():
        raise SpeechError("Enter 녹음에는 대화형 터미널이 필요합니다. 파일은 --file로 입력하세요.")
    recorder = Recorder(device, max_seconds)
    print("Enter를 눌러 녹음을 시작하세요.", file=sys.stderr)
    input()
    print("마이크 준비 중입니다.", file=sys.stderr)
    recorder.start()
    try:
        print(f"녹음 준비 완료. 지금 말씀하세요. 말을 마친 뒤 Enter를 누르세요. 최대 {max_seconds}초.",
              file=sys.stderr)
        deadline = monotonic() + max_seconds
        while recorder.recording:
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            if select([sys.stdin], [], [], min(0.1, remaining))[0]:
                input()
                sleep(min(STOP_TAIL_SECONDS, max(0, deadline - monotonic())))
                break
    finally:
        pcm = recorder.stop()
    return pcm


def main() -> int:
    parser = argparse.ArgumentParser(description="LabMate 한국어 Whisper STT")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--file", nargs="+", type=Path, help="전사할 음성 파일")
    source.add_argument("--text", action="store_true", help="마이크 대신 키보드 입력")
    source.add_argument("--record", type=Path, metavar="WAV", help="전사 없이 PTT 녹음을 WAV에 저장")
    parser.add_argument("--mic", default="default", help="ALSA 장치명 (예: plughw:2,0)")
    parser.add_argument("--max-seconds", default=10, type=int, help="최대 녹음 시간 (기본 10초)")
    parser.add_argument("--model", choices=MODELS, default="base")
    parser.add_argument("--device", choices=DEVICES, default="cpu")
    parser.add_argument("--initial-prompt", dest="initial_prompt", action="store_true",
                        help="Whisper에 LabMate 실습 용어 제공 (기본값)")
    parser.add_argument("--no-initial-prompt", dest="initial_prompt", action="store_false",
                        help="용어 프롬프트 끄기")
    parser.add_argument("--normalize", dest="normalizer", action="store_const", const=normalize_transcript,
                        help="부품명·주차·수량 표기 정규화 (기본값)")
    parser.add_argument("--normalize-components", dest="normalizer", action="store_const", const=normalize_components,
                        help="부품명만 정규화")
    parser.add_argument("--no-normalize", "--no-normalize-components", dest="normalizer",
                        action="store_const", const=None,
                        help="표기 정규화 끄기")
    parser.add_argument("--confirm", action="store_true", help="출력 전에 전사문을 확인하거나 직접 수정")
    parser.add_argument("--json", action="store_true", help="파일마다 원본·보정·시간을 JSON 한 줄로 출력")
    parser.set_defaults(initial_prompt=True, normalizer=normalize_transcript)
    args = parser.parse_args()
    if args.max_seconds < 1:
        parser.error("--max-seconds는 1 이상이어야 합니다.")
    if args.confirm and (args.text or args.record or not sys.stdin.isatty()):
        parser.error("--confirm은 대화형 터미널의 마이크·파일 전사에서 사용할 수 있습니다.")

    try:
        if args.text:
            print("질문을 입력하고 Enter를 누르세요.", file=sys.stderr)
            text = input().strip()
            if not text:
                raise SpeechError("입력한 문장이 비어 있습니다.")
            print(text)
            return 0
        if args.record:
            if args.record.exists():
                raise SpeechError(f"이미 존재하는 파일입니다. {args.record}")
            write_wav(args.record, record_ptt(args.mic, args.max_seconds))
            print(f"녹음 저장 완료 {args.record}", file=sys.stderr)
            return 0

        model = WhisperSTT(args.model, args.device)
        prompt = LABMATE_PROMPT if args.initial_prompt else None
        print(f"{args.model}/{args.device} 모델 로딩 {model.load_seconds:.3f}초", file=sys.stderr)
        for path in args.file or [None]:
            pcm = read_audio(path) if path is not None else record_ptt(args.mic, args.max_seconds)
            started = perf_counter()
            raw_text = model.transcribe(pcm, initial_prompt=prompt)
            elapsed = perf_counter() - started
            started = perf_counter()
            normalized_text = args.normalizer(raw_text) if args.normalizer else raw_text
            normalization_seconds = perf_counter() - started if args.normalizer else 0.0
            text = normalized_text
            if args.confirm or (args.normalizer and not args.json):
                print(f"원본 전사: {raw_text}\n표기 정규화: {normalized_text}", file=sys.stderr)
            if args.confirm:
                print("Enter로 확정하거나 수정한 문장을 입력하세요. Ctrl+C로 취소할 수 있습니다.", file=sys.stderr)
                text = input().strip() or normalized_text

            duration = len(pcm) / (SAMPLE_RATE * SAMPLE_BYTES)
            peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
            print(f"{path or '마이크'} | 음성 {duration:.3f}초 | 전사 {elapsed:.3f}초 | 최대 RSS {peak_rss:.1f} MiB",
                  file=sys.stderr)
            if args.json:
                print(json.dumps({
                    "file": str(path) if path is not None else None,
                    "raw_text": raw_text,
                    "normalized_text": normalized_text,
                    "text": text,
                    "confirmed": args.confirm,
                    "audio_seconds": round(duration, 6),
                    "load_seconds": round(model.load_seconds, 6),
                    "transcribe_seconds": round(elapsed, 6),
                    "normalization_seconds": round(normalization_seconds, 6),
                    "peak_rss_mib": round(peak_rss, 1),
                }, ensure_ascii=False), flush=True)
            else:
                print(text, flush=True)
        return 0
    except SpeechError as exc:
        print(f"오류: {exc}", file=sys.stderr)
        return 1
    except EOFError:
        print("오류: 터미널 입력이 종료되었습니다.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n사용자가 중단했습니다.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
