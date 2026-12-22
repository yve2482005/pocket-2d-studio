"""Demo project: idle / walk / run / jump / wave, one scene each (2s)."""
import os
from engine.scene import Project, Scene
from engine.objects import AnimObject
from animation.rigging import default_rig
from animation.presets import apply_preset

DEMO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "demo_project")

def build_demo_project():
    project = Project(name="Animation Demo", width=720, height=1280, fps=24)
    scenes = []
    specs = [("Idle", "idle", "stickman", 360),
             ("Walk", "walk", "stickman", 90),
             ("Run", "run", "cartoon", 40),
             ("Jump", "jump", "stickman", 360),
             ("Wave", "wave", "cartoon", 360)]
    for title, preset, style, start_x in specs:
        scene = Scene(name=title, duration_frames=48,
                      background="#f7f3ea", transition="fade",
                      transition_frames=8)
        layer = scene.layers[0].id
        ground = AnimObject(kind="rect", name="Ground", x=360, y=1010,
                            width=720, height=60, color="#1b9e57",
                            layer_id=layer)
        label = AnimObject(kind="text", name="Label", x=360, y=170,
                           text=title, font_size=64, width=500,
                           color="#1f2430", layer_id=layer)
        hero = AnimObject(kind="character", name="Hero", x=start_x, y=844,
                          rig=default_rig(style), layer_id=layer)
        apply_preset(hero, preset, start=0, duration=48, fps=24)
        scene.objects = [ground, hero, label]
        scenes.append(scene)
    project.scenes = scenes
    return project

if __name__ == "__main__":
    from storage.project_format import save_project
    os.makedirs(DEMO_DIR, exist_ok=True)
    save_project(build_demo_project(), os.path.join(DEMO_DIR, "project.json"))
    print("Demo written to", DEMO_DIR)
