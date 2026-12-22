"""Project / Scene data model. Time is integer frames everywhere."""
from dataclasses import dataclass, field
import uuid
from .objects import AnimObject
from .layers import Layer
from .camera import Camera

@dataclass
class Scene:
    id: str = ""
    name: str = "Scene 1"
    duration_frames: int = 96
    background: str = "#f7f3ea"
    background_asset: str = ""
    transition: str = "cut"        # cut | fade
    transition_frames: int = 12
    layers: list = field(default_factory=list)
    objects: list = field(default_factory=list)
    camera: Camera = field(default_factory=Camera)
    def __post_init__(self):
        if not self.id: self.id = uuid.uuid4().hex[:10]
        if not self.layers: self.layers = [Layer(name="Main")]
    def layer_index(self, layer_id):
        for i, layer in enumerate(self.layers):
            if layer.id == layer_id: return i
        return len(self.layers)
    def get_object(self, obj_id):
        for o in self.objects:
            if o.id == obj_id: return o
        return None
    def to_dict(self):
        return {"id": self.id, "name": self.name,
                "duration_frames": self.duration_frames, "background": self.background,
                "background_asset": self.background_asset, "transition": self.transition,
                "transition_frames": self.transition_frames,
                "layers": [l.to_dict() for l in self.layers],
                "objects": [o.to_dict() for o in self.objects],
                "camera": self.camera.to_dict()}
    @classmethod
    def from_dict(cls, d):
        scene = cls(id=d.get("id", ""), name=d.get("name", "Scene"),
                    duration_frames=int(d.get("duration_frames", 96)),
                    background=d.get("background", "#f7f3ea"),
                    background_asset=d.get("background_asset", ""),
                    transition=d.get("transition", "cut"),
                    transition_frames=int(d.get("transition_frames", 12)))
        scene.layers = [Layer.from_dict(x) for x in d.get("layers", [])] or [Layer(name="Main")]
        scene.objects = [AnimObject.from_dict(x) for x in d.get("objects", [])]
        scene.camera = Camera.from_dict(d.get("camera"))
        return scene

@dataclass
class Project:
    name: str = "Untitled"
    width: int = 720
    height: int = 1280
    fps: int = 24
    schema_version: int = 1
    scenes: list = field(default_factory=list)
    audio_tracks: list = field(default_factory=list)  # list of dicts, see audio.audio_manager
    export_defaults: dict = field(default_factory=lambda: {
        "width": 720, "height": 1280, "fps": 24, "bitrate_kbps": 6000})
    def __post_init__(self):
        if not self.scenes: self.scenes = [Scene()]
    @property
    def total_frames(self):
        return sum(max(1, s.duration_frames) for s in self.scenes)
    @property
    def duration_seconds(self):
        return self.total_frames / float(self.fps)
    def scene_at_frame(self, global_frame):
        """Return (scene_index, scene, local_frame). Clamps to the project range."""
        frame = max(0, min(int(global_frame), self.total_frames - 1))
        acc = 0
        for i, scene in enumerate(self.scenes):
            dur = max(1, scene.duration_frames)
            if frame < acc + dur:
                return i, scene, frame - acc
            acc += dur
        last = self.scenes[-1]
        return len(self.scenes) - 1, last, max(1, last.duration_frames) - 1
    def to_dict(self):
        return {"name": self.name, "width": self.width, "height": self.height,
                "fps": self.fps, "schema_version": self.schema_version,
                "scenes": [s.to_dict() for s in self.scenes],
                "audio_tracks": self.audio_tracks,
                "export_defaults": self.export_defaults}
    @classmethod
    def from_dict(cls, d):
        project = cls(name=d.get("name", "Untitled"), width=int(d.get("width", 720)),
                      height=int(d.get("height", 1280)), fps=int(d.get("fps", 24)),
                      schema_version=int(d.get("schema_version", 1)),
                      audio_tracks=list(d.get("audio_tracks", [])),
                      export_defaults=dict(d.get("export_defaults", {})))
        project.scenes = [Scene.from_dict(x) for x in d.get("scenes", [])] or [Scene()]
        return project
