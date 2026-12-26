"""Native Qt sampler. Uses only the two test windows, no desktop input injection."""
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtTest import QTest
from PySide6.QtGui import QImage,QPainter,QColor
from main import VERSION,QApplication,PetWindow,PetController,PetSettings
from unittest.mock import patch
from pet_core import PetMode
from time import monotonic

app=QApplication([])
assert app.platformName()=='windows'
app.setQuitOnLastWindowClosed(False)
for low in (False,True):
    w=PetWindow(PetController(),PetSettings(mode=PetMode.STAY,low_power=low,outfit='christmas'))
    w.set_requested_visible(True)
    QTest.qWait(120)
    im=QImage(1440,540,QImage.Format.Format_ARGB32)
    im.fill(QColor('#e5eff2'))
    try:
        with patch('main.save_settings') as save:
            for row,key in enumerate(('huling','comet')):
                w.start_shift(key)
                s=w.shift
                assert s and not s.compact
                for i,t in enumerate((1390,1850,2680,3570)):
                    QTest.qWait(max(1,round(s.started_ms+t-monotonic()*1000)))
                    assert w.shift
                    p=QPainter(im)
                    for g in (w.guest,w,w.effect):
                        if not g or not g.isVisible():
                            continue
                        if g!=w:
                            assert not g.isActiveWindow()
                        pix=g.grab()
                        x=i*360+(110 if s.side>0 else 250)+round(g.x()-s.origin.x)
                        y=row*270+255+round(g.y()-s.origin.y)
                        p.drawPixmap(x,y,pix)
                    p.end()
                QTest.qWait(400)
                assert not w.shift and w.effective_character==key and s.origin==w.controller.anchor
            assert save.call_count==2
            print('native OK',low,[s.devicePixelRatio() for s in app.screens()],flush=True)
        folder=root/'build'/VERSION
        folder.mkdir(parents=True,exist_ok=True)
        im.save(str(folder/('native-low.png' if low else 'native-normal.png')))
    finally:
        w.quit()

