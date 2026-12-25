import unittest
from unittest.mock import patch
from test_v16 import window
from petting import PettingSession
from pet_core import PetController,PetState,Point,HitRegion,WindowId,WindowSupport,Rect
from pet_art import get_frame
from settings import OUTFITS

class Touch(unittest.TestCase):
    def down(self,zone='crown'):
        p=PetController()
        p.initialize_pet(Rect(0,0,900,700))
        p.on_pointer_down(1,1,Point(500,600),True,HitRegion.HEAD,zone,0)
        return p

    def test_boundary(self):
        for t,result in [(349,'drag'),(350,'pet')]:
            for move in (True,False):
                p=self.down()
                pt=Point(506,600)
                if move:
                    p.on_pointer_move(1,pt,now_ms=t,zone='chin')
                self.assertEqual(p.on_pointer_up(1,pt,now_ms=t,zone='chin'),result)
        p=self.down()
        p.advance_gesture(5000)
        self.assertEqual(p.press.session.active_ms,0)
        self.assertEqual(p.touch_pose(5000).closed,1)
        self.assertEqual(self.down().on_pointer_up(1,Point(500,600),now_ms=100),'click')
        self.assertEqual(self.down('body').on_pointer_up(1,Point(510,600),now_ms=800),'drag')

    def test_grace(self):
        for gap in (179,180):
            p=self.down()
            p.advance_gesture(350)
            p.advance_gesture(360,Point(580,600),'ear_l')
            self.assertEqual(p.press.session.until,350)
            p.advance_gesture(400,Point(580,600),None)
            p.advance_gesture(400+gap,Point(510,600),'chin')
            self.assertEqual(p.press.gesture,'petting' if gap==179 else 'consumed')
            p.cancel_pointer(1)
            self.assertIsNone(p.press)

    def test_path(self):
        totals=[]
        for fps in (30,60):
            a=PettingSession(Point(0,0),'ear_l',0)
            for i in range(1,7*fps+1):
                a.sample(Point(8*(i%2),0),('ear_l','cheek_r','chin')[i%3],1000*i/fps)
            self.assertGreater(a.active_ms,6900)
            totals.append(a.active_ms)
            heart=a.heart_at
            a.sample(Point(0,0),'chin',9000)
            before=a.active_ms
            a.sample(Point(0,0),'chin',10000)
            self.assertEqual(before,a.active_ms)
            self.assertTrue(heart and a.heart_at==heart)
        self.assertLess(abs(totals[0]-totals[1]),34)

    def test_masks(self):
        for k in ('comet','huling'):
            for face in (-1,1):
                for size in (75,100,125):
                    for outfit in OUTFITS:
                        f=get_frame(PetState.IDLE,0,face,size_percent=size,outfit=outfit,character=k)
                        areas={f.zones.at(f.image,x,y) for x in range(0,f.image.width(),3)
                               for y in range(0,f.image.height(),3)}
                        self.assertTrue({'paw_l','paw_r','cheek_l','cheek_r','crown',None}<=areas)
                        if outfit=='none':
                            self.assertTrue({'ear_l','ear_r','chin'}<=areas)

    def test_interrupt(self):
        p=self.down()
        p.window_support=WindowSupport(WindowId(8,3),200,Rect(0,300,700,800))
        p.anchor=Point(200,300)
        p.advance_gesture(500)
        p.update_window_support(None)
        self.assertIsNone(p.press)
        self.assertEqual(p.state,PetState.FALLING)
        w=window(self)
        w.toggle_source(6,True)
        p=w.controller
        p.on_pointer_down(1,1,p.anchor,True,HitRegion.HEAD,'chin',0)
        w._render()
        self.assertFalse(w.monitor.active)
        p.advance_gesture(351)
        w.pom_command('start',400)
        w.update_pomodoro(1500400)
        self.assertIsNone(p.celebration_ms)
        w.set_requested_visible(False)
        self.assertFalse(p.press or p.release_pose)


    @patch('main.save_settings')
    def test_window_release_and_focus(self,save):
        from unittest.mock import Mock
        from PySide6.QtCore import Qt
        w=window(self)
        p=w.controller
        pt=Point(p.anchor.x,p.anchor.y-118)
        e=Mock()
        e.button.return_value=Qt.MouseButton.LeftButton
        e.globalPosition.return_value.x.return_value=pt.x
        e.globalPosition.return_value.y.return_value=pt.y
        with patch.object(w.windows,'read_foreground_window',return_value=None):
            with patch('main.clock',return_value=0):
                w.mousePressEvent(e)
            with patch('main.clock',return_value=350):
                e.globalPosition.return_value.x.return_value=pt.x+8
                w.mouseReleaseEvent(e)
        self.assertIsNone(p.press)
        self.assertIsNotNone(p.release_pose)
        self.assertEqual(p.state,PetState.IDLE)
        save.assert_not_called()
        a=PettingSession(pt,'crown',0)
        for i in range(110):
            a.sample(Point(pt.x+8*(i%2),pt.y),'crown',i*50,True)
        self.assertGreater(a.active_ms,4000)
        self.assertIsNone(a.heart_at)

    def test_no_window_motion_credit(self):
        w=window(self)
        p=w.controller
        pt=Point(p.anchor.x,p.anchor.y-118)
        w.touch_base=w.frame
        p.on_pointer_down(1,1,pt,True,HitRegion.HEAD,'crown',0)
        for i in range(25):
            p.anchor=Point(p.anchor.x+(-1)**i*5,p.anchor.y)
            p.advance_gesture(350+i*50,pt,w.contact_zone(pt))
        self.assertEqual(p.press.session.active_ms,0)
