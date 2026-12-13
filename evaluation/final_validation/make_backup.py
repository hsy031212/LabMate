"""Make a one-minute captioned backup from the prior live rehearsal and current evidence."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps


SIZE = (1280, 720)
FPS = 20
BACKGROUND = "#111d25"
WHITE = "#f2f5f5"
MUTED = "#b7c5c8"
GREEN = "#9be5bd"
RED = "#ffad9e"
FONT_PATH = "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"
BOLD_PATH = "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf"


def fonts(size, bold=False):
    return ImageFont.truetype(BOLD_PATH if bold else FONT_PATH, size)


def card(kicker, heading, rows, footer):
    slide = Image.new("RGB", SIZE, BACKGROUND)
    draw = ImageDraw.Draw(slide)
    draw.text((78, 77), kicker, font=fonts(26, True), fill=GREEN)
    draw.text((78, 137), heading, font=fonts(58, True), fill=WHITE)
    for i, row in enumerate(rows):
        draw.text((80, 261 + i * 64), row, font=fonts(30), fill=WHITE)
    draw.line((80, 595, 1200, 595), fill="#41535a", width=2)
    draw.text((80, 618), footer, font=fonts(24), fill=MUTED)
    return slide


def video_frame(frame, heading, note, accent):
    crop = cv2.cvtColor(frame[96:1000, 352:1568], cv2.COLOR_BGR2RGB)
    thumbnail = ImageOps.contain(Image.fromarray(crop), (1040, 540))
    slide = Image.new("RGB", SIZE, BACKGROUND)
    slide.paste(thumbnail, ((SIZE[0] - thumbnail.width) // 2, 86))
    draw = ImageDraw.Draw(slide)
    draw.text((55, 34), heading, font=fonts(31, True), fill=accent)
    draw.text((55, 650), note, font=fonts(25), fill=WHITE)
    return slide


def write_slide(writer, slide, seconds):
    frame = cv2.cvtColor(np.asarray(slide), cv2.COLOR_RGB2BGR)
    for _ in range(seconds * FPS):
        writer.write(frame)


def write_clip(writer, capture, first_second, seconds, heading, note, accent):
    source_rate = capture.get(cv2.CAP_PROP_FPS)
    first = round(first_second * source_rate)
    if not capture.set(cv2.CAP_PROP_POS_FRAMES, first):
        raise RuntimeError("Cannot seek in the rehearsal recording.")
    current, frame = first - 1, None
    for n in range(seconds * FPS):
        target = first + int(n * source_rate / FPS)
        while current < target:
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("Rehearsal recording ended before the selected excerpt.")
            current += 1
        writer.write(cv2.cvtColor(np.asarray(video_frame(frame, heading, note, accent)), cv2.COLOR_RGB2BGR))


def backup(args):
    cv2.setNumThreads(1)
    success = json.loads(args.live_log.read_text())["result"]
    log = json.loads(args.live_log.read_text())
    verdict = success["model_output"]["tool_calls"][0]["function"]
    grams = log["inspection"]["weight_sensor"]["grams"]
    hardware = success["hardware"]
    audit = json.loads((args.live_log.parent / "receipt-audit.json").read_text())
    if not (success["ledger_saved"] and any(row["operation"] == success["operation"] and row["receipt"] == 1
                                            for row in audit)):
        raise ValueError("The selected success has no verified ledger receipt.")
    if args.output.exists():
        raise FileExistsError(args.output)

    capture = cv2.VideoCapture(str(args.rehearsal))
    pipeline = (
        "appsrc ! queue max-size-buffers=4 ! videoconvert ! video/x-raw,format=I420 ! "
        'x264enc speed-preset=ultrafast bitrate=3500 threads=1 ! h264parse ! mp4mux faststart=true ! '
        f'filesink location="{args.output}"'
    )
    writer = cv2.VideoWriter(pipeline, cv2.CAP_GSTREAMER, 0, FPS, SIZE)
    if not capture.isOpened() or not writer.isOpened():
        raise RuntimeError("OpenCV must be able to read the rehearsal and use the GStreamer H.264 encoder.")
    try:
        write_slide(writer, card("LabMate", "실습 물품 반납 검수",
                                 ["카메라로 품목과 개수를 확인합니다.", "HX711 실측과 대여 장부를 함께 확인합니다."],
                                 "12월 11일 리허설 영상과 12월 13일 Jetson 검증 기록"), 5)
        write_clip(writer, capture, 106, 15, "정상 반납  ·  12월 11일 리허설",
                   "원박스 한 개를 검출하고 기준 무게 범위에서 반납을 저장합니다.", GREEN)
        write_clip(writer, capture, 66, 15, "비정상 반납  ·  12월 11일 리허설",
                   "원박스와 케이블이 함께 놓여 품목·수량과 무게가 요청과 어긋납니다.", RED)
        write_slide(writer, card("12월 13일 5020 실물 실행 로그", "정상 반납 처리 기록",
                                 [f"Arduino Uno와 초음파 센서 각 1개  ·  HX711 {grams:.2f} g",
                                  f"Qwen {verdict['name']}  ·  SQLite 반납 영수증 확인",
                                  f"Uno 기록  ·  {hardware['led']}  ·  {hardware['servo']}"],
                                 "Arduino 기록은 핀 상태와 시리얼 명령 응답입니다."), 15)
        final_rows = ["검증 앱과 llama.cpp에서 루프백 인터페이스만 사용했습니다.",
                      "동일 Jetson에서 거래 모델 30건의 생성 응답을 받았습니다.",
                      "카메라·저울 입력을 재현하고 장치는 시리얼 응답을 모사했습니다."]
        if args.physical_run:
            physical = json.loads((args.physical_run / "physical-summary.json").read_text())
            voice = json.loads((args.physical_run / "voice-live.json").read_text())
            failed, count = physical["all"]["false_approval_saved"]
            final_rows = [
                f"카메라·HX711·Uno를 연결한 Jetson에서 텍스트 {count}건을 실행했습니다.",
                f"음성 대여도 저장됐고 전사까지 {voice['voice_timing']['after_recording_ms'] / 1000:.2f}초였습니다.",
                f"수량·무게 불일치 {failed}건이 승인돼 시험 장부에 기록됐습니다.",
            ]
        write_slide(writer, card("12월 13일 Jetson 검증", "외부 경로를 차단한 실험",
                                 final_rows, "동결 소스  " + args.revision), 10)
    finally:
        capture.release()
        writer.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rehearsal", type=Path)
    parser.add_argument("live_log", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--physical-run", type=Path)
    backup(parser.parse_args())
