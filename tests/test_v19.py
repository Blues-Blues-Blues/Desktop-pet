import unittest,random
from unittest.mock import patch
from test_v16 import window
from shift_controller import choose_target,ShiftSession
from settings import CHARACTERS
from pet_core import Rect,Point

class Shift(unittest.TestCase):
    def test_candidates(self):
        rng=random.Random(0)
        self.assertIsNone(choose_target('comet',['comet'],rng))
        self.assertEqual(choose_target('comet',['comet','huling'],rng),'huling')
        for k in CHARACTERS:
            self.assertNotEqual(choose_target(k,CHARACTERS,rng),k)
    def test_space(self):
        w=window(self)
        p=w.controller
        for size in (75,100,125):
            p.set_size_percent(size)
            for width,x,compact in [(240,120,True),(1200,105,False),(1200,1050,False),(1200,600,False)]:
                p.work_area=Rect(-width,0,0,800)
                p.anchor=Point(x-width,800)
                s=ShiftSession.plan(p,'comet','huling',0)
                self.assertEqual(s.compact,compact)
                self.assertEqual(s.sample(3800)[0],'done')
    def test_lifecycle(self):
        w=window(self)
        w.toggle_source(6,True)
        for age in [0,700,1750,2700,3500]:
            w.start_shift('huling')
            self.assertFalse(w.monitor.active)
            with patch('main.clock',return_value=w.shift.started_ms+age):
                w._render()
            w.clear_shift()
            w._render()
            self.assertIsNone(w.guest)
            self.assertEqual(w.settings.character,'comet')
        with patch('main.save_settings') as save:
            for i in range(30):
                w.start_shift('huling' if i%2==0 else 'comet')
                w.start_shift('huling')
                w.shift.started_ms-=4000
                w._tick()
                w._tick()
                self.assertFalse(w.shift or w.guest or w.gear)
                self.assertEqual(w.monitor.active,{6})
            self.assertEqual(save.call_count,30)
        w.start_shift('huling')
        w.pom_command('start',0)
        self.assertIsNone(w.shift)
        self.assertFalse(w.monitor.active)


    def test_outfits_and_save_failure(self):
        import tempfile
        from pathlib import Path
        from settings import load_settings,save_settings
        w=window(self)
        with tempfile.TemporaryDirectory() as d,patch("settings.settings_path",return_value=Path(d)/"prefs.json"):
            w.set_outfit("christmas")
            for target in ["huling","comet"]:
                old=w.controller.anchor
                w.start_shift(target)
                w.shift.started_ms-=3900
                w._tick()
                self.assertEqual(load_settings().character,target)
                self.assertEqual(old,w.controller.anchor)
                self.assertEqual(load_settings().outfit,"christmas")
            with patch("settings.os.replace",side_effect=OSError):
                w.start_shift("huling")
                w.shift.started_ms-=3900
                w._tick()
            self.assertEqual(load_settings().character,"comet")
            self.assertEqual(w.settings.character,"huling")
            w.start_shift("comet")
            w.set_requested_visible(False)
            self.assertIsNone(w.shift)
            self.assertEqual(w.settings.character,"huling")

    @patch("main.save_settings")
    def test_locked_and_stop(self,save):
        w=window(self)
        w.open_panel()
        w.toggle_source(6,True)
        from keyboard_layout import resolve_slot
        w.work.on_key(1,resolve_slot(30),True,0)
        w.start_shift("huling")
        self.assertFalse(w.panel.controls["character"].isEnabled())
        w.set_character("huling")
        w.set_outfit("christmas")
        save.assert_not_called()
        self.assertFalse(w.work.held)
        w.stop_work()
        w.shift.started_ms-=5000
        w._tick()
        self.assertTrue(w.panel.controls["character"].isEnabled())
        self.assertFalse(w.monitor.active)
        self.assertEqual(w.effective_character,"huling")
        self.assertEqual(w.settings.outfit,"none")
        save.assert_called_once()

    def test_screen_reset_exit(self):
        w=window(self)
        w.start_shift("huling")
        with patch.object(w.windows,"read_foreground_window",return_value=None):
            w._screens_changed()
        self.assertFalse(w.shift)
        self.assertEqual(w.effective_character,"comet")
        w.start_shift("huling")
        w.shift.started_ms-=1800
        w._tick()
        self.assertIsNotNone(w.guest)
        w.quit()
        self.assertFalse(w.guest or w.shift)
