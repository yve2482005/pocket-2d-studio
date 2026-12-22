"""Editor state: current project, selection, tool, playhead."""
from engine.scene import Project
from engine.animation_player import AnimationPlayer
from .history import History

class EditorState:
    TOOLS = ("select", "draw", "rect", "ellipse", "text", "eraser")
    def __init__(self, project=None):
        self.project = project or Project()
        self.scene_index = 0
        self.selected_ids = []
        self.tool = "select"
        self.color = "#1f2430"
        self.stroke_width = 8.0
        self.fill = True
        self.history = History()
        self.player = AnimationPlayer(self.project.total_frames, self.project.fps)
        self.project_path = ""
    @property
    def scene(self):
        return self.project.scenes[self.scene_index]
    @property
    def frame(self):
        return self.player.frame
    def local_frame(self):
        _, _, local = self.project.scene_at_frame(self.player.frame)
        return local
    def snapshot(self):
        self.history.push(self.project.to_dict())
    def restore(self, project_dict):
        self.project = Project.from_dict(project_dict)
        self.scene_index = min(self.scene_index, len(self.project.scenes) - 1)
        self.player = AnimationPlayer(self.project.total_frames, self.project.fps)
        self.selected_ids = []
    def undo(self):
        prev = self.history.undo(self.project.to_dict())
        if prev is not None: self.restore(prev)
        return prev is not None
    def redo(self):
        nxt = self.history.redo(self.project.to_dict())
        if nxt is not None: self.restore(nxt)
        return nxt is not None
    def selected_objects(self):
        return [o for o in self.scene.objects if o.id in self.selected_ids]
