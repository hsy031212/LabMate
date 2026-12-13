"""Load weight references and prepare the scale configuration."""

import csv
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from agent.return_weight import number

MEASURED_SOURCE = "실측 중앙값"
SAMPLING = {"max_age_s": 4, "settle_timeout_s": 6, "stable_samples": 4, "max_span_g": 1.5}


def write_atomic(path: Path, value: dict) -> None:
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp_path = Path(stream.name)
        try:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def from_json(source: Path) -> dict:
    try:
        references = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(references, dict) or not references:
            raise ValueError("품목별 무게 기준을 입력하세요.")
        for item, row in references.items():
            for ref in (row, *row.get("sizes", {}).values()):
                grams = number(ref["unit_weight_g"])
                tolerance = number(ref["tolerance_g"])
                if not item.strip() or grams <= 0 or tolerance < 0:
                    raise ValueError(f"{item}의 기준 무게와 허용오차를 확인하세요.")
    except (OSError, AttributeError, TypeError, KeyError, ValueError, OverflowError) as error:
        raise ValueError(f"무게 기준 JSON {source} 확인: {error}") from error
    return {"source_json": str(source.resolve()), "sampling": SAMPLING.copy(), "weight_db": references}


def from_csv(source: Path) -> dict:
    references = {}
    provenance = {}
    with source.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            item = row["item_id"]
            if not item or item in references or row["quantity"] != "1":
                raise ValueError(f"기준표에 중복 품목 또는 단품이 아닌 행이 있습니다. {item}")

            low, high = Decimal(row["min_g"]), Decimal(row["max_g"])
            if not low.is_finite() or not high.is_finite() or not 0 < low <= high:
                raise ValueError(f"무게 범위가 올바르지 않습니다. {item}")
            if row["median_g"]:
                center = Decimal(row["median_g"])
                if not center.is_finite() or not low <= center <= high or int(row["sample_count"]) <= 0:
                    raise ValueError(f"측정 중앙값 또는 샘플 수가 올바르지 않습니다. {item}")
                # A demo allowance for placement and tare drift; not a sensor uncertainty estimate.
                tolerance = max(Decimal("3"), center * Decimal("0.02"), center - low, high - center)
                tolerance = tolerance.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                source_type = MEASURED_SOURCE
            else:
                center = (low + high) / 2
                tolerance = (high - low) / 2
                source_type = "사용자 지정 참고 범위"

            references[item] = {"unit_weight_g": float(center), "tolerance_g": float(tolerance)}
            provenance[item] = {
                "label": row["item_name"],
                "source": source_type,
                "source_min_g": float(low),
                "source_max_g": float(high),
                "condition": row.get("condition", ""),
            }
    if not references:
        raise ValueError("중량 기록표에 품목이 없습니다.")
    return {
        "source_csv": str(source.resolve()),
        "sampling": SAMPLING.copy(),
        "weight_db": references,
        "reference_origin": provenance,
    }
