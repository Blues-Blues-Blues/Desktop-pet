from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from pet_art import get_frame,QImage,QPainter,QColor,PetState
from petting import Pose

def sheet(name,poses):
    im=QImage(180*len(poses),380,QImage.Format.Format_ARGB32)
    im.fill(QColor('#dceced'))
    p=QPainter(im)
    for row,key in enumerate(('comet','huling')):
        for i,pose in enumerate(poses):
            f=get_frame(PetState.IDLE,0,character=key,touch_pose=pose,outfit='red_scarf')
            p.drawImage(i*180,190*row,f.image)
    p.end()
    im.save(str(root/name))
if __name__=='__main__':
    sheet('touch.png',[Pose(),Pose(ears=1,ear_side=-1,closed=.65),Pose(lean=4,tilt=6,closed=1,heart=.5),Pose(chin=1,closed=1),Pose(paw=1)])

