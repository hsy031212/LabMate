"""Verify one load at a time while retaining evidence for each requested item."""

from collections import Counter, deque
import json
from time import monotonic
from uuid import uuid4

from agent.return_decision import timestamp
from .weekly_catalog import KIT, KIT_PARTS


class ItemInspection:
    def __init__(self, weights, directory):
        self.weights = weights
        self.path = directory / "item-checks.jsonl"
        self.action = self.request_id = None
        self.requested = {}
        self.confirmed = {}
        self.parts = {}
        self.mismatches = {}
        self.loads = deque(maxlen=16)
        self.reset_scale(armed=False)

    def set_request(self, action, items, *, tared, fresh=False):
        if not fresh and action == self.action and items == self.requested:
            return
        self.action, self.request_id = action, uuid4().hex
        self.requested = items.copy()
        self.confirmed.clear()
        self.parts.clear()
        self.mismatches.clear()
        self.loads.clear()
        self.reset_scale(armed=tared)

    def reset_scale(self, *, armed=True):
        self.started = monotonic() if armed else None
        self.empty_at = None
        self.pending = {}
        self.load_item = None
        self.placement = None
        self.visible_on_load = {}
        self.status = "empty" if armed else "tare" if self.requested else "request"

    def snapshot(self):
        measured = {**self.mismatches, **self.confirmed}
        sightings = {**self.pending, **{name: record["sighting"] for name, record in measured.items()}}
        return dict(confirmed=self.confirmed.copy(), parts=self.parts.copy(), pending=list(self.pending),
                    status=self.status, measured=measured, sightings=sightings, loads=list(self.loads))

    @staticmethod
    def sighting(evidence, labels):
        return dict(frame_sequence=evidence["frame_sequence"], captured_monotonic=evidence["captured_monotonic"],
                    detections=[obj for obj in evidence["yolo"] if obj["name"] in labels])

    def observe(self, evidence):
        captured = evidence["captured_monotonic"]
        if self.started is None or captured < self.started:
            return
        sample = self.weights.read_stable(self.started)
        if sample["status"] not in ("stable", "sensor_unstable"):
            self.status = "sensor"
            return
        if sample["latest_g"] < -3:
            self.empty_at = None
            self.placement = None
            self.visible_on_load.clear()
            self.status = "tare"
            return
        if abs(sample["latest_g"]) <= 3:
            self.empty_at = sample["sampled_monotonic"]
            self.pending.clear()
            self.load_item = None
            self.placement = None
            self.visible_on_load.clear()
            self.status = "ready"
            return
        if self.empty_at is None:
            self.status = "remove"
            return
        if captured <= self.empty_at:
            return

        seen = (Counter(evidence["counts"]) & Counter(obj["name"] for obj in evidence["yolo"])).keys()
        self.observe_load(evidence, sample, seen)
        kit_parts = seen & KIT_PARTS.keys() if KIT in self.requested else set()
        if self.load_item in (None, KIT):
            for name in kit_parts - self.parts.keys():
                self.parts[name] = self.sighting(evidence, {name})
        if self.load_item is not None:
            if self.status not in ("confirmed", "already"):
                self.status = "remove"
            return

        external = self.requested.keys() - {KIT}
        for name in seen & external:
            if name not in self.confirmed and name not in self.pending:
                self.pending[name] = self.sighting(evidence, {name})

        known_kit = (KIT in self.requested and KIT_PARTS.keys() <= self.parts.keys() and not seen & external)
        if KIT in self.requested and KIT not in self.confirmed and KIT not in self.pending:
            if kit_parts:
                self.pending[KIT] = self.sighting(evidence, kit_parts)
            elif known_kit:
                recent = max(self.parts.values(), key=lambda row: row["captured_monotonic"])
                self.pending[KIT] = {**recent, "kit_parts": self.parts.copy()}

        if sample["status"] != "stable":
            self.status = "settling"
            return

        matches = []
        for name, sighting in self.pending.items():
            if sample["first_sampled_monotonic"] < max(self.empty_at, sighting["captured_monotonic"]):
                continue
            weight = self.weights.compare_item(name, sample["measured_g"])
            if weight["status"] == "passed":
                matches.append((name, sighting, weight))
            else:
                self.mismatches[name] = dict(weight=weight, sighting=sighting,
                                             sample={**sample, "measured_g": weight["measured_g"]})
        if len(matches) != 1:
            duplicates = seen & external & self.confirmed.keys()
            if (kit_parts or known_kit) and KIT in self.confirmed:
                duplicates.add(KIT)
            already = next((name for name in duplicates
                            if self.weights.compare_item(name, sample["measured_g"])["status"] == "passed"), None)
            self.load_item = already
            self.status = "already" if already else "checking"
            return

        name, sighting, weight = matches[0]
        record = dict(at=timestamp(), action=self.action, request_id=self.request_id,
                      item=name, quantity=1, weight=weight, sighting=sighting, empty_at=self.empty_at,
                      sample={**sample, "measured_g": weight["measured_g"]})
        try:
            with self.path.open("a", encoding="utf-8") as stream:
                print(json.dumps(record, ensure_ascii=False), file=stream)
        except OSError:
            self.status = "evidence_error"
            return

        self.confirmed[name] = record
        self.mismatches.pop(name, None)
        self.pending.clear()
        self.load_item = name
        self.status = "confirmed"

    def observe_load(self, evidence, sample, seen):
        for obj in evidence["yolo"]:
            name = obj["name"]
            if name in seen:
                score = round(obj["confidence"], 3)
                self.visible_on_load[name] = max(score, self.visible_on_load.get(name, 0))
        if sample["status"] != "stable" or sample["first_sampled_monotonic"] < self.empty_at:
            return

        row = dict(g=float(sample["measured_g"]), seen=dict(sorted(self.visible_on_load.items())))
        if self.placement is None:
            self.loads.append(row)
            self.placement = self.empty_at
        elif self.load_item is None:
            self.loads[-1] = row
        elif row["seen"] != self.loads[-1]["seen"]:
            self.loads[-1] = {**self.loads[-1], "seen": row["seen"]}
