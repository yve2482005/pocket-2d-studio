"""GIF fallback export. Frames are collected at reduced size; for long
projects prefer MP4 (streaming) to bound memory."""
from engine.render_queue import RenderJob
def export_gif(project, out_path, width=360, height=640, base_dir="", progress=None, job=None):
    job = job or RenderJob(project, width, height, base_dir, progress)
    frames = [image.convert("RGB") for _, image in job.iter_frames()]
    if not frames:
        raise ValueError("Nothing to export")
    duration_ms = int(round(1000 / project.fps))
    frames[0].save(out_path, save_all=True, append_images=frames[1:],
                   duration=duration_ms, loop=0)
    return {"path": out_path, "frames": len(frames), "fps": project.fps}
