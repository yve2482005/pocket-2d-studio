"""Frame <-> seconds conversion. Single source of truth for A/V sync."""
def frame_to_seconds(frame, fps): return int(frame) / float(fps)
def seconds_to_frame(seconds, fps): return int(round(float(seconds) * fps))
def track_start_seconds(track, fps): return frame_to_seconds(track["start_frame"], fps)
def audio_mix_plan(project):
    """Describe exactly how each track lands in the export mix."""
    plan = []
    for raw in project.audio_tracks:
        if raw.get("muted"):
            continue
        plan.append({
            "asset": raw.get("asset", ""),
            "delay_seconds": frame_to_seconds(raw.get("start_frame", 0), project.fps),
            "trim_start_seconds": float(raw.get("trim_start_seconds", 0)),
            "duration_seconds": float(raw.get("duration_seconds", 0)),
            "volume": float(raw.get("volume", 1.0)),
            "fade_in_seconds": float(raw.get("fade_in_seconds", 0)),
            "fade_out_seconds": float(raw.get("fade_out_seconds", 0)),
        })
    return plan
