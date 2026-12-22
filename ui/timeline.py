"""Timeline bar: play/pause, scrub slider, frame readout, add-keyframe."""
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.slider import Slider
from kivy.uix.label import Label
from engine.animation_player import frame_to_timecode

class TimelineBar(BoxLayout):
    def __init__(self, state, on_frame_changed, on_add_keyframe, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=56,
                         spacing=4, padding=4, **kw)
        self.state = state; self.on_frame_changed = on_frame_changed
        self.play_btn = Button(text="Play", size_hint_x=None, width=64)
        self.play_btn.bind(on_release=self._toggle_play)
        self.speed = 1.0
        extra = []
        for label, fn, w in (("Stop", self._stop, 56),
                             ("<f", lambda: self._step(-1), 44),
                             ("f>", lambda: self._step(1), 44),
                             ("1x", self._cycle_speed, 44),
                             ("Loop", self._toggle_loop, 56),
                             ("<K", lambda: self._jump_key(-1), 44),
                             ("K>", lambda: self._jump_key(1), 44)):
            btn = Button(text=label, size_hint_x=None, width=w)
            btn.bind(on_release=lambda _b, f=fn, b=btn: f(b) if f.__code__.co_argcount else f())
            extra.append(btn)
        self._extra_btns = extra
        self.slider = Slider(min=0, max=max(1, state.project.total_frames - 1),
                             value=0, step=1)
        self.slider.bind(value=self._scrubbed)
        self.readout = Label(text="00:00:00", size_hint_x=None, width=110)
        key_btn = Button(text="+ Key", size_hint_x=None, width=76)
        key_btn.bind(on_release=lambda _b: on_add_keyframe())
        for w in (self.play_btn, *self._extra_btns, self.slider,
                  self.readout, key_btn):
            self.add_widget(w)
    def _toggle_play(self, _btn):
        player = self.state.player
        if player.playing:
            player.pause(); self.play_btn.text = "Play"
        else:
            player.play(); self.play_btn.text = "Pause"
    def _stop(self, _btn=None):
        self.state.player.pause(); self.state.player.seek(0)
        self.play_btn.text = "Play"; self.refresh(); self.on_frame_changed()
    def _step(self, delta):
        self.state.player.pause(); self.play_btn.text = "Play"
        self.state.player.seek(self.state.player.frame + delta)
        self.refresh(); self.on_frame_changed()
    def _cycle_speed(self, btn):
        speeds = [0.25, 0.5, 1.0, 1.5, 2.0]
        i = speeds.index(self.speed) if self.speed in speeds else 2
        self.speed = speeds[(i + 1) % len(speeds)]
        btn.text = f"{self.speed:g}x"
    def _toggle_loop(self, btn):
        self.state.player.loop = not self.state.player.loop
        btn.text = "Loop" if self.state.player.loop else "Once"
    def _keyframe_frames(self):
        frames = set()
        for obj in self.state.scene.objects:
            for track in obj.keyframes.values():
                frames.update(kf.frame for kf in track)
            clips = obj.procedural if isinstance(obj.procedural, list) else \
                ([obj.procedural] if obj.procedural else [])
            frames.update(int(c.get("start_frame", 0)) for c in clips)
        return sorted(frames)
    def _jump_key(self, direction):
        frames = self._keyframe_frames()
        if not frames:
            return
        current = self.state.local_frame()
        target = None
        for f in frames:
            if direction > 0 and f > current:
                target = f; break
            if direction < 0 and f < current:
                target = f
        if target is not None:
            offset = self.state.player.frame - current
            self.state.player.seek(offset + target)
            self.refresh(); self.on_frame_changed()
    def _scrubbed(self, _slider, value):
        self.state.player.seek(int(value))
        self.refresh()
        self.on_frame_changed()
    def refresh(self):
        frame = self.state.player.frame
        self.slider.max = max(1, self.state.project.total_frames - 1)
        if int(self.slider.value) != frame:
            self.slider.value = frame
        keys = self._keyframe_frames()
        marker = " ◆" if self.state.local_frame() in keys else ""
        self.readout.text = (f"{frame_to_timecode(frame, self.state.project.fps)}"
                             f"  f{frame}{marker}  keys:{len(keys)}")
