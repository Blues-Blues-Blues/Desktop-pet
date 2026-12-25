import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from pet_core import (HitRegion, PetController, PetMode, PetState, Point, Rect,
                      WindowId, WindowSnapshot, WindowSupport)
from settings import load_settings, save_settings


def window(x=100, y=300, width=500, hwnd=1):
    return WindowSnapshot(WindowId(hwnd, 10), Rect(x, y, x + width, y + 300), 0)


class InteractionTests(unittest.TestCase):
    def setUp(self):
        self.pet = PetController()
        self.pet.initialize_pet(Rect(0, 0, 1200, 900))

    def support(self):
        w = window()
        self.pet.anchor = Point(300, 300)
        self.pet.window_support = WindowSupport(w.window_id, 200, w.bounds)
        self.pet.set_state(PetState.SITTING)

    def test_pressed_region_click_and_legacy_default(self):
        for state in (PetState.IDLE, PetState.WALKING, PetState.SITTING,
                      PetState.STRETCHING, PetState.NAPPING):
            for region in (HitRegion.HEAD, HitRegion.BODY, None):
                self.pet.set_state(state)
                point = self.pet.anchor
                self.pet.on_pointer_down(0, 1, point, True, region)
                self.pet.on_pointer_up(0, Point(point.x + 3, point.y), True)
                self.assertEqual(self.pet.state, PetState.REACTING)
                self.assertEqual(self.pet.reaction_region, region or HitRegion.BODY)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True, HitRegion.HEAD)
        self.pet.on_pointer_up(0, self.pet.anchor, True)
        self.assertEqual(self.pet.reaction_region, HitRegion.BODY)

    def test_drag_final_threshold_miss_and_cancel(self):
        for region in (HitRegion.HEAD, HitRegion.BODY):
            self.pet.set_state(PetState.IDLE)
            point = self.pet.anchor
            self.pet.on_pointer_down(0, 1, point, True, region)
            self.pet.on_pointer_up(0, Point(point.x + 6, point.y), True)
            self.assertEqual(self.pet.state, PetState.LANDING)
            self.assertIsNone(self.pet.reaction_region)
        self.pet.set_state(PetState.IDLE)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True, HitRegion.HEAD)
        self.pet.on_pointer_up(0, self.pet.anchor, False)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True, HitRegion.HEAD)
        self.pet.cancel_pointer(0)
        self.assertEqual(self.pet.state, PetState.IDLE)

    def test_balance_enter_hysteresis_settle_and_press_priority(self):
        self.support()
        self.pet.set_mode(PetMode.STAY)
        self.pet.update_window_support(window(), sampled_at_ms=0)
        self.pet.update_window_support(window(110), sampled_at_ms=50)  # 200/s
        self.assertFalse(self.pet.balancing)
        self.pet.update_window_support(window(150), sampled_at_ms=100)  # 800/s
        self.assertTrue(self.pet.balancing)
        self.assertEqual(self.pet.anchor, Point(350, 300))
        self.pet.update_window_support(window(150), sampled_at_ms=150)
        self.pet.update_window_support(window(160), sampled_at_ms=200)  # resets quiet period
        self.assertIsNone(self.pet.balance_quiet_since_ms)
        for t in (250, 300, 350):
            self.pet.update_window_support(window(160), sampled_at_ms=t)
        self.assertTrue(self.pet.balancing)
        self.pet.update_window_support(window(160), sampled_at_ms=400)
        self.assertFalse(self.pet.balancing)
        self.pet.update_window_support(window(210), sampled_at_ms=450)
        self.assertTrue(self.pet.balancing)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True, HitRegion.HEAD)
        self.assertFalse(self.pet.balancing)
        self.pet.on_pointer_up(0, self.pet.anchor, True)
        self.assertTrue(self.pet.reaction_from_sitting)
        self.pet.tick(0)
        for t in range(50, 451, 50):
            self.pet.tick(t)
        self.assertEqual(self.pet.state, PetState.SITTING)

    def test_balance_invalid_samples_and_support_loss(self):
        for invalid in ("gap", "backwards", "resize", "different"):
            self.support()
            self.pet.update_window_support(window(), sampled_at_ms=100)
            self.pet.update_window_support(window(150), sampled_at_ms=150)
            self.assertTrue(self.pet.balancing)
            w, time = window(220), 200
            if invalid == "gap": time = 400
            if invalid == "backwards": time = 150
            if invalid == "resize": w = window(220, width=510)
            if invalid == "different": w = window(220, hwnd=2)
            self.pet.update_window_support(w, sampled_at_ms=time)
            self.assertFalse(self.pet.balancing)
        self.support()
        self.pet.update_window_support(window(), sampled_at_ms=0)
        self.pet.update_window_support(window(150), sampled_at_ms=50)
        self.pet.update_window_support(None, sampled_at_ms=100)
        self.assertFalse(self.pet.balancing)
        self.assertIsNone(self.pet.balance_sample)
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.assertFalse(self.pet.fall_can_land_on_window)

    def test_outfit_old_invalid_and_failed_save(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            original = {"schema_version": 1, "size_percent": 125, "mode": "stay",
                        "saved_position": {"screen_id": "screen", "horizontal_ratio": 0.4}}
            for outfit in (None, "invalid", ["red_scarf"]):
                data = dict(original)
                if outfit is not None: data["outfit"] = outfit
                path.write_text(json.dumps(data), encoding="utf-8")
                settings = load_settings(path)
                self.assertEqual(settings.outfit, "none")
                self.assertEqual(settings.size_percent, 125)
                self.assertEqual(settings.mode, PetMode.STAY)
                self.assertEqual(settings.saved_position.horizontal_ratio, 0.4)
            scarf = replace(settings, outfit="red_scarf")
            save_settings(scarf, path)
            self.assertEqual(load_settings(path), scarf)
            with patch("settings.os.replace", side_effect=OSError("failed")):
                with self.assertRaises(OSError): save_settings(settings, path)
            self.assertEqual(load_settings(path), scarf)


if __name__ == "__main__":
    unittest.main()
