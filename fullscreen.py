"""Foreground geometry and visibility decisions independent of Qt/Win32."""

from dataclasses import dataclass

from pet_core import Config, Rect, WindowId
from screen_utils import ScreenInfo


@dataclass(frozen=True)
class ForegroundWindowSnapshot:
    window_id: WindowId
    bounds: Rect
    maximized: bool = False
    has_caption: bool = False
    excluded: bool = False


def is_fullscreen_on(screen: ScreenInfo, window: ForegroundWindowSnapshot,
                     tolerance: float = 2) -> bool:
    if window.excluded or (window.maximized and window.has_caption):
        return False
    area = screen.geometry or screen.work_area
    bounds = window.bounds
    return (bounds.left <= area.left + tolerance and bounds.top <= area.top + tolerance and
            bounds.right >= area.right - tolerance and bounds.bottom >= area.bottom - tolerance)


class FullscreenVisibility:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.requested_visible = True
        self.fullscreen_suppressed = False
        self.nonfullscreen_samples = 0
        self.unknown_since_ms: float | None = None

    @property
    def effective_visible(self) -> bool:
        return self.requested_visible and not self.fullscreen_suppressed

    def sample(self, fullscreen: bool | None, now_ms: float, menu_open: bool = False) -> None:
        if fullscreen is None:
            if self.unknown_since_ms is None:
                self.unknown_since_ms = now_ms
            if now_ms - self.unknown_since_ms < self.config.fullscreen_unknown_timeout_ms:
                self.nonfullscreen_samples = 0
                return
            fullscreen = False
        else:
            self.unknown_since_ms = None
        if fullscreen:
            self.fullscreen_suppressed = True
            self.nonfullscreen_samples = 0
        elif menu_open:
            self.nonfullscreen_samples = 0
        else:
            self.nonfullscreen_samples += 1
            if self.nonfullscreen_samples >= self.config.fullscreen_exit_samples:
                self.fullscreen_suppressed = False
