"""Versioned JSON project format with validation + atomic writes.
Project files are untrusted data: JSON only, never executable code."""
import json, os, tempfile
from engine.scene import Project

SCHEMA_VERSION = 1
class ProjectFormatError(Exception):
    pass

def validate(data):
    if not isinstance(data, dict):
        raise ProjectFormatError("Project file is not a JSON object")
    for key in ("width", "height", "fps", "scenes"):
        if key not in data:
            raise ProjectFormatError(f"Missing required field: {key}")
    if not (16 <= int(data["width"]) <= 4096 and 16 <= int(data["height"]) <= 4096):
        raise ProjectFormatError("Canvas size out of supported range")
    if not (1 <= int(data["fps"]) <= 60):
        raise ProjectFormatError("FPS out of supported range (1-60)")
    if not isinstance(data["scenes"], list) or not data["scenes"]:
        raise ProjectFormatError("Project must contain at least one scene")
    return data

def migrate(data):
    version = int(data.get("schema_version", 0))
    if version > SCHEMA_VERSION:
        raise ProjectFormatError(
            f"Project schema v{version} is newer than this app (v{SCHEMA_VERSION})")
    if version == 0:  # v0 had no audio_tracks / export_defaults
        data.setdefault("audio_tracks", [])
        data.setdefault("export_defaults", {})
        data["schema_version"] = 1
    return data

def save_project(project, path):
    """Atomic save: write temp file in same directory, then os.replace."""
    data = validate(project.to_dict())
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
            fh.flush(); os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp): os.remove(tmp)
        raise
    return path

def load_project(path):
    if not os.path.exists(path):
        raise ProjectFormatError(f"Project file not found: {path}")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ProjectFormatError(f"Corrupted project file: {exc}") from exc
    return Project.from_dict(validate(migrate(data)))

def missing_assets(project, base_dir):
    missing = []
    for scene in project.scenes:
        assets = [scene.background_asset] + [o.asset for o in scene.objects]
        for asset in assets:
            if asset and not os.path.exists(os.path.join(base_dir, asset)):
                missing.append(asset)
    for track in project.audio_tracks:
        asset = track.get("asset", "")
        if asset and not os.path.exists(os.path.join(base_dir, asset)):
            missing.append(asset)
    return missing
