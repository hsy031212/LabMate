"""Independently check camera counts and scale readings before approving a transaction."""

from collections import Counter
from itertools import combinations_with_replacement
import re

from agent.return_weight import number
from .commands import BREADBOARD_NAMES, BREADBOARD_SIZES, RETURN, request_phrase, route
from .contract import ACTIONS, EMPTY_KIT_BOX, SERVO_CLOSED, finite, item_counts, item_list, resolve_request


def requested_items(payload, action):
    command = payload["user_command"]
    if action == "return" and (verb := RETURN.search(command)):
        phrase = request_phrase(command, verb)
        if re.fullmatch(r"(?:(?:남은|빌린)\s*(?:물품|것|거)?\s*)?(?:전부|모두|다|전체|전량)[를을]?", phrase):
            items = Counter()
            for loan in payload["loan_db"]:
                items.update(item_counts(loan["items"]))
            return items
    return resolve_request(command, payload["RAG_list"])[1] if action in ACTIONS else Counter()


def weight_bounds(reference):
    center = number(reference["unit_weight_g"])
    tolerance = number(reference["tolerance_g"])
    return center - tolerance, center + tolerance


def breadboard_references(reference, command):
    sizes = {"large": reference, **reference.get("sizes", {})}
    text = re.sub(r"\s+", "", command.casefold())
    selected = [
        sizes[size] for size, aliases in BREADBOARD_SIZES.items()
        if size in sizes and any(
            alias + name.replace(" ", "") in text for alias in aliases for name in BREADBOARD_NAMES
        )
    ]
    return selected or sizes.values()


def weight_matches(items, references, sensor, command):
    counts = items.copy()
    boards = counts.pop("breadboard", 0)
    if sensor.get("container") == EMPTY_KIT_BOX and not counts.get("loaded_kit_box"):
        counts[EMPTY_KIT_BOX] += 1
    lower = upper = 0
    for name, quantity in counts.items():
        low, high = weight_bounds(references[name])
        lower += low * quantity
        upper += high * quantity
    variants = tuple(map(weight_bounds, breadboard_references(references["breadboard"], command))) if boards else ()
    measured = number(sensor["grams"])
    return any(
        lower + sum(low for low, _ in mixture) <= measured <= upper + sum(high for _, high in mixture)
        for mixture in combinations_with_replacement(variants, boards)
    )


def rejection_reason(payload, approval):
    command = payload["user_command"]
    action = route(command)
    approved_items = item_counts(approval["arguments"]["processed_items"])
    stated_items = requested_items(payload, action)
    if (action in ACTIONS and action != approval["arguments"]["action"]
            or EMPTY_KIT_BOX in approved_items):
        return "request_unresolved", Counter(), Counter()

    expected = stated_items or approved_items
    detected = Counter(box["name"] for box in payload["yolo"])
    sensor = payload["weight_sensor"]
    if sensor.get("container") == EMPTY_KIT_BOX:
        detected.pop(EMPTY_KIT_BOX, None)
    missing, extra = expected - detected, detected - expected
    if missing or extra:
        reason = "quantity_mismatch" if missing and extra else "missing_items" if missing else "extra_items"
        return reason, missing, extra
    if expected != approved_items:
        return "request_unresolved", Counter(), Counter()

    references = payload["weight_db"]
    required = set(approved_items)
    if sensor.get("container") == EMPTY_KIT_BOX and "loaded_kit_box" not in required:
        required.add(EMPTY_KIT_BOX)
    if not required <= references.keys():
        reason = "weight_reference_missing"
    elif not finite(sensor.get("grams")) or sensor.get("status") == "unavailable":
        reason = "weight_unavailable"
    elif sensor.get("status") != "stable":
        reason = "weight_unstable"
    elif not weight_matches(approved_items, references, sensor, command):
        reason = "weight_mismatch"
    else:
        return None
    return reason, Counter(), Counter()


def rejected_approval(payload, verdict):
    failure = rejection_reason(payload, verdict)
    if failure is None:
        return None
    reason, missing, extra = failure
    action = route(payload["user_command"])
    if action not in ACTIONS:
        action = verdict["arguments"]["action"]
    return [
        {"name": "transaction_failure", "arguments": {
            "action": action, "reason": reason, "processed_items": [],
            "missing_items": item_list(missing), "extra_items": item_list(extra),
        }},
        {"name": "set_leds", "arguments": {"green": "off", "red": "on"}},
        {"name": "set_lcd", "arguments": {
            "line1": "Loan Denied" if action == "borrow" else "Return Denied",
            "line2_pages": [],
        }},
        {"name": "set_servo", "arguments": {"angle": SERVO_CLOSED}},
    ]
