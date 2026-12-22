from dataclasses import dataclass, asdict
import uuid
@dataclass
class Layer:
    id: str = ""
    name: str = "Layer"
    visible: bool = True
    locked: bool = False
    opacity: float = 1.0
    def __post_init__(self):
        if not self.id: self.id = uuid.uuid4().hex[:10]
    def to_dict(self): return asdict(self)
    @classmethod
    def from_dict(cls, d): return cls(**{k: d[k] for k in
        ("id", "name", "visible", "locked", "opacity") if k in d})
