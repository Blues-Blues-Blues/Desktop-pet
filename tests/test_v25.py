"""Synthetic sources only. Never open OS taps or request user permission."""
import os,unittest
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
from unittest.mock import patch
from main import QApplication,PetWindow,PetSettings
from pet_art import get_frame
from pet_core import PetController,WindowId,Rect,Point,PetState
from screen_utils import ScreenInfo
from platform_adapters.base import Capabilities,Services,DesktopOnly
from platform_adapters.macos.coordinates import Mapping,convert,anchor_screen
from platform_adapters.macos.windows import Windows
from platform_adapters.macos.input_monitor import Monitor,POSITIONS
from keyboard_layout import resolve_slot
from fullscreen import FullscreenVisibility,is_fullscreen_on
from settings import OUTFITS

def display(name,x,y,dpr=1):
    return ScreenInfo(name,name=="A",Rect(x,y+24,x+1000,y+750),Point(x,y),Point(x,y),dpr,Rect(x,y,x+1000,y+800))

class Source:
    items=[]
    def rows(self): return iter(self.items)
    def foreground(self): return 10001

class Displays(unittest.TestCase):
    def setUp(self):
        self.screen=display("A",0,0)
        self.s=Source()
        self.t=0
        self.w=Windows(0,self.screen.work_area,self.screen,self.s,lambda:self.t)

    def test_coordinates(self):
        for a,b in [(Rect(-2000,0,0,1600),Rect(-1000,0,0,800)),(Rect(0,-1600,2000,0),Rect(0,-800,1000,0))]:
            for flip in [False,True]:
                m=Mapping(a,b,flip)
                pt=m.point(a.left+100,a.top+20)
                back=Mapping(b,a,flip).point(pt.x,pt.y)
                self.assertAlmostEqual(back.x,a.left+100)
                self.assertAlmostEqual(back.y,a.top+20)
        self.assertEqual(convert(Rect(-40,100,100,200),[Mapping(Rect(-2000,0,0,1600),Rect(-1000,0,0,800)),Mapping(self.screen.geometry,self.screen.geometry)]),Rect(-20,50,100,200))
        screens=[self.screen,display("B",-1000,0,2)]
        self.assertEqual(anchor_screen(screens,"B",0,100).screen_id,"B")
        self.assertEqual(anchor_screen(screens,"B",1,100).screen_id,"A")

    def test_retina(self):
        for key in ("comet","huling"):
            for outfit in OUTFITS:
                for size in (75,100,125):
                    opts=dict(character=key,outfit=outfit,size_percent=size)
                    a=get_frame(PetState.IDLE,0,**opts)
                    b=get_frame(PetState.IDLE,0,dpr=2,**opts)
                    self.assertEqual(b.image.devicePixelRatio(),2)
                    self.assertEqual(b.hit_image.size(),a.image.size())
                    self.assertEqual(a.anchor_in_frame,b.anchor_in_frame)
                    self.assertGreater(b.hit_image.pixelColor(b.hit_image.width()//2,b.hit_image.height()//2).alpha(),128)

    def test_occlusion(self):
        p=PetController()
        p.initialize_pet(self.screen.work_area)
        first=WindowId(1,10001)
        second=WindowId(2,10002)
        self.s.items=[(WindowId(4,os.getpid()),Rect(0,200,800,650)),
                      (first,Rect(0,370,800,650)),(second,Rect(0,300,800,470))]
        def pick():
            return p.select_window_landing(240,440,320,self.w.list_candidate_windows(p.work_area))
        self.assertEqual(pick().window_id,second)
        self.s.items[1]=(first,Rect(0,300,800,650))
        self.assertEqual(pick().window_id,first)
        self.s.items[1]=(first,Rect(300,200,360,500))
        self.assertIsNone(pick())

    def test_stale(self):
        k=WindowId(30,10001)
        self.s.items=[(k,Rect(10,300,650,500))]
        self.assertIsNotNone(self.w.read_window(k))
        with patch.object(self.s,"rows",side_effect=TimeoutError):
            self.t=.149
            self.assertIsNotNone(self.w.read_window(k))
            self.t=.151
            self.assertIsNone(self.w.read_window(k))
            self.assertFalse(self.w.list_candidate_windows(None))
        self.s.items=[(WindowId(30,10002),Rect(10,300,650,500))]
        self.assertIsNone(self.w.read_window(k))

    def test_full(self):
        self.s.items=[(WindowId(4,10002),Rect(2,2,110,220)),(WindowId(1,10001),self.screen.geometry)]
        f=self.w.read_foreground_window(self.screen)
        self.assertTrue(is_fullscreen_on(self.screen,f))
        self.assertFalse(is_fullscreen_on(display("B",-1000,0),f))
        v=FullscreenVisibility(PetController().config)
        for sample,t in [(True,0),(None,100),(None,1099),(None,1100)]:
            v.sample(sample,t)
            self.assertTrue(v.fullscreen_suppressed)
        self.assertEqual(v.nonfullscreen_samples,1)
        v.sample(False,1300)
        self.assertTrue(v.effective_visible)

class Backend:
    ok=True
    def __init__(self):
        self.live={}
    def allowed(self): return self.ok
    def start(self,k,send):
        assert k not in self.live
        self.live[k]=send
        return lambda:self.live.pop(k)

class Inputs(unittest.TestCase):
    def setUp(self):
        self.app=QApplication.instance() or QApplication([])
        self.b=Backend()
        services=Services(Capabilities(True,True,True,True),None,DesktopOnly,
                          lambda owner:Monitor(owner,self.b),lambda w,on:True)
        self.w=w=PetWindow(PetController(),PetSettings(),services)
        self.addCleanup(w.quit)
        self.m=w.monitor
        self.m.own=lambda k:False

    def enable(self,*keys):
        self.w.requested.update(keys)
        self.w._render()

    def test_default_and_denial(self):
        w=self.w
        with patch.object(self.b,"allowed",side_effect=AssertionError),patch("platform_adapters.macos.permission.ask",return_value=False):
            w.toggle_source(6,True)
            self.assertFalse(self.b.live)
        self.b.ok=False
        self.enable(6)
        self.assertFalse(w.requested)
        self.b.ok=True
        from platform_adapters.macos.permission import recheck
        recheck(w)
        self.assertFalse(w.requested or self.m.active)

    def test_late(self):
        self.enable(6,2)
        late=self.b.live[6]
        for i in range(50):
            self.w.stop_work()
            self.assertFalse(self.b.live)
            self.enable(6,2)
        late("key",object(),30,True)
        self.m.flush()
        self.assertFalse(self.w.work.held)
        self.b.live[6]("disabled")
        self.m.flush()
        self.assertEqual(self.m.active,{2})
        self.b.ok=False
        self.m.check()
        self.assertFalse(self.m.active or self.b.live or self.w.requested)

    def test_keys(self):
        self.assertTrue(all(resolve_slot(code) for code in POSITIONS.values()))
        self.enable(6,2)
        m=self.m
        token=object()
        for _ in range(10): self.b.live[6]("key",token,30,True)
        self.b.live[2]("button",0,True)
        self.b.live[2]("scroll",600)
        self.assertEqual(m.delta,480)
        m.flush()
        self.assertEqual(len(self.w.work.held),1)
        self.w.toggle_source(2,False)
        self.assertTrue(self.w.work.held)
        m.own=lambda k:True
        self.b.live[6]("key",token,30,False)
        self.b.live[6]("key",object(),31,True)
        m.flush()
        self.assertFalse(self.w.work.held or self.w.work.buttons)

    def test_pause_chain(self):
        w=self.w
        self.enable(6,2)
        w.start_shift("huling")
        self.assertTrue(w.gear)
        self.assertFalse(self.m.active)
        w.toggle_source(2,False)
        w.pom_command("start")
        w.pom_command("pause")
        w.session("sleep",True)
        w.session("sleep",False)
        self.assertFalse(self.m.active)
        w.pom_command("stop")
        self.assertEqual(self.m.active,{6})
        w.set_visible(False)
        w.stop_work()
        w.set_visible(True)
        self.assertFalse(self.m.active)

    def test_partial_failure(self):
        self.enable(2)
        with patch.object(self.b,"start",side_effect=OSError):
            self.enable(6)
        self.assertEqual(self.m.active,{2})
        self.assertEqual(self.w.requested,{2})

    def test_secure_and_revocation(self):
        self.enable(2,6)
        self.b.secure=lambda:True
        self.m.check()
        self.assertEqual(self.m.active,{2})
        self.b.secure=lambda:False
        self.m.check()
        self.assertEqual(self.m.active,{2,6})
        self.b.ok=False
        self.m.check()
        self.assertFalse(self.w.requested)
        self.b.ok=True
        self.m.check()
        self.assertFalse(self.b.live)

    def test_privacy(self):
        import tempfile,io,contextlib
        from pathlib import Path
        from settings import save_settings
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()) as out,contextlib.redirect_stderr(io.StringIO()) as err:
            self.enable(6,2)
            self.b.live[6]("key","synthetic-private-token",30,True)
            self.m.flush()
            self.assertTrue(self.w.work.held)
            p=Path(tmp)/"test.json"
            save_settings(self.w.settings,p)
            self.assertNotIn("synthetic-private-token",p.read_text()+out.getvalue()+err.getvalue())
            self.assertNotIn("requested",p.read_text())

    def test_modifiers_and_coarse(self):
        self.enable(6)
        send=self.b.live[6]
        a,b=object(),object()
        send("key",a,42,True)
        send("key",b,54,True)
        self.m.flush()
        self.assertEqual(len(self.w.work.held),2)
        send("key",a,42,False)
        self.m.flush()
        self.assertEqual(set(self.w.work.held),{b})
        with patch("main.save_settings"):
            self.w.toggle_source(0,True)
        self.assertFalse(self.w.work.held)
        send("key",a,42,True)
        self.m.flush()
        self.assertEqual(self.w.work.held[a][0],33)

    def test_cross_screen_support(self):
        from pet_core import WindowSupport,WindowSnapshot
        w=self.w
        p=w.controller
        screens=[display("A",0,0),display("B",-1000,0,2)]
        p.set_screens(screens)
        key=WindowId(55,420)
        p.window_support=WindowSupport(key,210,Rect(0,300,600,550))
        p.set_state(PetState.SITTING)
        w.windows.invalidate=lambda:None
        w.windows.read_window=lambda wid:WindowSnapshot(key,Rect(-700,320,-100,530),0)
        w._tick()
        self.assertEqual(p.active_screen_id,"B")
        self.assertEqual(p.anchor,Point(-490,320))
        self.assertFalse(p.balancing)
        self.assertEqual(w.windows.screen_info,screens[1])

    def test_old_configuration(self):
        from settings import save_settings,load_settings
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"settings.json"
            saved=PetSettings(character="huling",outfit="christmas",coarse_paws=True,low_power=True)
            save_settings(saved,path)
            w=PetWindow(PetController(),load_settings(path),self.w.services)
            self.addCleanup(w.quit)
            self.assertEqual(w.settings,saved)
            self.assertFalse(w.requested or w.monitor.active)
            self.assertTrue(w.work.coarse)

    def test_device_resume_and_stop(self):
        w=self.w
        self.enable(2,6)
        with patch.object(self.m,"available",return_value={2}):
            for _ in range(3): w.device_change(True)
            self.assertEqual(self.m.active,{2})
            self.assertEqual(w.suspended,{6})
            self.assertEqual(w.requested,{2,6})
        w.device_change(False)
        self.assertEqual(self.m.active,{2,6})
        w.stop_work()
        w.device_change(False)
        self.assertFalse(self.m.active or w.requested)

class Packaging(unittest.TestCase):
    def test_missing_data_and_foreign_cpu(self):
        from pathlib import Path
        from verify_build import check
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with self.assertRaisesRegex(SystemExit,"Missing asset"): check(root,"x64")
            for item in Path("assets.txt").read_text().splitlines():
                p=root/"_internal/assets"/item
                p.parent.mkdir(parents=True,exist_ok=True)
                p.touch()
            (root/"fake.exe").write_bytes(bytes(60)+bytes([64,0,0,0])+b"PE"+bytes([0,0,100,170]))
            with self.assertRaisesRegex(SystemExit,"Wrong CPU"): check(root,"x64")
