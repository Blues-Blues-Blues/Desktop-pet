import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from main import PetWindow
from pet_art import get_frame
from pet_core import HitRegion, PetController, PetState, Point
from settings import PetSettings


class FrameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_regions_use_current_frame_for_all_sizes_poses_and_mirrors(self):
        window = PetWindow(PetController(), PetSettings())
        window.timer.stop()
        try:
            for size in (75, 100, 125):
                window.controller.set_size_percent(size)
                for state in (PetState.IDLE, PetState.SITTING, PetState.NAPPING):
                    window.controller.set_state(state)
                    for facing in (-1, 1):
                        window.controller.facing = facing
                        window.settings = PetSettings(size_percent=size, outfit="red_scarf")
                        window._render()
                        split = window.frame.head_split_y
                        self.assertEqual(window.hit_region_at(Point(window.x() + window.width() // 2,
                                                                    window.y() + split)), HitRegion.BODY)
                        for y in (round(split) - 4, round(split) + 4):
                            point = Point(window.x() + window.width() // 2, window.y() + y)
                            self.assertEqual(window.hit_region_at(point),
                                             HitRegion.HEAD if y < split else HitRegion.BODY)
                        self.assertIsNone(window.hit_region_at(Point(window.x(), window.y())))
        finally:
            window.quit()

    def test_head_body_balance_and_scarf_produce_distinct_frames(self):
        head = get_frame(PetState.REACTING, 200, reaction_region=HitRegion.HEAD)
        body = get_frame(PetState.REACTING, 200, reaction_region=HitRegion.BODY)
        self.assertNotEqual(head.image, body.image)
        seated = get_frame(PetState.SITTING, 0)
        grip = get_frame(PetState.SITTING, 0, balancing=True)
        self.assertNotEqual(seated.image, grip.image)
        self.assertEqual(seated.anchor_in_frame, grip.anchor_in_frame)
        for state in PetState:
            plain = get_frame(state, 100)
            scarf = get_frame(state, 100, outfit="red_scarf")
            self.assertNotEqual(plain.image, scarf.image)
            self.assertEqual(plain.anchor_in_frame, scarf.anchor_in_frame)
            self.assertEqual(plain.image.size(), scarf.image.size())

    def test_set_outfit_persists_and_renders_immediately(self):
        window = PetWindow(PetController(), PetSettings())
        window.timer.stop()
        try:
            before = window.frame.image.copy()
            with patch("main.save_settings") as save:
                window.set_outfit("red_scarf")
                self.assertEqual(save.call_args.args[0].outfit, "red_scarf")
                self.assertNotEqual(before, window.frame.image)
            with patch("main.save_settings", side_effect=OSError("read only")):
                window.set_outfit("none")
            self.assertEqual(window.settings.outfit, "none")
        finally:
            window.quit()
