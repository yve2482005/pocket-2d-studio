"""AI Router: explicit Offline (default) / Gemini selection with honest
fallback reporting. UI-independent; call from a background thread."""
from .offline_planner import OfflinePlanner
from .gemini_adapter import GeminiAdapter, GeminiError
from .local_model_adapter import LocalModelAdapter, LocalModelUnavailable
from .plan_schema import LIMITS

class RouterResult:
    def __init__(self, plan, source, warnings=None):
        self.plan = plan            # validated plan dict
        self.source = source        # "offline" | "gemini" | "offline-fallback"
        self.warnings = warnings or []
    @property
    def used_fallback(self):
        return self.source == "offline-fallback"

class AIRouter:
    def __init__(self, settings=None, gemini=None, offline=None, local=None):
        self.settings = settings or {}
        self.offline = offline or OfflinePlanner()
        self.gemini = gemini or GeminiAdapter(
            api_key=self.settings.get("gemini_api_key", ""),
            model=self.settings.get("gemini_model", "gemini-2.5-flash"),
            proxy_url=self.settings.get("proxy_url", ""))
        self.local = local or LocalModelAdapter()
    def plan(self, prompt, mode=None):
        mode = (mode or self.settings.get("mode") or "offline").lower()
        text = (prompt or "").strip()
        if len(text) > LIMITS["max_prompt_chars"]:
            text = text[:LIMITS["max_prompt_chars"]]
        if mode == "offline":
            return RouterResult(self.offline.plan(text), "offline")
        if mode == "local":
            try:
                return RouterResult(self.local.plan(text), "local")
            except LocalModelUnavailable as exc:
                return RouterResult(self.offline.plan(text),
                                    "offline-fallback", [str(exc)])
        if mode == "gemini":
            try:
                return RouterResult(self.gemini.plan(text), "gemini")
            except GeminiError as exc:
                if self.settings.get("fallback_to_offline", True):
                    return RouterResult(
                        self.offline.plan(text), "offline-fallback",
                        [f"Gemini unavailable ({exc.kind}): {exc} "
                         "Used the offline planner instead — this is not "
                         "Gemini output."])
                raise
        raise ValueError(f"Unknown AI mode: {mode}")
