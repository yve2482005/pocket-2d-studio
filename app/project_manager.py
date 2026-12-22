"""Project CRUD on disk: one folder per project (project.json + assets/)."""
import os, shutil, re
from engine.scene import Project
from storage.project_format import save_project, load_project, missing_assets

def _slug(name):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", name.strip()).strip("-") or "project"

class ProjectManager:
    def __init__(self, root):
        self.root = root
        os.makedirs(root, exist_ok=True)
    def project_dir(self, name):
        return os.path.join(self.root, _slug(name))
    def create(self, name="Untitled", width=720, height=1280, fps=24):
        project = Project(name=name, width=width, height=height, fps=fps)
        directory = self.project_dir(name)
        os.makedirs(os.path.join(directory, "assets"), exist_ok=True)
        save_project(project, os.path.join(directory, "project.json"))
        return project, directory
    def save(self, project, directory):
        os.makedirs(os.path.join(directory, "assets"), exist_ok=True)
        return save_project(project, os.path.join(directory, "project.json"))
    def save_as(self, project, new_name):
        project.name = new_name
        directory = self.project_dir(new_name)
        os.makedirs(os.path.join(directory, "assets"), exist_ok=True)
        save_project(project, os.path.join(directory, "project.json"))
        return directory
    def open(self, directory):
        project = load_project(os.path.join(directory, "project.json"))
        missing = missing_assets(project, directory)
        return project, missing
    def duplicate(self, directory, new_name):
        target = self.project_dir(new_name)
        if os.path.exists(target):
            raise FileExistsError(f"Project already exists: {new_name}")
        shutil.copytree(directory, target)
        project = load_project(os.path.join(target, "project.json"))
        project.name = new_name
        save_project(project, os.path.join(target, "project.json"))
        return target
    def delete(self, directory):
        if os.path.abspath(directory).startswith(os.path.abspath(self.root)):
            shutil.rmtree(directory)
        else:
            raise ValueError("Refusing to delete outside the projects folder")
    def list_projects(self):
        out = []
        for entry in sorted(os.listdir(self.root)):
            path = os.path.join(self.root, entry)
            if os.path.exists(os.path.join(path, "project.json")):
                out.append({"name": entry, "dir": path})
        return out
