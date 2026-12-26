"""Synthetic regression. Optional --minutes 30 runs real time per mode."""
import argparse,ctypes,gc,os,sys,time
from pathlib import Path
from unittest.mock import patch
os.environ["QT_QPA_PLATFORM"]="offscreen"
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/"tests")]
from test_v25 import Backend,Monitor,Services,Capabilities,DesktopOnly
from main import QApplication,PetController,PetSettings,PetWindow,QTimer,QEvent
from fullscreen import ForegroundWindowSnapshot
from pet_core import WindowId,Rect
from PySide6.QtTest import QTest

def memory():
    if sys.platform=="win32":
        values=(ctypes.c_size_t*12)()
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(values),ctypes.sizeof(values)):
            return round(values[2]/1048576,2)
    else:
        import subprocess
        return round(int(subprocess.check_output(["ps","-o","rss=","-p",str(os.getpid())]))/1024,2)

def measure(label):
    app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
    gc.collect()
    timers=[t for t in w.findChildren(QTimer) if t.isActive()]
    counts=len(app.topLevelWidgets()),len(timers),len(b.live)
    print(label,"RSS MiB",memory(),"CPU seconds",round(time.process_time(),3),
          "widgets/timers/taps",counts,flush=True)
    return counts

args=argparse.ArgumentParser()
args.add_argument("--minutes",type=float,default=0)
duration=args.parse_args().minutes
app=QApplication([])
app.setQuitOnLastWindowClosed(False)
for low in [False,True]:
    b=Backend()
    s=Services(Capabilities(True,True,True,True),None,DesktopOnly,lambda w:Monitor(w,b),lambda w,on:True)
    w=PetWindow(PetController(),PetSettings(low_power=low),s)
    w.show()
    screen=w._screen_info()
    full=ForegroundWindowSnapshot(WindowId(1,1),screen.geometry)
    normal=ForegroundWindowSnapshot(WindowId(1,1),Rect(0,0,50,50))
    print("low_power",low,"extra real minutes",duration)
    with patch("main.save_settings"),patch.object(w.windows,"read_foreground_window",return_value=normal) as query:
        w.requested.update((6,2))
        w._render()
        w.stop_work()
        before=measure("start")
        for i in range(50):
            w.requested.update((6,2))
            w._render()
            assert len(b.live)==2
            if i<30:
                w.start_shift("comet" if i%2 else "huling")
                assert not b.live
                w.shift.started_ms-=4000
                w._tick()
                assert w.shift is None and not w.guest and not w.gear
            if i<20:
                query.return_value=full
                w.update_fullscreen_visibility()
                assert not b.live and not w.timer.isActive()
                query.return_value=normal
                w.update_fullscreen_visibility()
                w.update_fullscreen_visibility()
                assert len(b.live)==2
            w.stop_work()
            app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        if duration:
            w.requested.update((6,2))
            w._render()
            QTest.qWait(int(duration*60000))
            w.stop_work()
        after=measure("end")
        assert after==before,(before,after)
        w.quit()
        assert not b.live and not any(t.isActive() for t in w.findChildren(QTimer))
        w.deleteLater()
        app.sendPostedEvents(None,QEvent.Type.DeferredDelete)
        print('after disposal',len(app.topLevelWidgets()),flush=True)
        assert not app.topLevelWidgets()
