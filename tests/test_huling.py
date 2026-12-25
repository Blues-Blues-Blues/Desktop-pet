import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_v16 import window
from pet_art import get_frame
from pet_core import PetState
from settings import load_settings, OUTFITS
from work_controller import WorkController


class CharacterTests(unittest.TestCase):
    def test_choice_persists_without_changing_outfit(self):
        w = window(self)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            with patch("settings.settings_path", return_value=path):
                w.set_outfit("christmas")
                original = w.frame.image.copy()
                w.open_panel()
                box = w.panel.controls["character"]
                box.activated.emit(box.findData("huling"))
                self.assertEqual(load_settings().character, "huling")
                self.assertEqual(load_settings().outfit, "christmas")
                self.assertNotEqual(w.frame.image, original)
                w.set_character("comet")
                self.assertEqual(box.currentData(), "comet")
                self.assertEqual(w.frame.image, original)

    def test_old_settings_and_invalid_character(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "settings.json"
            for data in ({}, {"character": []}, {"character": "invalid"}):
                path.write_text(json.dumps(data))
                self.assertEqual(load_settings(path).character, "comet")

    def test_huling_poses(self):
        work = WorkController()
        work.keyboard = work.mouse = True
        work.open = 1
        for state in PetState:
            for outfit in OUTFITS:
                for size in (75,100,125):
                    options = dict(size_percent=size, outfit=outfit)
                    old = get_frame(state, 120, **options)
                    new = get_frame(state, 120, character="huling", **options)
                    self.assertEqual(old.anchor_in_frame, new.anchor_in_frame)
                    self.assertNotEqual(old.image, new.image)
                    self.assertEqual(new.image.pixelColor(0,0).alpha(), 0)
                    self.assertGreater(new.image.pixelColor(new.image.width()//2,
                                       round(new.head_split_y)).alpha(), 0)
        self.assertIsNotNone(get_frame(PetState.SITTING, 0, work=work,
                                       character="huling").silhouette)
