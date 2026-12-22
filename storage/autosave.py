import os, time
from .project_format import save_project, load_project
def autosave_path(directory):
    return os.path.join(directory, "autosave", "autosave.json")
def write_autosave(project, directory):
    path = autosave_path(directory)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    save_project(project, path)
    with open(path + ".time", "w") as fh:
        fh.write(str(time.time()))
    return path
def read_autosave(directory):
    path = autosave_path(directory)
    if not os.path.exists(path):
        return None
    return load_project(path)
