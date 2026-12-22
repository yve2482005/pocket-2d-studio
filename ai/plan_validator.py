"""Strict validator for Animation Plan JSON. Returns (plan, errors);
plan is None when errors is non-empty. Never executes plan content."""
import json, re
from .plan_schema import (PLAN_VERSION, SUPPORTED_ACTIONS, CHARACTER_KINDS,
                          DIRECTIONS, LIMITS, PROP_KINDS)

_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
_TOP = {"version", "canvas", "fps", "duration_frames", "characters",
        "actions", "notes", "props"}
_CANVAS = {"width", "height", "background"}
_CHAR = {"id", "kind", "x", "y", "scale"}
_ACTION = {"character_id", "type", "start_frame", "duration_frames",
           "direction", "intensity"}

def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
def _int(v): return isinstance(v, int) and not isinstance(v, bool)

def parse_plan_json(text):
    """Parse model output text into a validated plan. (plan, errors)"""
    if isinstance(text, bytes):
        if len(text) > LIMITS["max_response_bytes"]:
            return None, ["response too large"]
        text = text.decode("utf-8", "replace")
    if len(text.encode("utf-8")) > LIMITS["max_response_bytes"]:
        return None, ["response too large"]
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned)
    try:
        data = json.loads(cleaned)
    except (json.JSONDecodeError, ValueError) as exc:
        return None, [f"invalid JSON: {exc}"]
    return validate_plan(data)

def validate_plan(data):
    errors = []
    if not isinstance(data, dict):
        return None, ["plan must be a JSON object"]
    unknown = set(data) - _TOP
    if unknown:
        errors.append(f"unexpected fields: {sorted(unknown)}")
    if data.get("version") != PLAN_VERSION:
        errors.append(f"unsupported plan version: {data.get('version')!r}")
    canvas = data.get("canvas")
    if not isinstance(canvas, dict):
        errors.append("canvas must be an object"); canvas = {}
    if set(canvas) - _CANVAS:
        errors.append(f"unexpected canvas fields: {sorted(set(canvas) - _CANVAS)}")
    for key in ("width", "height"):
        v = canvas.get(key)
        if not _int(v) or not (LIMITS["min_canvas"] <= v <= LIMITS["max_canvas"]):
            errors.append(f"canvas.{key} out of range")
    if not isinstance(canvas.get("background"), str) \
            or not _COLOR.match(canvas.get("background", "")):
        errors.append("canvas.background must be #RRGGBB")
    if data.get("fps") not in LIMITS["fps"]:
        errors.append(f"fps must be one of {LIMITS['fps']}")
    duration = data.get("duration_frames")
    if not _int(duration) or not (1 <= duration <= LIMITS["max_duration_frames"]):
        errors.append("duration_frames out of range")
        duration = 0
    characters = data.get("characters")
    if not isinstance(characters, list) or not characters \
            or len(characters) > LIMITS["max_characters"]:
        errors.append("characters must be a list of 1..4")
        characters = characters if isinstance(characters, list) else []
    ids = set()
    for i, char in enumerate(characters):
        if not isinstance(char, dict):
            errors.append(f"characters[{i}] must be an object"); continue
        if set(char) - _CHAR:
            errors.append(f"characters[{i}] unexpected fields")
        if not isinstance(char.get("id"), str) or not _ID.match(char.get("id", "")):
            errors.append(f"characters[{i}].id invalid")
        elif char["id"] in ids:
            errors.append(f"duplicate character id: {char['id']}")
        else:
            ids.add(char["id"])
        if char.get("kind") not in CHARACTER_KINDS:
            errors.append(f"characters[{i}].kind unsupported")
        for key in ("x", "y"):
            if not _num(char.get(key)) or not (0 <= char[key] <= 1):
                errors.append(f"characters[{i}].{key} must be 0..1")
        if not _num(char.get("scale")) or not (0.3 <= char["scale"] <= 2.5):
            errors.append(f"characters[{i}].scale out of range")
    actions = data.get("actions")
    if not isinstance(actions, list) or not actions \
            or len(actions) > LIMITS["max_actions"]:
        errors.append("actions must be a list of 1..24")
        actions = actions if isinstance(actions, list) else []
    for i, action in enumerate(actions):
        if not isinstance(action, dict):
            errors.append(f"actions[{i}] must be an object"); continue
        if set(action) - _ACTION:
            errors.append(f"actions[{i}] unexpected fields")
        if action.get("character_id") not in ids:
            errors.append(f"actions[{i}].character_id unknown")
        if action.get("type") not in SUPPORTED_ACTIONS:
            errors.append(f"actions[{i}].type unsupported: {action.get('type')!r}")
        if action.get("direction") not in DIRECTIONS:
            errors.append(f"actions[{i}].direction invalid")
        if not _num(action.get("intensity")) \
                or not (0.1 <= action["intensity"] <= 1.5):
            errors.append(f"actions[{i}].intensity out of range")
        start, dur = action.get("start_frame"), action.get("duration_frames")
        if not _int(start) or start < 0:
            errors.append(f"actions[{i}].start_frame invalid")
        if not _int(dur) or not (4 <= dur <= LIMITS["max_duration_frames"]):
            errors.append(f"actions[{i}].duration_frames out of range")
        if _int(start) and _int(dur) and duration and start + dur > duration:
            errors.append(f"actions[{i}] extends past plan duration")
    props = data.get("props", [])
    if not isinstance(props, list) or len(props) > 6:
        errors.append("props must be a list of at most 6")
        props = props if isinstance(props, list) else []
    for i, prop in enumerate(props):
        if not isinstance(prop, dict) or set(prop) - {"kind", "x"}:
            errors.append(f"props[{i}] invalid"); continue
        if prop.get("kind") not in PROP_KINDS:
            errors.append(f"props[{i}].kind unsupported")
        if not _num(prop.get("x")) or not (0 <= prop["x"] <= 1):
            errors.append(f"props[{i}].x must be 0..1")
    notes = data.get("notes", "")
    if not isinstance(notes, str) or len(notes) > 500:
        errors.append("notes must be a string <= 500 chars")
    if errors:
        return None, errors
    plan = {"version": PLAN_VERSION,
            "canvas": {"width": canvas["width"], "height": canvas["height"],
                       "background": canvas["background"]},
            "fps": data["fps"], "duration_frames": duration,
            "characters": characters, "actions": actions, "notes": notes,
            "props": props}
    return plan, []
