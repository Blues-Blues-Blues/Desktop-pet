"""Knitted scarf fitted to the jaw and shoulder of each painted pose."""
from motion_art import WALK_MS
from functools import lru_cache
from math import pi, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QRadialGradient


# Cubic upper and lower seams in sprite-local pixels, knot location and size.
# The upper seam runs just under the chin, leaving the cheek fur in front.
_FIT = {
    "idle": ((129,551, 238,626, 529,687, 735,634),
             (110,612, 183,766, 596,814, 769,691), (611,700,43)),
    "blink": ((47,177, 84,204, 177,221, 241,202),
              (42,195, 64,245, 193,260, 249,222), (198,226,14)),
    "wave": ((62,173, 98,199, 204,226, 257,201),
             (57,194, 98,242, 220,258, 264,218), (215,223,14)),
    "yawn": ((53,188, 108,218, 189,219, 235,202),
             (46,207, 91,249, 192,255, 244,223), (198,227,14)),
    "step": ((236,74, 228,122, 276,160, 347,144),
             (213,78, 198,127, 277,195, 344,166), (237,126,13)),
    "pass": ((220,75, 215,117, 260,156, 338,138),
             (196,80, 182,132, 261,191, 330,162), (223,125,13)),
    "stride": ((240,74, 236,121, 286,156, 356,140),
               (217,79, 204,130, 281,190, 350,164), (244,125,13)),
    "nap": ((116,57, 187,24, 263,111, 211,183),
            (145,42, 218,9, 301,121, 230,174), None),
    "stretch": ((147,209, 125,235, 135,279, 166,299),
                (131,194, 96,222, 121,285, 151,297), (127,228,12)),
    "lift": ((49,137, 90,163, 176,171, 215,142),
             (44,149, 76,184, 184,193, 220,155), None),
}
WALK = ("step", "pass", "stride")


def _line(p, path, color, width):
    p.strokePath(path, QPen(QColor(color), width, Qt.PenStyle.SolidLine,
                           Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))


def _seam(points):
    path = QPainterPath(QPointF(*points[:2]))
    path.cubicTo(*points[2:])
    return path


def _knit(p, top, base, unit):
    upper, lower = _seam(top), _seam(base)
    fabric = QPainterPath(upper)
    # Turn the rim around the far side of the neck instead of a cut edge.
    def cap(t, direction):
        a, b = upper.pointAtPercent(t), lower.pointAtPercent(t)
        d = b-a
        return (a+b)*.5 + QPointF(d.y(),-d.x())*(direction*.55)
    fabric.quadTo(cap(1,1), lower.currentPosition())
    fabric.connectPath(lower.toReversed())
    fabric.quadTo(cap(0,-1), upper.pointAtPercent(0))
    fabric.closeSubpath()
    p.save()
    p.translate(0, unit*.24)
    _line(p, fabric, '#54472922', unit*.42)
    p.restore()
    p.fillPath(fabric, QColor('#ac2430'))
    _line(p, fabric, '#85212b', unit*.14)
    for t, color, weight in ((.11,'#701826',.22),(.34,'#d4403b',.4),
                             (.6,'#e64c43',.32),(.84,'#bc2830',.22)):
        _line(p, _seam([a+(b-a)*t for a,b in zip(top,base)]), color, weight*unit)
    p.save()
    p.setClipPath(fabric)
    count = max(2, round(upper.length()/(unit*.46)))
    for i in range(count):
        t = (i+.5)/count
        a,b = upper.pointAtPercent(t),lower.pointAtPercent(t)
        d = b-a
        path = QPainterPath(a+d*.23)
        path.lineTo(a+d*.50+QPointF(d.y(),-d.x())*.10)
        path.lineTo(a+d*.81)
        _line(p,path,'#70ff9b73',unit*.105)
    p.restore()


def _ends(p, pose, phase):
    # In shoulder coordinates +y is gravity. The loose tips lag behind the knot.
    if pose in WALK:
        t = 2*pi*phase/32
        lift = sin(2*t-.7)*.78 + sin(t-.9)*.28
        p.rotate(52)
    elif pose == "stretch":
        p.rotate(33)
        p.scale(.83,.72)
        lift = 0
    else:
        p.rotate(-9)
        lift = 0
    for sign, length in ((1,3.4),(-1,4.5)):
        x = sign*.83 + lift
        def edge(offset):
            return (offset,0, offset+sign*.32,1.1,
                    x+offset-.32,length-.85, x+offset,length)
        _knit(p, edge(-.56), edge(.56), .88)
        for i in range(-2,3):
            tip = QPainterPath(QPointF(x+i*.22,length))
            tip.lineTo(x+i*.24+.08,length+.37)
            _line(p,tip,'#b62b2c',.15)
    p.setPen(Qt.PenStyle.NoPen)
    for y,r,colors in ((0,1.09,('#ff7860','#c82b31','#821e2a')),
                       (1.02,.64,('#fff6b1','#e9aa3f','#864019'))):
        g = QRadialGradient(-r*.27,y-r*.33,r*1.4)
        for i,color in enumerate(colors):
            g.setColorAt(i/2,QColor(color))
        p.setBrush(g)
        p.drawEllipse(QPointF(0,y),r,r)
    p.setBrush(QColor('#6d3719'))
    p.drawEllipse(QPointF(0,1.26),.14,.14)


@lru_cache(maxsize=64)
def _layer(pose, width, height, phase, fit):
    image = QImage(width,height,QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    top, base, knot = fit
    _knit(p,top,base,knot[2] if knot else 10)
    if knot:
        x,y,r = knot
        p.translate(x,y)
        p.scale(r,r)
        _ends(p,pose,phase)
    p.end()
    return image


def draw_scarf(p, pose, size, target: QRectF, elapsed_ms, fit=None):
    phase = int((elapsed_ms % WALK_MS) * 32 / WALK_MS) if pose in WALK else 0
    p.drawImage(target,_layer(pose,*size,phase,fit or _FIT[pose]))
