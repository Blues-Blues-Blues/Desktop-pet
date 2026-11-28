"""Original placeholder character drawn into transparent Qt image frames."""

from __future__ import annotations

from dataclasses import dataclass
from math import sin, pi

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

from pet_core import PetState


SIZE = (180, 190)
ANCHOR = QPoint(90, 178)


@dataclass(frozen=True)
class Frame:
    image: QImage
    anchor_in_frame: QPoint
    duration_ms: float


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


def get_frame(state: PetState, elapsed_ms: float, facing: int = 1,
              look_direction: int = 0) -> Frame:
    image = QImage(*SIZE, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    breath = sin(2 * pi * (elapsed_ms % 1600) / 1600) if state == PetState.IDLE else 0
    blink = state == PetState.IDLE and elapsed_ms % 1600 > 1470
    reacting = state == PetState.REACTING
    lifted = state in (PetState.DRAGGING, PetState.FALLING)
    landing = state == PetState.LANDING
    walking = state == PetState.WALKING
    sitting = state == PetState.SITTING
    stretching = state == PetState.STRETCHING
    napping = state == PetState.NAPPING
    local_look = look_direction * facing
    stride = sin(2 * pi * (elapsed_ms % 480) / 480) if walking else 0
    # Feet stay on the anchor during idle and landing. Lifted poses visibly tuck them up.
    squash = (1 - abs(elapsed_ms / 100 - 1)) if landing else 0
    squash = max(0, squash)
    body_top = (59 + 16 * squash - 2 * breath + (5 if lifted else 0)
                + (13 if sitting or napping else 0) - (14 if stretching else 0)
                + (2 * abs(stride) if walking else 0))
    body_bottom = 165 if lifted else 176
    body_width = 112 + 12 * squash + 2 * breath + (12 if sitting or napping else 0)
    left = 90 - body_width / 2

    # Small comet tail, ears, body, belly and feet make one readable silhouette.
    _ellipse(p, "#4a6a93", 32, 115 + 8 * squash, 44, 23)
    _path(p, "#395473", [(43, 57 + 12 * squash), (50, 17 + 10 * squash),
                          (76, 48 + 12 * squash)])
    _path(p, "#395473", [(108, 47 + 12 * squash), (134, 16 + 10 * squash),
                          (139, 61 + 12 * squash)])
    _path(p, "#ec8f9d", [(52, 49 + 12 * squash), (54, 29 + 10 * squash),
                          (69, 51 + 12 * squash)])
    _path(p, "#ec8f9d", [(117, 51 + 12 * squash), (132, 29 + 10 * squash),
                          (132, 52 + 12 * squash)])
    _ellipse(p, "#395473", left, body_top, body_width, body_bottom - body_top)
    _ellipse(p, "#85b9bc", 56 - 5 * squash, 99 + 7 * squash,
             68 + 10 * squash, 66 - 10 * squash)
    if lifted:
        _ellipse(p, "#283d59", 54, 139, 27, 18)
        _ellipse(p, "#283d59", 101, 139, 27, 18)
    else:
        _ellipse(p, "#283d59", 48 - 3 * squash - 8 * stride, 161 - max(0, stride) * 7, 38, 17)
        _ellipse(p, "#283d59", 96 + 3 * squash + 8 * stride, 161 - max(0, -stride) * 7, 38, 17)

    eye_y = 81 + 10 * squash + (2 if reacting else 0) + (9 if sitting or napping else 0) - (9 if stretching else 0)
    eye_shift = 5 * local_look
    _ellipse(p, "#486b83", 57 + eye_shift, eye_y - 12, 66, 43)
    if blink or napping:
        p.setPen(QPen(QColor("#1d3048"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(65 + eye_shift, int(eye_y + 7), 77 + eye_shift, int(eye_y + 7))
        p.drawLine(103 + eye_shift, int(eye_y + 7), 115 + eye_shift, int(eye_y + 7))
    else:
        _ellipse(p, "#1d3048", 67 + eye_shift, eye_y, 8, 14)
        _ellipse(p, "#1d3048", 105 + eye_shift, eye_y, 8, 14)
        _ellipse(p, "#ffffff", 69 + eye_shift, eye_y + 2, 3, 4)
        _ellipse(p, "#ffffff", 107 + eye_shift, eye_y + 2, 3, 4)
    _ellipse(p, "#f5a7a9", 55 + eye_shift, eye_y + 18, 14, 7)
    _ellipse(p, "#f5a7a9", 112 + eye_shift, eye_y + 18, 14, 7)
    _ellipse(p, "#1d3048", 86 + eye_shift, eye_y + 16, 8, 5)

    # A raised paw and bright spark distinguish the click response.
    if reacting or stretching:
        _ellipse(p, "#395473", 123, 66, 27, 39)
        _ellipse(p, "#85b9bc", 129, 62, 19, 18)
        if reacting:
            _path(p, "#f6d478", [(151, 41), (155, 51), (165, 54),
                                  (155, 58), (151, 68), (147, 58), (137, 54), (147, 51)])
        else:
            _ellipse(p, "#85b9bc", 32, 62, 19, 18)
    elif lifted:
        _ellipse(p, "#85b9bc", 39, 108, 23, 19)
        _ellipse(p, "#85b9bc", 119, 108, 23, 19)
    else:
        _ellipse(p, "#85b9bc", 43, 132 + 5 * squash, 26, 22)
        _ellipse(p, "#85b9bc", 112, 132 + 5 * squash, 26, 22)

    if napping:
        _ellipse(p, "#cce7eb", 143, 55 + 3 * sin(elapsed_ms / 450), 10, 10)
        _ellipse(p, "#cce7eb", 155, 37 + 4 * sin(elapsed_ms / 600), 7, 7)

    p.end()
    if facing < 0:
        image = image.mirrored(True, False)
    duration = 1600 if state == PetState.IDLE else (400 if reacting else (200 if landing else 0))
    return Frame(image, ANCHOR, duration)
