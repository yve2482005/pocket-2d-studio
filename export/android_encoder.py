"""Android H.264 + AAC MP4 encoding.

Primary path: org.pocket2d.PocketEncoder (Java, packaged via
android.add_src) owns MediaCodec/MediaMuxer; Python streams rendered
frames (converted to I420 or NV12, whichever the device encoder accepts)
and mixed PCM16 audio (audio.pcm_mixer) into it with exact timestamps.

Fallback: if the Java helper class is missing from the APK, a Pyjnius
video-only encoder is used and audio export fails clearly. Outside a
packaged Android app everything raises AndroidEncoderUnavailable instead
of pretending to work. Nothing here assumes FFmpeg or subprocess.
"""
import os, tempfile
from engine.render_queue import RenderCancelled
from audio.pcm_mixer import PcmMixer, prepare_track, SAMPLE_RATE, CHANNELS

class AndroidEncoderUnavailable(Exception):
    pass

def _rgb_to_yuv(image, color_format):
    """PIL RGB -> I420 (format 19) or NV12 (format 21) bytes."""
    w, h = image.size
    try:
        import numpy as np
        rgb = np.asarray(image, dtype=np.float32)
        r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
        y = (0.299 * r + 0.587 * g + 0.114 * b).clip(0, 255).astype("uint8")
        u = (-0.168736 * r - 0.331264 * g + 0.5 * b + 128)
        v = (0.5 * r - 0.418688 * g - 0.081312 * b + 128)
        u = u.reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3)).clip(0, 255).astype("uint8")
        v = v.reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3)).clip(0, 255).astype("uint8")
        if color_format == 21:  # NV12: interleaved UV
            uv = np.empty((h // 2, w), dtype="uint8")
            uv[:, 0::2] = u; uv[:, 1::2] = v
            return y.tobytes() + uv.tobytes()
        return y.tobytes() + u.tobytes() + v.tobytes()
    except ImportError:
        pass
    px = image.load()
    y_plane = bytearray(w * h)
    u_plane = bytearray(w * h // 4); v_plane = bytearray(w * h // 4)
    for yy in range(h):
        for xx in range(w):
            r, g, b = px[xx, yy][:3]
            y_plane[yy * w + xx] = int(0.299 * r + 0.587 * g + 0.114 * b)
            if xx % 2 == 0 and yy % 2 == 0:
                i = (yy // 2) * (w // 2) + xx // 2
                u_plane[i] = max(0, min(255, int(-0.168736 * r - 0.331264 * g + 0.5 * b + 128)))
                v_plane[i] = max(0, min(255, int(0.5 * r - 0.418688 * g - 0.081312 * b + 128)))
    if color_format == 21:
        uv = bytearray(w * h // 2)
        uv[0::2] = u_plane; uv[1::2] = v_plane
        return bytes(y_plane + uv)
    return bytes(y_plane + u_plane + v_plane)

# Backwards-compatible name from v0.1
def _rgb_to_i420(image):
    return _rgb_to_yuv(image, 19)

def encoder_status():
    """Report whether native MP4 encoding can run here (for UI warning)."""
    from app.config import is_android
    if not is_android():
        return {"available": False,
                "reason": "Not on Android: desktop FFmpeg path is used."}
    helper = _load_helper()
    if helper is None:
        return {"available": True, "audio": False,
                "reason": "Java helper missing from APK: video-only "
                          "fallback, AAC audio unavailable."}
    return {"available": True, "audio": True,
            "reason": "MediaCodec H.264 + AAC via PocketEncoder."}

def _load_helper():
    try:
        from jnius import autoclass
    except ImportError as exc:
        raise AndroidEncoderUnavailable(
            "Pyjnius/MediaCodec is only available inside the packaged "
            "Android app. Build the APK (docs/BUILD_APK.md) or use the "
            "desktop encoder.") from exc
    try:
        return autoclass("org.pocket2d.PocketEncoder")
    except Exception:
        return None  # helper not packaged; caller decides fallback

def _java_decode_fn(PocketEncoder, tmp_dir):
    counter = [0]
    def decode(path):
        counter[0] += 1
        pcm_path = os.path.join(tmp_dir, f"decoded_{counter[0]}.pcm")
        result = str(PocketEncoder.decodeAudioToPcm(path, pcm_path))
        rate, channels, _duration = result.split(",")
        return pcm_path, int(rate), int(channels)
    return decode

def encode_mp4_android(frame_iter, total_frames, width, height, fps,
                       bitrate_kbps, out_path, progress=None,
                       audio_plan=None, base_dir="", job=None):
    """Stream frames (+ optional mixed audio) into an Android MP4.

    audio_plan comes from audio.synchronization.audio_mix_plan; delays,
    trims, volume and fades are applied in the PCM mixer, then encoded
    to AAC and muxed with the H.264 track. Cancellation via job.cancel()
    deletes the partial file.
    """
    if width % 2 or height % 2:
        raise ValueError("H.264 requires even width/height")
    PocketEncoder = _load_helper()
    if PocketEncoder is None:
        if audio_plan:
            raise AndroidEncoderUnavailable(
                "org.pocket2d.PocketEncoder is not in this APK, so AAC "
                "audio cannot be muxed. Rebuild with android.add_src "
                "(docs/BUILD_APK.md). Audio was NOT silently dropped.")
        return _encode_pyjnius_video_only(
            frame_iter, total_frames, width, height, fps, bitrate_kbps,
            out_path, progress, job)
    with_audio = bool(audio_plan)
    encoder = PocketEncoder(out_path, width, height, int(fps),
                            int(bitrate_kbps) * 1000, with_audio,
                            SAMPLE_RATE, CHANNELS, 160000)
    color_format = int(encoder.getColorFormat())
    frame_duration_us = int(1000000 / fps)
    tmp_dir = tempfile.mkdtemp(prefix="pocket_audio_")
    try:
        # Interleave audio chunks with video frames by timestamp so the
        # muxer receives both tracks in roughly presentation order.
        audio_chunks = []
        if with_audio:
            decode_fn = _java_decode_fn(PocketEncoder, tmp_dir)
            prepared = [prepare_track(item, base_dir, decode_fn)
                        for item in audio_plan]
            mixer = PcmMixer(prepared, total_frames / float(fps))
            audio_chunks = list(mixer.iter_chunks(chunk_seconds=0.5))
        audio_index = 0
        def feed_audio_until(pts_us):
            nonlocal audio_index
            while (audio_index < len(audio_chunks)
                   and audio_chunks[audio_index][0] <= pts_us):
                chunk_pts, pcm = audio_chunks[audio_index]
                encoder.writeAudioPcm(pcm, chunk_pts, SAMPLE_RATE, CHANNELS)
                audio_index += 1
        for frame_no, image in frame_iter:
            if job is not None and job.cancelled:
                raise RenderCancelled(f"Cancelled at frame {frame_no}")
            pts_us = frame_no * frame_duration_us
            feed_audio_until(pts_us)
            encoder.writeVideoFrame(
                _rgb_to_yuv(image.convert("RGB"), color_format), pts_us)
            if progress:
                progress(frame_no + 1, total_frames)
        feed_audio_until(1 << 62)
        size = int(encoder.finish())
    except BaseException:
        try:
            encoder.cancel()
        except Exception:
            pass
        raise
    finally:
        for name in os.listdir(tmp_dir):
            try: os.remove(os.path.join(tmp_dir, name))
            except OSError: pass
        try: os.rmdir(tmp_dir)
        except OSError: pass
    info = {"path": out_path, "bytes": size, "frames": total_frames,
            "width": width, "height": height, "fps": fps,
            "encoder": "android-mediacodec", "audio": with_audio}
    # Output validation via MediaMetadataRetriever/MediaExtractor.
    try:
        probe = str(PocketEncoder.probe(out_path)).split(",")
        info.update({"duration_seconds": int(probe[0]) / 1000.0,
                     "probe_width": int(probe[1]), "probe_height": int(probe[2]),
                     "rotation": int(probe[3]), "has_audio": probe[4] == "1",
                     "video_mime": probe[5] if len(probe) > 5 else ""})
        if info["probe_width"] != width or info["probe_height"] != height:
            raise IOError(
                f"Encoded size {info['probe_width']}x{info['probe_height']} "
                f"!= requested {width}x{height}")
        if with_audio and not info["has_audio"]:
            raise IOError("Encoded MP4 is missing its AAC audio track")
    except (ValueError, IndexError):
        info["probe"] = "unavailable"
    return info

def _encode_pyjnius_video_only(frame_iter, total_frames, width, height, fps,
                               bitrate_kbps, out_path, progress, job):
    """Fallback when the Java helper is not packaged: video-only H.264."""
    from jnius import autoclass
    MediaCodec = autoclass("android.media.MediaCodec")
    MediaFormat = autoclass("android.media.MediaFormat")
    MediaMuxer = autoclass("android.media.MediaMuxer")
    BufferInfo = autoclass("android.media.MediaCodec$BufferInfo")
    fmt = MediaFormat.createVideoFormat("video/avc", width, height)
    fmt.setInteger("bitrate", int(bitrate_kbps) * 1000)
    fmt.setInteger("frame-rate", int(fps))
    fmt.setInteger("i-frame-interval", 1)
    fmt.setInteger("color-format", 19)
    codec = MediaCodec.createEncoderByType("video/avc")
    codec.configure(fmt, None, None, MediaCodec.CONFIGURE_FLAG_ENCODE)
    codec.start()
    muxer = MediaMuxer(out_path, 0)
    track_index = -1; muxer_started = False
    info = BufferInfo()
    frame_duration_us = int(1000000 / fps)
    def drain():
        nonlocal track_index, muxer_started
        while True:
            index = codec.dequeueOutputBuffer(info, 10000)
            if index == -2:
                track_index = muxer.addTrack(codec.getOutputFormat())
                muxer.start(); muxer_started = True
            elif index >= 0:
                buf = codec.getOutputBuffer(index)
                if info.size > 0 and muxer_started:
                    buf.position(info.offset)
                    buf.limit(info.offset + info.size)
                    muxer.writeSampleData(track_index, buf, info)
                codec.releaseOutputBuffer(index, False)
                if info.flags & 4:
                    return True
            else:
                return False
    try:
        for frame_no, image in frame_iter:
            if job is not None and job.cancelled:
                raise RenderCancelled(f"Cancelled at frame {frame_no}")
            data = _rgb_to_yuv(image.convert("RGB"), 19)
            while True:
                index = codec.dequeueInputBuffer(10000)
                if index >= 0:
                    break
                drain()
            buf = codec.getInputBuffer(index)
            buf.clear(); buf.put(data)
            codec.queueInputBuffer(index, 0, len(data),
                                   frame_no * frame_duration_us, 0)
            drain()
            if progress:
                progress(frame_no + 1, total_frames)
        index = codec.dequeueInputBuffer(10000)
        codec.queueInputBuffer(index, 0, 0, total_frames * frame_duration_us, 4)
        while not drain():
            pass
    except BaseException:
        if os.path.exists(out_path):
            os.remove(out_path)
        raise
    finally:
        try: codec.stop(); codec.release()
        except Exception: pass
        if muxer_started:
            muxer.stop()
        muxer.release()
    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        raise IOError("MediaCodec produced no output file")
    return {"path": out_path, "bytes": os.path.getsize(out_path),
            "frames": total_frames, "width": width, "height": height,
            "fps": fps, "encoder": "android-mediacodec-pyjnius-fallback",
            "audio": False}
