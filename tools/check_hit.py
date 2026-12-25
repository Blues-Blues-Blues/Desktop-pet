"""Windows hit target probe. Never injects a click."""
import sys,ctypes as c
from ctypes.wintypes import POINT
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from main import QApplication,QWidget,PetWindow,PetController,PetSettings,QSystemTrayIcon,QIcon,QPixmap
from PySide6.QtTest import QTest
from pet_core import Point

app=QApplication([])
base=QWidget()
base.setGeometry(150,180,490,400)
base.show()
w=PetWindow(PetController(),PetSettings())
w.controller.anchor=Point(420,460)
w.tray=QSystemTrayIcon(QIcon(QPixmap.fromImage(w.frame.image)))
w.tray.show()
w.show()
w._render()
QTest.qWait(250)
api=c.windll.user32
api.WindowFromPoint.restype=c.c_void_p
def target():
    point=POINT(round(w.width()/2*w.devicePixelRatioF()),round(75*w.devicePixelRatioF()))
    api.ClientToScreen(c.c_void_p(int(w.winId())),c.byref(point))
    return api.WindowFromPoint(point)
try:
    for on,expected in [(False,w),(True,base),(False,w)]:
        w.set_click_through(on)
        QTest.qWait(240)
        matched=target()==int(expected.winId())
        print('through',on,'expected target',matched,flush=True)
        assert matched
finally:
    w.tray.hide()
    w.quit()
    base.close()

