"""Qt-independent interaction and motion rules, in screen logical pixels."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import hypot
from random import Random
from ambient import Ambient
from petting import HEAD, PettingSession, tap_pose
from typing import TYPE_CHECKING, Callable, Sequence

if TYPE_CHECKING:
    from screen_utils import ScreenInfo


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
    blockers: tuple[Rect,...] = ()

    def exposed(self,x):
        return not any(r.left<=x<r.right and r.top<=self.bounds.top<r.bottom for r in self.blockers)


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
    POUNCING = "pouncing"


@dataclass
class SnowballRound:
    phase: str
    screen_id: str | None
    ball_x: float
    roll_start_x: float
    roll_target_x: float
    direction: int
    elapsed_ms: float = 0
    phase_elapsed_ms: float = 0


class PetMode(str, Enum):
    ROAM = "roam"
    STAY = "stay"


class HitRegion(str, Enum):
    HEAD = "head"
    BODY = "body"


@dataclass(frozen=True)
class BalanceSample:
    window_id: WindowId
    bounds: Rect
    sampled_at_ms: float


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
    balance_enter_speed_px_per_sec: float = 600
    balance_exit_speed_px_per_sec: float = 120
    balance_settle_ms: float = 150
    balance_sample_max_gap_ms: float = 150
    snowball_radius_px: float = 14
    snowball_spawn_gap_px: float = 12
    snowball_roll_distance_px: float = 140
    snowball_roll_ms: float = 500
    snowball_chase_speed_px_per_sec: float = 220
    snowball_pounce_gap_px: float = 8
    snowball_pounce_ms: float = 220
    snowball_timeout_ms: float = 15000
    fullscreen_poll_ms: int = 200
    fullscreen_edge_tolerance_px: float = 2
    fullscreen_exit_samples: int = 2
    fullscreen_unknown_timeout_ms: float = 1000
    pomodoro_refresh_ms: int = 250
    focus_celebration_ms: int = 700
    stretch_ms: int = 1800
    yawn_ms: int = 2600
    ambient_enabled: bool = True


@dataclass
class Press:
    pointer_id: int
    start_point: Point
    grab_offset: Point | None
    can_react: bool
    region: HitRegion | None = None
    start_zone: str = "body"
    started_ms: float = 0
    gesture: str = "pending"
    eligible: bool = False
    session: PettingSession | None = None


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
        self.release_pose=None
        self.tap_zone='body'
        self.ambient=Ambient(self.rng)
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
        self.size_percent = 100
        self.active_screen_id: str | None = None
        self.screens: list[ScreenInfo] = []
        self.reaction_region: HitRegion | None = None
        self.reaction_from_sitting = False
        self.balance_sample: BalanceSample | None = None
        self.balancing = False
        self.balance_started_ms: float | None = None
        self.balance_quiet_since_ms: float | None = None
        self.snowball_round: SnowballRound | None = None
        self.focus_active = False
        self.break_action = None
        self.break_action_elapsed_ms = 0
        self.celebration_ms = None

    def try_start_break_action(self, phase: str) -> bool:
        action = {"short_break": "stretch", "long_break": "yawn"}.get(phase)
        if not action or self.focus_active or self.break_action:
            return False
        self.celebration_ms = None
        if (not self.visible or self.press or self.snowball_round or self.balancing
                or self.state not in (PetState.IDLE, PetState.SITTING)):
            return False
        self.look_direction = 0
        self.break_action = action
        self.break_action_elapsed_ms = 0
        return True

    @property
    def break_progress(self):
        duration = self.config.stretch_ms if self.break_action == "stretch" else self.config.yawn_ms
        return min(1, self.break_action_elapsed_ms / duration)

    def tick_break_action(self, dt_ms):
        if not self.break_action:
            return
        self.break_action_elapsed_ms += dt_ms
        if self.break_progress >= 1:
            self.cancel_break_action()

    def cancel_break_action(self):
        if self.break_action:
            self.break_action = None
            self.break_action_elapsed_ms = 0
            if not self.window_support and self.state in (PetState.IDLE, PetState.SITTING):
                self.set_state(PetState.IDLE)

    def set_focus_active(self, active: bool) -> None:
        if active == self.focus_active:
            return
        self.focus_active = active
        if active:
            self.ambient.clear()
        self.look_direction = 0
        if active:
            self.cancel_snowball_round()
        if not self.window_support and self.state in (
                PetState.WALKING, PetState.SITTING, PetState.STRETCHING,
                PetState.NAPPING, PetState.IDLE):
            self.set_state(PetState.IDLE)

    def play_focus_celebration(self) -> bool:
        if (not self.visible or self.press or self.snowball_round or self.balancing
                or self.state not in (PetState.IDLE, PetState.SITTING)):
            return False
        self.celebration_ms = 0
        return True

    def can_start_snowball_round(self) -> bool:
        return (self.visible and not self.focus_active and self.snowball_round is None and self.press is None and
                self.window_support is None and self.anchor.y == self.work_area.bottom and
                self.state in (PetState.IDLE, PetState.WALKING, PetState.SITTING,
                               PetState.STRETCHING, PetState.NAPPING))

    def start_snowball_round(self) -> bool:
        if not self.can_start_snowball_round():
            return False
        radius = self.config.snowball_radius_px
        gap = self.config.snowball_spawn_gap_px
        right = self.anchor.x + self.sprite_bounds.right + gap + radius
        left = self.anchor.x + self.sprite_bounds.left - gap - radius
        options = []
        if right <= self.work_area.right - radius:
            options.append((self.work_area.right - radius - right, 1, right))
        if left >= self.work_area.left + radius:
            options.append((left - self.work_area.left - radius, -1, left))
        if not options:
            self.set_state(PetState.IDLE)
            return False
        _, direction, ball_x = max(options)
        self.set_state(PetState.IDLE)
        self.snowball_round = SnowballRound("ready", self.active_screen_id, ball_x,
                                             ball_x, ball_x, direction)
        return True

    def click_snowball(self) -> None:
        game = self.snowball_round
        if game is None or game.phase != "ready" or self.press is not None:
            return
        radius = self.config.snowball_radius_px
        game.phase = "chasing"
        game.phase_elapsed_ms = 0
        game.roll_start_x = game.ball_x
        game.roll_target_x = min(max(game.ball_x + game.direction * self.config.snowball_roll_distance_px,
                                     self.work_area.left + radius), self.work_area.right - radius)
        self.facing = game.direction
        self.set_state(PetState.WALKING)

    def cancel_snowball_round(self) -> None:
        if self.snowball_round is None:
            return
        self.snowball_round = None
        if self.state in (PetState.IDLE, PetState.WALKING, PetState.POUNCING):
            self.set_state(PetState.IDLE)

    def tick_snowball(self, dt_ms: float) -> None:
        game = self.snowball_round
        if game is None or self.press is not None:
            return
        game.elapsed_ms += dt_ms
        game.phase_elapsed_ms += dt_ms
        if game.elapsed_ms >= self.config.snowball_timeout_ms:
            self.cancel_snowball_round()
            return
        if game.phase == "chasing":
            progress = min(1, game.phase_elapsed_ms / self.config.snowball_roll_ms)
            game.ball_x = game.roll_start_x + (game.roll_target_x - game.roll_start_x) * progress
            radius = self.config.snowball_radius_px
            edge = self.sprite_bounds.right if game.direction > 0 else self.sprite_bounds.left
            target = game.ball_x - game.direction * (radius + self.config.snowball_pounce_gap_px) - edge
            delta = target - self.anchor.x
            step = self.config.snowball_chase_speed_px_per_sec * dt_ms / 1000
            if delta * game.direction > 0:
                self.anchor = self._clamp(Point(self.anchor.x + game.direction * min(abs(delta), step),
                                                self.work_area.bottom))
            self.state_elapsed_ms += dt_ms
            distance = (game.ball_x - self.anchor.x - edge) * game.direction - radius
            if distance <= self.config.snowball_pounce_gap_px + 0.001:
                game.phase = "pouncing"
                game.phase_elapsed_ms = 0
                self.set_state(PetState.POUNCING)
        elif game.phase == "pouncing":
            self.state_elapsed_ms += dt_ms
            if game.phase_elapsed_ms >= self.config.snowball_pounce_ms:
                self.cancel_snowball_round()
        else:
            self.state_elapsed_ms += dt_ms

    def initialize_pet(self, work_area: Rect) -> None:
        self.clear_balance()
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
        self.break_action = None
        self.break_action_elapsed_ms = 0
        self.celebration_ms = None
        self.ambient.cancel()
        self.state = next_state
        self.state_elapsed_ms = 0.0
        if next_state != PetState.REACTING:
            self.reaction_region = None
            self.reaction_from_sitting = False
        if next_state != PetState.SITTING:
            self.clear_balance()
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
        left = max(bounds.left + self.config.ledge_margin_px - self.sprite_bounds.left,
                   self.work_area.left - self.sprite_bounds.left)
        right = min(bounds.right - self.config.ledge_margin_px - self.sprite_bounds.right,
                    self.work_area.right - self.sprite_bounds.right)
        return (left, right) if left <= right else None

    def select_window_landing(self, previous_y: float, next_y: float, x: float,
                              windows: Sequence[WindowSnapshot]) -> WindowSnapshot | None:
        eligible = []
        for window in windows:
            interval = self._ledge_interval(window.bounds)
            if interval and window.exposed(x) and interval[0] <= x <= interval[1] and previous_y <= window.bounds.top <= next_y:
                eligible.append(window)
        return min(eligible, key=lambda w: (w.bounds.top, w.z_order), default=None)

    def clear_balance(self) -> None:
        self.balance_sample = None
        self.balancing = False
        self.balance_started_ms = None
        self.balance_quiet_since_ms = None

    def _sample_balance(self, window: WindowSnapshot, sampled_at_ms: float) -> None:
        previous = self.balance_sample
        sample = BalanceSample(window.window_id, window.bounds, sampled_at_ms)
        if self.state != PetState.SITTING or self.press is not None:
            self.clear_balance()
            return
        dt = sampled_at_ms - previous.sampled_at_ms if previous else 0
        same_size = (previous is not None and
                     abs((window.bounds.right - window.bounds.left) -
                         (previous.bounds.right - previous.bounds.left)) < 0.01 and
                     abs((window.bounds.bottom - window.bounds.top) -
                         (previous.bounds.bottom - previous.bounds.top)) < 0.01)
        if (previous is None or previous.window_id != window.window_id or not same_size or
                not 0 < dt <= self.config.balance_sample_max_gap_ms):
            self.clear_balance()
            self.balance_sample = sample
            return
        speed = hypot(window.bounds.left - previous.bounds.left,
                      window.bounds.top - previous.bounds.top) * 1000 / dt
        self.balance_sample = sample
        if not self.balancing:
            if speed >= self.config.balance_enter_speed_px_per_sec:
                self.balancing = True
                self.cancel_break_action()
                self.celebration_ms = None
                self.balance_started_ms = sampled_at_ms
        elif speed <= self.config.balance_exit_speed_px_per_sec:
            if self.balance_quiet_since_ms is None:
                self.balance_quiet_since_ms = sampled_at_ms
            if sampled_at_ms - self.balance_quiet_since_ms >= self.config.balance_settle_ms:
                self.balancing = False
                self.balance_started_ms = None
                self.balance_quiet_since_ms = None
        else:
            self.balance_quiet_since_ms = None

    def update_window_support(self, window: WindowSnapshot | None, *,
                              sampled_at_ms: float | None = None) -> None:
        support = self.window_support
        if support is None:
            self.clear_balance()
            return
        interval = (self._ledge_interval(window.bounds) if window is not None and
                    window.window_id == support.window_id else None)
        if interval and not window.exposed(min(max(window.bounds.left+support.offset_x,interval[0]),interval[1])):
            interval=None
        if interval is None:
            self.clear_balance()
            self.abort_touch()
            self.window_support = None
            self.fall_can_land_on_window = False
            self.set_state(PetState.FALLING if self.anchor.y < self.work_area.bottom else PetState.LANDING)
            return
        x = min(max(window.bounds.left + support.offset_x, interval[0]), interval[1])
        self.anchor = Point(x, window.bounds.top)
        support.bounds = window.bounds
        support.offset_x = x - window.bounds.left
        if sampled_at_ms is not None:
            self._sample_balance(window, sampled_at_ms)

    def set_work_area(self, work_area: Rect) -> None:
        self.cancel_break_action()
        self.cancel_snowball_round()
        self.clear_balance()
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

    def set_size_percent(self, percent: int) -> None:
        if percent not in (75, 100, 125):
            raise ValueError("size_percent must be 75, 100 or 125")
        self.cancel_snowball_round()
        if percent == self.size_percent:
            return
        self.cancel_break_action()
        scale = percent / 100
        self.size_percent = percent
        self.sprite_bounds = Rect(-76 * scale, -171 * scale, 76 * scale, 0)
        if self.window_support is not None:
            support = self.window_support
            self.update_window_support(WindowSnapshot(support.window_id, support.bounds, 0))
        else:
            self.anchor = self._clamp(self.anchor)
        if self.state == PetState.WALKING:
            self.set_state(PetState.IDLE)

    def set_screens(self, screens: Sequence[ScreenInfo]) -> None:
        self.cancel_snowball_round()
        self.clear_balance()
        if not screens:
            return
        self.screens = list(screens)
        current = next((s for s in screens if s.screen_id == self.active_screen_id), None)
        if current is None:
            from screen_utils import restore_position
            current, position = restore_position(None, screens, self.sprite_bounds)
            self.press = None
            self.abort_touch()
            self.window_support = None
            self.fall_can_land_on_window = False
            self.work_area = current.work_area
            self.active_screen_id = current.screen_id
            self.anchor = position
            self.set_state(PetState.IDLE)
        else:
            self.set_work_area(current.work_area)

    def reset_position(self, screen: ScreenInfo) -> None:
        self.cancel_snowball_round()
        self.clear_balance()
        from screen_utils import restore_position
        self.press = None
        self.window_support = None
        self.fall_can_land_on_window = False
        self.active_screen_id = screen.screen_id
        self.work_area = screen.work_area
        _, self.anchor = restore_position(None, [screen], self.sprite_bounds)
        self.set_state(PetState.IDLE)

    def on_pointer_down(self, pointer_id: int, button: int, point: Point, hit: bool,
                        region: HitRegion | None = None, zone=None, now_ms=0) -> bool:
        if button != 1 or not hit or self.press is not None or not self.visible:
            return False
        self.ambient.cancel()
        self.ambient.ears=None
        eligible=(zone in HEAD and self.state in (PetState.IDLE,PetState.SITTING)
                  and not (self.balancing or self.break_action or self.snowball_round)
                  and self.celebration_ms is None)
        self.release_pose=None
        self.clear_balance()
        self.celebration_ms = None
        self.press = Press(pointer_id, point, None,
                           self.state in (PetState.IDLE, PetState.WALKING,
                                          PetState.SITTING, PetState.STRETCHING,
                                          PetState.NAPPING, PetState.POUNCING) or (zone is not None and self.state==PetState.REACTING), region or HitRegion.BODY,
                           zone or 'body',now_ms,eligible=eligible)
        return True

    def abort_touch(self):
        if self.press:
            self.cancel_pointer(self.press.pointer_id)
        self.release_pose=None

    def end_pet(self,t):
        self.release_pose=(t,self.press.session.pose(t,bool(self.window_support),self.focus_active))
        self.press.session=None
        self.press.gesture='consumed'

    def advance_gesture(self,now_ms,point=None,zone=None):
        q=self.press
        if not q:
            return
        if q.gesture=='pending' and q.eligible and now_ms-q.started_ms>=350:
            q.gesture='petting'
            q.session=PettingSession(q.start_point,q.start_zone,q.started_ms+350,self.size_percent/100)
        if q.session:
            if point is None:
                point=q.session.prev
                zone=q.session.zone if point is not None else None
            if not q.session.sample(point,zone,now_ms,self.focus_active):
                self.end_pet(now_ms)

    def touch_pose(self,t):
        if self.press and self.press.session:
            return self.press.session.pose(t,bool(self.window_support),self.focus_active)
        if self.release_pose:
            start,pose=self.release_pose
            if t-start<300:
                return pose.fade(1-max(0,t-start)/300)
            self.release_pose=None
        if self.ambient.ears is not None:
            return self.ambient.pose(t)
        if self.state==PetState.REACTING:
            return tap_pose(self.tap_zone,self.state_elapsed_ms)

    def on_pointer_move(self, pointer_id: int, point: Point,
                        screens: Sequence[ScreenInfo] | None = None, now_ms=0, zone=None):
        press = self.press
        if press is None or press.pointer_id != pointer_id:
            return
        self.advance_gesture(now_ms,point,zone)
        if press.gesture in ('petting','consumed'):
            return
        if self.state != PetState.DRAGGING:
            if hypot(point.x - press.start_point.x, point.y - press.start_point.y) < self.config.drag_threshold_px:
                return
            # Keep the current anchor under the same grab point, even during a fall.
            press.gesture='dragging'
            press.grab_offset = Point(self.anchor.x - point.x, self.anchor.y - point.y)
            self.cancel_break_action()
            self.cancel_snowball_round()
            self.window_support = None
            self.set_state(PetState.DRAGGING)
        assert press.grab_offset is not None
        if screens:
            from screen_utils import screen_at
            screen = screen_at(point, screens)
            if screen is not None and screen.screen_id != self.active_screen_id:
                self.active_screen_id = screen.screen_id
                self.work_area = screen.work_area
        self.anchor = self._clamp(Point(point.x + press.grab_offset.x,
                                        point.y + press.grab_offset.y))

    def _finish_drag(self, allow_window: bool = False) -> None:
        if self.anchor.y >= self.work_area.bottom:
            self.anchor = Point(self.anchor.x, self.work_area.bottom)
            self.set_state(PetState.LANDING)
        else:
            self.set_state(PetState.FALLING)
            self.fall_can_land_on_window = allow_window

    def on_pointer_up(self, pointer_id: int, point: Point, hit: bool = True,
                      screens: Sequence[ScreenInfo] | None = None, now_ms=0, zone=None):
        press = self.press
        if press is None or press.pointer_id != pointer_id:
            return 'cancelled'
        self.on_pointer_move(pointer_id, point, screens,now_ms,zone)
        result='cancelled'
        if press.session:
            self.end_pet(now_ms)
            result='pet'
        self.press = None
        if press.gesture=='consumed':
            return result
        if self.state == PetState.DRAGGING:
            self._finish_drag(allow_window=True)
            return 'drag'
        elif press.can_react and hit:
            self.cancel_break_action()
            self.cancel_snowball_round()
            from_sitting = self.window_support is not None
            self.set_state(PetState.REACTING)
            self.reaction_region = press.region or HitRegion.BODY
            self.reaction_from_sitting = from_sitting
            self.tap_zone=press.start_zone
            if press.start_zone in HEAD:
                self.ambient.tap(now_ms)
            return 'click'
        return 'cancelled'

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
            if interval and confirmed.exposed(self.anchor.x) and interval[0] <= self.anchor.x <= interval[1] and self.anchor.y <= confirmed.bounds.top <= y:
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
        self.cancel_snowball_round()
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
        if self.focus_active:
            return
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
        if (self.focus_active or self.mode != PetMode.ROAM or self.press is not None or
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
        if self.press:
            self.advance_gesture(now_ms)
        eligible=(self.config.ambient_enabled and self.state==PetState.SITTING and not self.window_support and self.mode==PetMode.ROAM
                  and not (self.press or self.focus_active or self.snowball_round or self.break_action
                           or self.release_pose or self.celebration_ms is not None))
        self.ambient.update(now_ms,eligible,self.state==PetState.NAPPING)
        if self.last_tick_ms is None:
            self.last_tick_ms = now_ms
            return
        dt_ms = max(0.0, min(now_ms - self.last_tick_ms, self.config.max_step_ms))
        self.last_tick_ms = now_ms
        if self.break_action:
            if not self.press:
                self.tick_break_action(dt_ms)
            return
        if self.celebration_ms is not None:
            self.celebration_ms += dt_ms
            if self.celebration_ms >= self.config.focus_celebration_ms:
                self.set_state(self.state)
            return
        if self.snowball_round is not None:
            self.tick_snowball(dt_ms)
            return
        if self.press is not None and self.state in (PetState.IDLE, PetState.WALKING,
                                                     PetState.SITTING, PetState.STRETCHING,
                                                     PetState.NAPPING):
            self._update_look(cursor)
            return
        if self.state == PetState.FALLING:
            self.update_fall(dt_ms / 1000, windows, validate_window)
        else:
            self.state_elapsed_ms += dt_ms
            if self.state == PetState.REACTING and self.state_elapsed_ms >= (450 if self.tap_zone.startswith('paw') else self.config.reacting_ms):
                self.set_state(PetState.SITTING if self.window_support else PetState.IDLE)
            elif self.state == PetState.LANDING and self.state_elapsed_ms >= self.config.landing_ms:
                self.set_state(PetState.SITTING if self.window_support else PetState.IDLE)
            elif self.state == PetState.IDLE and self.mode == PetMode.ROAM and self.next_walk_delay_ms is not None and self.state_elapsed_ms >= self.next_walk_delay_ms:
                self.start_walk()
            elif self.state == PetState.WALKING:
                self.update_walk(dt_ms / 1000)
            elif self.state == PetState.SITTING and not self.ambient.candidate and self.window_support is None and self.sit_duration_ms is not None and self.state_elapsed_ms >= self.sit_duration_ms:
                self.set_state(self.next_rest_action)
            elif self.state == PetState.STRETCHING and self.state_elapsed_ms >= self.config.stretch_duration_ms:
                self.set_state(PetState.IDLE)
            elif self.state == PetState.NAPPING and self.state_elapsed_ms >= self.config.nap_duration_ms:
                self.set_state(PetState.IDLE)
        self._update_look(cursor)

    def set_visible(self, visible: bool, work_area: Rect | None = None) -> None:
        self.cancel_snowball_round()
        self.clear_balance()
        if self.press is not None:
            self.cancel_pointer(self.press.pointer_id)
        self.release_pose=None
        self.ambient.clear()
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

    def suspend_for_fullscreen(self) -> None:
        self.ambient.clear()
        self.release_pose=None
        self.cancel_break_action()
        self.celebration_ms = None
        self.cancel_snowball_round()
        if self.press is not None:
            self.cancel_pointer(self.press.pointer_id)
        self.clear_balance()
        self.visible = False
        self.last_tick_ms = None

    def resume_from_fullscreen(self, work_area: Rect,
                               window: WindowSnapshot | None = None) -> None:
        if (self.window_support is not None and window is not None and
                self.window_support.window_id == window.window_id):
            self.window_support.bounds = window.bounds
        self.set_work_area(work_area)
        if self.window_support is not None:
            self.update_window_support(window)
        self.visible = True
        self.last_tick_ms = None
