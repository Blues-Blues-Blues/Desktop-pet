from platform_adapters import configure_window
from math import sin, pi
from PySide6.QtWidgets import QWidget
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from pet_art import get_frame
from pet_core import PetState
from work_controller import clamp

class Guest(QWidget):
    def __init__(self,services,role="visitor"):
        f=Qt.WindowType
        super().__init__(None,f.Tool|f.FramelessWindowHint|f.WindowStaysOnTopHint|
                         f.WindowTransparentForInput|f.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)

        configure_window(self,role,services)

    def paintEvent(self,event):
        p=QPainter(self)
        if hasattr(self.clip,"rectCount"):
            p.setClipRegion(self.clip)
        else:
            p.setClipRect(self.clip)
        p.drawImage(0,0,self.image)
        p.end()

def render_shift(w,now):
    s=w.shift
    pair=s.sample_pair(now)
    side=s.side
    scale=s.scale
    def frame(cat,spark=False):
        settling=cat.key==s.target and s.sample(now)[0]=='settle' and w.gear
        work=None
        if settling:
            from copy import copy
            work=copy(w.work)
            work.keyboard=6 in w.requested
            work.mouse=2 in w.requested
            work.owner="mouse" if work.mouse else "free"
            work.open=1
            work.relaxed=False
            work.doze=work.lick=work.yawn=work.nod=work.turn=work.ear=0
            work.gaze=(0,0)
        return get_frame(PetState.WALKING if cat.walk else PetState.IDLE,now-s.started_ms,
                         cat.face,size_percent=round(scale*100),outfit=s.outfit,
                         greeting=cat.paw,spark=spark,character=cat.key,touch_pose=cat.pose,work=work,dpr=w.render_dpr())
    guest=pair.guest
    if guest:
        gx,gy,ga=guest.x,guest.y,guest.alpha
        if not w.guest:
            w.guest=Guest(w.services)
        g=w.guest
        f=frame(guest)
        g.image=f.image
        px=round(s.origin.x+side*gx*scale-f.anchor_in_frame.x())
        py=round(s.origin.y+gy*scale-f.anchor_in_frame.y())
        area=w.controller.work_area
        from PySide6.QtCore import QRect
        g.clip=QRect(round(area.left-px),round(area.top-py),round(area.right-area.left),round(area.bottom-area.top))
        g.setGeometry(px,py,f.hit_image.width(),f.hit_image.height())
        g.setWindowOpacity(ga*w.settings.opacity_percent/100)
        g.show()
        if pair.main.key==s.target and not getattr(g,'behind',False):
            g.behind=True
            w.raise_()
        g.update()
    elif w.guest:
        w.guest.hide()
    w.setWindowOpacity(pair.main.alpha*w.settings.opacity_percent/100)
    return frame(pair.main,pair.star),side*pair.main.x*scale,pair.main.y*scale

