"""AI prompt panel: prompt input, Offline/Gemini mode toggle, Generate.
Planning runs on a background thread; the UI never blocks. Fallback is
reported honestly in the status line."""
import threading
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.textinput import TextInput
from kivy.clock import Clock
from ai.ai_router import AIRouter
from ai.plan_adapter import plan_to_project
from ai.settings import load_settings, save_settings

class AIPanel(BoxLayout):
    def __init__(self, state, on_project, set_status, **kw):
        super().__init__(orientation="horizontal", size_hint_y=None, height=56,
                         spacing=4, padding=4, **kw)
        self.state = state; self.on_project = on_project
        self.set_status = set_status
        self.settings = load_settings()
        self.mode = self.settings.get("mode", "offline")
        self.input = TextInput(hint_text="Describe animation: run then jump",
                               multiline=False, size_hint_x=0.52)
        self.mode_btn = Button(text=f"AI: {self.mode.title()}",
                               size_hint_x=None, width=118)
        self.mode_btn.bind(on_release=self._toggle_mode)
        gen_btn = Button(text="Generate", size_hint_x=None, width=104)
        gen_btn.bind(on_release=lambda _b: self._generate())
        for w in (self.input, self.mode_btn, gen_btn):
            self.add_widget(w)
    def _toggle_mode(self, _btn):
        self.mode = "gemini" if self.mode == "offline" else "offline"
        self.mode_btn.text = f"AI: {self.mode.title()}"
        self.settings["mode"] = self.mode
        save_settings(self.settings)
        if self.mode == "gemini" and not self.settings.get("gemini_api_key") \
                and not self.settings.get("proxy_url"):
            self.set_status("Gemini needs a key/proxy in ai_config.json; "
                            "will fall back to Offline and say so.")
        else:
            self.set_status(f"AI mode: {self.mode}")
    def _generate(self):
        prompt = self.input.text.strip()
        if not prompt:
            self.set_status("Type a prompt first, e.g. 'run then jump and wave'")
            return
        self.set_status(f"Planning ({self.mode})...")
        settings = dict(self.settings); mode = self.mode
        def work():
            try:
                result = AIRouter(settings).plan(prompt, mode=mode)
                project = plan_to_project(result.plan)
                message = (f"Plan ready via {result.source}: "
                           + result.plan.get("notes", ""))
                if result.warnings:
                    message += " " + " ".join(result.warnings)
                Clock.schedule_once(
                    lambda _dt: (self.on_project(project),
                                 self.set_status(message)))
            except Exception as exc:
                Clock.schedule_once(
                    lambda _dt: self.set_status(f"AI planning failed: {exc}"))
        threading.Thread(target=work, daemon=True).start()
