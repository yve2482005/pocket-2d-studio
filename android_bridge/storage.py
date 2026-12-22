"""Android storage bridge: MediaStore publishing + SAF document pickers.

Everything here is guarded: on desktop these raise AndroidUnavailable with
a clear message. No broad storage permission is requested anywhere;
MediaStore (API 29+) and user-granted SAF URIs are the only routes to
user-visible storage.
"""
import os
from app.config import is_android

class AndroidUnavailable(Exception):
    pass

def _require_android():
    if not is_android():
        raise AndroidUnavailable(
            "Android storage APIs are only available inside the packaged "
            "Android app (see docs/BUILD_APK.md).")

def _activity():
    from jnius import autoclass
    PythonActivity = autoclass("org.kivy.android.PythonActivity")
    return PythonActivity.mActivity

def publish_video(path, display_name=None):
    """Copy a finished MP4 into Movies/Pocket2DStudio via MediaStore.
    Returns the content URI string."""
    _require_android()
    from jnius import autoclass
    PocketStorage = autoclass("org.pocket2d.PocketStorage")
    name = display_name or os.path.basename(path)
    return str(PocketStorage.publishVideo(_activity(), path, name))

def copy_file_to_uri(path, uri):
    _require_android()
    from jnius import autoclass
    autoclass("org.pocket2d.PocketStorage").copyFileToUri(_activity(), path, uri)

def copy_uri_to_file(uri, path):
    _require_android()
    from jnius import autoclass
    autoclass("org.pocket2d.PocketStorage").copyUriToFile(_activity(), uri, path)

# --- Storage Access Framework pickers -------------------------------------
_saf_callbacks = {}
SAF_CREATE = 4101
SAF_OPEN = 4102

def _bind_result_handler():
    try:
        from android import activity as android_activity
    except ImportError:
        return False
    if getattr(_bind_result_handler, "_bound", False):
        return True
    def _on_result(request_code, result_code, intent):
        callback = _saf_callbacks.pop(request_code, None)
        if callback is None:
            return
        uri = None
        if result_code == -1 and intent is not None:  # RESULT_OK
            data = intent.getData()
            uri = str(data.toString()) if data is not None else None
        callback(uri)
    android_activity.bind(on_activity_result=_on_result)
    _bind_result_handler._bound = True
    return True

def saf_create_document(filename, mime_type, callback):
    """Ask the user where to save (e.g. an exported MP4 or project file).
    callback(uri_or_None) is called with the granted content URI."""
    _require_android()
    if not _bind_result_handler():
        raise AndroidUnavailable("SAF result handler unavailable in this build")
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    intent = Intent(Intent.ACTION_CREATE_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType(mime_type)
    intent.putExtra(Intent.EXTRA_TITLE, filename)
    _saf_callbacks[SAF_CREATE] = callback
    _activity().startActivityForResult(intent, SAF_CREATE)

def saf_open_document(mime_type, callback):
    """Ask the user to pick a file (project JSON, image, or audio)."""
    _require_android()
    if not _bind_result_handler():
        raise AndroidUnavailable("SAF result handler unavailable in this build")
    from jnius import autoclass
    Intent = autoclass("android.content.Intent")
    intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
    intent.addCategory(Intent.CATEGORY_OPENABLE)
    intent.setType(mime_type)
    _saf_callbacks[SAF_OPEN] = callback
    _activity().startActivityForResult(intent, SAF_OPEN)

def request_media_permissions(callback=None):
    """Runtime permission for importing media (only where needed).
    Export/publishing needs no permission on Android 10+."""
    _require_android()
    try:
        from android.permissions import request_permissions, Permission
        request_permissions(
            [Permission.READ_MEDIA_IMAGES, Permission.READ_MEDIA_AUDIO],
            callback)
        return True
    except ImportError:
        return False
