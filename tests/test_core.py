from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.planner import build_plan
from core.organizer import execute, remove_empty_folders, undo
from models.domain import Category, MediaFile, MoveOperation, Rule
from rules.rule_engine import classify


class RuleEngineTests(unittest.TestCase):
    def test_order_controls_priority(self):
        categories = [
            Category("Images", rules=[Rule("contains", "-WA")]),
            Category("Screenshots", rules=[Rule("starts_with", "Screenshot")]),
            Category("Camera", is_default=True),
        ]
        self.assertEqual("Images", classify(Path("Screenshot_IMG-20250706-WA001.jpg"), categories))

    def test_disabled_category_falls_back(self):
        categories = [Category("Images", enabled=False, rules=[Rule("contains", "-WA")]), Category("Camera", is_default=True)]
        self.assertEqual("Camera", classify(Path("IMG-WA001.jpg"), categories))

    def test_ends_with(self):
        categories = [Category("Test", rules=[Rule("ends_with", "-WA001.jpg")]), Category("Camera", is_default=True)]
        self.assertEqual("Test", classify(Path("IMG-WA001.jpg"), categories))


class PlannerTests(unittest.TestCase):
    def test_threshold_creates_day_folder_only_for_camera(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            date = datetime(2025, 3, 2)
            camera = [MediaFile(root / f"IMG_{i}.jpg", "image", date, "Filename", "Camera") for i in range(3)]
            image = MediaFile(root / "IMG-WA.jpg", "image", date, "Filename", "Images")
            build_plan(root, camera + [image], 2)
            self.assertEqual(root / "2025" / "03-02" / "IMG_0.jpg", camera[0].destination)
            self.assertEqual(root / "2025" / "Images" / "IMG-WA.jpg", image.destination)

    def test_plan_avoids_overwriting_existing_names(self):
        with TemporaryDirectory() as directory:
            root = Path(directory); destination_dir = root / "2025"; destination_dir.mkdir(); (destination_dir / "IMG.jpg").write_text("exists")
            media = MediaFile(root / "IMG.jpg", "image", datetime(2025, 1, 1), "Filename", "Camera")
            build_plan(root, [media], 10)
            self.assertEqual("IMG (1).jpg", media.destination.name)

    def test_already_organized_file_is_not_a_collision_or_move(self):
        with TemporaryDirectory() as directory:
            root = Path(directory); folder = root / "2025"; folder.mkdir(); source = folder / "IMG.jpg"; source.write_text("exists")
            media = MediaFile(source, "image", datetime(2025, 1, 1), "Filename", "Camera")
            moves = build_plan(root, [media], 10)
            self.assertEqual(source, media.destination)
            self.assertFalse(media.duplicate_rename)
            self.assertEqual([], moves)


class OrganizerTests(unittest.TestCase):
    def test_execution_and_undo_restore_the_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.jpg"; source.write_text("image")
            destination = root / "2025" / "source.jpg"
            result = execute([MoveOperation(source, destination, "Camera", "Filename")])
            log = root / "undo.json"; log.write_text(__import__("json").dumps(result))
            self.assertTrue(destination.exists())
            restored, errors = undo(log)
            self.assertEqual(1, restored)
            self.assertFalse(errors)
            self.assertTrue(source.exists())

    def test_empty_folder_cleanup_leaves_protected_folders_alone(self):
        with TemporaryDirectory() as directory:
            root = Path(directory); removable = root / "old" / "nested" / "deepest"; protected = root / "excluded"; removable.mkdir(parents=True); protected.mkdir()
            removed = remove_empty_folders(root, [protected])
            self.assertIn(removable, removed)
            self.assertFalse((root / "old").exists())
            self.assertTrue(protected.exists())


if __name__ == "__main__":
    unittest.main()
