from preview_touch import *
from petting import Pose
from shift_controller import ShiftSession
from pet_core import Point
from PySide6.QtGui import QPainter
sheet("daily.png",[Pose(left=1),Pose(right=1),Pose(tuck=2,sink=15),Pose(ears=1,closed=1),Pose(ear_side=1,ears=1,closed=1)])
im=QImage(5*360,540,QImage.Format.Format_ARGB32)
im.fill(QColor("#e8f2ec"))
p=QPainter(im)
for row,(a,b) in enumerate([('comet','huling'),('huling','comet')]):
    session=ShiftSession(a,b,Point(0,0),1,1,0,300,1,False,"christmas")
    for i,t in enumerate((300,1390,1850,2680,3550)):
        pair=session.sample_pair(t)
        for c in (pair.guest,pair.main):
            if c:
                f=get_frame(PetState.WALKING if c.walk else PetState.IDLE,t,c.face,character=c.key,
                            touch_pose=c.pose,greeting=c.paw,spark=pair.star and c==pair.main,outfit='christmas')
                p.drawImage(round(i*360+15+c.x),round(row*270+80+c.y),f.image)
p.end()
im.save(str(root/'pair.png'))

