"""Quartz display/window bounds: top-left, +Y down in display points.
Qt cursor positions are already global logical points. AppKit local coordinates
(+Y up) may be converted by using flip=True on a paired screen.
"""
from dataclasses import dataclass
from pet_core import Point, Rect

def intersect(a,b):
    x,y=max(a.left,b.left),max(a.top,b.top)
    r,d=min(a.right,b.right),min(a.bottom,b.bottom)
    if r>x and d>y: return Rect(x,y,r,d)

@dataclass(frozen=True)
class Mapping:
    native: Rect
    logical: Rect
    flip: bool=False

    def point(self,x,y):
        a,b=self.native,self.logical
        u=(x-a.left)/(a.right-a.left)
        v=(y-a.top)/(a.bottom-a.top)
        return Point(b.left+u*(b.right-b.left),b.top+(1-v if self.flip else v)*(b.bottom-b.top))

    def rect(self,r):
        a,b=self.point(r.left,r.top),self.point(r.right,r.bottom)
        return Rect(a.x,min(a.y,b.y),b.x,max(a.y,b.y))

def convert(rect,maps):
    pieces=[m.rect(piece) for m in maps if (piece:=intersect(rect,m.native))]
    if not pieces: return None
    # Preserve real offscreen edges and horizontal offsets, even across a seam.
    if all(m.native==m.logical and not m.flip for m in maps): return rect
    return Rect(min(p.left for p in pieces),min(p.top for p in pieces),
                max(p.right for p in pieces),max(p.bottom for p in pieces))

def pair_displays(quartz,appkit):
    from PySide6.QtGui import QGuiApplication
    screens=list(QGuiApplication.screens())
    result=[]
    for display in appkit.NSScreen.screens():
        b=quartz.CGDisplayBounds(display.deviceDescription()["NSScreenNumber"])
        x,y=b.origin
        w,h=b.size
        if not screens: break
        def distance(screen):
            g=screen.geometry()
            return abs(g.x()-x)+abs(g.y()-y)+abs(w-g.width())+abs(h-g.height())
        match=min(screens,key=distance)
        screens.remove(match)
        g=match.geometry()
        result.append(Mapping(Rect(x,y,x+w,y+h),Rect(g.x(),g.y(),g.x()+g.width(),g.y()+g.height())))
    return result

def anchor_screen(screens,current,x,y):
    for s in sorted(screens,key=lambda s:s.screen_id!=current):
        a=s.geometry or s.work_area
        if a.left<=x<=a.right and a.top<=y<=a.bottom: return s
