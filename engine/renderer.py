"""Offline frame renderer (Pillow). Deterministic, streaming-friendly:
render_frame() produces ONE frame; callers iterate and discard."""
import os
from PIL import Image, ImageDraw, ImageFont
from .transforms import hex_to_rgba, rotate_point
from .camera import world_to_screen
from animation.rigging import compute_pose

_font_cache = {}
def _font(size):
    size = max(8, int(size))
    if size not in _font_cache:
        try:
            _font_cache[size] = ImageFont.load_default(size=size)
        except TypeError:
            _font_cache[size] = ImageFont.load_default()
    return _font_cache[size]

class Renderer:
    def __init__(self, project, base_dir=""):
        self.project = project; self.base_dir = base_dir or ""
        self._image_cache = {}
    def _load_image(self, asset):
        if asset not in self._image_cache:
            path = asset if os.path.isabs(asset) else os.path.join(self.base_dir, asset)
            if not os.path.exists(path):
                raise FileNotFoundError(f"Missing asset: {asset}")
            if len(self._image_cache) >= 24:  # bounded cache, low-RAM safe
                self._image_cache.pop(next(iter(self._image_cache)))
            self._image_cache[asset] = Image.open(path).convert("RGBA")
        return self._image_cache[asset]

    def render_frame(self, global_frame, out_w=None, out_h=None):
        project = self.project
        out_w = int(out_w or project.width); out_h = int(out_h or project.height)
        # Supersampled anti-aliasing: render 2x, Lanczos downscale.
        # AA supersampling for preview/small outputs; full-res export
        # renders 1x to stay fast on low-memory Android devices.
        ss = 2 if out_h <= 960 else 1
        if ss > 1:
            img = self._render_frame_scaled(global_frame, out_w * ss, out_h * ss)
            return img.resize((out_w, out_h), Image.LANCZOS)
        return self._render_frame_scaled(global_frame, out_w, out_h)

    def _render_frame_scaled(self, global_frame, out_w, out_h):
        project = self.project
        index, scene, local = project.scene_at_frame(global_frame)
        img = self._render_scene(scene, local, out_w, out_h)
        # Fade transition from previous scene's last frame.
        if (scene.transition == "fade" and index > 0
                and local < max(1, scene.transition_frames)):
            prev = project.scenes[index - 1]
            prev_img = self._render_scene(prev, prev.duration_frames - 1, out_w, out_h)
            t = (local + 1) / (max(1, scene.transition_frames) + 1)
            img = Image.blend(prev_img, img, t)
        return img

    def _render_scene(self, scene, local_frame, out_w, out_h):
        project = self.project
        img = Image.new("RGBA", (out_w, out_h), hex_to_rgba(scene.background))
        if scene.background_asset:
            bg = self._load_image(scene.background_asset).resize((out_w, out_h))
            img.alpha_composite(bg)
        cam = scene.camera.evaluated(local_frame)
        def S(p): return world_to_screen(p, cam, project.width, project.height, out_w, out_h)
        unit = out_w / float(project.width) * cam["zoom"]
        layer_order = {layer.id: i for i, layer in enumerate(scene.layers)}
        hidden = {layer.id for layer in scene.layers if not layer.visible}
        objects = sorted(scene.objects, key=lambda o: layer_order.get(o.layer_id, 999))
        for obj in objects:
            if obj.layer_id in hidden:
                continue
            props = obj.evaluated(local_frame)
            if props["visible"] < 0.5 or props["opacity"] <= 0:
                continue
            if props["opacity"] < 1.0:
                overlay = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
                self._draw_object(overlay, obj, props, S, unit)
                alpha = overlay.getchannel("A").point(lambda a: int(a * props["opacity"]))
                overlay.putalpha(alpha)
                img.alpha_composite(overlay)
            else:
                self._draw_object(img, obj, props, S, unit)
        return img

    def _draw_object(self, img, obj, props, S, unit):
        draw = ImageDraw.Draw(img)
        cx, cy = props["x"], props["y"]
        rot = props["rotation"]; sx, sy = props["scale_x"], props["scale_y"]
        color = hex_to_rgba(obj.color)
        width_px = max(1, int(obj.stroke_width * unit * max(abs(sx), abs(sy))))
        def T(p):
            local = (cx + p[0] * sx, cy + p[1] * sy)
            if rot:
                local = rotate_point(local, (cx, cy), rot)
            return S(local)
        kind = obj.kind
        if kind in ("stroke", "line", "polygon") and len(obj.points) >= 2:
            pts = [T(p) for p in obj.points]
            if kind == "polygon":
                if obj.fill: draw.polygon(pts, fill=color)
                draw.line(pts + [pts[0]], fill=color, width=width_px, joint="curve")
            else:
                draw.line(pts, fill=color, width=width_px, joint="curve")
                r = width_px / 2
                for p in (pts[0], pts[-1]):
                    draw.ellipse([p[0]-r, p[1]-r, p[0]+r, p[1]+r], fill=color)
        elif kind in ("rect", "ellipse"):
            w, h = obj.width / 2, obj.height / 2
            corners = [T(p) for p in ((-w, -h), (w, -h), (w, h), (-w, h))]
            if kind == "rect":
                if obj.fill: draw.polygon(corners, fill=color)
                else: draw.line(corners + [corners[0]], fill=color, width=width_px)
            else:
                box_w = max(2, int(obj.width * abs(sx) * unit))
                box_h = max(2, int(obj.height * abs(sy) * unit))
                patch = Image.new("RGBA", (box_w, box_h), (0, 0, 0, 0))
                pd = ImageDraw.Draw(patch)
                if obj.fill: pd.ellipse([0, 0, box_w - 1, box_h - 1], fill=color)
                else: pd.ellipse([0, 0, box_w - 1, box_h - 1], outline=color, width=width_px)
                if rot: patch = patch.rotate(-rot, expand=True, resample=Image.BICUBIC)
                center = S((cx, cy))
                img.alpha_composite(patch, (int(center[0] - patch.width / 2),
                                            int(center[1] - patch.height / 2)))
        elif kind == "text":
            font = _font(obj.font_size * unit * max(abs(sx), abs(sy)))
            anchor_pt = S((cx, cy))
            if rot:
                patch = Image.new("RGBA", (max(2, int(obj.width * unit * 2)),
                                           max(2, int(obj.font_size * unit * 2))), (0, 0, 0, 0))
                ImageDraw.Draw(patch).text((patch.width / 2, patch.height / 2),
                                           obj.text, font=font, fill=color, anchor="mm")
                patch = patch.rotate(-rot, expand=True, resample=Image.BICUBIC)
                img.alpha_composite(patch, (int(anchor_pt[0] - patch.width / 2),
                                            int(anchor_pt[1] - patch.height / 2)))
            else:
                draw.text(anchor_pt, obj.text, font=font, fill=color, anchor="mm")
        elif kind == "image" and obj.asset:
            src = self._load_image(obj.asset)
            tw = max(2, int(obj.width * abs(sx) * unit))
            th = max(2, int(obj.height * abs(sy) * unit))
            patch = src.resize((tw, th), Image.LANCZOS)
            if rot: patch = patch.rotate(-rot, expand=True, resample=Image.BICUBIC)
            center = S((cx, cy))
            img.alpha_composite(patch, (int(center[0] - patch.width / 2),
                                        int(center[1] - patch.height / 2)))
        elif kind == "character":
            self._draw_character(img, draw, obj, props, S, unit)

    def _draw_character(self, img, draw, obj, props, S, unit):
        rig = obj.rig or {}
        pose = compute_pose(rig, props.get("joints"))
        cx, cy = props["x"], props["y"]; rot = props["rotation"]
        sx, sy = props["scale_x"], props["scale_y"]
        def T(p):
            local = (cx + p[0] * sx, cy + p[1] * sy)
            if rot: local = rotate_point(local, (cx, cy), rot)
            return S(local)
        colors = rig.get("colors", {})
        cartoon = rig.get("style") == "cartoon"
        lw = max(2, int(rig.get("line_width", 11) * unit * max(abs(sx), abs(sy))))
        if rig.get("shadow", True):
            ground_y = cy + (pose["lengths"]["upper_leg"]
                             + pose["lengths"]["lower_leg"]) * abs(sy)
            shadow_c = S((cx, ground_y + 8))
            sw = 78 * unit * abs(sx); sh = 12 * unit
            shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
            ImageDraw.Draw(shadow).ellipse(
                [shadow_c[0] - sw, shadow_c[1] - sh,
                 shadow_c[0] + sw, shadow_c[1] + sh], fill=(0, 0, 0, 52))
            img.alpha_composite(shadow)
        seg_color = {"torso": colors.get("shirt", obj.color)}
        for name, p1, p2 in pose["segments"]:
            if name.startswith(("leg", "foot", "pelvis")):
                c = colors.get("pants", obj.color)
            elif name.startswith(("arm", "hand")):
                c = colors.get("shirt" if cartoon else "body", obj.color)
            else:
                c = seg_color.get(name, obj.color)
            a, b = T(p1), T(p2)
            draw.line([a, b], fill=hex_to_rgba(c), width=lw)
            for p in (a, b):
                r = lw / 2
                draw.ellipse([p[0]-r, p[1]-r, p[0]+r, p[1]+r], fill=hex_to_rgba(c))
        head = T(pose["points"]["head"])
        hr = pose["head_r"] * unit * max(abs(sx), abs(sy))
        head_fill = hex_to_rgba(colors.get("head", obj.color)) if cartoon else None
        draw.ellipse([head[0]-hr, head[1]-hr, head[0]+hr, head[1]+hr],
                     fill=head_fill, outline=hex_to_rgba(colors.get("body", obj.color)),
                     width=max(2, lw // 2))
        expression = rig.get("expression", "happy" if cartoon else "neutral")
        if cartoon or expression != "neutral":
            ink = (30, 30, 30, 255)
            for dx in (-0.35, 0.35):
                ex, ey = head[0] + dx * hr, head[1] - 0.1 * hr
                er = max(2, hr * (0.13 if expression == "surprised" else 0.09))
                draw.ellipse([ex-er, ey-er, ex+er, ey+er], fill=ink)
            if expression == "happy":
                draw.arc([head[0]-hr*0.45, head[1]-hr*0.1, head[0]+hr*0.45, head[1]+hr*0.55],
                         start=15, end=165, fill=ink, width=max(2, int(hr*0.08)))
            elif expression == "surprised":
                mr = hr * 0.18
                draw.ellipse([head[0]-mr, head[1]+hr*0.28-mr,
                              head[0]+mr, head[1]+hr*0.28+mr], outline=ink,
                             width=max(2, int(hr*0.07)))
            else:
                draw.line([head[0]-hr*0.3, head[1]+hr*0.38,
                           head[0]+hr*0.3, head[1]+hr*0.38],
                          fill=ink, width=max(2, int(hr*0.07)))
