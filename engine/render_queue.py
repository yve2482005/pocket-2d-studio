"""Streaming render iteration with progress + cancellation (bounded memory)."""
from .renderer import Renderer

class RenderCancelled(Exception):
    pass

class RenderJob:
    def __init__(self, project, out_w, out_h, base_dir="", progress=None):
        self.project = project; self.out_w = out_w; self.out_h = out_h
        self.base_dir = base_dir; self.progress = progress
        self.cancelled = False
    def cancel(self): self.cancelled = True
    def iter_frames(self):
        renderer = Renderer(self.project, self.base_dir)
        total = self.project.total_frames
        for frame in range(total):
            if self.cancelled:
                raise RenderCancelled(f"Cancelled at frame {frame}/{total}")
            image = renderer.render_frame(frame, self.out_w, self.out_h)
            if self.progress:
                self.progress(frame + 1, total)
            yield frame, image
            image.close()
