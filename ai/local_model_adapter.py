"""Future local-model adapter interface — NOT implemented yet.

Candidate: Qwen2.5-0.5B-Instruct GGUF (Q4_K_M) via llama.cpp with
Android NDK native integration, as an optional user-downloaded asset
(~400MB) outside the APK. Until the runtime is built and memory/latency/
quality are measured on a real device, this adapter reports
'not configured' instead of pretending to generate output.
"""
import os

class LocalModelUnavailable(Exception):
    pass

class LocalModelAdapter:
    name = "local"
    CANDIDATE = {"model": "Qwen2.5-0.5B-Instruct", "format": "GGUF",
                 "quantization": "Q4_K_M", "runtime": "llama.cpp (Android NDK)",
                 "approx_size_mb": 400}
    def __init__(self, model_path="", runtime=None):
        self.model_path = model_path
        self._runtime = runtime  # future llama.cpp bridge object
    def is_configured(self):
        return bool(self._runtime and self.model_path
                    and os.path.exists(self.model_path))
    def status(self):
        if self.is_configured():
            return "configured"
        return ("not configured: local inference is not implemented yet "
                f"(candidate {self.CANDIDATE['model']} "
                f"{self.CANDIDATE['quantization']} via "
                f"{self.CANDIDATE['runtime']}, optional download)")
    def plan(self, prompt):
        raise LocalModelUnavailable(self.status())
