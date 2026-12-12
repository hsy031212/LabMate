"""Reference masses and fresh, stable scale readings for R2 returns."""
import json
from decimal import Decimal
from math import isfinite
from pathlib import Path
from time import monotonic, sleep

from loan_system.loan import LoanConflict

CONFIG_NAME = "return_weights.json"
SAMPLES_NAME = "return_weight_samples.json"
BOOT_ID = Path("/proc/sys/kernel/random/boot_id")

FAILURES = {
    "reference_missing": "반납 품목의 실측 기준 무게가 미설정입니다",
    "sensor_unresponsive": "무게 센서가 응답하지 않았습니다.",
    "sensor_stale": "현재 검수에서 받은 최신 무게 샘플이 없습니다.",
    "sensor_unstable": "현재 검수에서 안정된 무게를 확보하지 못했습니다.",
    "sensor_invalid": "무게 센서의 샘플 형식 또는 측정 시각을 확인하세요.",
    "weight_mismatch": "실측 무게가 요청 품목의 허용 범위를 벗어났습니다.",
    "item_weight_missing": "개별 무게 확인이 필요한 반납 품목이 있습니다.",
}


def number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("유한한 숫자가 필요합니다.")
    return Decimal(str(value))


class ReturnWeights:
    def __init__(self, directory):
        self.sample_path = directory / SAMPLES_NAME
        config_path = directory / CONFIG_NAME
        self.references = {}
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return

        try:
            for name, row in config["weight_db"].items():
                grams = number(row["unit_weight_g"])
                tolerance = number(row["tolerance_g"])
                if grams <= 0 or tolerance < 0:
                    raise ValueError("품목 기준 무게와 허용오차를 확인하세요.")
                self.references[name] = (grams, tolerance)
            if self.references:
                sampling = config["sampling"]
                self.max_age = float(number(sampling["max_age_s"]))
                self.timeout = float(number(sampling["settle_timeout_s"]))
                self.min_samples = sampling["stable_samples"]
                self.max_span = number(sampling["max_span_g"])
                if (self.max_age <= 0 or self.timeout <= 0 or self.max_span < 0
                        or type(self.min_samples) is not int or self.min_samples < 2):
                    raise ValueError("샘플 유효 시간, 대기 시간, 개수, 최대 편차를 확인하세요.")
                self.boot_id = BOOT_ID.read_text(encoding="ascii").strip()
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(f"무게 설정 파일 {config_path} 확인: {exc}") from exc

    def reference_data(self, items):
        return {name: {"unit_weight_g": float(grams), "tolerance_g": float(tolerance)}
                for name, (grams, tolerance) in self.references.items() if name in items}

    def compare_item(self, name, measured_g):
        expected, tolerance = self.references[name]
        lower, upper = expected - tolerance, expected + tolerance
        measured = measured_g if isinstance(measured_g, Decimal) else number(measured_g)
        return {"status": "passed" if lower <= measured <= upper else "weight_mismatch",
                "measured_g": float(measured), "expected_g": float(expected),
                "min_g": float(lower), "max_g": float(upper)}

    def read_stable(self, after):
        try:
            if not self.sample_path.is_file():
                return {"status": "sensor_unresponsive"}
            data = json.loads(self.sample_path.read_text(encoding="utf-8"))
            if data["boot_id"] != self.boot_id:
                return {"status": "sensor_stale"}
            samples = data["samples"]
            if not isinstance(samples, list):
                raise ValueError("samples")
            if not samples:
                return {"status": "sensor_unresponsive"}
            times, values = zip(*[(float(number(row["sampled_monotonic"])), number(row["measured_g"]))
                                  for row in samples[-self.min_samples:]])
            now = monotonic()
            if times[-1] > now or any(t1 >= t2 for t1, t2 in zip(times, times[1:])):
                raise ValueError("sampled_monotonic")
        except OSError:
            return {"status": "sensor_unresponsive"}
        except (KeyError, TypeError, ValueError, OverflowError):
            return {"status": "sensor_invalid"}

        oldest_allowed = max(after, now - self.max_age)
        evidence = {"first_sampled_monotonic": times[0], "sampled_monotonic": times[-1],
                    "latest_g": float(values[-1]),
                    "sample_age_s": now - times[-1]}
        if times[-1] < oldest_allowed:
            return {**evidence, "status": "sensor_stale"}
        span = max(values) - min(values)
        if len(times) < self.min_samples or times[0] < oldest_allowed or span > self.max_span:
            return {**evidence, "status": "sensor_unstable"}
        return {**evidence, "status": "stable", "measured_g": values[-1], "sample_span_g": float(span)}

    def evaluate(self, items, *, after, wait=False):
        missing = sorted(set(items) - self.references.keys())
        if missing:
            return {"status": "reference_missing", "missing_items": missing}

        expected = sum(self.references[name][0] * count for name, count in items.items())
        tolerance = sum(self.references[name][1] * count for name, count in items.items())
        lower, upper = expected - tolerance, expected + tolerance
        bounds = {"expected_g": float(expected), "tolerance_g": float(tolerance),
                  "min_g": float(lower), "max_g": float(upper), "sample_after_monotonic": after}
        if not all(isfinite(value) for value in bounds.values()):
            raise ValueError("반납 요청의 기준 무게를 계산할 수 없습니다.")

        deadline = monotonic() + self.timeout if wait else monotonic()
        while True:
            result = self.read_stable(after)
            if result["status"] == "stable":
                grams = result["measured_g"]
                result.update(status="passed" if lower <= grams <= upper else "weight_mismatch",
                              measured_g=float(grams))
                break
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            sleep(min(.05, remaining))
        return {**bounds, **result}

    @staticmethod
    def require_pass(result):
        status = result["status"]
        if status == "passed":
            return
        message = FAILURES[status]
        if status == "reference_missing":
            message += " (" + ", ".join(result["missing_items"]) + ")"
        elif status == "weight_mismatch":
            message += f" {result['measured_g']:g} g / {result['min_g']:g}–{result['max_g']:g} g"
        raise LoanConflict(message)
