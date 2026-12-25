import unittest
from test_v16 import window
from work_controller import WorkController,map_cursor
from keyboard_layout import resolve_slot
from pet_core import Point,Rect

class Mouse(unittest.TestCase):
    def test_edges(self):
        area=Rect(-1920,-200,0,880)
        self.assertEqual(map_cursor(Point(500,999),area),(12,6))
        self.assertEqual(map_cursor(Point(-3000,-900),area),(-12,-6))
        result=[]
        for frames in (30,60):
            w=WorkController()
            w.sources(True,True,0)
            for i in range(1,frames+1):
                w.tick(1000*i/frames,Point(100,200),area,Point(-500,800))
                if i==1:
                    self.assertGreater(w.gaze[0],w.turn/8)
            result.append(w.position)
        self.assertAlmostEqual(result[0][0],result[1][0])
    def test_ownership(self):
        w=WorkController()
        w.sources(True,True,0)
        w.button(0,True,0)
        w.button(1,True,1)
        w.button(0,False,2)
        for k in (38,16,57):
            w.on_key(k,resolve_slot(k),True,20)
            w.on_key(k,resolve_slot(k),False,21)
        w.scroll(120,20)
        w.scroll(-120,25)
        self.assertEqual(w.wheel,-1)
        for t in range(0,301,10):
            w.tick(t,Point(10,10),Rect(0,0,900,900),Point(400,900))
            if t==50:
                self.assertIn(38,w.lit)
            if t==120:
                self.assertEqual(w.owner,'mouse')
                self.assertIn(16,w.lit)
                w.button(1,False,121)
        self.assertFalse(w.buttons or w.paws[1].target or w.wheel)
    def test_single_toggle(self):
        w=window(self)
        w.toggle_source(2,True)
        w.work.button(1,True,0)
        w.toggle_source(6,True)
        w.toggle_source(6,False)
        self.assertEqual(w.work.buttons,{1})
        w.work.button(1,False,1)
        w.toggle_source(2,False)
        self.assertFalse(w.monitor.active)


    def test_double_click_and_hover(self):
        w=WorkController()
        w.sources(True,True,0)
        def tick(t):
            w.tick(t,Point(421,775),Rect(0,0,900,800),Point(450,800))
        tick(10)
        tick(500)
        self.assertLess(w.gaze[1],0)
        for t in (510,550):
            w.button(0,True,t)
            w.button(0,False,t+10)
        tick(580)
        self.assertLess(w.contact[0],580)
        tick(601)
        self.assertGreater(w.contact[0],601)
        w.sources(False,False,620)
        self.assertEqual(w.contact,[0,0])
