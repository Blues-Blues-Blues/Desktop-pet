import unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch
from test_v16 import window
from settings import load_settings,save_settings
from keyboard_layout import resolve_slot
from work_controller import WorkController
from pet_core import Point,Rect

class Daily(unittest.TestCase):
    def test_sleep(self):
        w=WorkController()
        w.sources(True,False,0)
        def tick(t):
            w.tick(t,Point(t,t),Rect(0,0,900,900),Point(450,900))
            return w.idle_stage
        for t,state in [(10001,'look'),(30001,'groom'),(60001,'yawn'),(125000,'sleep')]:
            self.assertEqual(tick(t),state)
        w.on_key(1,resolve_slot(30),True,125001)
        tick(125002)
        tick(125100)
        self.assertIn(30,w.lit)
        self.assertEqual(tick(300000),'awake')
        w.on_key(1,resolve_slot(30),False,300001)
        w.sleep=0
        self.assertEqual(tick(900000),'awake')
    def test_panel(self):
        w=window(self)
        with tempfile.TemporaryDirectory() as d,patch('settings.settings_path',return_value=Path(d)/'s.json'):
            w.open_panel()
            panel=w.panel
            w.open_panel()
            self.assertIs(panel,w.panel)
            panel.pref(opacity_percent=65,sleep_after_s=600,low_power=True)
            w.toggle_source(6,True)
            w.set_size_percent(125)
            self.assertEqual(panel.controls['size_percent'].currentData(),125)
            self.assertEqual(load_settings(),w.settings)
            w.set_click_through(True)
            self.assertFalse(w.click_through)
            data=json.loads((Path(d)/'s.json').read_text())
            self.assertNotIn('requested',data)
            self.assertNotIn('click_through',data)
            data.update(sleep_after_s=10,opacity_percent=True)
            (Path(d)/'s.json').write_text(json.dumps(data))
            self.assertEqual(load_settings().opacity_percent,100)
            self.assertEqual(load_settings().sleep_after_s,120)
    def test_sequence(self):
        w=window(self)
        w.toggle_source(6,True)
        w.work.on_key(1,resolve_slot(16),True,0)
        w.start_shift('huling')
        w.shift.started_ms-=4000
        with patch('main.save_settings'):
            w._tick()
        w.pom_command('start',0)
        w.update_pomodoro(1500000)
        w.pom_command('start',1500001)
        self.assertTrue(w.controller.break_action)
        w.controller.tick_break_action(2000)
        w._tick()
        self.assertTrue(w.work.keyboard)
        w.work.activity-=125000
        w._tick()
        self.assertEqual(w.work.idle_stage,'sleep')
        w.work.on_key(2,resolve_slot(30),True,w.work.last)
        w._tick()
        self.assertEqual(w.work.idle_stage,'awake')


    def test_sleep_on_ledge(self):
        from pet_core import PetState,WindowSupport,WindowId,WindowSnapshot
        w=window(self)
        p=w.controller
        p.work_area=Rect(0,0,1000,800)
        key=WindowId(8,9)
        p.window_support=WindowSupport(key,210,Rect(0,300,500,550))
        p.set_state(PetState.SITTING)
        w.toggle_source(6,True)
        w.work.activity-=130000
        with patch.object(w.windows,"read_window",return_value=WindowSnapshot(key,Rect(10,310,510,560),0)):
            w._tick()
            self.assertEqual(w.work.idle_stage,"sleep")
            self.assertEqual(p.anchor,Point(220,310))
        w._next_support_ms=0
        with patch.object(w.windows,"read_window",return_value=None):
            w._tick()
        self.assertEqual(p.state,PetState.FALLING)
        self.assertFalse(w.monitor.active)
