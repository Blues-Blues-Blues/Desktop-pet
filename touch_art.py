from dataclasses import dataclass
from math import sin,pi
from PySide6.QtCore import QRectF,Qt
from PySide6.QtGui import QPainter,QPainterPath,QColor

@dataclass
class Zones:
    key:str
    face:int
    scale:float
    split:float
    outfit:str
    pose:str
    paws:bool

    def at(self,image,x,y):
        x,y=int(x),int(y)
        if not image.valid(x,y) or image.pixelColor(x,y).alpha()<128:
            return None
        color=image.pixelColor(x,y)
        u,v=(x+.5)/self.scale,(y+.5)/self.scale
        if self.face<0:
            u=180-u
        dark=self.key=='huling'
        center=89 if dark else 85
        top=self.split-77
        def lateral(part,left):
            return part+('_l' if left==(self.face>0) else '_r')
        if self.pose not in ('idle','blink','wave','yawn'):
            return 'crown' if v<self.split else 'body'
        if self.paws and 152<v<179 and (57 if dark else 46)<u<(109 if dark else 99):
            return lateral('paw',u<(83 if dark else 73))
        red=color.red()>color.green()*1.65
        if self.outfit in ('christmas','santa_hat') and v<top+20 and (red or 66<u<115):
            return 'crown'
        if self.outfit in ('christmas','red_scarf') and v>self.split-15 and red:
            return 'body'
        if v<top+(32 if dark else 23) and (u<center-18 or u>center+20):
            return lateral('ear',u<center)
        if self.split-15<=v<self.split+2 and abs(u-center)<18:
            return 'chin'
        if self.split-36<v<self.split and abs(u-center)>12:
            return lateral('cheek',u<center)
        return 'crown' if v<self.split else 'body'

def heart(p,u):
    p.save()
    p.setOpacity(sin(pi*u)**.55)
    p.translate(150+4*sin(pi*u),55-36*u)
    path=QPainterPath()
    path.moveTo(0,9)
    path.cubicTo(-22,-5,-7,-15,0,-6)
    path.cubicTo(7,-15,22,-5,0,9)
    p.fillPath(path,QColor('#ed6681'))
    p.restore()

def details(p,image,s,key,pose,outfit,paw,curve,face):
    dark=key=='huling'
    # Taper local ear and tail motion to zero at the joint.
    def move(x,y,w,h,dx,dy):
        src=image.copy()
        p.save()
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        p.fillRect(QRectF(x,y,w,h),Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        for n in range(h if dx else w):
            a=(1-n/h) if dx else n/w
            xx,yy=(x,y+n) if dx else (x+n,y)
            ww,hh=(w,1) if dx else (1,h)
            p.drawImage(QRectF(xx+min(dx*a,0),yy+min(dy*a,0),ww+abs(dx*a),hh+abs(dy*a)),
                        src,QRectF(xx*s,yy*s,ww*s,hh*s))
        p.restore()
    if pose.ears:
        for sign in (-1,1):
            if pose.ear_side and sign!=pose.ear_side*face:
                continue
            x=(41 if dark else 28) if sign<0 else 116
            width=(26 if dark else 36) if sign<0 else 33
            if outfit in ('christmas','santa_hat') and sign<0:
                width-=10
            move(x,19,width,46,sign*27*pose.ears,0)
    if pose.tail:
        move(122,108,48,70,0,-6*pose.tail)
    if pose.tuck:
        for i in (0,1):
            k=min(1,max(0,pose.tuck-i))
            if not k:
                continue
            x=((70,93) if dark else (59,86))[i]
            p.save()
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
            p.setOpacity(k)
            p.translate(x+(1-2*i)*5*k,176)
            p.scale(1.18,.62)
            paw(p,0,0)
            p.restore()
    for i,value in enumerate((pose.left,pose.right)):
        if not value:
            continue
        x=((71,94) if dark else (58,84))[i]
        k=min(1,max(0,pose.tuck*2-i))
        paw(p,x+(1-2*i)*10*k,169+8*value-14*k)
    if pose.paw:
        d=face if pose.paw>0 else -face
        k=abs(pose.paw)
        x=89+d*(18+35*k)
        y=171-82*k
        for c,width in (('#754f38',19),('#bf9469' if dark else '#fff1df',16)):
            curve(p,None,(89+d*19,137),(x,143,x,y-10),stroke=c,width=width)
        paw(p,x,y)

