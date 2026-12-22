"""Main editor screen: dashboard actions, tools, canvas, panels, timeline."""
import os
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.clock import Clock
from app.state import EditorState
from app.config import data_dir
from app.project_manager import ProjectManager
from animation.keyframes import add_keyframe
from .toolbar import make_toolbar
from .drawing_canvas import DrawingCanvas
from .timeline import TimelineBar
from .properties_panel import PropertiesPanel
from .asset_library import AssetLibrary
from .export_screen import ExportBar
from .joint_panel import JointPanel
from .ai_panel import AIPanel

COLORS = ["#1f2430", "#e4572e", "#2e86ab", "#1b9e57", "#f2b705", "#8e44ad", "#ffffff"]

class MainScreen(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", **kw)
        self.state = EditorState()
        self.manager = ProjectManager(os.path.join(data_dir(), "projects"))
        self._color_i = 0
        self.status = Label(text="Pocket 2D Studio — new project", size_hint_y=None, height=30)
        self.canvas_widget = DrawingCanvas(self.state, self._changed)
        self.timeline = TimelineBar(self.state, self._changed, self._add_keyframe)
        self.properties = PropertiesPanel(self.state, self._changed)
        self.add_widget(make_toolbar([
            ("New", self._new), ("Sample", self._sample), ("Save", self._save),
            ("Undo", self._undo), ("Redo", self._redo)]))
        self.add_widget(make_toolbar([
            ("Select", lambda: self._tool("select")), ("Draw", lambda: self._tool("draw")),
            ("Rect", lambda: self._tool("rect")), ("Ellipse", lambda: self._tool("ellipse")),
            ("Eraser", lambda: self._tool("eraser")), ("Color", self._cycle_color),
            ("Fill", self._toggle_fill)]))
        self.add_widget(AssetLibrary(self.state, self._changed))
        self.add_widget(AIPanel(self.state, self._load_project, self._set_status))
        self.add_widget(self.canvas_widget)
        self.add_widget(self.properties)
        self.add_widget(JointPanel(self.state, self._changed))
        self.add_widget(self.timeline)
        self.add_widget(ExportBar(self.state, self._set_status))
        self.add_widget(self.status)
        Clock.schedule_interval(self._tick, 1 / 30)
        Clock.schedule_once(lambda _dt: self._changed(), 0.2)
    def _set_status(self, text):
        self.status.text = text
    def _changed(self):
        self.canvas_widget.redraw(); self.timeline.refresh(); self.properties.refresh()
    def _tick(self, dt):
        if self.state.player.playing:
            self.state.player.advance(dt * getattr(self.timeline, 'speed', 1.0))
            self._changed()
    def _tool(self, name):
        self.state.tool = name; self._set_status(f"Tool: {name}")
    def _cycle_color(self):
        self._color_i = (self._color_i + 1) % len(COLORS)
        self.state.color = COLORS[self._color_i]
        self._set_status(f"Color: {self.state.color}")
    def _toggle_fill(self):
        self.state.fill = not self.state.fill
        self._set_status(f"Fill: {self.state.fill}")
    def _new(self):
        project, directory = self.manager.create("Untitled")
        self.state = EditorState(project); self.state.project_path = directory
        self._rebind(); self._set_status("New project created")
    def _sample(self):
        from tools.make_sample import build_sample_project
        self.state = EditorState(build_sample_project())
        self._rebind(); self._set_status("Sample project loaded")
    def _save(self):
        directory = self.state.project_path or self.manager.project_dir(self.state.project.name)
        self.manager.save(self.state.project, directory)
        self.state.project_path = directory
        self._set_status(f"Saved to {directory}")
    def _undo(self):
        self._set_status("Undo" if self.state.undo() else "Nothing to undo")
        self._changed()
    def _redo(self):
        self._set_status("Redo" if self.state.redo() else "Nothing to redo")
        self._changed()
    def _add_keyframe(self):
        objs = self.state.selected_objects()
        if not objs:
            self._set_status("Select an object first"); return
        self.state.snapshot()
        frame = self.state.local_frame()
        for obj in objs:
            for prop in ("x", "y", "rotation", "scale_x", "scale_y", "opacity"):
                add_keyframe(obj.keyframes.setdefault(prop, []), frame, getattr(obj, prop))
        self._set_status(f"Keyframes added at frame {frame}")
    def _load_project(self, project):
        self.state = EditorState(project)
        self._rebind()
    def _rebind(self):
        self.canvas_widget.state = self.state
        self.timeline.state = self.state
        self.properties.state = self.state
        for child in self.children:
            if hasattr(child, "state"):
                child.state = self.state
        self._changed()
