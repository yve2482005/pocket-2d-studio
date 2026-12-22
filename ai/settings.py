"""AI settings + credential loading.

Priority for the Gemini key: GEMINI_API_KEY environment variable, then a
local config file OUTSIDE the repo (app data dir / ai_config.json).
Keys are never hardcoded, never logged, and never put in URLs.
Production note: a key inside an APK can be extracted; prefer a backend
proxy that holds the key (see docs/AI_SUBSYSTEM.md).
"""
import json, os

def config_path():
    try:
        from app.config import data_dir
        return os.path.join(data_dir(), "ai_config.json")
    except Exception:
        return os.path.join(os.path.expanduser("~"), ".pocket_2d_ai.json")

def load_settings():
    settings = {"mode": "offline", "gemini_model": "gemini-2.5-flash",
                "gemini_api_key": "", "proxy_url": "",
                "fallback_to_offline": True}
    path = config_path()
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                stored = json.load(fh)
            for key in settings:
                if key in stored:
                    settings[key] = stored[key]
        except (OSError, ValueError):
            pass
    env_key = os.environ.get("GEMINI_API_KEY", "")
    if env_key:
        settings["gemini_api_key"] = env_key
    if os.environ.get("POCKET_AI_PROXY_URL"):
        settings["proxy_url"] = os.environ["POCKET_AI_PROXY_URL"]
    return settings

def save_settings(settings):
    path = config_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    stored = {k: settings.get(k, "") for k in
              ("mode", "gemini_model", "gemini_api_key", "proxy_url",
               "fallback_to_offline")}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(stored, fh)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path
