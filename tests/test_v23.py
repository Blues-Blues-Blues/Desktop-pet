import unittest
from itertools import product
from unittest.mock import patch,Mock
from test_v16 import window
from ambient import Ambient
from pet_core import PetController,Point,Rect,PetState,HitRegion
from shift_controller import ShiftSession,greeting_paw_tip
from settings import OUTFITS

class Daily(unittest.TestCase):
    def test_choices(self):
        for choice in ('knead','loaf',None):
            rng=Mock()
            rng.choice.return_value=choice
            rng.uniform.return_value=5000
            a=Ambient(rng)
            for t in (0,5999,7999):
                a.update(t,True,False)
                self.assertIsNone(a.action)
            a.update(8000,True,False)
            self.assertEqual(a.action,choice)
            rng.choice.assert_called_once()
            if choice=='knead':
                self.assertGreater(a.pose(8300).right,a.pose(8300).left)
                self.assertGreater(a.pose(8600).left,a.pose(8600).right)
            if choice:
                a.update(8000+a.duration,True,False)
                self.assertIsNone(a.action)
                a.cancel()
                a.schedule(16000)
                self.assertFalse(a.candidate)
    def test_ears_dream(self):
        p=PetController()
        p.initialize_pet(Rect(0,0,800,600))
        for t in (0,300,600):
            p.on_pointer_down(1,1,p.anchor,True,HitRegion.HEAD,'crown',t)
            self.assertEqual(p.on_pointer_up(1,p.anchor,now_ms=t+50),'click')
        a=p.ambient
        self.assertTrue(a.pose(1000).ears)
        a.update(1600,False,True)
        for t in (1700,1800,1900):
            a.tap(t)
        self.assertFalse(a.taps)
        a.update(11600,False,True)
        self.assertTrue(a.pose(11900).ears)
        a.update(11901,False,False)
        self.assertIsNone(a.pose(11901))

    def test_matrix(self):
        p=PetController()
        p.initialize_pet(Rect(-1300,0,0,850))
        for key,side,size,outfit in product(('comet','huling'),(-1,1),(75,100,125),OUTFITS):
            p.set_size_percent(size)
            p.anchor=Point(-930 if side==-1 else -370,850)
            s=ShiftSession.plan(p,key,'comet' if key=='huling' else 'huling',0,outfit)
            self.assertEqual(s.side,side)
            for t in (1780,1850,1919):
                pair=s.sample_pair(t)
                self.assertTrue(pair.star)
                for cat in (pair.main,pair.guest):
                    self.assertAlmostEqual(cat.paw,1)
                    x,y=greeting_paw_tip(cat.key,cat.face,outfit)
                    self.assertAlmostEqual(s.origin.x+(side*cat.x+x)*s.scale,s.contact_point[0])
                    self.assertAlmostEqual(s.origin.y+y*s.scale,s.contact_point[1])
            self.assertFalse(s.sample_pair(2000).star)
            self.assertEqual(s.sample_pair(3800).main.x,0)
            for t in (400,1500,2200,3300,3800):
                prev=s.sample_pair(t-.01)
                cur=s.sample_pair(t)
                for cat in [prev.main,prev.guest]:
                    if not cat:
                        continue
                    for other in (cur.main,cur.guest):
                        if other and cat.key==other.key:
                            self.assertLess(abs(cat.x-other.x)+abs(cat.y-other.y),1)

    @patch('main.save_settings')
    def test_compact_and_stale(self,save):
        w=window(self)
        p=w.controller
        p.work_area=Rect(0,0,240,700)
        p.anchor=Point(120,700)
        w.start_shift('huling')
        old=w.shift
        self.assertTrue(old.compact)
        w.clear_shift()
        w.start_shift('huling')
        s=w.shift
        w.finish_shift(old.session_id,old.started_ms+4000)
        w.finish_shift(s.session_id,s.started_ms+899)
        save.assert_not_called()
        self.assertIsNone(w.guest)
        w.finish_shift(s.session_id,s.started_ms+900)
        w.finish_shift(s.session_id,s.started_ms+999)
        save.assert_called_once()
        self.assertEqual(w.effective_character,'huling')

    @patch('main.save_settings')
    def test_partial_stop(self,save):
        w=window(self)
        w.toggle_source(2,True)
        w.toggle_source(6,True)
        w.start_shift('huling')
        w.toggle_source(2,False)
        self.assertTrue(w.gear)
        self.assertFalse(w.monitor.active)
        w.finish_shift(w.shift.session_id,w.shift.started_ms+4000)
        self.assertEqual(w.monitor.active,{6})
        self.assertFalse(w.gear or w.guest)


    @patch('main.save_settings')
    def test_interrupt_matrix(self,save):
        from fullscreen import ForegroundWindowSnapshot
        from pet_core import WindowId
        from PySide6.QtCore import Qt
        for age,event in product((200,900,1850,2900,3600),('cancel','press','full','size','focus')):
            w=window(self)
            w.start_shift('huling')
            w.shift.started_ms-=age
            w._render()
            if event=='cancel':
                w.clear_shift()
            elif event=='press':
                # Only points on the restored body may create a gesture.
                a=w.controller.anchor
                e=Mock()
                e.button.return_value=Qt.MouseButton.LeftButton
                e.globalPosition.return_value.x.return_value=a.x
                e.globalPosition.return_value.y.return_value=a.y-118
                w.mousePressEvent(e)
                self.assertTrue(w.controller.press)
                w.controller.advance_gesture(w.controller.press.started_ms+350)
                self.assertEqual(w.controller.press.gesture,'petting')
                w.drop_capture()
            elif event=='full':
                sample=ForegroundWindowSnapshot(WindowId(1,2),w._screen_info().geometry)
                with patch.object(w.windows,'read_foreground_window',return_value=sample):
                    w.update_fullscreen_visibility()
            elif event=='size':
                w.set_size_percent(75)
            else:
                w.pom_command('start',0)
            self.assertFalse(w.shift or w.guest or w.gear,(age,event))
            self.assertEqual(w.effective_character,'comet')
