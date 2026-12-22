"""Touch toolbar (Kivy). Imported only when Kivy is present."""
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button

def make_toolbar(items, height=52):
    """items: list of (label, callback). Returns a horizontal BoxLayout."""
    bar = BoxLayout(orientation="horizontal", size_hint_y=None, height=height, spacing=4, padding=4)
    for label, callback in items:
        btn = Button(text=label, font_size="14sp")
        btn.bind(on_release=lambda _b, cb=callback: cb())
        bar.add_widget(btn)
    return bar
