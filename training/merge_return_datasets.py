"""Merge reviewed YOLO splits for the four LabMate return classes."""

import argparse
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from return_components import CLASSES, SPLITS, VIEW_SIZES, prepare, read_counts, sha256


def check_classes(source):
    config = source / "data.yaml"
    if not config.is_file():
        return
    from yaml import safe_load

    names = safe_load(config.read_text(encoding="utf-8")).get("names")
    if isinstance(names, dict):
        names = {int(index): name for index, name in names.items()}
    elif isinstance(names, list):
        names = dict(enumerate(names))
    if names != dict(enumerate(CLASSES)):
        raise ValueError(f"{config} 클래스 ID 순서를 확인하세요. 필요한 순서: {CLASSES}")


def merge(sources, output):
    if output.exists():
        raise ValueError(f"출력 폴더가 이미 있습니다. 새 경로를 지정하세요: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    known_images, known_groups, plan = {}, {}, []
    for source in sources:
        if not (source / "images").is_dir():
            raise ValueError(f"{source} 아래에 images 폴더가 없습니다.")
        check_classes(source)
        for split in SPLITS:
            root = source / "images" / split
            for image in sorted(root.rglob("*")):
                if image.suffix.lower() not in VIEW_SIZES or not image.is_file():
                    continue
                relative = image.relative_to(root)
                if len(relative.parts) != 2:
                    raise ValueError(f"{image}는 images/{split}/<촬영묶음>/ 아래에 두세요.")
                group = relative.parts[0]
                if known_groups.setdefault(group, split) != split:
                    raise ValueError(f"촬영 묶음이 여러 분할에 있습니다: {group}")
                label = (source / "labels" / split / relative).with_suffix(".txt")
                boxes = None
                if split != "calibration":
                    read_counts(label)
                    # Preserve box coordinates and ignore line order/spacing when comparing duplicates.
                    boxes = sorted(tuple(map(float, line.split()))
                                   for line in label.read_text(encoding="utf-8").splitlines() if line.strip())
                digest = sha256(image)
                previous = known_images.get(digest)
                if previous is not None:
                    if previous != (split, boxes):
                        raise ValueError(f"동일 사진의 분할 또는 라벨이 다릅니다: {image}")
                    continue
                known_images[digest] = (split, boxes)
                # Prefix file names so distinct captures with the same name can coexist.
                filename = f"{digest[:16]}_{image.name}"
                plan.append((split, group, filename, image, label))

    with TemporaryDirectory(prefix=".return-merge-", dir=output.parent) as temporary:
        staging = Path(temporary) / "dataset"
        for split, group, filename, image, label in plan:
            image_dest = staging / "images" / split / group / filename
            image_dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(image, image_dest)
            if split != "calibration":
                label_dest = (staging / "labels" / split / group / filename).with_suffix(".txt")
                label_dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(label, label_dest)
        has_test = (staging / "images/test").is_dir()
        has_calibration = (staging / "images/calibration").is_dir()
        config = prepare(staging, training_only=not has_test, calibration_from_train=not has_calibration)
        config.write_text(
            config.read_text(encoding="utf-8").replace(json.dumps(str(staging)), json.dumps(str(output)), 1),
            encoding="utf-8",
        )
        staging.rename(output)
    return output / "data.yaml"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, action="append", required=True,
                        help="images/<split>/<group>/과 labels/<split>/<group>/이 있는 데이터셋")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(merge([source.resolve() for source in args.source], args.output.resolve()))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"오류: {exc}\n")


if __name__ == "__main__":
    main()
