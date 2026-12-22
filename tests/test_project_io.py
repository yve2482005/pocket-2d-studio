import os, tempfile, unittest
from tools.make_sample import build_sample_project, SAMPLE_DIR
from storage.project_format import (save_project, load_project, missing_assets,
                                    ProjectFormatError)
from app.project_manager import ProjectManager
from app.history import History

class TestProjectIO(unittest.TestCase):
    def test_save_load_round_trip(self):  # TEST A
        project = build_sample_project()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "project.json")
            save_project(project, path)
            loaded = load_project(path)
        self.assertEqual(loaded.name, project.name)
        self.assertEqual(len(loaded.scenes), 2)
        self.assertEqual(loaded.total_frames, project.total_frames)
        hero = loaded.scenes[0].objects[2]
        self.assertEqual(hero.kind, "character")
        self.assertEqual(hero.procedural["name"], "wave")
        self.assertEqual(len(loaded.audio_tracks), 1)
    def test_missing_assets_reported(self):
        project = build_sample_project()
        self.assertEqual(missing_assets(project, SAMPLE_DIR), [])
        with tempfile.TemporaryDirectory() as empty:
            self.assertTrue(missing_assets(project, empty))
    def test_corrupt_file_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.json")
            with open(path, "w") as fh: fh.write("{not json")
            with self.assertRaises(ProjectFormatError):
                load_project(path)
    def test_manager_crud_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = ProjectManager(tmp)
            project, directory = manager.create("My Film")
            manager.save(project, directory)
            loaded, missing = manager.open(directory)
            self.assertEqual(loaded.name, "My Film")
            self.assertEqual(len(manager.list_projects()), 1)
            dup = manager.duplicate(directory, "My Film 2")
            self.assertTrue(os.path.exists(os.path.join(dup, "project.json")))
            manager.delete(dup)
            self.assertEqual(len(manager.list_projects()), 1)
        history = History()
        history.push({"v": 1})
        self.assertEqual(history.undo({"v": 2}), {"v": 1})
        self.assertEqual(history.redo({"v": 1}), {"v": 2})
if __name__ == "__main__":
    unittest.main()
