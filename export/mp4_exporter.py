"""MP4 export dispatcher.
- On Android (packaged app): MediaCodec via export.android_encoder.
- On desktop/dev: FFmpeg pipe (rawvideo -> libx264 + AAC audio mix).
The desktop path exists for development and verification; the app never
assumes an FFmpeg binary exists on Android."""
import os, shutil, subprocess
from engine.render_queue import RenderJob, RenderCancelled
from audio.synchronization import audio_mix_plan
from app.config import is_android

class ExportError(Exception):
    pass

def export_mp4(project, out_path, width=720, height=1280, fps=None,
               bitrate_kbps=6000, base_dir="", progress=None, job=None):
    fps = int(fps or project.fps)
    if width % 2 or height % 2:
        raise ExportError("H.264 requires even width/height")
    job = job or RenderJob(project, width, height, base_dir, progress)
    plan = audio_mix_plan(project)
    if is_android():
        from .android_encoder import encode_mp4_android, AndroidEncoderUnavailable
        try:
            return encode_mp4_android(
                ((n, img) for n, img in job.iter_frames()),
                project.total_frames, width, height, fps, bitrate_kbps,
                out_path, progress, audio_plan=plan, base_dir=base_dir,
                job=job)
        except AndroidEncoderUnavailable as exc:
            raise ExportError(str(exc)) from exc
    return _export_ffmpeg(project, job, plan, out_path, width, height, fps,
                          bitrate_kbps, base_dir)

def _export_ffmpeg(project, job, plan, out_path, width, height, fps,
                   bitrate_kbps, base_dir):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ExportError("FFmpeg not found on this (desktop) system; on "
                          "Android use the packaged MediaCodec path.")
    cmd = [ffmpeg, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{width}x{height}", "-r", str(fps), "-i", "-"]
    for item in plan:
        path = item["asset"] if os.path.isabs(item["asset"]) else os.path.join(base_dir, item["asset"])
        if not os.path.exists(path):
            raise ExportError(f"Missing audio asset: {item['asset']}")
        if item["trim_start_seconds"]:
            cmd += ["-ss", str(item["trim_start_seconds"])]
        cmd += ["-i", path]
    filters = []
    labels = []
    for i, item in enumerate(plan):
        delay_ms = int(round(item["delay_seconds"] * 1000))
        chain = f"[{i+1}:a]aresample=44100,volume={item['volume']}"
        if item["duration_seconds"]:
            chain += f",atrim=0:{item['duration_seconds']}"
        if item["fade_in_seconds"]:
            chain += f",afade=t=in:st=0:d={item['fade_in_seconds']}"
        if delay_ms:
            chain += f",adelay={delay_ms}|{delay_ms}"
        chain += f"[a{i}]"
        filters.append(chain); labels.append(f"[a{i}]")
    if plan:
        if len(plan) == 1:
            filters.append(f"{labels[0]}anull[aout]")
        else:
            filters.append("".join(labels) + f"amix=inputs={len(plan)}:normalize=0[aout]")
        cmd += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]",
                "-c:a", "aac", "-b:a", "160k"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-b:v", f"{bitrate_kbps}k", "-movflags", "+faststart",
            "-t", str(project.total_frames / fps), out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _, image in job.iter_frames():
            proc.stdin.write(image.convert("RGB").tobytes())
        proc.stdin.close()
    except (BrokenPipeError, RenderCancelled):
        proc.kill()
        if os.path.exists(out_path):
            os.remove(out_path)
        raise
    stderr = proc.stderr.read().decode("utf-8", "replace")
    proc.stderr.close()
    if proc.wait() != 0:
        if os.path.exists(out_path):
            os.remove(out_path)  # never leave a partial/corrupt MP4
        raise ExportError("FFmpeg failed: " + stderr[-800:])
    return verify_mp4(out_path, width, height, fps, project.total_frames)

def verify_mp4(path, width=None, height=None, fps=None, frames=None):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise ExportError(f"MP4 was not created: {path}")
    info = {"path": path, "bytes": os.path.getsize(path), "encoder": "ffmpeg-desktop"}
    ffprobe = shutil.which("ffprobe")
    if ffprobe:
        import json
        out = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json",
             "-show_streams", "-show_format", path],
            capture_output=True, text=True)
        data = json.loads(out.stdout or "{}")
        video = next((s for s in data.get("streams", []) if s["codec_type"] == "video"), {})
        audio = next((s for s in data.get("streams", []) if s["codec_type"] == "audio"), None)
        info.update({"codec": video.get("codec_name"), "width": video.get("width"),
                     "height": video.get("height"),
                     "duration_seconds": float(data.get("format", {}).get("duration", 0)),
                     "audio_codec": audio.get("codec_name") if audio else None})
        if width and info["width"] != width:
            raise ExportError(f"Width mismatch: {info['width']} != {width}")
        if height and info["height"] != height:
            raise ExportError(f"Height mismatch: {info['height']} != {height}")
    return info
