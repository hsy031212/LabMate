"""Write one redacted, atomic record for each demo execution."""

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

from ..references import write_atomic


IDENTITY = {"group_number": 1, "representative_name": "학습용대여자", "student_id": "0000000000"}
REQUEST_FIELDS = ("user_command", "operation", "model", "kit_on_scale", *IDENTITY)


def now():
    return datetime.now(ZoneInfo("Asia/Seoul")).isoformat(timespec="milliseconds")


def redact(value, identity):
    if isinstance(value, dict):
        return {key: IDENTITY[key] if key in IDENTITY and field not in (None, "") else redact(field, identity)
                for key, field in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(element, identity) for element in value]
    if not isinstance(value, str):
        return value

    # Some chat messages and tool arguments contain an entire JSON object as text.
    if value.lstrip().startswith(("{", "[")):
        try:
            decoded = json.loads(value)
        except ValueError:
            pass
        else:
            return json.dumps(redact(decoded, identity), ensure_ascii=False, separators=(",", ":"))
    name = identity.get("representative_name")
    if isinstance(name, str) and name.strip():
        name = name.strip()
        pattern = re.escape(name)
        if name.isascii() or len(name) == 1:
            pattern = r"(?<!\w)" + pattern + r"(?!\w)"
        value = re.sub(pattern, IDENTITY["representative_name"], value)
    student_id = identity.get("student_id")
    if isinstance(student_id, str) and student_id.strip():
        value = re.sub(r"(?<!\d)" + re.escape(student_id.strip()) + r"(?!\d)", IDENTITY["student_id"], value)
    return value


@dataclass(frozen=True)
class TrainingAttempt:
    path: Path
    record: dict
    identity: dict
    started: float

    @property
    def model(self):
        return self.record["selected_model"]

    @property
    def relative_path(self):
        return f"training/{self.path.name}"

    def finish(self, status, result, model_calls=(), inspection=None):
        data = {**self.record, "status": status, "finished_at": now(),
                "duration_ms": round((monotonic() - self.started) * 1000),
                "inspection": inspection, "result": result, "model_calls": model_calls}
        write_atomic(self.path, redact(data, self.identity))


class TrainingLog:
    def __init__(self, directory, default_model):
        self.directory = directory / "training"
        self.directory.mkdir(mode=0o700)
        write_atomic(self.directory / "run.json", {
            "schema_version": 1, "started_at": now(), "default_model": default_model,
        })

    def begin(self, body, model, command):
        attempt_id = uuid4().hex
        request = {key: body[key] for key in REQUEST_FIELDS if key in body}
        request.setdefault("user_command", command)
        identity = {key: request.get(key) for key in IDENTITY}
        record = {
            "schema_version": 1, "attempt_id": attempt_id, "started_at": now(), "selected_model": model,
            "status": "started", "review_status": "unreviewed", "request": request,
        }
        attempt = TrainingAttempt(self.directory / f"{attempt_id}.json", record, identity, monotonic())
        write_atomic(attempt.path, redact(record, identity))
        return attempt
