"""Joint editor strip: pick a joint of the selected character, rotate it,
and keyframe the pose at the current frame. Manual joint keyframes blend
over procedural preset motion (see docs/ANIMATION_SYSTEM.md)."""
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from animation.rigging import JOINTS
from animation.keyframes import add_keyframe

class JointPanel(BoxLayout):
    def __init__(self, state, on_changed, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=52,
                         spacing=4, padding=4, **kw)
        self.state = state; self.on_changed = on_changed
        self.joint_index = JOINTS.index("arm_r_upper")
        self.label = Label(text="Joint: arm_r_upper", size_hint_x=0.34)
        self.add_widget(self.label)
        for text, fn in (("Joint >", self._next_joint),
                         ("-15°", lambda: self._rotate(-15)),
                         ("+15°", lambda: self._rotate(15)),
                         ("Key Pose", self._key_pose),
                         ("Clear Proc.", self._clear_procedural)):
            btn = Button(text=text, font_size="13sp")
            btn.bind(on_release=lambda _b, f=fn: f())
            self.add_widget(btn)
    @property
    def joint(self):
        return JOINTS[self.joint_index]
    def _characters(self):
        return [o for o in self.state.selected_objects() if o.kind == "character"]
    def _next_joint(self):
        self.joint_index = (self.joint_index + 1) % len(JOINTS)
        self.label.text = f"Joint: {self.joint}"
    def _rotate(self, delta):
        objs = self._characters()
        if not objs:
            self.label.text = "Select a character"
            return
        self.state.snapshot()
        frame = self.state.local_frame()
        for obj in objs:
            current = obj.evaluated(frame)["joints"].get(
                self.joint, (obj.rig or {}).get("angles", {}).get(self.joint, 0.0))
            add_keyframe(obj.keyframes.setdefault("joint:" + self.joint, []),
                         frame, current + delta)
        self.label.text = f"Joint: {self.joint}"
        self.on_changed()
    def _key_pose(self):
        objs = self._characters()
        if not objs:
            self.label.text = "Select a character"
            return
        self.state.snapshot()
        frame = self.state.local_frame()
        for obj in objs:
            for joint, value in obj.evaluated(frame)["joints"].items():
                add_keyframe(obj.keyframes.setdefault("joint:" + joint, []),
                             frame, value)
        self.on_changed()
    def _clear_procedural(self):
        self.state.snapshot()
        for obj in self._characters():
            obj.procedural = None
        self.on_changed()
