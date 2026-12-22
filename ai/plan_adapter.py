"""Convert a validated Animation Plan into real engine animation data:
characters with sequential procedural clips / baked keyframes on the
existing timeline. Preview and export then use the normal renderer."""
from engine.scene import Project, Scene
from engine.objects import AnimObject
from animation.rigging import default_rig, ground_offset
from animation.procedural import PROCEDURAL_PRESETS, pose_at, default_params
from animation.presets import apply_preset

def plan_to_project(plan, name="AI Animation"):
    canvas = plan["canvas"]; fps = plan["fps"]
    project = Project(name=name, width=canvas["width"],
                      height=canvas["height"], fps=fps)
    scene = Scene(name="AI Scene", duration_frames=plan["duration_frames"],
                  background=canvas["background"])
    layer = scene.layers[0].id
    ground_y = canvas["height"] * 0.79
    ground = AnimObject(kind="rect", name="Ground", x=canvas["width"] / 2,
                        y=ground_y + 30, width=canvas["width"], height=60,
                        color="#2E7D52", layer_id=layer)
    scene.objects.append(ground)
    for prop in plan.get("props", []):
        px = prop["x"] * canvas["width"]
        if prop["kind"] == "door":
            scene.objects.append(AnimObject(
                kind="rect", name="Door", x=px, y=ground_y - 150,
                width=110, height=300, color="#8B5E34", layer_id=layer))
            scene.objects.append(AnimObject(
                kind="ellipse", name="Knob", x=px + 36, y=ground_y - 150,
                width=18, height=18, color="#F2B705", layer_id=layer))
        elif prop["kind"] == "obstacle":
            scene.objects.append(AnimObject(
                kind="rect", name="Obstacle", x=px, y=ground_y - 45,
                width=90, height=90, color="#E4572E", layer_id=layer))
        elif prop["kind"] == "chair":
            scene.objects.append(AnimObject(
                kind="rect", name="ChairSeat", x=px, y=ground_y - 95,
                width=110, height=18, color="#5B4A8A", layer_id=layer))
            scene.objects.append(AnimObject(
                kind="rect", name="ChairBack", x=px - 46, y=ground_y - 170,
                width=18, height=170, color="#5B4A8A", layer_id=layer))
            scene.objects.append(AnimObject(
                kind="rect", name="ChairLeg", x=px + 40, y=ground_y - 45,
                width=14, height=90, color="#5B4A8A", layer_id=layer))
    characters = {}
    for char in plan["characters"]:
        rig = default_rig(char["kind"])
        obj = AnimObject(
            kind="character", name=char["id"],
            x=char["x"] * canvas["width"],
            y=ground_y - ground_offset(rig) * char["scale"],
            scale_x=char["scale"], scale_y=char["scale"],
            rig=rig, layer_id=layer)
        characters[char["id"]] = obj
        scene.objects.append(obj)
    # Sequential clips per character; root travel accumulates across clips.
    travel = {cid: 0.0 for cid in characters}
    clips = {cid: [] for cid in characters}
    for action in sorted(plan["actions"], key=lambda a: a["start_frame"]):
        obj = characters[action["character_id"]]
        atype = action["type"]
        start = action["start_frame"]; duration = action["duration_frames"]
        direction = -1 if action["direction"] == "left" else 1
        intensity = action["intensity"]
        if atype in PROCEDURAL_PRESETS:
            params = default_params(atype, duration, fps)
            if atype in ("walk", "run"):
                params["intensity"] = intensity
                params["stride"] = params["stride"] * (0.8 + 0.3 * intensity)
                # Fit travel inside the canvas: cap stride so this clip
                # does not run the character off-screen.
                current_x = obj.x + travel[action["character_id"]]
                budget = (canvas["width"] * 0.84 - current_x) if direction > 0 \
                    else (current_x - canvas["width"] * 0.12)
                seconds = duration / fps
                max_stride = max(6.0, budget / (2 * params["cadence"] * seconds)) \
                    if budget > 0 else 6.0
                params["stride"] = min(params["stride"], max_stride)
            elif atype == "jump":
                params["height"] = 190 * intensity
            clips[action["character_id"]].append({
                "name": atype, "start_frame": start,
                "duration_frames": duration, "fps": fps, "params": params,
                "manual_weight": 1.0, "direction": direction,
                "root_offset_x": travel[action["character_id"]]})
            end_pose = pose_at(atype, duration / fps, params,
                               obj.rig["lengths"])
            travel[action["character_id"]] += direction * end_pose["dx"]
        else:
            # Baked presets (fall/punch/point/sit): keyframes at clip time,
            # offset by accumulated travel. Direction flips via scale sign
            # keyframe at clip start.
            saved_x = obj.x
            obj.x = saved_x + travel[action["character_id"]]
            apply_preset(obj, atype, start=start, duration=duration, fps=fps)
            obj.x = saved_x
    for cid, obj in characters.items():
        if clips[cid]:
            obj.procedural = clips[cid] if len(clips[cid]) > 1 else clips[cid][0]
    project.scenes = [scene]
    return project
