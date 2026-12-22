"""Import assets into the project folder; projects reference relative paths."""
import os, shutil, hashlib
SUPPORTED_IMAGES = (".png", ".jpg", ".jpeg", ".webp")
SUPPORTED_AUDIO = (".wav", ".mp3", ".m4a", ".ogg", ".aac")
def import_asset(source_path, project_dir):
    if not os.path.exists(source_path):
        raise FileNotFoundError(source_path)
    ext = os.path.splitext(source_path)[1].lower()
    if ext not in SUPPORTED_IMAGES + SUPPORTED_AUDIO:
        raise ValueError(f"Unsupported asset type: {ext}")
    assets_dir = os.path.join(project_dir, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    with open(source_path, "rb") as fh:
        digest = hashlib.sha1(fh.read()).hexdigest()[:8]
    base = os.path.splitext(os.path.basename(source_path))[0]
    name = f"{base}-{digest}{ext}"
    target = os.path.join(assets_dir, name)
    if not os.path.exists(target):
        shutil.copyfile(source_path, target)
    return os.path.join("assets", name)
def asset_kind(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in SUPPORTED_IMAGES: return "image"
    if ext in SUPPORTED_AUDIO: return "audio"
    return "unknown"
