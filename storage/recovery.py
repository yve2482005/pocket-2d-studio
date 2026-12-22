import os
from .autosave import autosave_path, read_autosave
def has_recovery(directory, last_clean_exit_marker=True):
    """Recovery is offered when an autosave exists and no clean-exit marker
    newer than it exists."""
    path = autosave_path(directory)
    if not os.path.exists(path):
        return False
    marker = os.path.join(directory, "clean_exit")
    if last_clean_exit_marker and os.path.exists(marker):
        return os.path.getmtime(path) > os.path.getmtime(marker)
    return True
def mark_clean_exit(directory):
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "clean_exit"), "w") as fh:
        fh.write("ok")
def recover(directory):
    return read_autosave(directory)
