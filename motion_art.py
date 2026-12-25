"""Articulated details in the local pixel coordinates of each painted pose."""
from functools import lru_cache
from math import cos, pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainterPath, QPen

WALK_MS = 960


def _foot(phase):
    # 50 logical px/s for the grounded half-cycle. Lift only on the return.
    phase %= 1
    if phase < .5:
        return 30 - 120*phase, 0
    t = 2*phase-1
    return -30*cos(pi*t), 28*sin(pi*t)**2


@lru_cache(maxsize=2)
def _fur(sprite):
    return QBrush(sprite("fur"))


def _leg(p, paint, phase, front, near, bob, sprite):
    dx, lift = _foot(phase)
    hip = 277 if front else 137
    x = hip + dx + (3 if front else -16)
    y = 278 - lift - bob
    bend = (-14 if front else 23) + lift*.45
    path = QPainterPath(QPointF(hip-29, 158))
    path.cubicTo(hip-31+bend,207,x-21, y-48,x-18,y-17)
    path.quadTo(x,y-4,x+21,y-16)
    path.cubicTo(x+14,y-49,hip+30+bend,209,hip+31,158)
    path.quadTo(hip,135,hip-29,158)
    p.setBrushOrigin(hip-64,130)
    p.fillPath(path,_fur(sprite))
    p.setBrushOrigin(0,0)
    fur = QLinearGradient(hip-28,160,hip+26,160-dx*.55)
    for t,c in zip((0,.42,1), ('#306c3419','#06ffead3','#26a95428') if near else
                   ('#995a3623','#448b5232','#80985a36')):
        fur.setColorAt(t,QColor(c))
    p.fillPath(path,fur)
    paint(p,QRectF(x-19,y-31,49,32),'paw')
    if not near:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#5061361b'))
        p.drawEllipse(QRectF(x-18,y-29,47,29))


def walk(p, paint, sprite, t, ear_height=0):
    # Opposite feet are half a cycle apart. A hind foot leads the ipsilateral front foot.
    phase = (t % WALK_MS)/WALK_MS
    bob = -4*sin(4*pi*phase)
    for near in (False,True):
        offset = phase + (0 if near else .5)
        _leg(p,paint,offset+.24,False,near,bob,sprite)
        _leg(p,paint,offset,True,near,bob,sprite)
        if not near:
            p.save()
            clip = QPainterPath(QPointF(0,-ear_height))
            clip.lineTo(402,-ear_height)
            clip.lineTo(402,154)
            clip.lineTo(338,154)
            clip.cubicTo(319,185,292,206,253,194)
            clip.quadTo(178,186,134,205)
            clip.quadTo(93,210,95,142)
            clip.lineTo(100,133)
            clip.lineTo(0,135)
            p.setClipPath(clip)
            paint(p,QRectF(0,-ear_height,402,280+ear_height),'pass')
            p.restore()
    # A second pass brings the haunch over the hip joint.
    p.save()
    haunch = QPainterPath(QPointF(80,125))
    haunch.lineTo(194,125)
    haunch.quadTo(183,176,139,180)
    haunch.quadTo(102,184,80,156)
    p.setClipPath(haunch)
    paint(p,QRectF(0,-ear_height,402,280+ear_height),'pass')
    p.restore()


def blink(p, closed):
    if closed <= 0:
        return
    for x,y,r in ((339,321,72),(627,400,75)):
        p.save()
        p.translate(x,y)
        p.rotate(15)
        lid = QPainterPath(QPointF(-r,16))
        lid.cubicTo(-r,-99,r,-100,r,13)
        h = -87 + 139*closed
        lid.cubicTo(r*.77,h,-r*.77,h,-r,16)
        g = QLinearGradient(0,-72,0,47)
        for t,c in ((0,'#905431'),(.62,'#b87547'),(1,'#efb886')):
            g.setColorAt(t,QColor(c))
        p.fillPath(lid,g)
        edge = QPainterPath(QPointF(r,13))
        edge.cubicTo(r*.77,h,-r*.77,h,-r,16)
        p.strokePath(edge,QPen(QColor('#492312'),9))
        p.restore()


def wave(p, paint, sprite, reach, t):
    x = 63-23*reach + 10*sin(t/83)*reach
    y = 284-160*reach
    arm = QPainterPath(QPointF(101,251))
    arm.quadTo(x+1,243,x,y+8)
    p.setBrushOrigin(0,120)
    for brush,width in ((QBrush(QColor('#dfbd9f')),53),(_fur(sprite),50)):
        p.strokePath(arm,QPen(brush,width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
    paint(p,QRectF(x-33,y-29,66,58),'pads')


def mouth(p, amount):
    p.save()
    p.translate(144,159)
    p.rotate(11)
    opening = QRectF(-19*amount,0,38*amount,53*amount)
    g = QLinearGradient(0,0,0,opening.height())
    g.setColorAt(0,QColor('#4c1915'))
    g.setColorAt(1,QColor('#af5247'))
    p.setPen(QPen(QColor('#893425'),1.8))
    p.setBrush(g)
    p.drawEllipse(opening)
    p.setBrush(QColor('#f49186'))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QRectF(-13*amount,29*amount,26*amount,21*amount))
    p.restore()
