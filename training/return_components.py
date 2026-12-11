"""Capture return components or prepare their reviewed labels for training and evaluation."""

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

BENCHMARK = Path(__file__).resolve().parents[1] / "benchmarks/yolo_tensorrt"
sys.path.insert(0, str(BENCHMARK))

from benchmark import read_image, sha256
from capture_int8_images import Camera, KST, Preview, save_json, write_atomic

CLASSES = ("jetson_unit", "jetson_box", "usb_cable", "hdmi_cable")
SPLITS = ("train", "val", "calibration", "test")
VIEW_SIZES = {".jpg", ".jpeg", ".png"}


def capture(args):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.group):
        raise ValueError("촬영 묶음에는 영문, 숫자, 밑줄, 하이픈을 사용하세요.")
    for split in SPLITS:
        if split != args.split and (args.dataset / "images" / split / args.group).exists():
            raise ValueError(f"촬영 묶음 {args.group}은 이미 {split}에 있습니다.")
    args.camera_720p = True
    camera = Camera(args)
    try:
        preview = Preview(camera, args.preview_port)
        try:
            description = f"{args.split}/{args.group} · {', '.join(args.items) or '빈 장면'}"
            preview.progress = description
            port = preview.server.server_port
            print(f"촬영 미리보기 http://127.0.0.1:{port} · VS Code 포트 {port}", flush=True)
            for _ in range(args.limit):
                if input(f"{description} · 구도 확인 뒤 Enter 촬영 · q 종료 > ").strip():
                    break
                frame = camera.next_frame()
                ok, jpeg = camera.cv2.imencode(".jpg", frame, [camera.cv2.IMWRITE_JPEG_QUALITY, 96])
                if not ok:
                    raise RuntimeError("JPEG를 저장할 수 없습니다.")
                captured_at = datetime.now(KST)
                stem = captured_at.strftime("%Y%m%dT%H%M%S") + "-" + uuid4().hex[:8]
                file = Path("images") / args.split / args.group / (stem + ".jpg")
                metadata = args.dataset / "capture" / args.split / args.group / (stem + ".json")
                pixels = jpeg.tobytes()
                path = args.dataset / file
                write_atomic(path, pixels)
                record = {
                    "file": file.as_posix(), "sha256": sha256(path), "size": camera.details["size"],
                    "captured_at": captured_at.isoformat(), "capture_group": args.group,
                    "planned_counts": dict(Counter(args.items)), "label_status": "review_required",
                }
                save_json(metadata, record)
                preview.show_saved(record, pixels)
                print(path, flush=True)
        finally:
            preview.close()
    finally:
        camera.close()


def read_counts(path):
    counts = Counter()
    for number, row in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not row.strip():
            continue
        fields = row.split()
        if len(fields) != 5:
            raise ValueError(f"{path}:{number} YOLO 검출 라벨 5개 필드가 필요합니다.")
        index = int(fields[0])
        x, y, width, height = map(float, fields[1:])
        if not (0 <= index < len(CLASSES) and width > 0 and height > 0
                and -0.000001 <= x - width / 2 <= x + width / 2 <= 1.000001
                and -0.000001 <= y - height / 2 <= y + height / 2 <= 1.000001):
            raise ValueError(f"{path}:{number} 클래스 ID 또는 정규화 좌표가 잘못됐습니다.")
        counts[CLASSES[index]] += 1
    return counts


def prepare(dataset, *, training_only=False, calibration_from_train=False):
    hashes, groups, coverage = {}, {}, {}
    holdout = []
    splits = ("train", "val") if training_only else SPLITS
    for split in splits:
        if split == "calibration" and calibration_from_train:
            coverage[split] = {"images": coverage["train"]["images"], "source": "images/train"}
            continue
        directory = dataset / "images" / split
        paths = sorted(file for file in directory.rglob("*") if file.suffix.lower() in VIEW_SIZES and file.is_file())
        if not paths:
            raise ValueError(f"{directory}에 촬영 이미지가 없습니다.")
        totals = Counter()
        for path in paths:
            relative = path.relative_to(directory)
            if len(relative.parts) != 2:
                raise ValueError(f"{path}를 images/{split}/<촬영묶음>/ 아래에 두세요.")
            group = relative.parts[0]
            if groups.setdefault(group, split) != split:
                raise ValueError(f"촬영 묶음이 split 간 겹칩니다 ({group}).")
            digest = sha256(path)
            if digest in hashes:
                raise ValueError(f"사진 SHA-256 중복 ({path}, {hashes[digest]}).")
            hashes[digest] = path
            frame = read_image(path)
            if split == "calibration":
                continue
            counts = read_counts((dataset / "labels" / split / relative).with_suffix(".txt"))
            totals.update(counts)
            if split == "test":
                holdout.append({
                    "shot_id": relative.with_suffix("").as_posix(),
                    "file": path.relative_to(dataset).as_posix(), "sha256": digest,
                    "size": list(frame.shape[:2][::-1]), "expected_counts": dict(counts),
                })
        if split != "calibration" and set(totals) != set(CLASSES):
            raise ValueError(f"{split} 검토 라벨에 빠진 클래스 {sorted(set(CLASSES) - totals.keys())}.")
        coverage[split] = {"images": len(paths), "objects": dict(totals)}
    names = "\n".join(f"  {index}: {name}" for index, name in enumerate(CLASSES))
    yaml = f"path: {json.dumps(str(dataset))}\ntrain: images/train\nval: images/val\n"
    if not training_only:
        yaml += "test: images/test\n"
    yaml += f"names:\n{names}\n"
    configuration = dataset / "data.yaml"
    write_atomic(configuration, yaml.encode())
    if not training_only:
        save_json(dataset / "test_manifest.json", {"coverage": coverage, "images": holdout})
    print(json.dumps(coverage, ensure_ascii=False, indent=2), flush=True)
    return configuration


def train(args):
    configuration = prepare(args.dataset, training_only=True)
    weights = args.weights.resolve(strict=True)
    from ultralytics import YOLO

    model = YOLO(str(weights))
    model.train(
        data=str(configuration), imgsz=640, device=args.device, epochs=args.epochs,
        batch=args.batch, workers=0, seed=42, project=str(args.dataset.parent / "train"),
        amp=False, plots=False, name="return-components", exist_ok=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    camera = commands.add_parser("capture", help="지정한 촬영 묶음에 원본과 배치 메모 저장")
    camera.add_argument("dataset", type=Path)
    camera.add_argument("--split", choices=SPLITS, required=True)
    camera.add_argument("--group", required=True)
    camera.add_argument("--items", nargs="*", choices=CLASSES, default=[])
    camera.add_argument("--limit", type=int, default=1)
    camera.add_argument("--camera", default="/dev/video0")
    camera.add_argument("--preview-port", type=int, default=5012)
    validate = commands.add_parser("prepare", help="검토 라벨·묶음·해시 검수 후 학습 설정 생성")
    validate.add_argument("dataset", type=Path)
    validate.add_argument("--calibration-from-train", action="store_true",
                          help="파일럿 INT8 보정에 학습 이미지를 사용")
    training = commands.add_parser("train", help="검토한 구성품 사진으로 YOLO 검출기를 학습")
    training.add_argument("dataset", type=Path)
    training.add_argument("--weights", type=Path, default=BENCHMARK.parents[1] / "models/circuitcoach-yolo26n.pt")
    training.add_argument("--epochs", type=int, default=60)
    training.add_argument("--batch", type=int, default=2)
    training.add_argument("--device", default="0")
    args = parser.parse_args()
    args.dataset = args.dataset.resolve()
    try:
        if args.command == "capture":
            if args.limit < 1:
                parser.error("--limit은 1 이상이어야 합니다.")
            capture(args)
        elif args.command == "train":
            if args.batch < 1 or args.epochs < 1:
                parser.error("--batch와 --epochs는 1 이상이어야 합니다.")
            train(args)
        else:
            prepare(args.dataset, calibration_from_train=args.calibration_from_train)
    except (OSError, EOFError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"오류 {exc}\n")


if __name__ == "__main__":
    main()
