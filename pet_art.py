"""White and brown tabby drawn into transparent Qt image frames."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from math import hypot, sin, pi

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from pet_core import HitRegion, PetState
import motion_art as motion
import huling_art
import touch_art
import character_assets as assets
from scarf_art import WALK, draw_scarf


SIZE = (180, 190)
ANCHOR = QPoint(90, 178)


@dataclass(frozen=True)
class Frame:
    image: QImage
    anchor_in_frame: QPoint
    duration_ms: float
    head_split_y: float
    silhouette: QImage | None = None
    zones: touch_art.Zones | None = None
    hit_image: QImage | None = None


def _ellipse(p: QPainter, color: str, x: float, y: float, w: float, h: float) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(QRectF(x, y, w, h))


def _path(p: QPainter, color: str, points: list[tuple[float, float]]) -> None:
    path = QPainterPath()
    path.moveTo(*points[0])
    for xy in points[1:]:
        path.lineTo(*xy)
    path.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPath(path)


INK = "#d8baa3"
MILK = "#fff0e1"


def _curve(p, fill, start, *segments, stroke=INK, width=2.4):
    path = QPainterPath()
    path.moveTo(*start)
    for seg in segments:
        if len(seg) == 2:
            path.lineTo(*seg)
        elif len(seg) == 4:
            path.quadTo(*seg)
        else:
            path.cubicTo(*seg)
    if fill:
        path.closeSubpath()
    p.setBrush(QColor(fill) if isinstance(fill, str) else fill or Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(stroke), width, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
             if stroke else Qt.PenStyle.NoPen)
    p.drawPath(path)
    return path


# Source rectangles exclude the transparent gutters. Hat and scarf anchors
# are measured in each drawing, so accessories follow the cat when mirrored.
_ASSETS = Path(__file__).resolve().parent / "assets" / "portraits"
# name: (source rectangle, hat centre x / brim y / angle, neck x / y / angle)
_POSES = {
    "idle": ((110, 30, 980, 1200), (515, 130, 12), (403, 591, 10)),
    "blink": ((58, 22, 318, 387), (164, 43, 12), (129, 192, 10)),
    "wave": ((459, 22, 318, 387), (178, 43, 12), (149, 192, 10)),
    "yawn": ((890, 22, 318, 387), (157, 42, 8), (142, 202, 5)),
    "step": ((6, 470, 416, 274), (310, 27, -10), (267, 150, -12)),
    "pass": ((424, 470, 402, 280), (298, 27, -8), (255, 150, -12)),
    "stride": ((828, 470, 426, 278), (320, 27, -8), (275, 150, -12)),
    "nap": ((20, 900, 378, 260), (117, 72, -12), (236, 148, -60)),
    "stretch": ((423, 815, 416, 365), (228, 187, -16), (134, 230, -66)),
    "lift": ((905, 801, 270, 439), (149, 31, 9), (137, 151, 6)),
}
_ITEMS = {"hat": (27, 137, 554, 416),
          "pads": (713, 780, 438, 383), "paw": (106, 780, 398, 377)}


@lru_cache(maxsize=3)
def _sheet(name):
    image = QImage(str(_ASSETS / (name + ".png")))
    if image.isNull():
        raise FileNotFoundError(_ASSETS / (name + ".png"))
    return image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


@lru_cache(maxsize=20)
def _sprite(name):
    if name == "fur":
        return _sprite("idle").copy(330,730,135,170)
    if name in _ITEMS:
        return _sheet("accessories").copy(*_ITEMS[name])
    sheet = "illustrated" if name == "idle" else "poses"
    return _sheet(sheet).copy(*_POSES[name][0])


@lru_cache(maxsize=80)
def _filtered(name, width):
    return _sprite(name).scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)


def _paint(p, rect, name):
    # Average fine pencil strokes before subpixel movement to avoid shimmer.
    transform = p.transform()
    scale = hypot(transform.m11(), transform.m12())
    width = round(rect.width() * scale / 8) * 8
    p.drawImage(rect, _filtered(name, max(16, width)))


def _paw(p, x, y):
    if assets.accessories():
        _paint(p, QRectF(x-14, y-21, 28, 22), "paw")
    else:
        _ellipse(p, MILK, x-13, y-19, 26, 20)


def _draw_cat(p, pose, cx, bottom, height, outfit, tilt, elapsed_ms, closed, reach, opening):
    (_, _, sw, sh), hat, scarf = _POSES[pose]
    ratio = height / sh
    width = sw * ratio
    p.save()
    p.translate(cx, bottom)
    p.rotate(tilt)
    p.translate(-width / 2, -height)
    p.save()
    p.scale(ratio, ratio)
    if pose in WALK:
        motion.walk(p, _paint, _sprite, elapsed_ms)
    elif pose == "wave":
        # The waving foreleg is drawn separately in front of the collar.
        p.save()
        clip = QPainterPath()
        clip.moveTo(71,196)
        clip.lineTo(318,196)
        clip.lineTo(318,387)
        clip.lineTo(0,387)
        clip.lineTo(0,274)
        clip.quadTo(60,259,71,196)
        p.setClipPath(clip)
        _paint(p, QRectF(0, 0, sw, sh), pose)
        p.restore()
        p.save()
        head = QPainterPath()
        head.moveTo(0,0)
        head.lineTo(318,0)
        head.lineTo(318,159)
        head.quadTo(285,199,231,210)
        head.quadTo(154,214,0,170)
        p.setClipPath(head)
        _paint(p, QRectF(19, -4, sw, sh), "idle")
        p.restore()
    else:
        _paint(p, QRectF(0, 0, sw, sh), pose)
        if pose == "idle":
            motion.blink(p, closed)
        elif pose == "blink" and opening:
            motion.mouth(p, opening)
    p.restore()
    if outfit in ("red_scarf", "christmas"):
        draw_scarf(p, pose, (sw, sh), QRectF(0, 0, width, height), elapsed_ms)
    if pose == "wave":
        p.save()
        p.scale(ratio, ratio)
        motion.wave(p, _paint, _sprite, reach, elapsed_ms)
        p.restore()
    if outfit in ("santa_hat", "christmas"):
        x, y, angle = hat
        p.translate(x * ratio, y * ratio)
        p.rotate(angle)
        w = 52 if pose in ("nap", "stretch") else min(63, width * .43)
        if pose in WALK:
            w = 48
        h = min(w * .72, bottom - height + y * ratio - 3)
        _paint(p, QRectF(-w*.43, -h, w, h), "hat")
    p.restore()
    return bottom - height + scarf[1] * ratio


def get_frame(state: PetState, elapsed_ms: float, facing: int = 1,
              look_direction: int = 0, size_percent: int = 100,
              reaction_region: HitRegion | None = None, balancing: bool = False,
              outfit: str = "none", reaction_from_sitting: bool = False,
              celebration_ms: float | None = None, break_action=None, progress=0.0,
              work=None, greeting=0, spark=False, character="comet", touch_pose=None, dpr=1.0) -> Frame:
    progress = min(1, max(0, progress))
    amount = min(1, progress / .3, (1 - progress) / .3)
    amount = amount * amount * (3 - 2 * amount)
    stretch = amount if break_action == "stretch" else 0
    yawn = amount if break_action == "yawn" else 0
    logical = size_percent / 100
    scale = logical * dpr
    image = QImage(round(SIZE[0] * scale), round(SIZE[1] * scale),
                   QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.scale(scale, scale)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    breath = sin(2 * pi * (elapsed_ms % 1600) / 1600) if state == PetState.IDLE else 0
    closed = max(0, 1 - abs(elapsed_ms % 1600 - 1490) / 106) if state in (
        PetState.IDLE, PetState.SITTING) else 0
    reach = opening = 0
    reacting = state == PetState.REACTING
    head_reaction = reacting and reaction_region == HitRegion.HEAD
    body_reaction = reacting and not head_reaction and not touch_pose
    head_dip = 6 * sin(pi * min(1, max(0, elapsed_ms / 400))) if head_reaction else 0
    lifted = state in (PetState.DRAGGING, PetState.FALLING)
    landing = state == PetState.LANDING
    walking = state == PetState.WALKING
    sitting = state == PetState.SITTING or (reacting and reaction_from_sitting)
    balancing = balancing and state == PetState.SITTING
    pouncing = state == PetState.POUNCING
    stretching = state == PetState.STRETCHING
    napping = state == PetState.NAPPING
    local_look = look_direction * facing
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    if head_reaction:
        closed = min(1, head_dip / 3)
    pose = "blink" if closed >= .85 else "idle"
    if sitting and not work:
        breath = sin(2*pi*elapsed_ms/2300)
    height = (146 if sitting else 154) + 2 * breath - head_dip
    cx, bottom, tilt = 97, 178, local_look * 2
    if work:
        facing = 1
        cx = 90 + work.gaze[0]
        tilt = work.turn * .45 + work.ear
        height -= work.nod * 5 + work.doze * (13 if work.ledge else 28) + work.gaze[1]
        if work.doze > .55:
            pose = "blink"
        if work.yawn > .05:
            opening = work.yawn
            pose = "yawn" if opening > .8 else "blink"
    elif lifted:
        pose, cx, height, bottom = "lift", 90, 143, 162
        tilt = 3 * sin(elapsed_ms / 210)
        bottom += 3 * sin(elapsed_ms / 145)
        height += 2 * sin(elapsed_ms / 188)
    elif walking:
        pose = "pass"
        cx, height, tilt = 90, 112, 0
        bottom -= 1.6 * sin(4*pi*elapsed_ms/motion.WALK_MS)
    elif napping:
        pose, cx, height, tilt = "nap", 90, 109 + sin(elapsed_ms / 580), 0
    elif stretching or pouncing or stretch > .45:
        pose, cx, tilt = "stretch", 90, 0
        arch = sin(pi * min(1,elapsed_ms / (220 if pouncing else 750)))
        if stretch:
            arch = sin(pi * progress)
        height = 124 + 9 * arch if pouncing else 129 + 13 * arch
        cx += 3 * arch
        # Keep the front paws reaching forward as the hindquarters rise.
        tilt = 1.6 * (1 - arch)
    elif body_reaction or celebration_ms is not None or greeting > .15:
        pose, cx = "wave", 90
        if celebration_ms is not None:
            reach = .84 + .16*sin(celebration_ms/81)
        else:
            reach = greeting or min(1, 1.5*sin(pi*min(1,elapsed_ms/400)))
        tilt = 2 * sin(elapsed_ms/90) * reach
    elif yawn > .05:
        opening = yawn * (.9 + .1*sin(pi*progress))
        pose = "yawn" if opening > .8 else "blink"
        height += 6 * opening
    elif balancing:
        height -= 10
        tilt += 3 * sin(elapsed_ms / 320)
    elif landing:
        height -= 20 * max(0, 1 - abs(elapsed_ms / 100 - 1))
    if greeting:
        pose="blink" if greeting>=.95 else "idle"
        tilt=0
        reach=0
    pose,elapsed_ms=assets.sample(character,pose,elapsed_ms)
    if not assets.accessories():
        outfit="red_scarf" if outfit in ("red_scarf","christmas") else "none"
    if touch_pose:
        tilt+=touch_pose.tilt*facing
        cx+=touch_pose.lean*facing
        height+=6*touch_pose.chin-touch_pose.sink
        if touch_pose.tuck:
            height-=6*touch_pose.tuck
        closed=max(closed,touch_pose.closed)
        if closed>=.86 and pose=="idle":
            pose=assets.sample(character,"blink",elapsed_ms)[0]
    draw = huling_art.draw if character == "huling" else _draw_cat
    collar_y = draw(p, pose, cx, bottom, height, outfit, tilt, elapsed_ms, closed, reach, opening)
    if touch_pose:
        touch_art.details(p,image,scale,character,touch_pose,outfit,
                          huling_art.paw if character=="huling" else _paw,_curve,facing)
    silhouette=image.copy() if body_reaction or celebration_ms is not None or napping else None
    if body_reaction or celebration_ms is not None:
        _path(p, "#f6b841", [(156, 43), (160, 53), (169, 57), (160, 60),
                              (156, 70), (152, 60), (143, 57), (152, 53)])

    if napping:
        for offset in (0, .5):
            age = (elapsed_ms / 1950 + offset) % 1
            p.save()
            p.setOpacity(sin(pi * age))
            radius = 3 + 3 * age
            _ellipse(p, "#cce7eb", 136 + 16*age + 2*sin(2*pi*age),
                     76 - 42*age, 2*radius, 2*radius)
            p.restore()
    if body_reaction:
        for x, y, phase in ((42, 48, 0), (151, 32, 1), (156, 82, 2), (35, 92, 3)):
            drift = (elapsed_ms / 400) * (7 + phase * 2)
            center_x, center_y = x + drift / 3, y + drift
            p.setPen(QPen(QColor("#eaf9ff"), 2, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawLine(int(center_x - 4), int(center_y), int(center_x + 4), int(center_y))
            p.drawLine(int(center_x), int(center_y - 4), int(center_x), int(center_y + 4))
            p.drawLine(int(center_x - 3), int(center_y - 3), int(center_x + 3), int(center_y + 3))
            p.drawLine(int(center_x - 3), int(center_y + 3), int(center_x + 3), int(center_y - 3))

    if greeting:
        dark=character=="huling"
        from shift_controller import greeting_paw_tip
        tx,ty=greeting_paw_tip(character,1,outfit)
        x,y=112+(tx-31)*greeting,158+(ty+30)*greeting
        for color,width in (("#704631",19),("#c89c70" if dark else MILK,16)):
            _curve(p,None,(115,134),(x-10,135,x,y-9),stroke=color,width=width)
        (huling_art.paw if dark else _paw)(p,x,y)
    if spark:
        silhouette=image.copy()
        from shift_controller import greeting_paw_tip
        sx,sy=greeting_paw_tip(character,1,outfit)
        _path(p,"#ffc444",[(90+sx+x,158+sy+y) for x,y in
                            [(0,-13),(4,-4),(13,0),(4,4),(0,13),(-4,4),(-13,0),(-4,-4)]])
    if touch_pose and 0<touch_pose.heart<1:
        silhouette=image.copy()
        touch_art.heart(p,touch_pose.heart)
    if work:
        from work_art import devices,paws
        hands = (huling_art.paw, _curve, "#73503b", "#c89c70", True) if character == "huling" else (_paw, _curve, INK, MILK)
        silhouette=image.copy()
        hit=QPainter(silhouette)
        hit.scale(scale,scale)
        hit.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        paws(hit,work,*hands)
        hit.end()
        devices(p,work)
        paws(p,work,*hands)
    p.end()
    if facing < 0:
        image = image.flipped(Qt.Orientation.Horizontal)
        if silhouette is not None:
            silhouette=silhouette.flipped(Qt.Orientation.Horizontal)
    anchor = QPoint(round(ANCHOR.x() * logical), round(ANCHOR.y() * logical))
    hit_image=silhouette or image
    if dpr!=1:
        hit_image=hit_image.scaled(round(SIZE[0]*logical),round(SIZE[1]*logical),
                                   Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
        image.setDevicePixelRatio(dpr)
        if silhouette is not None: silhouette.setDevicePixelRatio(dpr)
    duration = 1600 if state == PetState.IDLE else (400 if reacting else (200 if landing else 0))
    return Frame(image, anchor, duration, round(collar_y * logical), silhouette,
                 touch_art.Zones(character,facing,logical,collar_y,outfit,pose,
                                 not work and not (touch_pose and touch_pose.tuck>.35)),hit_image)
