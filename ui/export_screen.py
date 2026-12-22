"""Export controls: profile picker + GIF/MP4 buttons with status reporting.
Rendering runs on a background thread; the UI thread stays responsive."""
import os, threading
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.spinner import Spinner
from kivy.clock import Clock
from app.config import EXPORT_PROFILES, data_dir

class ExportBar(BoxLayout):
    def __init__(self, state, set_status, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=52,
                         spacing=4, padding=4, **kw)
        self.state = state; self.set_status = set_status
        self.spinner = Spinner(text="720x1280@24", values=list(EXPORT_PROFILES.keys()))
        self.add_widget(self.spinner)
        for label, fn in (("Export MP4", self._export_mp4), ("Export GIF", self._export_gif),
                          ("Cancel", self._cancel)):
            btn = Button(text=label)
            btn.bind(on_release=lambda _b, f=fn: f())
            self.add_widget(btn)
        self._job = None
    def _profile(self):
        return EXPORT_PROFILES[self.spinner.text]
    def _run(self, work, label):
        self.set_status(f"{label} started...")
        def runner():
            try:
                result = work()
                msg = f"{label} done: {result.get('path', '')}"
            except Exception as exc:
                msg = f"{label} failed: {exc}"
            Clock.schedule_once(lambda _dt: self.set_status(msg))
        threading.Thread(target=runner, daemon=True).start()
    def _cancel(self):
        if self._job is not None:
            self._job.cancel()
            self.set_status("Cancelling export...")
    def _export_mp4(self):
        from export.mp4_exporter import export_mp4
        from engine.render_queue import RenderJob
        from app.config import is_android
        profile = self._profile()
        out = os.path.join(data_dir(), "exports",
                           self.state.project.name.replace(" ", "_") + ".mp4")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        project = self.state.project
        self._job = RenderJob(project, profile["width"], profile["height"])
        job = self._job
        def work():
            result = export_mp4(project, out, job=job, **profile)
            if is_android():
                # Publish to Movies/Pocket2DStudio so the video is visible
                # in the gallery; no storage permission needed (API 29+).
                try:
                    from android_bridge.storage import publish_video
                    result = dict(result)
                    result["path"] = "Movies/Pocket2DStudio/" + os.path.basename(out)
                    publish_video(out)
                except Exception as exc:
                    result = dict(result)
                    result["path"] = out + f" (MediaStore publish failed: {exc})"
            return result
        self._run(work, "MP4 export")
    def _export_gif(self):
        from export.gif_exporter import export_gif
        out = os.path.join(data_dir(), "exports",
                           self.state.project.name.replace(" ", "_") + ".gif")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        project = self.state.project
        self._run(lambda: export_gif(project, out), "GIF export")
