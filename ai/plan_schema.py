"""Animation Plan JSON contract v1 (documented, versioned).

{
  "version": 1,
  "canvas": {"width": 720, "height": 1280, "background": "#171B26"},
  "fps": 24,
  "duration_frames": 72,
  "characters": [{"id": "hero", "kind": "stickman",
                  "x": 0.5, "y": 0.75, "scale": 1.0}],
  "actions": [{"character_id": "hero", "type": "run", "start_frame": 0,
               "duration_frames": 36, "direction": "right",
               "intensity": 0.8}],
  "notes": "Run, jump, then land."
}
Coordinates are normalized (0..1). Plans are data only: unknown fields
are rejected and nothing in a plan can trigger code execution.
"""
PLAN_VERSION = 1
SUPPORTED_ACTIONS = ("idle", "walk", "run", "jump", "wave", "fall",
                     "land", "punch", "point", "sit", "get_up", "step_back")
PROP_KINDS = ("door", "obstacle", "chair")
CHARACTER_KINDS = ("stickman", "cartoon")
DIRECTIONS = ("left", "right")
LIMITS = {
    "max_canvas": 1920, "min_canvas": 64,
    "fps": (12, 24, 30), "max_duration_frames": 24 * 30,
    "max_characters": 4, "max_actions": 24,
    "max_prompt_chars": 500, "max_response_bytes": 65536,
}
JSON_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Pocket2D Animation Plan", "type": "object",
    "additionalProperties": False,
    "required": ["version", "canvas", "fps", "duration_frames",
                 "characters", "actions"],
    "properties": {
        "version": {"const": 1},
        "canvas": {"type": "object", "additionalProperties": False,
                   "required": ["width", "height", "background"],
                   "properties": {
                       "width": {"type": "integer", "minimum": 64, "maximum": 1920},
                       "height": {"type": "integer", "minimum": 64, "maximum": 1920},
                       "background": {"type": "string",
                                      "pattern": "^#[0-9A-Fa-f]{6}$"}}},
        "fps": {"enum": [12, 24, 30]},
        "duration_frames": {"type": "integer", "minimum": 1, "maximum": 720},
        "characters": {"type": "array", "minItems": 1, "maxItems": 4,
                       "items": {"type": "object",
                                 "additionalProperties": False,
                                 "required": ["id", "kind", "x", "y", "scale"],
                                 "properties": {
                                     "id": {"type": "string", "maxLength": 32},
                                     "kind": {"enum": list(CHARACTER_KINDS)},
                                     "x": {"type": "number", "minimum": 0, "maximum": 1},
                                     "y": {"type": "number", "minimum": 0, "maximum": 1},
                                     "scale": {"type": "number",
                                               "minimum": 0.3, "maximum": 2.5}}}},
        "actions": {"type": "array", "minItems": 1, "maxItems": 24,
                    "items": {"type": "object", "additionalProperties": False,
                              "required": ["character_id", "type",
                                           "start_frame", "duration_frames",
                                           "direction", "intensity"],
                              "properties": {
                                  "character_id": {"type": "string"},
                                  "type": {"enum": list(SUPPORTED_ACTIONS)},
                                  "start_frame": {"type": "integer", "minimum": 0},
                                  "duration_frames": {"type": "integer",
                                                      "minimum": 4, "maximum": 720},
                                  "direction": {"enum": list(DIRECTIONS)},
                                  "intensity": {"type": "number",
                                                "minimum": 0.1, "maximum": 1.5}}}},
        "notes": {"type": "string", "maxLength": 500},
    },
}
