from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from PySide6.QtGui import QPainter,QImage,QColor
from pet_art import get_frame
from pet_core import PetState
from settings import CHARACTERS,OUTFITS
from work_controller import WorkController

def render():
    sheet=QImage(6*230,8*240,QImage.Format.Format_ARGB32)
    sheet.fill(QColor('#dbebee'))
    p=QPainter(sheet)
    for i,key in enumerate(CHARACTERS):
        for j,outfit in enumerate(OUTFITS):
            for k,size in enumerate([75,100,125]):
                for l,face in enumerate([1,-1]):
                    f=get_frame(PetState.IDLE,0,face,size_percent=size,outfit=outfit,character=key)
                    p.drawImage((2*k+l)*230+115-f.anchor_in_frame.x(),(i*4+j)*240+223-f.anchor_in_frame.y(),f.image)
    p.end()
    sheet.save(str(root/'characters-48.png'))
    sheet=QImage(690,380,QImage.Format.Format_ARGB32)
    sheet.fill(QColor('#f0e7d7'))
    p=QPainter(sheet)
    for row,(a,b) in enumerate([('comet','huling'),('huling','comet')]):
        for x,face,key in [(0,1,a),(132,-1,b)]:
            p.drawImage(x,row*190,get_frame(PetState.IDLE,0,face,character=key,outfit='christmas',greeting=1,spark=face==1).image)
        w=WorkController()
        w.sources(True,True,0)
        w.open=1
        w.owner='mouse'
        for x,key in [(320,a),(505,b)]:
            p.drawImage(x,row*190,get_frame(PetState.SITTING,0,character=key,work=w,outfit='red_scarf').image)
    p.end()
    sheet.save(str(root/'handover.png'))

if __name__=='__main__':
    render()

