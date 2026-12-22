"""Asset library strip: add built-in characters/shapes/text to the scene."""
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from engine.objects import AnimObject
from animation.rigging import default_rig
from animation.presets import apply_preset

class AssetLibrary(BoxLayout):
    def __init__(self, state, on_changed, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=52,
                         spacing=4, padding=4, **kw)
        self.state = state; self.on_changed = on_changed
        for label, fn in (("+ Stickman", lambda: self._add_character("stickman")),
                          ("+ Cartoon", lambda: self._add_character("cartoon")),
                          ("Idle", lambda: self._preset("idle")),
                          ("Wave", lambda: self._preset("wave")),
                          ("Walk", lambda: self._preset("walk")),
                          ("Run", lambda: self._preset("run")),
                          ("Jump", lambda: self._preset("jump")),
                          ("+ Text", self._add_text),
                          ("+ Scene", self._add_scene)):
            btn = Button(text=label, font_size="13sp")
            btn.bind(on_release=lambda _b, f=fn: f())
            self.add_widget(btn)
    def _center(self):
        p = self.state.project
        return p.width / 2, p.height * 0.62
    def _add_character(self, style):
        self.state.snapshot()
        x, y = self._center()
        obj = AnimObject(kind="character", name=style.title(), x=x, y=y,
                         rig=default_rig(style),
                         layer_id=self.state.scene.layers[0].id)
        self.state.scene.objects.append(obj)
        self.state.selected_ids = [obj.id]
        self.on_changed()
    def _preset(self, name):
        objs = [o for o in self.state.selected_objects() if o.kind == "character"]
        if not objs:
            return
        self.state.snapshot()
        for obj in objs:
            apply_preset(obj, name, start=self.state.local_frame(), duration=48, fps=self.state.project.fps)
        self.on_changed()
    def _add_text(self):
        self.state.snapshot()
        x, _ = self._center()
        obj = AnimObject(kind="text", name="Text", x=x, y=180, text="Hello!",
                         font_size=72, width=500, color=self.state.color,
                         layer_id=self.state.scene.layers[0].id)
        self.state.scene.objects.append(obj)
        self.state.selected_ids = [obj.id]
        self.on_changed()
    def _add_scene(self):
        from engine.scene import Scene
        self.state.snapshot()
        self.state.project.scenes.append(
            Scene(name=f"Scene {len(self.state.project.scenes) + 1}"))
        self.state.scene_index = len(self.state.project.scenes) - 1
        self.on_changed()
