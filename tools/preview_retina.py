"""Both character sheets at native 1x and 2x physical resolution."""
import os,sys
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from main import QApplication,PetState,get_frame,OUTFITS
from PySide6.QtGui import QImage,QPainter,QColor

app=QApplication([])
folder=root/"evidence/2.5"
folder.mkdir(parents=True,exist_ok=True)
for ratio in (1,2):
    image=QImage(960*ratio,1470*ratio,QImage.Format.Format_ARGB32)
    image.fill(QColor("#ebeff3"))
    image.setDevicePixelRatio(ratio)
    painter=QPainter(image)
    for i,key in enumerate(["comet","huling"]):
        for j,size in enumerate([75,100,125]):
            for column,outfit in enumerate(OUTFITS):
                f=get_frame(PetState.IDLE,0,size_percent=size,character=key,outfit=outfit,dpr=ratio)
                painter.drawImage(column*240+120-f.anchor_in_frame.x(),
                                  (i*3+j)*245+225-f.anchor_in_frame.y(),f.image)
    painter.end()
    assert image.save(str(folder/f"scale-{ratio}.png"))
    if ratio==2: image.scaledToWidth(480).save(str(root/"build/retina-small.png"))
