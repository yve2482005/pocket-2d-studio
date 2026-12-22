"""Offline rule-based planner: prompt -> validated Animation Plan.
Deterministic, no network, no API key, no model download. Unknown
prompts return a safe default plan (idle + wave) instead of failing."""
import re
from .plan_validator import validate_plan
from .plan_schema import LIMITS

# Ordered keyword rules; sequence in the prompt = sequence of actions.
_RULES = [
    ("step_back", ("step backward", "step back", "backwards", "backward")),
    ("get_up", ("get up", "stand up", "stands up", "rise")),
    ("run", ("run", "running", "sprint", "dash", "race")),
    ("walk", ("walk", "walking", "stroll", "march")),
    ("jump", ("jump", "jumping", "leap", "hop")),
    ("land", ("land", "landing", "touch down")),
    ("wave", ("wave", "waving", "hello", "greet")),
    ("fall", ("fall down", "fall", "falling", "trip", "slip", "collapse")),
    ("punch", ("punch", "punching", "hit", "fight")),
    ("point", ("point", "pointing")),
    ("sit", ("sit", "sitting")),
    ("idle", ("stop", "idle", "stand", "standing", "wait", "breathe", "rest")),
]
_COUNTS = {"twice": 2, "two times": 2, "three times": 3, "thrice": 3}
_DURATIONS = {"idle": 48, "walk": 48, "run": 36, "jump": 36, "wave": 48,
              "fall": 36, "land": 18, "punch": 24, "point": 36, "sit": 48,
              "get_up": 36, "step_back": 36}
_COLORS = {"dark": "#171B26", "night": "#171B26", "sky": "#BFE3F2",
           "sunset": "#F6C79B", "green": "#DFF2D8", "white": "#FFFFFF",
           "pink": "#F9DCE6"}

class OfflinePlanner:
    name = "offline"
    def plan(self, prompt):
        text = (prompt or "").strip()
        if len(text) > LIMITS["max_prompt_chars"]:
            text = text[:LIMITS["max_prompt_chars"]]
        lowered = text.lower()
        found = []
        claimed = []  # spans already matched by longer phrases
        for action, keywords in _RULES:
            for kw in keywords:
                for match in re.finditer(r"\b" + re.escape(kw) + r"\b", lowered):
                    if any(match.start() < end and match.end() > start
                           for start, end in claimed):
                        continue
                    claimed.append((match.start(), match.end()))
                    # Repetition: "punch twice", "jump three times", "punch 2 times"
                    tail = lowered[match.end():match.end() + 16]
                    count = 1
                    for word, n in _COUNTS.items():
                        if word in tail:
                            count = n
                    num = re.search(r"\b(\d+)\s*times\b", tail)
                    if num:
                        count = max(1, min(4, int(num.group(1))))
                    found.append((match.start(), action, count))
        found.sort()
        actions_seq = []
        for _, action, count in found:
            for _ in range(count):
                actions_seq.append(action)
        # Collapse accidental duplicates from synonyms, keep repeats asked for.
        deduped = []
        for action in actions_seq:
            if deduped and deduped[-1] == action and action in ("idle",):
                continue
            deduped.append(action)
        actions_seq = deduped[:8]
        if not actions_seq:
            actions_seq = ["idle", "wave"]
            notes = "Safe default plan (prompt not recognized): idle, then wave."
        else:
            notes = "Offline plan: " + " -> ".join(actions_seq) + "."
        direction = "left" if re.search(r"\bleft\b", lowered) else "right"
        intensity = 1.0
        if any(w in lowered for w in ("fast", "quickly", "energetic", "big")):
            intensity = 1.25
        if any(w in lowered for w in ("slow", "slowly", "gentle", "small")):
            intensity = 0.7
        kind = "cartoon" if "cartoon" in lowered else "stickman"
        background = "#F7F3EA"
        for word, color in _COLORS.items():
            if re.search(r"\b" + word + r"\b", lowered):
                background = color
                break
        # Travel actions start near the opposite edge so they stay in frame.
        start_x = 0.5
        if actions_seq[0] in ("walk", "run"):
            start_x = 0.78 if direction == "left" else 0.16
        fps = 24
        actions = []
        frame = 0
        for action in actions_seq[:8]:
            duration = _DURATIONS[action]
            actions.append({"character_id": "hero", "type": action,
                            "start_frame": frame, "duration_frames": duration,
                            "direction": direction, "intensity": intensity})
            frame += duration
        props = []
        for prop_kind, x in (("door", 0.82), ("obstacle", 0.55), ("chair", 0.55)):
            if re.search(r"\b" + prop_kind + r"\b", lowered):
                props.append({"kind": prop_kind, "x": x})
        plan = {"version": 1, "props": props,
                "canvas": {"width": 720, "height": 1280,
                           "background": background},
                "fps": fps, "duration_frames": frame,
                "characters": [{"id": "hero", "kind": kind, "x": start_x,
                                "y": 0.66, "scale": 1.0}],
                "actions": actions, "notes": notes}
        validated, errors = validate_plan(plan)
        if errors:  # planner bug guard: never return an invalid plan
            raise RuntimeError(f"Offline planner produced invalid plan: {errors}")
        return validated
