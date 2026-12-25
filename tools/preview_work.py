from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from pet_art import get_frame,PetState,QPainter,QImage,QColor
from pet_core import Point,Rect
from keyboard_layout import resolve_slot
from work_controller import WorkController

sheet=QImage(720,570,QImage.Format.Format_ARGB32)
sheet.fill(QColor('#e2f1f0'))
p=QPainter(sheet)
for i in range(8):
    w=WorkController()
    w.sources(i!=2,i>=2,0)
    def tick(t):
        w.tick(t,Point(900,100),Rect(0,0,1000,800),Point(500,800))
    tick(200)
    if i in (1,3):
        for k in (16,38):
            w.on_key(k,resolve_slot(k),True,201)
        if i==3:
            w.button(0,True,210)
    tick([400,310,400,310,10750,30850,61300,121000][i])
    p.drawImage(i%4*180,i//4*190,get_frame(PetState.SITTING,0,work=w,outfit='christmas').image)
for x,d,o in [(195,1,'red_scarf'),(327,-1,'santa_hat')]:
    p.drawImage(x,380,get_frame(PetState.IDLE,0,d,outfit=o,greeting=1,spark=d==1).image)
p.end()
sheet.save(str(root/'work-preview.png'))

