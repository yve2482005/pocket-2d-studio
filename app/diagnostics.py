"""Release diagnostics report. Never includes credentials: Gemini status
is reported as configured/not-configured only."""
import os, platform, shutil, sys
from .config import APP_VERSION, EXPORT_PROFILES, data_dir, is_android

def collect_diagnostics():
    from ai.settings import load_settings
    from ai.local_model_adapter import LocalModelAdapter
    from ai.offline_planner import OfflinePlanner
    from export.android_encoder import encoder_status
    settings = load_settings()
    try:
        OfflinePlanner().plan("wave")
        offline = "available"
    except Exception as exc:
        offline = f"unavailable ({exc})"
    gemini = ("configured (proxy)" if settings.get("proxy_url")
              else "configured (user key)" if settings.get("gemini_api_key")
              else "not configured (optional)")
    try:
        free_gb = shutil.disk_usage(data_dir()).free / 1e9
        storage = f"{free_gb:.1f} GB free"
    except Exception:
        storage = "unknown"
    android = "not Android (desktop)"
    if is_android():
        try:
            from jnius import autoclass
            build = autoclass("android.os.Build")
            android = (f"Android {build.VERSION.RELEASE} "
                       f"(API {build.VERSION.SDK_INT}), {build.MODEL}, "
                       f"{', '.join(build.SUPPORTED_ABIS)}")
        except Exception as exc:
            android = f"Android (details unavailable: {exc})"
    return {
        "app_version": APP_VERSION,
        "platform": android,
        "python": sys.version.split()[0],
        "architecture": platform.machine(),
        "ai_mode": settings.get("mode", "offline"),
        "offline_planner": offline,
        "gemini": gemini,
        "local_model": LocalModelAdapter().status(),
        "export_backend": encoder_status(),
        "export_profiles": list(EXPORT_PROFILES),
        "storage": storage,
    }

def format_diagnostics(report=None):
    r = report or collect_diagnostics()
    backend = r["export_backend"]
    lines = [
        f"Pocket 2D Studio v{r['app_version']}",
        f"Platform: {r['platform']}",
        f"Python {r['python']} / {r['architecture']}",
        f"AI mode: {r['ai_mode']}",
        f"Offline planner: {r['offline_planner']}",
        f"Gemini: {r['gemini']}",
        f"Local model: {r['local_model']}",
        f"Export backend: {'available' if backend['available'] else 'unavailable'}"
        f" — {backend['reason']}",
        f"Export profiles: {', '.join(r['export_profiles'])}",
        f"Storage: {r['storage']}",
    ]
    return "\n".join(lines)
