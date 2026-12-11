#!/usr/bin/env python3
"""LabMate INT8 촬영을 안내하고 원본 사진과 촬영 기록을 저장한다."""

import argparse
from collections import Counter
import csv
from datetime import datetime
import fcntl
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import StringIO
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
from threading import Condition, Event, Thread
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

from benchmark import HERE, KST, PROJECT, read_json, sha256


ENGINE_RUN = HERE / "runs/20261208_145305_KST_recovery_M3DNb0"
WEIGHTS = PROJECT / "models/circuitcoach-yolo26n.pt"
TOTALS = {"calibration": 500, "validation": 60}
REFERENCE_ITEMS = (
    ("jetson_box", "Jetson 원박스", "본체와 분리하고 상자의 앞면과 한쪽 면이 보이게 둡니다."),
    ("jetson_unit", "케이스 장착 Jetson 본체", "상자를 치우고 본체와 케이스의 윤곽이 보이게 둡니다."),
    ("issued_usb_cable", "실제 지급 USB 케이블", "본체를 치우고 케이블의 양쪽 단자가 보이게 펼칩니다."),
)
PARTS = {
    "arduino_uno": ("Arduino Uno", "Arduino-Uno"),
    "breadboard": ("브레드보드", "Breadboard"),
    "servo": ("서보", "Servo-Motor"),
    "tact_switch": ("택트 스위치", "Tact-Switch"),
    "led": ("LED", "LED-Light"),
    "ldr": ("조도센서(CdS)", "LDR-Sensor"),
    "resistor": ("저항", "Resistor"),
}
PLACEMENTS = (
    "중앙에 놓고 정면 배치",
    "검수 영역 안에서 왼쪽으로 옮기고 약간 회전",
    "오른쪽으로 옮기고 기울기나 각도 변경",
    "테이블 앞쪽에 놓고, 복수 물품이면 간격 변경",
    "테이블 뒤쪽에 놓고, 복수 물품이면 순서 변경",
)
EMPTY_PLACEMENTS = (
    "빈 작업대 또는 트레이를 중앙에서 촬영",
    "빈 트레이 또는 보이는 실제 배경을 왼쪽 쪽으로 변경",
    "빈 트레이 또는 보이는 실제 배경을 오른쪽 쪽으로 변경",
    "빈 트레이를 테이블 앞쪽에 놓거나 앞쪽의 다른 실제 배경 사용",
    "빈 트레이를 테이블 뒤쪽에 놓거나 뒤쪽의 다른 실제 배경 사용",
)

PREVIEW_HTML = """<!doctype html>
<html lang="ko">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LabMate 촬영 미리보기</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; color: #172426; background: #edf1ef; font: 16px system-ui, sans-serif; }
  main { max-width: 1600px; margin: auto; padding: clamp(16px, 3vw, 42px); }
  h1 { font-size: clamp(24px, 3vw, 34px); margin: 0 0 6px; }
  p { margin: 0; }
  #progress { margin: 18px 0 20px; color: #28564e; font-weight: 600; }
  .views { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
  section { min-width: 0; background: white; border: 1px solid #cbd6d2; border-radius: 12px; overflow: hidden; }
  h2 { font-size: 17px; margin: 0; padding: 13px 16px; }
  .frame { background: #142024; display: grid; place-items: center; aspect-ratio: 16/9; color: #dce7e4; }
  img { width: 100%; height: 100%; object-fit: contain; min-height: 0; }
  #filename { padding: 10px 16px; min-height: 42px; overflow-wrap: anywhere; }
  @media (max-width: 760px) { .views { grid-template-columns: 1fr; } }
</style>
<main>
  <h1>LabMate 촬영 미리보기</h1>
  <p>구도를 맞춘 뒤 터미널에서 Enter를 눌러 저장하세요.</p>
  <p id="progress" role="status">카메라 연결 중</p>
  <div class="views">
    <section><h2>실시간 카메라</h2><div class="frame"><img src="/live.mjpg" alt="실시간 카메라 영상"></div></section>
    <section><h2>마지막 저장 원본</h2><div class="frame"><span id="empty">저장한 사진이 여기에 표시됩니다.</span><img id="last" alt="마지막으로 저장한 원본 사진" hidden></div><p id="filename"></p></section>
  </div>
</main>
<script>
  let revision = null;
  async function update() {
    try {
      const response = await fetch('/state', {cache: 'no-store'});
      const state = await response.json();
      document.querySelector('#progress').textContent = state.progress;
      if (state.revision !== revision) {
        revision = state.revision;
        const last = document.querySelector('#last');
        last.src = '/last.jpg?v=' + encodeURIComponent(revision);
        last.hidden = false;
        document.querySelector('#empty').hidden = true;
        document.querySelector('#filename').textContent = state.filename;
      }
    } catch {
      document.querySelector('#progress').textContent = '촬영 도구와 연결이 끊겼습니다.';
    }
    setTimeout(update, 650);
  }
  update();
</script>
</html>
"""


def now():
    return datetime.now(KST).isoformat(timespec="microseconds")


def sync_dir(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    with temporary.open("xb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)
    sync_dir(path.parent)


def save_json(path, value):
    write_atomic(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def prompt(message):
    # CPython can send TTY input prompts to stderr, which holds the camera log.
    print(message, end="", flush=True)
    return input()


def key_for_label(label):
    for key, (_, model_label) in PARTS.items():
        if model_label == label:
            return key
    return re.sub(r"[^0-9a-z]+", "_", label.casefold()).strip("_")


def label_map(model):
    return {key_for_label(label): label for label in model["classes"].values()}


def part_name(key, labels):
    return PARTS[key][0] if key in PARTS else labels[key]


def describe(items, labels):
    return " + ".join(f"{part_name(key, labels)} {count}개" for key, count in items.items()) or "빈 장면"


def read_counts(value, labels, limits=None):
    raw = json.loads(value)
    if not isinstance(raw, dict):
        raise ValueError("물품별 수량을 JSON 객체로 입력하세요.")
    aliases = {name.casefold(): key for key, label in labels.items() for name in (key, label)}
    counts = {}
    for name, count in raw.items():
        key = aliases.get(name.casefold())
        if key is None or key in counts or type(count) is not int or count < 0:
            raise ValueError(f"모델 클래스와 수량을 확인하세요 ({name})")
        if limits is not None and count > limits.get(key, 0):
            raise ValueError(f"확인한 실물 수량을 초과했습니다 ({name})")
        counts[key] = count
    return {key: count for key, count in counts.items() if count}


def requested_groups(split, inventory):
    uno, board, servo, tact, led, ldr, resistor = PARTS
    if split == "calibration":
        definitions = [
            ("C01", "빈 장면", 2, {}, "빈 작업대의 실제 배경을 바꿉니다."),
            ("C01", "빈 장면", 2, {}, "빈 트레이의 위치와 방향을 바꿉니다."),
            ("C02", "Arduino Uno", 10, {uno: 1}, "USB 단자 방향·보드 회전·케이블 유무를 바꿉니다."),
            ("C03", "브레드보드", 10, {board: 1}, "세로·가로·대각과 실제 시연할 크기나 색을 섞습니다."),
            ("C04", "서보", 8, {servo: 1}, "몸체와 혼을 보이게 두고 케이블 방향을 바꿉니다."),
            ("C05", "택트 스위치", 9, {tact: 1}, "무광 검수 구역에서 몸체와 검은 버튼이 보이게 놓습니다."),
            ("C06", "LED", 8, {led: 1}, "실제로 쓸 색과 방향을 섞고 시연 때와 같은 점등 상태로 둡니다."),
            ("C07", "조도센서", 7, {ldr: 1}, "CdS 감광면이 보이게 두고 위치·방향을 바꿉니다."),
            ("C08", "저항", 8, {resistor: 1}, "몸체를 보이게 놓고 실제 사용할 유형을 섞습니다."),
            ("C09", "한 종류 여러 개", 3, {uno: 2}, "두 보드의 방향·순서·간격을 바꿉니다."),
            ("C09", "한 종류 여러 개", 3, {board: 2}, "두 보드의 방향·순서·간격을 바꿉니다."),
            ("C09", "한 종류 여러 개", 1, {led: 2}, "LED의 방향·순서·간격을 바꿉니다."),
            ("C09", "한 종류 여러 개", 1, {led: 3 if inventory.get(led, 0) >= 3 else 2}, "LED의 색·방향·간격을 바꿉니다."),
            ("C09", "한 종류 여러 개", 1, {resistor: 2}, "저항이 서로 구별되게 놓고 간격을 바꿉니다."),
            ("C09", "한 종류 여러 개", 1, {resistor: 3 if inventory.get(resistor, 0) >= 3 else 2}, "저항 몸체의 방향과 순서를 바꿉니다."),
            ("C10", "일반 혼합", 6, {uno: 1, board: 1}, "검수면에서 각 물품 몸체가 보이게 놓습니다."),
            ("C10", "일반 혼합", 5, {uno: 1, led: 2}, "LED 두 개가 각각 보이도록 간격을 바꿉니다."),
            ("C10", "일반 혼합", 5, {board: 1, tact: 1, ldr: 1}, "소형 부품을 실제 검수 구역에 두고 위치를 바꿉니다."),
            ("C11", "어려운 혼합 · 누락", 4, {uno: 1, tact: 1}, "일반 혼합에서 일부가 빠진 배치를 구성합니다."),
            ("C11", "어려운 혼합 · 추가", 3, {uno: 1, board: 1, led: 1}, "기본 조합에 다른 물품을 하나 추가합니다."),
            ("C11", "어려운 혼합 · 약한 겹침", 3, {servo: 1, board: 1}, "케이블이나 물품이 살짝 겹치되 몸체가 보이게 합니다."),
        ]
    else:
        multiple = next((key for key in (led, *inventory) if inventory.get(key, 0) >= 2), led)
        definitions = [
            ("V01", "빈 장면", 1, {}, "검증용 빈 배경을 새로 구성합니다."),
            *(("V02", "단일 물품", 1, {key: 1}, "캘리브레이션과 다른 위치·각도로 새로 배치합니다.") for key in PARTS),
            ("V03", "한 종류 여러 개", 1, {multiple: 3 if inventory.get(multiple, 0) >= 3 else 2}, "같은 종류 2~3개를 각각 식별할 수 있게 배치합니다."),
            ("V04", "일반 혼합", 1, {uno: 1, board: 1}, "일반 혼합 배치를 새로 만듭니다."),
            ("V04", "일반 혼합", 1, {board: 1, tact: 1, ldr: 1}, "소형 부품을 포함한 혼합 배치를 새로 만듭니다."),
            ("V05", "누락·추가 혼합", 1, {uno: 1, board: 1, led: 1}, "일부가 빠지거나 다른 물품이 추가된 장면을 새로 만듭니다."),
        ]
    return definitions


def make_plan(split, inventory, labels):
    numbers = Counter()
    assigned = Counter()
    groups = []
    for scene, title, quantity, requested, note in requested_groups(split, inventory):
        for _ in range(quantity):
            numbers[scene] += 1
            items = {key: min(count, inventory[key]) for key, count in requested.items() if key in inventory}
            shortages = {key: count for key, count in requested.items() if count > inventory.get(key, 0)}
            alternatives = [key for key, count in inventory.items() if count >= sum(requested.values())]
            if shortages and len(requested) == 1 and sum(requested.values()) > 1 and alternatives:
                replacement = min(alternatives, key=lambda key: (assigned[key], key))
                items = {replacement: sum(requested.values())}
            else:
                for key, count in shortages.items():
                    missing = count - items.get(key, 0)
                    compatible = "push_switch" if key == "tact_switch" else None
                    candidates = sorted(
                        (other for other in inventory if other not in items),
                        key=lambda other: (other != compatible, inventory[other] < missing, assigned[other], other),
                    )
                    for other in candidates:
                        items[other] = min(missing, inventory[other])
                        missing -= items[other]
                        if missing == 0:
                            break
            for key in items:
                assigned[key] += 1
            reason = ""
            if shortages:
                short = ", ".join(f"{part_name(key, labels)} {count}개 필요, {inventory.get(key, 0)}개 확인"
                                  for key, count in shortages.items())
                reason = f"{short}. 실제 보유 물품으로 재배정."
                if sum(items.values()) < sum(requested.values()):
                    reason += " 보유 수량에 맞춰 동시 물품 수를 줄임."
            if requested and not items:
                raise ValueError("촬영할 실물을 적어도 한 종류 확인해야 합니다.")
            groups.append({"scene": scene, "title": title, "bundle": numbers[scene],
                           "requested": requested, "items": items, "reason": reason,
                           "note": note if not reason or scene in {"C11", "V05"} else
                           "재배정 물품이 각각 보이게 놓고 배치와 방향을 바꿉니다."})
    for group in groups:
        group["bundles_in_scene"] = numbers[group["scene"]]
    if len(groups) * 5 != TOTALS[split]:
        raise ValueError(f"{split} 묶음 합계를 확인하세요.")
    return groups


def shot_id(group, number):
    return f"{group['scene']}_B{group['bundle']:02d}_P{number:02d}"


def plan_slots(plan, split):
    return {shot_id(group, number): (group, number)
            for group in plan["groups"][split] for number in range(1, 6)}


def shot_instruction(group, number, expected=None):
    items = group["items"] if expected is None else expected
    return items, (PLACEMENTS if items else EMPTY_PLACEMENTS)[number - 1]


def write_guides(root):
    plan = read_json(root / "calibration/capture_plan.json")
    counts_path = root / "validation/bundle_counts.json"
    confirmed = read_json(counts_path) if counts_path.is_file() else {}
    columns = ("촬영 번호", "장면", "묶음", "품목과 수량", "구도", "장면 안내", "수량 기준")
    for split in TOTALS:
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(columns)
        for shot, (group, number) in plan_slots(plan, split).items():
            key = f"{group['scene']}_B{group['bundle']:02d}"
            actual = confirmed.get(key) if split == "validation" else None
            items, position = shot_instruction(group, number, actual)
            writer.writerow((shot, group["title"], f"{group['bundle']}/{group['bundles_in_scene']}",
                             describe(items, plan["labels"]), position, group["note"],
                             "실물 확인" if actual is not None else "촬영 계획"))
        path = root / split / "shooting-guide.csv"
        write_atomic(path, output.getvalue().encode("utf-8-sig"))
        print(path)


def read_shot(directory):
    record = read_json(directory / "capture.json")
    image = directory / f"{directory.name}.jpg"
    if record["shot_id"] != directory.name or record["sha256"] != sha256(image):
        raise ValueError(f"사진과 촬영 기록을 대조할 수 없습니다 ({directory})")
    return record


def read_captures(root, plan, split):
    image_dir = root / split / "images"
    slots = plan_slots(plan, split)
    records = {}
    if image_dir.is_dir():
        for directory in image_dir.iterdir():
            if directory.is_dir() and directory.name in slots:
                record = read_shot(directory)
                group, number = slots[directory.name]
                expected_file = f"{split}/images/{directory.name}/{directory.name}.jpg"
                if (record["file"] != expected_file or record["split"] != split
                        or record["scene"] != group["scene"] or record["bundle"] != group["bundle"]
                        or record["number"] != number or record["size"] != plan["camera"]["size"]):
                    raise ValueError(f"촬영 계획과 사진 기록이 다릅니다 ({directory})")
                records[directory.name] = record
        tracked = {root / record["file"] for record in records.values()}
        actual = {path for path in image_dir.rglob("*")
                  if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}}
        if actual != tracked:
            extra = sorted(str(path.relative_to(root)) for path in actual - tracked)
            raise ValueError(f"{split}/images에 촬영 기록에 연결되지 않은 사진이 있습니다 ({', '.join(extra[:4])})")
    return [records[key] for key in slots if key in records]


def progress_csv(records):
    columns = ("file", "split", "shot_id", "scene", "bundle", "number", "placement",
               "width", "height", "expected_counts", "planned_counts", "allocation_reason", "sha256", "captured_at")
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for record in records:
        writer.writerow(record | {
            "width": record["size"][0], "height": record["size"][1],
            "expected_counts": "" if record["expected_counts"] is None else json.dumps(record["expected_counts"], ensure_ascii=False),
            "planned_counts": json.dumps(record["planned_counts"], ensure_ascii=False),
        })
    return output.getvalue().encode("utf-8-sig")


def refresh_csv(root, split, records):
    write_atomic(root / split / "progress.csv", progress_csv(records))


def status_report(root, verify=False):
    path = root / "calibration/capture_plan.json"
    plan = read_json(path) if path.is_file() else None
    complete = plan is not None
    counts = {}
    hashes = {}
    bundle_path = root / "validation/bundle_counts.json"
    bundles = read_json(bundle_path) if bundle_path.is_file() else {}
    for split, total in TOTALS.items():
        images = root / split / "images"
        actual = sum(p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
                     for p in images.rglob("*"))
        records = read_captures(root, plan, split) if plan else []
        if actual and plan is None:
            raise ValueError(f"{split}: 촬영 계획 없이 원본 {actual}장이 있습니다.")
        by_id = {r["shot_id"] for r in records}
        slots = plan_slots(plan, split) if plan else {}
        following = next((key for key in slots if key not in by_id), None) if plan else (
            "C01_B01_P01" if split == "calibration" else "V01_B01_P01")
        label = "캘리브레이션" if split == "calibration" else "검증"
        progress = root / split / "progress.csv"
        csv_ok = progress.is_file() and progress.read_bytes() == progress_csv(records)
        pending = root / split / ".pending"
        pending_count = len(list(pending.iterdir())) if pending.is_dir() else 0
        print(f"{label} 유효 {len(records)}/{total}장 · 실제 원본 {actual}장 · 다음 {following or '완료'}"
              f" · 진행 CSV {'일치' if csv_ok else '없음' if not progress.is_file() else '불일치'}"
              + (f" · 복구 대기 {pending_count}장" if pending_count else ""))
        if records:
            last = max(records, key=lambda r: r["captured_at"])
            print(f"  최근 원본 {root / last['file']}")
        if following and plan:
            group, number = slots[following]
            key = f"{group['scene']}_B{group['bundle']:02d}"
            items, position = shot_instruction(group, number, bundles.get(key) if split == "validation" else None)
            print(f"  다음 배치 · {group['title']} · {describe(items, plan['labels'])} · {position}")
        counts[split] = len(records)
        hashes[split] = {r["sha256"] for r in records}
        if verify:
            import cv2

            for record in records:
                image = cv2.imread(str(root / record["file"]))
                if image is None or list(image.shape[:2][::-1]) != record["size"]:
                    raise ValueError(f"JPEG 디코딩 또는 실제 해상도 불일치 ({record['file']})")
                if split == "validation":
                    expected = record["expected_counts"]
                    key = f"{record['scene']}_B{record['bundle']:02d}"
                    if (not isinstance(expected, dict) or bundles.get(key) != expected
                            or read_counts(json.dumps(expected), plan["labels"], plan["inventory"]) != expected):
                        raise ValueError(f"검증 실물 수량과 묶음 기록 불일치 ({record['shot_id']})")
            complete = complete and actual == len(records) == total and csv_ok and not pending_count
    duplicates = len(hashes["calibration"] & hashes["validation"])
    within = sum(counts[name] - len(values) for name, values in hashes.items())
    print(f"세트 간 SHA-256 중복 {duplicates}건 · 세트 내부 중복 {within}건")
    if verify:
        reserved = {item["sha256"] for item in read_json(ENGINE_RUN / "inputs/sources.json").values()}
        reuse = len((hashes["calibration"] | hashes["validation"]) & reserved)
        print(f"고정 벤치마크 입력과 중복 {reuse}건")
        complete = complete and not (duplicates or within or reuse)
        print("촬영 560장 검수 통과" if complete else "촬영 560장 검수 미완료")
    return complete


def archive(directory, split_dir):
    target = split_dir / "retakes" / f"{directory.name}_{uuid4().hex[:12]}"
    target.parent.mkdir(parents=True, exist_ok=True)
    directory.rename(target)
    sync_dir(target.parent)
    sync_dir(directory.parent)
    return target


def recover_staged(split_dir):
    pending = split_dir / ".pending"
    if not pending.is_dir():
        return
    valid = list(pending.iterdir())
    for directory in valid:
        destination = split_dir / "images" / directory.name
        try:
            read_shot(directory)
        except (OSError, ValueError, KeyError):
            archive(directory, split_dir)
            continue
        if destination.exists():
            archive(directory, split_dir)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            directory.rename(destination)
            sync_dir(destination.parent)
            sync_dir(pending)


def commit_shot(root, record, jpeg, retake):
    split_dir = root / record["split"]
    key = record["shot_id"]
    pending = split_dir / ".pending" / key
    destination = split_dir / "images" / key
    if destination.exists() != retake:
        raise ValueError(f"저장할 컷의 상태가 바뀌었습니다 ({key})")
    destination.parent.mkdir(parents=True, exist_ok=True)
    pending.mkdir(parents=True)
    write_atomic(pending / f"{key}.jpg", jpeg)
    record["sha256"] = sha256(pending / f"{key}.jpg")
    save_json(pending / "capture.json", record)
    sync_dir(pending.parent)
    old = archive(destination, split_dir) if retake else None
    pending.rename(destination)
    sync_dir(destination.parent)
    sync_dir(pending.parent)
    return old


def video_path(value):
    path = Path(f"/dev/video{value}" if value.isdecimal() else value)
    resolved = path.resolve(strict=True)
    if not re.fullmatch(r"/dev/video\d+", str(resolved)) or not resolved.is_char_device():
        raise ValueError(f"V4L2 카메라 경로를 확인하세요 ({path})")
    return resolved


def camera_holders(device):
    if not shutil.which("fuser"):
        return []
    result = subprocess.run(["fuser", str(device)], capture_output=True, text=True, check=False, timeout=5)
    holders = []
    for match in re.finditer(r"\b\d+\b", result.stdout):
        pid = match[0]
        if int(pid) == os.getpid():
            continue
        try:
            proc = Path("/proc") / pid
            command = (proc / "comm").read_text().strip()
            args = (proc / "cmdline").read_bytes().decode(errors="replace").split("\0")
            script = next((Path(arg).name for arg in args[1:] if arg.endswith(".py") and not arg.startswith("-")), None)
            if script is None and "-m" in args:
                position = args.index("-m") + 1
                if position < len(args) and re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9.]*", args[position]):
                    script = args[position]
            holders.append(f"{script or command} (PID {pid})")
        except OSError:
            holders.append(f"PID {pid}")
    return holders


class Camera:
    def __init__(self, args, preview_enabled=True):
        import cv2

        self.cv2 = cv2
        device = video_path(args.camera)
        holders = camera_holders(device)
        if holders:
            raise RuntimeError(f"{device} 사용 중인 앱 {' · '.join(holders)}")
        self.cap = cv2.VideoCapture(str(device), cv2.CAP_V4L2)
        try:
            if not self.cap.isOpened():
                raise RuntimeError(f"{device}를 열 수 없습니다. 장치 권한과 점유 앱을 확인하세요.")
            if args.camera_720p:
                self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            ok, self.frame = self.cap.read()
            if not ok or self.frame is None:
                holders = camera_holders(device)
                raise RuntimeError(f"{device} 프레임 수신 실패" + (f" {' · '.join(holders)}" if holders else ""))
            sys_device = Path("/sys/class/video4linux") / device.name
            stable = next((str(alias) for alias in sorted(Path("/dev/v4l/by-id").glob("*"))
                           if alias.resolve() == device), str(device))
            native = int(self.cap.get(cv2.CAP_PROP_FOURCC))
            fourcc = "".join(chr((native >> (8 * n)) & 255) for n in range(4)).strip("\0")
            height, width = self.frame.shape[:2]
            self.details = {"device": str(device), "identity": stable, "size": [width, height], "fourcc": fourcc,
                            "name": (sys_device / "name").read_text().strip(),
                            "requested_720p": args.camera_720p}
        except BaseException:
            self.cap.release()
            raise
        self.changed = Condition()
        self.stopped = Event()
        self.sequence = 0
        self.preview_sequence = 0
        self.preview_frame = None
        self.error = None
        self.worker = Thread(target=self.read_loop, daemon=True) if preview_enabled else None
        if self.worker is not None:
            self.worker.start()

    def read_loop(self):
        last_preview = 0
        try:
            while not self.stopped.is_set():
                ok, frame = self.cap.read()
                if not ok or frame is None:
                    raise RuntimeError("카메라 연결이 끊겼습니다.")
                if list(frame.shape[:2][::-1]) != self.details["size"]:
                    raise RuntimeError("카메라 프레임 크기가 바뀌었습니다.")
                with self.changed:
                    self.sequence += 1
                    self.frame = frame
                    self.changed.notify_all()
                clock = monotonic()
                if clock - last_preview >= 0.10:
                    width, height = self.details["size"]
                    if width > 900:
                        frame = self.cv2.resize(frame, (900, round(900 * height / width)), interpolation=self.cv2.INTER_AREA)
                    ok, image = self.cv2.imencode(".jpg", frame, [self.cv2.IMWRITE_JPEG_QUALITY, 75])
                    if ok:
                        with self.changed:
                            self.preview_sequence += 1
                            self.preview_frame = image.tobytes()
                            self.changed.notify_all()
                        last_preview = clock
        except (RuntimeError, self.cv2.error) as exc:
            with self.changed:
                self.error = str(exc)
                self.changed.notify_all()
        finally:
            self.cap.release()

    def next_frame(self):
        with self.changed:
            sequence = self.sequence
            fresh = self.changed.wait_for(lambda: self.error or self.sequence != sequence, timeout=5)
            if not fresh or self.error:
                raise RuntimeError(self.error or "카메라에서 새 프레임이 오지 않습니다.")
            return self.frame.copy()

    def preview_after(self, sequence):
        with self.changed:
            self.changed.wait_for(
                lambda: self.stopped.is_set() or self.error or self.preview_sequence != sequence, timeout=3,
            )
            if self.stopped.is_set() or self.error:
                return None
            return self.preview_sequence, self.preview_frame

    def close(self):
        if self.worker is None:
            self.cap.release()
        else:
            self.stopped.set()
            with self.changed:
                self.changed.notify_all()
            self.worker.join(timeout=2)


class Preview:
    def __init__(self, camera, port=5003):
        self.camera = camera
        self.progress = "촬영 준비 중"
        self.last = None
        preview = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def payload(self, body, content_type):
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                path = urlsplit(self.path).path
                try:
                    if path == "/":
                        self.payload(PREVIEW_HTML.encode(), "text/html; charset=utf-8")
                    elif path == "/state":
                        last = preview.last
                        state = {"progress": preview.camera.error or preview.progress,
                                 "filename": last[0] if last else None, "revision": last[1] if last else None}
                        self.payload(json.dumps(state, ensure_ascii=False).encode(), "application/json; charset=utf-8")
                    elif path == "/last.jpg" and preview.last:
                        self.payload(preview.last[2], "image/jpeg")
                    elif path == "/live.mjpg":
                        self.connection.settimeout(5)
                        self.send_response(200)
                        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                        self.send_header("Cache-Control", "no-store")
                        self.end_headers()
                        sequence = -1
                        while (current := preview.camera.preview_after(sequence)) is not None:
                            number, jpeg = current
                            if jpeg is not None and number != sequence:
                                self.wfile.write(f"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n".encode())
                                self.wfile.write(jpeg + b"\r\n")
                            sequence = number
                    else:
                        self.send_error(404)
                except (ConnectionError, TimeoutError):
                    pass

        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError as exc:
            raise RuntimeError(f"미리보기 포트 {port}를 열 수 없습니다 ({exc})") from exc
        self.worker = Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()

    def show_saved(self, record, jpeg):
        self.last = (Path(record["file"]).name, record["captured_at"], jpeg)

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.worker.join(timeout=2)


def parse_roi(mode, coords):
    bounds = list(map(float, coords))
    if len(bounds) != 4 or not (0 <= bounds[0] < bounds[2] <= 1 and 0 <= bounds[1] < bounds[3] <= 1):
        raise ValueError("ROI는 0~1 범위의 LEFT TOP RIGHT BOTTOM입니다.")
    return {"mode": mode, "bounds": bounds}


def select_roi(args):
    if args.no_roi:
        return {"mode": "none", "bounds": None}
    if args.small_parts_roi is not None:
        return parse_roi("small_parts", args.small_parts_roi)
    if args.button_roi is not None:
        return parse_roi("button", args.button_roi)
    while True:
        answer = prompt("발표 ROI 설정 [none / --small-parts-roi L T R B / --button-roi L T R B] ").split()
        if answer in (["none"], ["없음"]):
            return {"mode": "none", "bounds": None}
        if answer and answer[0] == "q":
            return None
        try:
            flag = {"--small-parts-roi": "small_parts", "--button-roi": "button"}[answer[0]]
            return parse_roi(flag, answer[1:])
        except (IndexError, KeyError, ValueError):
            print("실제 발표 실행 인자를 입력하세요. ROI를 사용하지 않으면 none을 입력합니다.")


def confirm_plan(root, args, camera, model, preview):
    labels = label_map(model)
    path = root / "calibration/capture_plan.json"
    if path.is_file():
        plan = read_json(path)
        if plan["weights_sha256"] != model["weights_sha256"] or plan["onnx_sha256"] != model["onnx_sha256"]:
            raise ValueError("이 촬영 계획의 모델 해시가 달라졌습니다.")
        for field in ("identity", "size", "fourcc"):
            if plan["camera"][field] != camera.details[field]:
                raise ValueError(f"처음 저장한 카메라 설정으로 맞추세요 ({field} {plan['camera'][field]})")
        if any((args.no_roi, args.small_parts_roi, args.button_roi)) and plan["roi"] != select_roi(args):
            raise ValueError("이 촬영 계획에 저장한 ROI 설정으로 실행하세요.")
        print(f"기존 촬영 계획 재개 · ROI {plan['roi']} · 실물 {describe(plan['inventory'], labels)}")
        return plan
    if args.split != "calibration" or args.retake:
        raise ValueError("캘리브레이션 촬영 계획을 먼저 만들어야 합니다.")
    preview.progress = "캘리브레이션 준비 · 터미널에서 발표용 ROI 입력"
    roi = select_roi(args)
    if roi is None:
        return None
    print("실물을 확인한 뒤 사용 가능한 수량을 입력하세요. 미보유 항목은 생략하거나 0으로 둡니다.")
    print('입력 형식 {"arduino_uno":2,"breadboard":1,"led":3}')
    print('택트와 푸시 스위치는 서로 다른 클래스입니다. 푸시 스위치는 "Push-Switch"로 입력하세요.')
    while True:
        preview.progress = "캘리브레이션 준비 · 터미널에 실제 보유 부품 수량 입력"
        answer = prompt("실물 수량 JSON · q 종료 > ").strip()
        if answer == "q":
            return None
        try:
            inventory = read_counts(answer, labels)
            if not inventory:
                raise ValueError("실제로 시연할 물품을 적어도 한 종류 입력하세요.")
            groups = {split: make_plan(split, inventory, labels) for split in TOTALS}
        except ValueError as exc:
            print(exc)
            continue
        print(f"확인한 실물 {describe(inventory, labels)}")
        for split, entries in groups.items():
            changes = Counter((g["scene"], describe(g["requested"], labels), describe(g["items"], labels), g["reason"])
                              for g in entries if g["reason"])
            for (scene, original, replacement, reason), count in changes.items():
                print(f"{split} {scene} {count}묶음 / {5 * count}장 · {original} → {replacement} · {reason}")
            print(f"{split} {len(entries)}묶음 / {TOTALS[split]}장 · 재배정 {sum(changes.values()) * 5}장")
        print("미리보기에서 발표 카메라의 높이·기울기·검수면을 확인하세요.")
        preview.progress = "캘리브레이션 준비 · 터미널에서 촬영표 확정"
        confirmation = prompt("Enter로 확정 · e 수량 수정 · q 종료 > ").strip()
        if confirmation == "q":
            return None
        if confirmation:
            continue
        plan = {"created_at": now(), "weights_sha256": model["weights_sha256"], "onnx_sha256": model["onnx_sha256"],
                "camera": camera.details, "roi": roi, "inventory": inventory, "labels": labels, "groups": groups}
        save_json(path, plan)
        return plan


def validation_counts(root, plan, group, records):
    path = root / "validation/bundle_counts.json"
    bundles = read_json(path) if path.is_file() else {}
    key = f"{group['scene']}_B{group['bundle']:02d}"
    if key in bundles:
        return bundles[key]
    if any(record["shot_id"].startswith(key + "_") for record in records):
        raise ValueError(f"이미 저장한 검증 묶음의 실제 수량 기록이 없습니다 ({key})")
    labels = plan["labels"]
    proposal = json.dumps(group["items"], ensure_ascii=False)
    while True:
        answer = prompt(f"검증 {key} 보이는 실물 수량 JSON · Enter는 {proposal} 확인 · q 종료 > ").strip()
        if answer == "q":
            return None
        try:
            counts = read_counts(answer or proposal, labels, plan["inventory"])
        except ValueError as exc:
            print(exc)
            continue
        print("실제 수량 매핑 " + (", ".join(f"{name}→{labels[name]} {count}개" for name, count in counts.items()) or "{} (빈 장면)"))
        check = prompt("다섯 컷에서 이 수량이 보이도록 배치한 경우 Enter · e 수정 · q 종료 > ").strip()
        if check == "q":
            return None
        if not check:
            bundles[key] = counts
            save_json(path, bundles)
            return counts


def similar_pose(cv2, frame, previous):
    import numpy as np

    def gray(image):
        return cv2.GaussianBlur(cv2.resize(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (320, 180)), (3, 3), 0)

    change = gray(frame).astype(np.float32) - gray(previous)
    return np.percentile(np.abs(change - np.median(change)), 99.9) < 6


def take_picture(root, split, camera, group, number, records, prior_hashes, retake, expected):
    key = shot_id(group, number)
    frame = camera.next_frame()
    ok, encoded = camera.cv2.imencode(".jpg", frame, [camera.cv2.IMWRITE_JPEG_QUALITY, 96])
    if not ok:
        raise RuntimeError("원본 JPEG를 저장할 수 없습니다.")
    jpeg = encoded.tobytes()
    if hashlib.sha256(jpeg).hexdigest() in prior_hashes:
        print("두 세트에 이미 기록된 것과 같은 파일입니다. 위치·각도·간격을 바꿔 다시 촬영하세요.")
        return None
    if records:
        previous = max(records, key=lambda record: record["captured_at"])
        reference = camera.cv2.imread(str(root / previous["file"]))
        if reference is not None and similar_pose(camera.cv2, frame, reference):
            if prompt("이전 저장 컷과 매우 비슷합니다. 실제로 재배치했으면 y · 그 외 취소 > ").strip().lower() != "y":
                return None
    _, placement = shot_instruction(group, number, expected)
    record = {
        "shot_id": key, "file": f"{split}/images/{key}/{key}.jpg",
        "split": split, "scene": group["scene"], "bundle": group["bundle"], "number": number,
        "placement": placement, "size": camera.details["size"], "expected_counts": expected,
        "planned_counts": group["items"], "allocation_reason": group["reason"], "captured_at": now(),
    }
    old = commit_shot(root, record, jpeg, retake)
    if old is not None:
        print(f"이전 원본 보관 {old}")
    prior_hashes.add(record["sha256"])
    return record, jpeg


def capture_references(root, camera, preview, logger, retake=None):
    recorded = {}
    if retake:
        for key, _, _ in REFERENCE_ITEMS:
            directory = root / "references/images" / key
            if directory.is_dir():
                record = read_shot(directory)
                recorded[key] = {"file": record["file"], "sha256": record["sha256"]}
        if retake not in recorded:
            raise ValueError(f"재촬영할 구성품 원본이 없습니다 ({retake}).")
    for key, title, instruction in REFERENCE_ITEMS:
        if retake and key != retake:
            continue
        directory = root / "references/images" / key
        if directory.exists() and not retake:
            record = read_shot(directory)
            preview.show_saved(record, (root / record["file"]).read_bytes())
            print(f"별도 원본 확인 {root / record['file']}")
        else:
            preview.progress = f"별도 구성품 촬영 · {title} · {instruction}"
            print(preview.progress)
            while True:
                choice = prompt("Enter 촬영 · q 종료 > ").strip().lower()
                if choice == "q":
                    return False
                if not choice:
                    break
            frame = camera.next_frame()
            ok, jpeg = camera.cv2.imencode(".jpg", frame, [camera.cv2.IMWRITE_JPEG_QUALITY, 96])
            if not ok:
                raise RuntimeError("구성품 JPEG 인코딩 실패")
            data = jpeg.tobytes()
            record = {"shot_id": key, "split": "references", "file": f"references/images/{key}/{key}.jpg",
                      "item": title, "size": camera.details["size"], "camera": camera.details["identity"],
                      "captured_at": now()}
            previous = commit_shot(root, record, data, bool(retake))
            preview.show_saved(record, data)
            print(f"별도 원본 저장 {root / record['file']}", flush=True)
            if previous is not None:
                print(f"이전 구성품 원본 보관 {previous}")
            logger.info("saved reference %s sha256=%s", record["file"], record["sha256"])
        recorded[key] = {"file": record["file"], "sha256": record["sha256"]}
        components = ("jetson_box", "jetson_unit")
        save_json(root / "references/manifest.json", {
            "source": "manual_component_photos",
            "jetson": {"components": list(components),
                       "photographed_sets": int(all(key in recorded for key in components))},
            "issued_usb_cable": {"photographed": "issued_usb_cable" in recorded},
            "photos": recorded,
        })
    preview.progress = f"별도 구성품 {len(recorded)}/3장 저장 · 캘리브레이션·검증 집계 제외"
    return True


def capture(root, args, camera, preview, plan, logger):
    split = args.split
    records = read_captures(root, plan, split)
    other_split = "validation" if split == "calibration" else "calibration"
    other = read_captures(root, plan, other_split)
    if split == "validation" and len(other) != TOTALS["calibration"]:
        raise ValueError(f"검증 전에 캘리브레이션 500장을 완료하세요 ({len(other)}/500).")
    prior_hashes = {record["sha256"] for record in records + other}
    if len(prior_hashes) != len(records) + len(other):
        raise ValueError("두 세트의 저장 원본에 동일 SHA-256이 있습니다.")
    by_id = {record["shot_id"]: record for record in records}
    slots = plan_slots(plan, split)
    refresh_csv(root, split, records)
    if records:
        last = max(records, key=lambda record: record["captured_at"])
        preview.show_saved(last, (root / last["file"]).read_bytes())
    if args.retake and args.retake not in by_id:
        raise ValueError(f"현재 세트에서 저장했던 컷 번호를 입력하세요 ({args.retake}).")
    retake = args.retake
    newly_saved = 0
    limit = args.limit
    while True:
        remaining = next((key for key in slots if key not in by_id), None)
        reached = not remaining or (limit is not None and newly_saved >= limit)
        if not retake and reached:
            preview.progress = f"{split} {len(by_id)}/{TOTALS[split]}장 저장"
            continuation = f" · 다음 {remaining} · c 계속 촬영" if remaining else ""
            choice = prompt(f"{preview.progress} · 미리보기 확인{continuation} · r [컷 번호] 재촬영 · Enter 종료 > ").strip()
            if choice == "c" and remaining:
                limit = None
                continue
        else:
            key = retake or remaining
            group, number = slots[key]
            expected = None
            preview.progress = (f"{split} · {group['scene']} {group['title']} · 묶음 "
                                f"{group['bundle']}/{group['bundles_in_scene']} · 다음 {key} · "
                                f"전체 {len(by_id)}/{TOTALS[split]}")
            if split == "validation":
                expected = validation_counts(root, plan, group, list(by_id.values()))
                if expected is None:
                    break
            items, placement = shot_instruction(group, number, expected)
            preview.progress = (
                f"{split} · {group['scene']} {group['title']} · 묶음 {group['bundle']}/{group['bundles_in_scene']} · "
                f"다음 {key} ({number}/5) · {describe(items, plan['labels'])} · {placement} "
                f"· 전체 {len(by_id)}/{TOTALS[split]}"
            )
            print(preview.progress + (" · 재촬영" if retake else ""))
            print(group["note"])
            choice = prompt("Enter 촬영 · r [컷 번호] 재촬영 · q 종료 > ").strip()
        if choice == "q" or (reached and not retake and not choice):
            break
        if choice == "r" or choice.startswith("r "):
            if by_id:
                candidate = (choice[2:].strip().upper() if len(choice) > 1 else
                             max(by_id, key=lambda key: by_id[key]["captured_at"]))
                if candidate in by_id:
                    retake = candidate
                    continue
            print("저장된 컷 번호를 확인하세요.")
            continue
        if choice:
            continue
        saved = take_picture(root, split, camera, group, number, list(by_id.values()), prior_hashes, bool(retake), expected)
        if not saved:
            continue
        record, jpeg = saved
        by_id[key] = record
        refresh_csv(root, split, [by_id[slot] for slot in slots if slot in by_id])
        preview.show_saved(record, jpeg)
        print(f"저장 {root / record['file']} · 전체 {len(by_id)}/{TOTALS[split]}")
        logger.info("saved %s progress=%s/%s retake=%s sha256=%s", record["file"], len(by_id), TOTALS[split], bool(retake), record["sha256"])
        if args.retake:
            preview.progress = f"{key} 재촬영 저장 · {split} {len(by_id)}/{TOTALS[split]}"
            prompt("미리보기에서 교체한 원본을 확인한 뒤 Enter 종료 > ")
            break
        if not retake:
            newly_saved += 1
        retake = None
    print(f"{split} {len(by_id)}/{TOTALS[split]}장 · 진행표 {root / split / 'progress.csv'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=TOTALS, help="촬영 세트")
    parser.add_argument("--camera", default="0", help="V4L2 카메라 번호 또는 장치 경로")
    parser.add_argument("--camera-720p", action="store_true", help="발표 앱과 같이 1280×720 MJPG 요청")
    parser.add_argument("--probe", action="store_true", help="사진을 저장하지 않고 카메라와 실제 프레임 크기 확인")
    audit = parser.add_mutually_exclusive_group()
    audit.add_argument("--status", action="store_true", help="카메라 없이 현재 장수와 다음 컷 확인")
    audit.add_argument("--verify", action="store_true", help="촬영 종료 후 560장·진행 CSV·중복 검수")
    audit.add_argument("--guide", action="store_true", help="확정한 촬영표에서 560컷의 품목·수량·구도 CSV 생성")
    parser.add_argument("--reference", action="store_true", help="같은 카메라로 반납 구성품 3장을 별도 촬영")
    parser.add_argument("--reference-retake", choices=[key for key, _, _ in REFERENCE_ITEMS],
                        help="저장된 별도 구성품 원본을 같은 이름으로 교체")
    parser.add_argument("--preview-port", type=int, default=5003, help="미리보기 루프백 포트 (0은 자동)")
    parser.add_argument("--limit", type=int, help="이 실행에서 새로 저장할 최대 장수")
    parser.add_argument("--retake", type=str.upper, help="같은 번호로 교체할 기존 컷 (예 C01_B01_P02)")
    roi = parser.add_mutually_exclusive_group()
    roi.add_argument("--no-roi", action="store_true", help="발표에서 전체 프레임만 추론")
    roi.add_argument("--small-parts-roi", type=float, nargs=4, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    roi.add_argument("--button-roi", type=float, nargs=4, metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"))
    args = parser.parse_args()
    if args.reference_retake:
        if args.split is not None:
            parser.error("--reference-retake는 캘리브레이션·검증과 별도로 실행하세요.")
        args.reference = True
    if not (args.probe or args.status or args.verify or args.guide or args.reference) and args.split is None:
        parser.error("--split calibration 또는 --split validation을 지정하세요.")
    if not 0 <= args.preview_port <= 65535:
        parser.error("--preview-port는 0~65535 범위입니다.")
    if args.reference and (args.split == "validation" or args.retake):
        parser.error("--reference는 단독 실행하거나 캘리브레이션 전에 실행하세요.")
    if args.limit is not None and (args.limit < 1 or args.retake):
        parser.error("--limit에는 양수를 지정하고 --retake는 별도로 실행하세요.")
    logger = logging.getLogger("capture")
    logger.setLevel(logging.INFO)
    camera = None
    preview = None
    try:
        if args.status:
            status_report(HERE)
            return 0
        if args.guide:
            if not (HERE / "calibration/capture_plan.json").is_file():
                raise ValueError("터미널에서 ROI와 보유 수량을 입력해 촬영표를 먼저 확정하세요.")
            write_guides(HERE)
            return 0
        if args.verify:
            with (HERE / ".capture.lock").open("a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except BlockingIOError:
                    raise RuntimeError("최종 검수 전에 촬영 도구를 종료하세요.") from None
                return 0 if status_report(HERE, verify=True) else 1
        model = read_json(ENGINE_RUN / "model.json")
        if sha256(WEIGHTS) != model["weights_sha256"]:
            raise ValueError(f"FP32·FP16에 사용한 체크포인트와 해시가 다릅니다 ({WEIGHTS})")
        labels = label_map(model)
        ids = {name: number for number, name in model["classes"].items()}
        for key, (title, label) in PARTS.items():
            if labels.get(key) != label:
                raise ValueError(f"모델 클래스가 누락됐습니다 ({label})")
            print(f"{title} · {key} → {label} (ID {ids[label]})")
        if args.probe:
            camera = Camera(args, preview_enabled=False)
            print(f"{camera.details['name']} {camera.details['device']} · 실제 {camera.details['size'][0]}×{camera.details['size'][1]} {camera.details['fourcc']}")
            return 0
        with (HERE / ".capture.lock").open("a") as lock:
            stderr_descriptor = None
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise RuntimeError("다른 LabMate 촬영 도구가 실행 중입니다.") from None
            try:
                for split in (*TOTALS, "references"):
                    recover_staged(HERE / split)
                log_dir = HERE / (args.split or "references") / "logs"
                log_dir.mkdir(parents=True, exist_ok=True)
                stamp = f"{datetime.now(KST):%Y%m%d_%H%M%S}_{uuid4().hex[:6]}"
                handler = logging.FileHandler(log_dir / f"capture_{stamp}.log", encoding="utf-8")
                handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
                logger.addHandler(handler)
                driver_log = log_dir / f"camera_{stamp}.log"
                stderr_descriptor = os.dup(2)
                with driver_log.open("ab") as diagnostic:
                    os.dup2(diagnostic.fileno(), 2)
                camera = Camera(args)
                logger.info("camera %s driver_log=%s", camera.details, driver_log)
                print(f"{camera.details['name']} {camera.details['device']} · 실제 {camera.details['size'][0]}×{camera.details['size'][1]} {camera.details['fourcc']}")
                preview = Preview(camera, args.preview_port)
                port = preview.server.server_port
                print(f"미리보기 http://127.0.0.1:{port} · VS Code Ports 탭에서 {port} 포워딩", flush=True)
                if args.reference:
                    if not capture_references(HERE, camera, preview, logger, args.reference_retake):
                        return 0
                    if args.split is None:
                        prompt("미리보기에서 마지막 원본 확인 · Enter 종료 > ")
                        return 0
                plan = confirm_plan(HERE, args, camera, model, preview)
                if plan:
                    logger.info("split=%s roi=%s plan_sha256=%s", args.split, plan["roi"], sha256(HERE / "calibration/capture_plan.json"))
                    capture(HERE, args, camera, preview, plan, logger)
            finally:
                if preview is not None:
                    preview.close()
                if camera is not None:
                    camera.close()
                if stderr_descriptor is not None:
                    os.dup2(stderr_descriptor, 2)
                    os.close(stderr_descriptor)
    except (KeyboardInterrupt, EOFError):
        print("\n촬영 종료. 같은 명령으로 저장한 지점부터 재개할 수 있습니다.")
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        logger.error("%s", exc)
        print(f"촬영 중단 · {exc}")
        return 1
    finally:
        if args.probe and camera is not None:
            camera.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
