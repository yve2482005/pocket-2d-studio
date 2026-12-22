"""Interactive canvas: renders the current frame (Pillow -> Kivy texture) and
handles touch drawing / selection / dragging in canvas coordinates."""
import io
from kivy.uix.widget import Widget
from kivy.graphics import Rectangle, Color
from kivy.core.image import Image as CoreImage
from engine.renderer import Renderer
from engine.objects import AnimObject

class DrawingCanvas(Widget):
    def __init__(self, state, on_changed, **kw):
        super().__init__(**kw)
        self.state = state; self.on_changed = on_changed
        self._stroke = None; self._drag = None
        self.bind(pos=lambda *_: self.redraw(), size=lambda *_: self.redraw())
    # -- coordinate mapping (letterboxed) --
    def _view(self):
        p = self.state.project
        scale = min(self.width / p.width, self.height / p.height)
        vw, vh = p.width * scale, p.height * scale
        return scale, self.x + (self.width - vw) / 2, self.y + (self.height - vh) / 2, vw, vh
    def _to_canvas(self, touch):
        scale, ox, oy, vw, vh = self._view()
        cx = (touch.x - ox) / scale
        cy = self.state.project.height - (touch.y - oy) / scale
        return cx, cy
    def redraw(self):
        if self.width < 10 or self.height < 10:
            return
        scale, ox, oy, vw, vh = self._view()
        renderer = Renderer(self.state.project)
        img = renderer.render_frame(self.state.player.frame,
                                    max(2, int(vw)), max(2, int(vh)))
        buf = io.BytesIO(); img.convert("RGB").save(buf, format="PNG"); buf.seek(0)
        texture = CoreImage(buf, ext="png").texture
        texture.flip_vertical()
        self.canvas.clear()
        with self.canvas:
            Color(0.12, 0.12, 0.14, 1)
            Rectangle(pos=self.pos, size=self.size)
            Color(1, 1, 1, 1)
            Rectangle(texture=texture, pos=(ox, oy), size=(vw, vh))
    # -- touch --
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return False
        cx, cy = self._to_canvas(touch)
        state = self.state
        if state.tool in ("draw", "eraser"):
            state.snapshot()
            self._stroke = AnimObject(
                kind="stroke", name="Stroke", x=0, y=0, points=[[cx, cy]],
                color="#f7f3ea" if state.tool == "eraser" else state.color,
                stroke_width=state.stroke_width * (3 if state.tool == "eraser" else 1),
                layer_id=state.scene.layers[0].id)
            state.scene.objects.append(self._stroke)
        elif state.tool in ("rect", "ellipse", "text"):
            state.snapshot()
            obj = AnimObject(kind=state.tool, name=state.tool.title(), x=cx, y=cy,
                             color=state.color, fill=state.fill,
                             text="Text" if state.tool == "text" else "",
                             layer_id=state.scene.layers[0].id)
            state.scene.objects.append(obj)
            state.selected_ids = [obj.id]
            self._drag = (obj, cx - obj.x, cy - obj.y)
            self.on_changed()
        else:  # select
            hit = None
            for obj in reversed(state.scene.objects):
                x0, y0, x1, y1 = obj.bounds()
                if x0 <= cx <= x1 and y0 <= cy <= y1 and not obj.locked:
                    hit = obj; break
            state.selected_ids = [hit.id] if hit else []
            self._drag = (hit, cx - hit.x, cy - hit.y) if hit else None
            if hit:
                state.snapshot()
            self.on_changed()
        self.redraw()
        return True
    def on_touch_move(self, touch):
        cx, cy = self._to_canvas(touch)
        if self._stroke is not None:
            self._stroke.points.append([cx, cy]); self.redraw(); return True
        if self._drag and self._drag[0] is not None:
            obj, dx, dy = self._drag
            obj.x, obj.y = cx - dx, cy - dy
            self.redraw(); return True
        return False
    def on_touch_up(self, touch):
        self._stroke = None; self._drag = None
        self.on_changed(); self.redraw()
        return True
