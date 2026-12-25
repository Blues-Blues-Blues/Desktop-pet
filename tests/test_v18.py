import itertools
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import character_assets as assets
from test_v16 import window
from keyboard_layout import resolve_slot
from pet_art import get_frame
from pet_core import PetState,WindowSupport,WindowId,Rect
from settings import CHARACTERS,OUTFITS,load_settings

class Dual(unittest.TestCase):
    def test_legacy(self):
        self.assertEqual(CHARACTERS,{'comet':'小耳朵','huling':'壶铃'})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'prefs'
            for key in [None,'comet','huling','unknown',[]]:
                raw=dict(size_percent=75,outfit='red_scarf')
                if key is not None:
                    raw['character']=key
                path.write_text(json.dumps(raw))
                s=load_settings(path)
                self.assertEqual(s.character,'huling' if key=='huling' else 'comet')
                self.assertEqual((s.size_percent,s.outfit),(75,'red_scarf'))

    def test_choices(self):
        w=window(self)
        w.open_panel()
        box=w.panel.controls['character']
        with patch('main.save_settings') as save:
            w.set_character('huling')
            w.set_character('huling')
            self.assertEqual(box.currentData(),'huling')
            self.assertEqual(save.call_count,1)
            w.controller.on_pointer_down(1,1,w.controller.anchor,True)
            w._render()
            self.assertFalse(box.isEnabled())
            w.set_character('comet')
            self.assertEqual(w.effective_character,'huling')
            w.controller.cancel_pointer(1)
            w._render()
            self.assertTrue(box.isEnabled())
            box.activated.emit(box.findData('comet'))
            self.assertEqual(save.call_count,2)

    def test_frames(self):
        for outfit,size,face in itertools.product(OUTFITS,(75,100,125),(-1,1)):
            a,b=[get_frame(PetState.IDLE,0,face,size_percent=size,outfit=outfit,character=k) for k in CHARACTERS]
            self.assertNotEqual(a.image,b.image)
            self.assertEqual(a.anchor_in_frame,b.anchor_in_frame)
            for f in (a,b):
                self.assertEqual(f.image.pixelColor(0,0).alpha(),0)
                self.assertGreater(f.image.pixelColor(f.image.width()//2,f.head_split_y).alpha(),0)

    @patch('main.save_settings')
    def test_continuity(self,_):
        w=window(self)
        p=w.controller
        def swap():
            old=(p.anchor,p.state,p.facing,p.state_elapsed_ms,p.velocity_y,p.window_support)
            for key in ['huling','comet']:
                w.set_character(key)
                self.assertEqual(old,(p.anchor,p.state,p.facing,p.state_elapsed_ms,p.velocity_y,p.window_support))
        w.toggle_source(6,True)
        w.work.on_key(1,resolve_slot(16),True,0)
        swap()
        self.assertIn(1,w.work.held)
        self.assertEqual(w.monitor.starts,1)
        w.stop_work()
        w.toggle_snowball()
        p.click_snowball()
        game=p.snowball_round
        swap()
        self.assertIs(p.snowball_round,game)
        w.toggle_snowball()
        p.window_support=WindowSupport(WindowId(1,2),200,Rect(0,300,600,600))
        p.set_state(PetState.SITTING)
        p.balancing=True
        swap()
        w.pom_command('start',0)
        w.pom_command('pause',20)
        left=w.pomodoro.paused_remaining_ms
        swap()
        self.assertEqual(w.pomodoro.paused_remaining_ms,left)
        p.suspend_for_fullscreen()
        w.visibility.fullscreen_suppressed=True
        w.hide()
        swap()
        self.assertFalse(w.isVisible())

    def test_fallback(self):
        root=assets.ROOT
        with tempfile.TemporaryDirectory() as d,patch.object(assets,'ROOT',Path(d)):
            with self.assertRaises(FileNotFoundError):
                assets.select('comet')
            f=assets.ROOT/assets.BASE['huling']
            f.parent.mkdir()
            shutil.copy(root/assets.BASE['huling'],f)
            self.assertEqual(assets.select('comet'),'huling')
            self.assertEqual(assets.sample('huling','nap',100),('idle',100))
            w=window(self)
            self.assertEqual(w.effective_character,'huling')
            self.assertEqual(w.settings.character,'comet')
            with patch('main.save_settings') as save:
                w.set_character('comet')
                save.assert_not_called()
            self.assertFalse(w.candidates())
            self.assertEqual(w.effective_character,'huling')

    def test_failure(self):
        w=window(self)
        with patch('main.save_settings',side_effect=OSError):
            w.set_character('huling')
        self.assertEqual(w.effective_character,'huling')

