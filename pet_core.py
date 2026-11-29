"""Qt-independent interaction and motion rules, in screen logical pixels."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import hypot
from random import Random
from typing import Callable, Sequence


@dataclass(frozen=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True)
class Rect:
    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class WindowId:
    hwnd: int
    process_id: int


@dataclass(frozen=True)
class WindowSnapshot:
    window_id: WindowId
    bounds: Rect
    z_order: int


@dataclass
class WindowSupport:
    window_id: WindowId
    offset_x: float
    bounds: Rect


class PetState(str, Enum):
    IDLE = "idle"
    REACTING = "reacting"
    DRAGGING = "dragging"
    FALLING = "falling"
    LANDING = "landing"
    WALKING = "walking"
    SITTING = "sitting"
    STRETCHING = "stretching"
    NAPPING = "napping"


class PetMode(str, Enum):
    ROAM = "roam"
    STAY = "stay"


@dataclass(frozen=True)
class Config:
    spawn_right_margin_px: float = 24
    drag_threshold_px: float = 6
    gravity_px_per_sec2: float = 1800
    max_fall_speed_px_per_sec: float = 1200
    max_step_ms: float = 50
    reacting_ms: float = 400
    landing_ms: float = 200
    idle_before_walk_ms: tuple[float, float] = (4000, 8000)
    walk_speed_px_per_sec: float = 50
    walk_distance_px: tuple[float, float] = (90, 240)
    sit_duration_ms: tuple[float, float] = (2000, 4000)
    stretch_duration_ms: float = 750
    nap_duration_ms: float = 4000
    look_enter_radius_px: float = 110
    look_exit_radius_px: float = 140
    ledge_margin_px: float = 12
    candidate_refresh_ms: float = 50
    support_refresh_ms: float = 33


@dataclass
class Press:
    pointer_id: int
    start_point: Point
    grab_offset: Point | None
    can_react: bool


class PetController:
    def __init__(self, config: Config = Config(), rng: Random | None = None) -> None:
        self.config = config
        self.rng = rng if rng is not None else Random()
        self.work_area = Rect(0, 0, 1920, 1080)
        self.sprite_bounds = Rect(-76, -171, 76, 0)
        self.anchor = Point(0, 0)
        self.state = PetState.IDLE
        self.state_elapsed_ms = 0.0
        self.velocity_y = 0.0
        self.press: Press | None = None
        self.last_tick_ms: float | None = None
        self.visible = True
        self.mode = PetMode.ROAM
        self.next_walk_delay_ms: float | None = None
        self.walk_target_x: float | None = None
        self.sit_duration_ms: float | None = None
        self.next_rest_action = PetState.STRETCHING
        self.facing = 1
        self.look_direction = 0
        self.window_support: WindowSupport | None = None
        self.fall_can_land_on_window = False

    def initialize_pet(self, work_area: Rect) -> None:
        self.work_area = work_area
        self.window_support = None
        self.anchor = self._clamp(Point(
            work_area.right - self.config.spawn_right_margin_px - self.sprite_bounds.right,
            work_area.bottom,
        ))
        self.press = None
        self.last_tick_ms = None
        self.set_state(PetState.IDLE)

    def _clamp(self, point: Point) -> Point:
        x_min = self.work_area.left - self.sprite_bounds.left
        x_max = self.work_area.right - self.sprite_bounds.right
        y_min = self.work_area.top - self.sprite_bounds.top
        return Point(min(max(point.x, x_min), max(x_min, x_max)),
                     min(max(point.y, y_min), self.work_area.bottom))

    def set_state(self, next_state: PetState) -> None:
        self.state = next_state
        self.state_elapsed_ms = 0.0
        if next_state != PetState.WALKING:
            self.walk_target_x = None
        if next_state == PetState.IDLE:
            self.next_walk_delay_ms = (self.rng.uniform(*self.config.idle_before_walk_ms)
                                       if self.mode == PetMode.ROAM else None)
        elif next_state == PetState.SITTING:
            self.sit_duration_ms = self.rng.uniform(*self.config.sit_duration_ms)
        if next_state in (PetState.STRETCHING, PetState.NAPPING):
            self.next_rest_action = (PetState.NAPPING if next_state == PetState.STRETCHING
                                     else PetState.STRETCHING)
        if next_state not in (PetState.IDLE, PetState.SITTING):
            self.look_direction = 0
        if next_state in (PetState.DRAGGING, PetState.FALLING, PetState.LANDING):
            self.velocity_y = 0.0
        if next_state != PetState.FALLING:
            self.fall_can_land_on_window = False

    def _ledge_interval(self, bounds: Rect) -> tuple[float, float] | None:
        if not (self.work_area.top - self.sprite_bounds.top <= bounds.top < self.work_area.bottom):
            return None
        left = max(bounds.left + self.config.ledge_margin_px,
                   self.work_area.left - self.sprite_bounds.left)
        right = min(bounds.right - self.config.ledge_margin_px,
                    self.work_area.right - self.sprite_bounds.right)
        return (left, right) if left <= right else None

    def select_window_landing(self, previous_y: float, next_y: float, x: float,
                              windows: Sequence[WindowSnapshot]) -> WindowSnapshot | None:
        eligible = []
        for window in windows:
            interval = self._ledge_interval(window.bounds)
            if interval and interval[0] <= x <= interval[1] and previous_y <= window.bounds.top <= next_y:
                eligible.append(window)
        return min(eligible, key=lambda w: (w.bounds.top, w.z_order), default=None)

    def update_window_support(self, window: WindowSnapshot | None) -> None:
        support = self.window_support
        if support is None:
            return
        interval = (self._ledge_interval(window.bounds) if window is not None and
                    window.window_id == support.window_id else None)
        if interval is None:
            self.window_support = None
            self.fall_can_land_on_window = False
            self.set_state(PetState.FALLING if self.anchor.y < self.work_area.bottom else PetState.LANDING)
            return
        x = min(max(window.bounds.left + support.offset_x, interval[0]), interval[1])
        self.anchor = Point(x, window.bounds.top)
        support.bounds = window.bounds
        support.offset_x = x - window.bounds.left

    def set_work_area(self, work_area: Rect) -> None:
        was_grounded = self.window_support is None and self.anchor.y >= self.work_area.bottom
        self.work_area = work_area
        if self.window_support is not None:
            support = self.window_support
            self.update_window_support(WindowSnapshot(support.window_id, support.bounds, 0))
        elif was_grounded and self.state != PetState.DRAGGING:
            self.anchor = self._clamp(Point(self.anchor.x, work_area.bottom))
        else:
            self.anchor = self._clamp(self.anchor)
        if self.state == PetState.WALKING:
            self.set_state(PetState.IDLE)

    def on_pointer_down(self, pointer_id: int, button: int, point: Point, hit: bool) -> bool:
        if button != 1 or not hit or self.press is not None or not self.visible:
            return False
        self.press = Press(pointer_id, point, None,
                           self.state in (PetState.IDLE, PetState.WALKING,
                                          PetState.SITTING, PetState.STRETCHING,
                                          PetState.NAPPING))
        return True

    def on_pointer_move(self, pointer_id: int, point: Point) -> None:
        press = self.press
        if press is None or press.pointer_id != pointer_id:
            return
        if self.state != PetState.DRAGGING:
            if hypot(point.x - press.start_point.x, point.y - press.start_point.y) < self.config.drag_threshold_px:
                return
            # Keep the current anchor under the same grab point, even during a fall.
            press.grab_offset = Point(self.anchor.x - point.x, self.anchor.y - point.y)
            self.window_support = None
            self.set_state(PetState.DRAGGING)
        assert press.grab_offset is not None
        self.anchor = self._clamp(Point(point.x + press.grab_offset.x,
                                        point.y + press.grab_offset.y))

    def _finish_drag(self, allow_window: bool = False) -> None:
        if self.anchor.y >= self.work_area.bottom:
            self.anchor = Point(self.anchor.x, self.work_area.bottom)
            self.set_state(PetState.LANDING)
        else:
            self.set_state(PetState.FALLING)
            self.fall_can_land_on_window = allow_window

    def on_pointer_up(self, pointer_id: int, point: Point, hit: bool = True) -> None:
        press = self.press
        if press is None or press.pointer_id != pointer_id:
            return
        self.on_pointer_move(pointer_id, point)
        self.press = None
        if self.state == PetState.DRAGGING:
            self._finish_drag(allow_window=True)
        elif press.can_react and hit:
            self.set_state(PetState.REACTING)

    def cancel_pointer(self, pointer_id: int) -> None:
        if self.press is None or self.press.pointer_id != pointer_id:
            return
        self.press = None
        if self.state == PetState.DRAGGING:
            self._finish_drag()

    def update_fall(self, dt_seconds: float,
                    windows: Sequence[WindowSnapshot] = (),
                    validate_window: Callable[[WindowId], WindowSnapshot | None] | None = None) -> None:
        self.velocity_y = min(self.config.max_fall_speed_px_per_sec,
                              self.velocity_y + self.config.gravity_px_per_sec2 * dt_seconds)
        y = self.anchor.y + self.velocity_y * dt_seconds
        target = (self.select_window_landing(self.anchor.y, y, self.anchor.x, windows)
                  if self.fall_can_land_on_window else None)
        if target is not None:
            confirmed = validate_window(target.window_id) if validate_window else target
            interval = (self._ledge_interval(confirmed.bounds) if confirmed is not None and
                        confirmed.window_id == target.window_id else None)
            if interval and interval[0] <= self.anchor.x <= interval[1] and self.anchor.y <= confirmed.bounds.top <= y:
                self.anchor = Point(self.anchor.x, confirmed.bounds.top)
                self.window_support = WindowSupport(confirmed.window_id,
                                                    self.anchor.x - confirmed.bounds.left,
                                                    confirmed.bounds)
                self.set_state(PetState.LANDING)
                return
        if y >= self.work_area.bottom:
            self.anchor = Point(self.anchor.x, self.work_area.bottom)
            self.set_state(PetState.LANDING)
        else:
            self.anchor = Point(self.anchor.x, y)

    def set_mode(self, mode: PetMode) -> None:
        if self.mode == mode:
            return
        self.mode = mode
        self.look_direction = 0
        self.next_walk_delay_ms = None
        if self.window_support is not None:
            return
        if self.state in (PetState.WALKING, PetState.SITTING,
                          PetState.STRETCHING, PetState.NAPPING):
            self.set_state(PetState.IDLE)
        elif self.state == PetState.IDLE:
            self.set_state(PetState.IDLE)

    def start_walk(self) -> None:
        if self.mode != PetMode.ROAM or self.press is not None or self.state != PetState.IDLE:
            return
        left = self.work_area.left - self.sprite_bounds.left
        right = self.work_area.right - self.sprite_bounds.right
        x = self.anchor.x
        distance = self.rng.uniform(*self.config.walk_distance_px)
        room_left, room_right = max(0, x - left), max(0, right - x)
        if max(room_left, room_right) < 1:
            self.set_state(PetState.IDLE)
            return
        if room_left >= distance and room_right >= distance:
            direction = self.rng.choice((-1, 1))
        else:
            direction = -1 if room_left >= room_right else 1
        self.facing = direction
        self.walk_target_x = x + direction * min(distance, room_left if direction < 0 else room_right)
        self.set_state(PetState.WALKING)

    def update_walk(self, dt_seconds: float) -> None:
        if self.walk_target_x is None:
            self.set_state(PetState.IDLE)
            return
        step = self.facing * self.config.walk_speed_px_per_sec * dt_seconds
        next_x = self.anchor.x + step
        reached = next_x >= self.walk_target_x if self.facing > 0 else next_x <= self.walk_target_x
        self.anchor = self._clamp(Point(self.walk_target_x if reached else next_x,
                                        self.work_area.bottom))
        if reached or self.anchor.x == self.work_area.left - self.sprite_bounds.left or self.anchor.x == self.work_area.right - self.sprite_bounds.right:
            self.set_state(PetState.SITTING)

    def _update_look(self, cursor: Point | None) -> None:
        if (self.mode != PetMode.ROAM or self.press is not None or
                self.state not in (PetState.IDLE, PetState.SITTING) or cursor is None):
            self.look_direction = 0
            return
        center_x = self.anchor.x + (self.sprite_bounds.left + self.sprite_bounds.right) / 2
        center_y = self.anchor.y + (self.sprite_bounds.top + self.sprite_bounds.bottom) / 2
        distance = hypot(cursor.x - center_x, cursor.y - center_y)
        radius = (self.config.look_exit_radius_px if self.look_direction
                  else self.config.look_enter_radius_px)
        if distance > radius:
            self.look_direction = 0
        else:
            self.look_direction = -1 if cursor.x < center_x else 1

    def tick(self, now_ms: float, cursor: Point | None = None,
             windows: Sequence[WindowSnapshot] = (),
             validate_window: Callable[[WindowId], WindowSnapshot | None] | None = None) -> None:
        if not self.visible:
            self.last_tick_ms = None
            return
        if self.last_tick_ms is None:
            self.last_tick_ms = now_ms
            return
        dt_ms = max(0.0, min(now_ms - self.last_tick_ms, self.config.max_step_ms))
        self.last_tick_ms = now_ms
        if self.press is not None and self.state in (PetState.IDLE, PetState.WALKING,
                                                     PetState.SITTING, PetState.STRETCHING,
                                                     PetState.NAPPING):
            self._update_look(cursor)
            return
        if self.state == PetState.FALLING:
            self.update_fall(dt_ms / 1000, windows, validate_window)
        else:
            self.state_elapsed_ms += dt_ms
            if self.state == PetState.REACTING and self.state_elapsed_ms >= self.config.reacting_ms:
                self.set_state(PetState.SITTING if self.window_support else PetState.IDLE)
            elif self.state == PetState.LANDING and self.state_elapsed_ms >= self.config.landing_ms:
                self.set_state(PetState.SITTING if self.window_support else PetState.IDLE)
            elif self.state == PetState.IDLE and self.mode == PetMode.ROAM and self.next_walk_delay_ms is not None and self.state_elapsed_ms >= self.next_walk_delay_ms:
                self.start_walk()
            elif self.state == PetState.WALKING:
                self.update_walk(dt_ms / 1000)
            elif self.state == PetState.SITTING and self.window_support is None and self.sit_duration_ms is not None and self.state_elapsed_ms >= self.sit_duration_ms:
                self.set_state(self.next_rest_action)
            elif self.state == PetState.STRETCHING and self.state_elapsed_ms >= self.config.stretch_duration_ms:
                self.set_state(PetState.IDLE)
            elif self.state == PetState.NAPPING and self.state_elapsed_ms >= self.config.nap_duration_ms:
                self.set_state(PetState.IDLE)
        self._update_look(cursor)

    def set_visible(self, visible: bool, work_area: Rect | None = None) -> None:
        if self.press is not None:
            self.cancel_pointer(self.press.pointer_id)
        self.visible = visible
        self.window_support = None
        self.fall_can_land_on_window = False
        self.last_tick_ms = None
        if work_area is not None:
            self.work_area = work_area
        if not visible:
            self.anchor = Point(self.anchor.x, self.work_area.bottom)
        self.anchor = self._clamp(self.anchor)
        self.set_state(PetState.IDLE)
