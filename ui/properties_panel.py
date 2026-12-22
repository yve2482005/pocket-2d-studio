"""Properties panel: nudge scale / rotation / opacity of the selection."""
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label

class PropertiesPanel(BoxLayout):
    def __init__(self, state, on_changed, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=52,
                         spacing=4, padding=4, **kw)
        self.state = state; self.on_changed = on_changed
        self.label = Label(text="No selection", size_hint_x=0.34)
        self.add_widget(self.label)
        for text, fn in (("Scale+", lambda o: setattr(o, "scale_x", o.scale_x * 1.1) or setattr(o, "scale_y", o.scale_y * 1.1)),
                         ("Scale-", lambda o: setattr(o, "scale_x", o.scale_x / 1.1) or setattr(o, "scale_y", o.scale_y / 1.1)),
                         ("Rot+", lambda o: setattr(o, "rotation", o.rotation + 15)),
                         ("Fade", lambda o: setattr(o, "opacity", max(0.1, o.opacity - 0.2))),
                         ("Delete", None)):
            btn = Button(text=text)
            btn.bind(on_release=lambda _b, f=fn: self._apply(f))
            self.add_widget(btn)
    def _apply(self, fn):
        self.state.snapshot()
        if fn is None:
            ids = set(self.state.selected_ids)
            self.state.scene.objects = [o for o in self.state.scene.objects if o.id not in ids]
            self.state.selected_ids = []
        else:
            for obj in self.state.selected_objects():
                fn(obj)
        self.refresh(); self.on_changed()
    def refresh(self):
        objs = self.state.selected_objects()
        self.label.text = objs[0].name if objs else "No selection"
