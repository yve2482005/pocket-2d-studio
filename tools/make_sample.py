"""Deterministic sample project: 2 scenes, stickman wave + walk, text,
shapes, camera move, fade transition, and a generated tone audio track."""
import math, os, struct, wave
from engine.scene import Project, Scene
from engine.objects import AnimObject
from animation.rigging import default_rig
from animation.presets import apply_preset
from animation.keyframes import add_keyframe
from audio.audio_manager import AudioTrack

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "sample_project")

def _write_tone(path, seconds=1.0, freq=660, rate=44100):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(12000 * math.sin(2 * math.pi * freq * i / rate)
                                  * (1 - i / (rate * seconds))))
            for i in range(int(rate * seconds)))
        wf.writeframes(frames)

def build_sample_project():
    project = Project(name="Sample Wave", width=720, height=1280, fps=24)
    # Scene 1: wave (48 frames)
    s1 = Scene(name="Wave", duration_frames=48, background="#f7f3ea")
    layer = s1.layers[0].id
    title = AnimObject(kind="text", name="Title", x=360, y=170, text="Pocket 2D Studio",
                       font_size=58, width=640, color="#1f2430", layer_id=layer)
    add_keyframe(title.keyframes.setdefault("opacity", []), 0, 0.0)
    add_keyframe(title.keyframes.setdefault("opacity", []), 12, 1.0)
    hero = AnimObject(kind="character", name="Hero", x=360, y=760,
                      rig=default_rig("stickman"), layer_id=layer)
    hero.rig["colors"]["accent"] = "#e4572e"
    apply_preset(hero, "wave", start=4, duration=40)
    sun = AnimObject(kind="ellipse", name="Sun", x=590, y=300, width=130, height=130,
                     color="#f2b705", layer_id=layer)
    add_keyframe(sun.keyframes.setdefault("y", []), 0, 340)
    add_keyframe(sun.keyframes.setdefault("y", []), 47, 260)
    ground = AnimObject(kind="rect", name="Ground", x=360, y=1010, width=720,
                        height=60, color="#1b9e57", layer_id=layer)
    s1.objects = [ground, sun, hero, title]
    # Scene 2: walk with camera follow + fade in (48 frames)
    s2 = Scene(name="Walk", duration_frames=48, background="#eaf2f8",
               transition="fade", transition_frames=10)
    layer2 = s2.layers[0].id
    walker = AnimObject(kind="character", name="Walker", x=150, y=760,
                        rig=default_rig("cartoon"), layer_id=layer2)
    apply_preset(walker, "walk", start=0, duration=47)
    caption = AnimObject(kind="text", name="Caption", x=360, y=170,
                         text="Editable keyframes!", font_size=54, width=640,
                         color="#2e86ab", layer_id=layer2)
    ground2 = AnimObject(kind="rect", name="Ground", x=360, y=1010, width=720,
                         height=60, color="#2e86ab", layer_id=layer2)
    s2.objects = [ground2, walker, caption]
    add_keyframe(s2.camera.keyframes.setdefault("x", []), 0, -60)
    add_keyframe(s2.camera.keyframes.setdefault("x", []), 47, 60)
    project.scenes = [s1, s2]
    tone_rel = os.path.join("assets", "tone.wav")
    tone_path = os.path.join(SAMPLE_DIR, tone_rel)
    if not os.path.exists(tone_path):
        _write_tone(tone_path)
    project.audio_tracks = [AudioTrack(name="Tone", asset=tone_rel, start_frame=12,
                                       duration_seconds=1.0, volume=0.8).to_dict()]
    return project

if __name__ == "__main__":
    from storage.project_format import save_project
    project = build_sample_project()
    os.makedirs(SAMPLE_DIR, exist_ok=True)
    save_project(project, os.path.join(SAMPLE_DIR, "project.json"))
    print("Sample written to", SAMPLE_DIR)
