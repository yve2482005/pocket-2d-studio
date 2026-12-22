import os
from engine.render_queue import RenderJob
def export_image_sequence(project, out_dir, width, height, base_dir="", progress=None, job=None):
    os.makedirs(out_dir, exist_ok=True)
    job = job or RenderJob(project, width, height, base_dir, progress)
    count = 0
    for frame, image in job.iter_frames():
        image.convert("RGB").save(os.path.join(out_dir, f"frame_{frame:05d}.png"))
        count += 1
    return {"frames": count, "dir": out_dir}
