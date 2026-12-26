import os,unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from unittest.mock import patch
from main import QApplication,PetController,PetWindow,PetSettings
from keyboard_layout import resolve_slot
from pet_core import Point,Rect
from work_controller import WorkController

class Fake:
    def __init__(self):
        self.active=set()
        self.locked=False
        self.api=None
        self.tokens={}
        self.starts=0
    def switch(self,u,on):
        if on:
            self.starts+=1
            self.active.add(u)
        else:
            self.active.discard(u)
    def available(self): return {2,6}
    def reset_pressed(self): self.tokens.clear()
    def shutdown(self):
        assert not self.active

def window(case):
    app=QApplication.instance() or QApplication([])
    case.app=app
    from platform_adapters.base import Services,Capabilities,DesktopOnly,NoInput
    w=PetWindow(PetController(),PetSettings(),Services(Capabilities(True,True,True,True),None,DesktopOnly,NoInput,lambda w,on:True))
    w.monitor.shutdown()
    w.monitor=Fake()
    w.warned=True
    case.addCleanup(w.quit)
    return w

class Work(unittest.TestCase):
    def setUp(self):
        self.w=WorkController()
        self.w.sources(True,False,0)
    def tick(self,t):
        self.w.tick(t,Point(0,0),Rect(0,0,800,800),Point(400,800))
    def test_keys(self):
        self.assertEqual(resolve_slot(16,True),resolve_slot(30,True))
        self.assertIsNone(resolve_slot(59))
        for k in [16,16,17,38,71,72]:
            self.w.on_key(k,resolve_slot(k),True,0)
        self.assertEqual(len(self.w.held),5)
        self.w.on_key(72,resolve_slot(72),False,10)
        self.assertIn(71,self.w.held)
        self.w.on_key(17,resolve_slot(17),False,12)
        for t in range(0,500,10):
            self.tick(t)
        self.assertIn(16,self.w.lit)
        self.assertIn(71,self.w.lit)
    def test_fast(self):
        for t in range(0,10301,10):
            if t%50==0 and t<10000:
                self.w.on_key(30,resolve_slot(30),True,t)
                self.w.on_key(30,resolve_slot(30),False,t+1)
            self.tick(t)
            if t==100:
                self.assertIn(30,self.w.lit)
        self.assertFalse(self.w.lit)
        self.assertFalse(self.w.paws[0].target)
    def test_restart(self):
        w=window(self)
        for i in range(20):
            w.toggle_source(6,True)
            w.work.on_key(1,resolve_slot(16),True,0)
            w._tick()
            w.stop_work()
            self.assertFalse(w.work.held)
        self.assertEqual(w.monitor.starts,20)
        w.toggle_source(6,True)
        w.pom_command('start',0)
        self.assertFalse(w.monitor.active)
        w.pom_command('pause',10)
        self.assertFalse(w.monitor.active)
        w.pom_command('stop',20)
        self.assertEqual(w.monitor.active,{6})
        w.set_requested_visible(False)
        self.assertFalse(w.monitor.active)
    def test_failure(self):
        w=window(self)
        with patch.object(w.monitor,'switch',side_effect=OSError('offline')):
            w.toggle_source(6,True)
        self.assertFalse(w.requested)
        self.assertIn('offline',w.status.text())


    def test_clear_and_restart(self):
        w=window(self)
        w.toggle_source(6,True)
        w.work.on_key(1,resolve_slot(16),True,0)
        w.monitor.locked=True
        w.lock_changed()
        self.assertFalse(w.monitor.active or w.work.held)
        w.monitor.locked=False
        w.lock_changed()
        self.assertEqual(w.monitor.active,{6})
        w.toggle_snowball()
        self.assertFalse(w.monitor.active)
        w.toggle_snowball()
        self.assertEqual(w.monitor.active,{6})
        p=w.controller
        p.on_pointer_down(1,1,p.anchor,True)
        w._render()
        self.assertFalse(w.monitor.active)
        p.on_pointer_move(1,Point(30,80))
        w._render()
        self.assertFalse(w.monitor.active)
