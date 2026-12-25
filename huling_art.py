"""Paint Huling in the same logical frame and gait as the original pet."""
from functools import lru_cache
from math import hypot, sin
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QImage, QPainterPath

import motion_art
from scarf_art import draw_scarf

_ROOT = Path(__file__).resolve().parent / "assets"
# Sheet crops and crown position. The hat sits between the upright ears.
_POSES = {
    "idle": ((135, 0, 978, 1254), (170, 84, 13)),
    "blink": ((58, 0, 322, 414), (166, 85, 12)),
    "wave": ((456, 0, 322, 414), (166, 85, 12)),
    "yawn": ((880, 0, 322, 414), (166, 84, 9)),
    "pass": ((422, 434, 402, 318), (305, 62, -6)),
    "nap": ((6, 885, 401, 253), (103, 96, -21)),
    "stretch": ((433, 796, 422, 389), (242, 187, -12)),
    "lift": ((934, 780, 236, 470), (111, 56, -3)),
}
# Paths are relative to the pose, with a shared 322 x 414 space for seated cats.
_SEATED = ((69,184, 99,214, 166,236, 215,205),
           (65,201, 93,242, 179,257, 225,222), (191,229,11))
_FIT = {
    "idle": _SEATED, "blink": _SEATED,
    "wave": ((70,183, 102,213, 172,234, 222,204),
             (66,203, 108,246, 172,251, 214,224), (98,219,11)),
    "yawn": ((69,190, 112,222, 160,236, 222,199),
             (65,209, 99,254, 190,250, 229,217), (186,229,11)),
    "pass": ((235,119, 244,146, 282,173, 357,154),
             (216,118, 231,174, 290,198, 348,177), (246,161,12)),
    "nap": ((160,37, 206,20, 260,101, 225,162),
            (178,23, 237,9, 282,105, 246,151), None),
    "stretch": ((178,178, 162,218, 171,269, 206,296),
                (159,165, 133,213, 155,279, 186,293), (155,211,12)),
    "lift": ((48,148, 74,169, 139,182, 176,149),
             (42,160, 75,192, 137,201, 182,161), None),
}


@lru_cache(maxsize=2)
def _sheet(name):
    path = _ROOT / "huling" / (name + ".png")
    image = QImage(str(path))
    if image.isNull():
        raise FileNotFoundError(path)
    return image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


@lru_cache(maxsize=12)
def _sprite(name):
    if name == "fur":
        # Prefilter the pencil texture before applying it to moving limbs.
        fur = _sheet("idle").copy(395, 934, 127, 171)
        return fur.scaledToWidth(25, Qt.SmoothTransformation).scaled(
            127,171,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    if name == "paw":
        return _sheet("idle").copy(404, 1130, 117, 105)
    if name == "hat":
        return QImage(str(_ROOT / "portraits/accessories.png")).copy(27,137,554,416)
    return _sheet("idle" if name == "idle" else "poses").copy(*_POSES[name][0])


@lru_cache(maxsize=64)
def _filtered(name, width):
    return _sprite(name).scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


def _paint(p, rect, name):
    p.save()
    if name == "paw":
        clip = QPainterPath()
        clip.addRoundedRect(rect,rect.width()*.41,rect.height()*.4)
        p.setClipPath(clip,Qt.ClipOperation.IntersectClip)
    scale = hypot(p.transform().m11(),p.transform().m12())
    p.drawImage(rect, _filtered(name, max(16, round(rect.width()*scale/8)*8)))
    p.restore()


def paw(p, x, y):
    _paint(p, QRectF(x-13,y-20,26,21), "paw")


def draw(p, pose, cx, bottom, height, outfit, tilt, elapsed_ms, closed, reach, opening):
    crop, (hx,hy,angle) = _POSES[pose]
    sw,sh = (322,414) if pose == "idle" else crop[2:]
    if pose == "pass":
        height += 13
    elif pose == "nap":
        height *= .94
    elif pose == "wave":
        tilt += 4*(reach-1) + 2*sin(elapsed_ms/85)
    ratio = height/sh
    p.save()
    p.translate(cx if pose not in ("idle","blink","yawn") else cx-5,bottom)
    p.rotate(tilt)
    p.scale(ratio,ratio)
    p.translate(-sw/2,-sh)
    rect = QRectF(0,0,sw,sh)
    if pose == "pass":
        p.save()
        p.translate(0,38)
        motion_art.walk(p,_paint,_sprite,elapsed_ms,ear_height=38)
        p.restore()
    else:
        _paint(p,rect,pose)
        if pose == "idle" and closed:
            p.save()
            p.translate(116,129)
            p.scale(.256,.256)
            p.translate(-339,-321)
            motion_art.blink(p,closed)
            p.restore()
        if pose == "blink" and opening:
            p.save()
            p.translate(1,27)
            motion_art.mouth(p,opening)
            p.restore()
    fit = _FIT[pose]
    if outfit in ("red_scarf","christmas"):
        draw_scarf(p,pose,(sw,sh),rect,elapsed_ms,fit)
    if outfit in ("santa_hat","christmas"):
        p.translate(hx,hy)
        p.rotate(angle)
        w = 126 if pose == "pass" else (97 if pose == "lift" else 146)
        h = min(w*.71,hy+(bottom-height-6)/ratio)
        _paint(p,QRectF(-w*.43,-h,w,h),"hat")
    p.restore()
    return bottom-height+ratio*fit[0][-1]
