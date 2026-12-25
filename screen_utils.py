"""Screen geometry and saved horizontal placement in Qt logical pixels."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from pet_core import Point, Rect


@dataclass(frozen=True)
class ScreenInfo:
    screen_id: str
    is_primary: bool
    work_area: Rect
    physical_origin: Point
    logical_origin: Point
    scale: float
    geometry: Rect | None = None


@dataclass(frozen=True)
class SavedPosition:
    screen_id: str
    horizontal_ratio: float


def horizontal_limits(screen: ScreenInfo, sprite_bounds: Rect) -> tuple[float, float]:
    left = screen.work_area.left - sprite_bounds.left
    right = screen.work_area.right - sprite_bounds.right
    return left, max(left, right)


def capture_position(screen: ScreenInfo, anchor: Point, sprite_bounds: Rect) -> SavedPosition:
    left, right = horizontal_limits(screen, sprite_bounds)
    ratio = (anchor.x - left) / (right - left) if right > left else 0.0
    return SavedPosition(screen.screen_id, min(1.0, max(0.0, ratio)))


def restore_position(saved: SavedPosition | None, screens: Sequence[ScreenInfo],
                     sprite_bounds: Rect) -> tuple[ScreenInfo, Point]:
    if not screens:
        raise ValueError("No screens available")
    primary = next((s for s in screens if s.is_primary), screens[0])
    screen = next((s for s in screens if saved and s.screen_id == saved.screen_id), primary)
    left, right = horizontal_limits(screen, sprite_bounds)
    if saved and screen.screen_id == saved.screen_id:
        x = left + min(1.0, max(0.0, saved.horizontal_ratio)) * (right - left)
    else:
        x = max(left, right - 24)
    return screen, Point(x, screen.work_area.bottom)


def screen_at(point: Point, screens: Sequence[ScreenInfo]) -> ScreenInfo | None:
    for screen in screens:
        area = screen.geometry or screen.work_area
        if area.left <= point.x < area.right and area.top <= point.y < area.bottom:
            return screen
    return None
