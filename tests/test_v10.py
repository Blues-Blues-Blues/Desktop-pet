import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pet_core import PetController, PetMode, PetState, Point, Rect, WindowId, WindowSnapshot, WindowSupport
from screen_utils import ScreenInfo, SavedPosition, capture_position, restore_position
from settings import PetSettings, load_settings, save_settings


def screen(name, left, right, primary=False):
    return ScreenInfo(name, primary, Rect(left, 0, right, 600),
                      Point(left, 0), Point(left, 0), 1)


class VersionOneTests(unittest.TestCase):
    def test_saved_position_ratio_and_fallback(self):
        main = screen("main", 0, 800, True)
        second = screen("second", 900, 1700)
        bounds = Rect(-76, -171, 76, 0)
        saved = capture_position(second, Point(1000, 600), bounds)
        chosen, restored = restore_position(saved, [main, second], bounds)
        self.assertEqual(chosen.screen_id, "second")
        self.assertAlmostEqual(restored.x, 1000)
        chosen, restored = restore_position(saved, [main], bounds)
        self.assertEqual(chosen.screen_id, "main")
        self.assertEqual(restored.y, 600)

    def test_size_bounds_and_support_loss(self):
        pet = PetController()
        pet.initialize_pet(Rect(0, 0, 800, 600))
        for size in (75, 100, 125):
            pet.set_size_percent(size)
            self.assertEqual(pet.sprite_bounds.right, 76 * size / 100)
            self.assertEqual(pet.anchor.y, 600)
        with self.assertRaises(ValueError):
            pet.set_size_percent(90)
        ledge = WindowSnapshot(WindowId(1, 2), Rect(200, 300, 385, 500), 0)
        pet.set_size_percent(75)
        pet.anchor = Point(290, 300)
        pet.window_support = WindowSupport(ledge.window_id, 90, ledge.bounds)
        pet.set_state(PetState.SITTING)
        pet.set_size_percent(125)
        self.assertIsNone(pet.window_support)
        self.assertEqual(pet.state, PetState.FALLING)

    def test_cross_screen_drag_and_removed_screen(self):
        main = screen("main", 0, 800, True)
        second = screen("second", 900, 1700)
        pet = PetController()
        pet.initialize_pet(main.work_area)
        pet.set_screens([main, second])
        start = pet.anchor
        pet.on_pointer_down(0, 1, start, True)
        pet.on_pointer_move(0, Point(start.x + 10, start.y - 10), [main, second])
        pet.on_pointer_move(0, Point(850, 300), [main, second])  # gap retains main
        self.assertEqual(pet.active_screen_id, "main")
        pet.on_pointer_move(0, Point(950, 300), [main, second])
        self.assertEqual(pet.active_screen_id, "second")
        self.assertEqual(pet.state, PetState.DRAGGING)
        pet.set_screens([main])
        self.assertEqual(pet.active_screen_id, "main")
        self.assertIsNone(pet.press)
        self.assertEqual(pet.anchor.y, 600)
        self.assertEqual(pet.state, PetState.IDLE)

    def test_settings_partial_corrupt_and_atomic_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            self.assertEqual(load_settings(path), PetSettings())
            path.write_text('{"size_percent":125,"mode":"stay",'
                            '"saved_position":{"screen_id":"s","horizontal_ratio":0.25}}', encoding="utf-8")
            loaded = load_settings(path)
            self.assertEqual(loaded.size_percent, 125)
            self.assertEqual(loaded.mode, PetMode.STAY)
            self.assertEqual(loaded.saved_position, SavedPosition("s", 0.25))
            path.write_text('{"size_percent":90,"mode":"invalid",'
                            '"saved_position":{"screen_id":"s","horizontal_ratio":3}}', encoding="utf-8")
            self.assertEqual(load_settings(path), PetSettings())
            path.write_text('{oops', encoding="utf-8")
            self.assertEqual(load_settings(path), PetSettings())
            save_settings(loaded, path)
            self.assertEqual(load_settings(path), loaded)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["schema_version"], 1)
            self.assertEqual(list(Path(folder).glob("*.tmp")), [])
            original = path.read_bytes()
            with patch("settings.os.replace", side_effect=OSError("disk unavailable")):
                with self.assertRaises(OSError):
                    save_settings(PetSettings(size_percent=75), path)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(folder).glob("*.tmp")), [])

    def test_secondary_physical_to_logical_mapping_and_hidden_fallback(self):
        secondary = ScreenInfo("secondary", False, Rect(2000, 0, 3000, 700),
                               Point(2000, 0), Point(2000, 0), 1.5)
        if __import__("sys").platform=="win32":
            from windows_adapter import RECT, WindowAdapter
            adapter = WindowAdapter(0, secondary.work_area, secondary)
            converted = adapter._logical_bounds(RECT(2150, 150, 2450, 450))
            self.assertEqual(converted, Rect(2100, 100, 2300, 300))
        main = screen("main", 0, 800, True)
        pet = PetController()
        pet.initialize_pet(secondary.work_area)
        pet.set_screens([main, secondary])
        pet.active_screen_id = "secondary"
        pet.set_visible(False)
        pet.set_screens([main])
        self.assertFalse(pet.visible)
        self.assertEqual(pet.active_screen_id, "main")

    def test_scaled_frame_and_snowflake_hit_pixels(self):
        from pet_art import get_frame
        idle = get_frame(PetState.IDLE, 0)
        reaction = get_frame(PetState.REACTING, 0)
        self.assertGreater(reaction.image.pixelColor(42, 48).alpha(),
                           idle.image.pixelColor(42, 48).alpha())
        for percent, width in ((75, 135), (100, 180), (125, 225)):
            frame = get_frame(PetState.REACTING, 100, size_percent=percent)
            self.assertEqual(frame.image.width(), width)
            self.assertEqual(frame.anchor_in_frame.x(), round(90 * percent / 100))


if __name__ == "__main__":
    unittest.main()
