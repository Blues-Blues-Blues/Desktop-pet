"""Run with -platform offscreen. Synthetic work only, no hardware registration."""
import sys,ctypes as c,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from main import QApplication,PetWindow,PetController,PetSettings,QTimer
from keyboard_layout import resolve_slot

def memory():
    values=(c.c_size_t*12)()
    c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(values),c.sizeof(values))
    return values[2]/1048576

class Fake:
    def __init__(self):
        self.api=None
        self.locked=False
        self.active=set()
    def switch(self,u,on):
        (self.active.add if on else self.active.discard)(u)
    def shutdown(self):
        pass

class Meter(PetWindow):
    count=0
    def paintEvent(self,e):
        self.count+=1
        super().paintEvent(e)

app=QApplication([])
assert app.platformName()=='offscreen'
w=Meter(PetController(),PetSettings(low_power='low' in sys.argv))
w.monitor.shutdown()
w.monitor=Fake()
w.requested.add(6)
w.show()
w.fullscreen_timer.stop()
w._render()
start=time.monotonic()
cpu=time.process_time()
mem=memory()
def step():
    t=time.monotonic()
    n=int((t-start)*5)%2
    w.work.on_key(n,resolve_slot([30,38][n]),True,t*1000)
    w.work.on_key(n,resolve_slot([30,38][n]),False,t*1000)
    if t-start>=300:
        print(w.settings.low_power,round(t-start,2),w.count,round(w.count/(t-start),2),
              round(100*(time.process_time()-cpu)/(t-start),3),round(mem,2),round(memory(),2),flush=True)
        timer.stop()
        w.set_requested_visible(False)
        before=w.count
        QTimer.singleShot(1000,lambda:app.exit(int(w.count!=before)))
timer=QTimer()
timer.timeout.connect(step)
timer.start(200)
sys.exit(app.exec())
