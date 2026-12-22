import os
APP_NAME = "Pocket 2D Studio"
APP_VERSION = "0.6.0"
EXPORT_PROFILES = {
    "480x854@24": {"width": 480, "height": 854, "fps": 24, "bitrate_kbps": 2500},
    "720x1280@24": {"width": 720, "height": 1280, "fps": 24, "bitrate_kbps": 6000},
    "720x1280@30": {"width": 720, "height": 1280, "fps": 30, "bitrate_kbps": 7000},
    "1080x1920@24": {"width": 1080, "height": 1920, "fps": 24, "bitrate_kbps": 12000},
    "1080x1920@30": {"width": 1080, "height": 1920, "fps": 30, "bitrate_kbps": 14000},
}
def is_android():
    return "ANDROID_ARGUMENT" in os.environ or os.path.exists("/system/build.prop")
def data_dir():
    """App-private writable directory on Android (via Kivy) or desktop fallback."""
    try:
        from kivy.app import App
        app = App.get_running_app()
        if app is not None:
            return app.user_data_dir
    except Exception:
        pass
    path = os.path.join(os.path.expanduser("~"), ".pocket_2d_studio")
    os.makedirs(path, exist_ok=True)
    return path
