"""Render a contact sheet for all representative actions.
Usage: python -m tools.contact_sheet [out.png]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image, ImageDraw
from engine.scene import Project, Scene
from engine.objects import AnimObject
from animation.rigging import default_rig
from animation.presets import apply_preset
from engine.renderer import Renderer

ACTIONS = ["idle", "walk", "run", "jump", "wave", "punch", "fall", "land"]

def build_sheet(out_path):
    tile_w, tile_h = 216, 384
    sheet = Image.new("RGB", (tile_w * 5, (tile_h + 24) * len(ACTIONS)), "white")
    draw = ImageDraw.Draw(sheet)
    for row, action in enumerate(ACTIONS):
        project = Project(width=720, height=1280, fps=24)
        scene = Scene(duration_frames=48, background="#f7f3ea")
        layer = scene.layers[0].id
        ground = AnimObject(kind="rect", x=360, y=1010, width=720, height=60,
                            color="#1b9e57", layer_id=layer)
        hero = AnimObject(kind="character", x=150 if action in ("walk", "run") else 360,
                          y=844, rig=default_rig("stickman"), layer_id=layer)
        apply_preset(hero, action, start=0, duration=48, fps=24)
        scene.objects = [ground, hero]
        project.scenes = [scene]
        renderer = Renderer(project)
        y0 = row * (tile_h + 24)
        draw.text((8, y0 + 6), action.upper(), fill="black")
        frames = (2, 6, 10, 14, 18) if action in ("walk", "run") else (4, 14, 24, 34, 44)
        for col, frame in enumerate(frames):
            tile = renderer.render_frame(frame, tile_w, tile_h).convert("RGB")
            sheet.paste(tile, (col * tile_w, y0 + 24))
    sheet.save(out_path)
    return out_path

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "docs/contact_sheet.png"
    print(build_sheet(out))
