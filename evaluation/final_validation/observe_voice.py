"""Record one microphone transaction initiated from the isolated 5020 page."""

import argparse
import json
from time import monotonic, sleep
from pathlib import Path

from .measure import dump, now
from .measure_physical import read_manifest, request, state


def observe(output):
    read_manifest(output)
    initial = state()
    prior_operation = (initial.get("result") or {}).get("operation")
    stop = monotonic() + 180
    prior_status = None
    recording_done = None
    heard_at = None
    transitions = []
    while monotonic() < stop:
        current = state()
        status = current["voice_status"]
        if status != prior_status:
            transitions.append(dict(at=now(), status=status, message=current["voice_message"]))
            prior_status = status
        if status == "transcribing" and recording_done is None:
            recording_done = monotonic()
        if current["transcript"] and current["input_source"] == "C270 마이크" and heard_at is None and recording_done:
            heard_at = monotonic()
        result = current.get("result") or {}
        if (result.get("operation") and result["operation"] != prior_operation
                and not current["running"] and result.get("input_source") == "C270 마이크"):
            ended = monotonic()
            record = json.loads(request("/api/evidence/" + Path(result["training_log"]).stem))
            dump(output / "voice-live.json", dict(
                state_transitions=transitions, voice_timing=current["voice_timing"],
                transcription_to_result_ms=round((ended - heard_at) * 1000, 3) if heard_at else None,
                transcription_start_to_result_ms=round((ended - recording_done) * 1000, 3) if recording_done else None,
                result=result, evidence=record,
            ))
            print(result.get("user_command"), current["voice_timing"], result.get("hardware"), flush=True)
            return
        if status == "error" and recording_done is not None:
            dump(output / "voice-error.json", dict(state_transitions=transitions, error=current["voice_message"]))
            raise RuntimeError(current["voice_message"])
        sleep(.08)
    dump(output / "voice-timeout.json", dict(state_transitions=transitions))
    raise TimeoutError("No new microphone transaction was observed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    observe(args.output)
