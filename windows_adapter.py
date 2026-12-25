"""Read-only Win32 window sampling; returns Qt logical screen coordinates."""

from __future__ import annotations

import ctypes
import os
import sys
from ctypes import wintypes

from PySide6.QtGui import QGuiApplication

from pet_core import Rect, WindowId, WindowSnapshot
from screen_utils import ScreenInfo
from fullscreen import ForegroundWindowSnapshot, is_fullscreen_on


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


class WindowAdapter:
    def __init__(self, own_hwnd: int, work_area: Rect,
                 screen_info: ScreenInfo | None = None) -> None:
        self.own_hwnd = own_hwnd
        self.work_area = work_area
        self.screen_info = screen_info
        self.available = sys.platform == "win32"
        if not self.available:
            return
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)
        self.user32.IsWindow.argtypes = [wintypes.HWND]
        self.user32.GetForegroundWindow.argtypes = []
        self.user32.GetForegroundWindow.restype = wintypes.HWND
        self.user32.IsWindowVisible.argtypes = [wintypes.HWND]
        self.user32.IsIconic.argtypes = [wintypes.HWND]
        self.user32.IsZoomed.argtypes = [wintypes.HWND]
        self.user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        self.user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
        self.user32.GetWindowLongW.restype = wintypes.LONG
        self.dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                                       ctypes.c_void_p, wintypes.DWORD]
        self.dwmapi.DwmGetWindowAttribute.restype = wintypes.LONG
        self._callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self.user32.EnumWindows.argtypes = [self._callback_type, wintypes.LPARAM]
        self.user32.EnumWindows.restype = wintypes.BOOL

    def _logical_bounds(self, physical: RECT) -> Rect:
        info = self.screen_info
        if info is None:
            screen = QGuiApplication.primaryScreen()
            geometry = screen.geometry()
            origin_x, origin_y = geometry.x(), geometry.y()
            logical_x, logical_y = origin_x, origin_y
            scale = screen.devicePixelRatio()
        else:
            origin_x, origin_y = info.physical_origin.x, info.physical_origin.y
            logical_x, logical_y = info.logical_origin.x, info.logical_origin.y
            scale = info.scale
        return Rect(logical_x + (physical.left - origin_x) / scale,
                    logical_y + (physical.top - origin_y) / scale,
                    logical_x + (physical.right - origin_x) / scale,
                    logical_y + (physical.bottom - origin_y) / scale)

    def _read(self, hwnd: int, z_order: int) -> WindowSnapshot | None:
        if (hwnd == self.own_hwnd or not self.user32.IsWindow(hwnd) or
                not self.user32.IsWindowVisible(hwnd) or self.user32.IsIconic(hwnd) or
                self.user32.IsZoomed(hwnd) or not self.user32.GetWindowTextLengthW(hwnd)):
            return None
        exstyle = self.user32.GetWindowLongW(hwnd, -20)
        style = self.user32.GetWindowLongW(hwnd, -16)
        if exstyle & 0x80 or style & 0x00C00000 != 0x00C00000:  # tool / no caption
            return None
        name = ctypes.create_unicode_buffer(128)
        self.user32.GetClassNameW(hwnd, name, len(name))
        if name.value in {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman",
                          "WorkerW", "#32768"}:
            return None
        cloaked = wintypes.DWORD()
        if self.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked),
                                              ctypes.sizeof(cloaked)) == 0 and cloaked.value:
            return None
        physical = RECT()
        if self.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(physical),
                                              ctypes.sizeof(physical)) != 0:
            return None
        bounds = self._logical_bounds(physical)
        if (bounds.right <= bounds.left or bounds.bottom <= bounds.top or
                bounds.right <= self.work_area.left or bounds.left >= self.work_area.right or
                bounds.bottom <= self.work_area.top or bounds.top >= self.work_area.bottom):
            return None
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == os.getpid():
            return None
        return WindowSnapshot(WindowId(hwnd, pid.value), bounds, z_order)

    def list_candidate_windows(self, work_area: Rect) -> list[WindowSnapshot]:
        self.work_area = work_area
        if not self.available:
            return []
        found: list[WindowSnapshot] = []
        order = 0

        def visit(hwnd, _lparam):
            nonlocal order
            try:
                snapshot = self._read(hwnd, order)
                if snapshot is not None:
                    found.append(snapshot)
                order += 1
            except (OSError, ValueError):
                pass
            return True

        callback = self._callback_type(visit)
        self.user32.EnumWindows(callback, 0)
        return found

    def read_window(self, window_id: WindowId) -> WindowSnapshot | None:
        if not self.available:
            return None
        try:
            snapshot = self._read(window_id.hwnd, 0)
            return snapshot if snapshot is not None and snapshot.window_id == window_id else None
        except (OSError, ValueError):
            return None

    def read_foreground_window(self, screen: ScreenInfo) -> ForegroundWindowSnapshot | None:
        try:
            return self._read_foreground_window(screen)
        except (OSError, ValueError):
            return None

    def _read_foreground_window(self, screen: ScreenInfo) -> ForegroundWindowSnapshot | None:
        if not self.available:
            return None
        hwnd = self.user32.GetForegroundWindow()
        if not hwnd or not self.user32.IsWindow(hwnd):
            return None
        pid = wintypes.DWORD()
        self.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        identifier = WindowId(hwnd, pid.value)
        name = ctypes.create_unicode_buffer(128)
        self.user32.GetClassNameW(hwnd, name, len(name))
        excluded = (pid.value == os.getpid() or hwnd == self.own_hwnd or
                    name.value in {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman",
                                   "WorkerW", "#32768"} or
                    not self.user32.IsWindowVisible(hwnd) or self.user32.IsIconic(hwnd))
        if excluded:
            return ForegroundWindowSnapshot(identifier, Rect(0, 0, 0, 0), excluded=True)
        physical = RECT()
        if self.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(physical),
                                             ctypes.sizeof(physical)) != 0:
            return None
        # Use the target screen mapping; candidate-window filtering is deliberately
        # separate so captionless full-screen windows can participate here.
        previous = self.screen_info
        try:
            self.screen_info = screen
            bounds = self._logical_bounds(physical)
        finally:
            self.screen_info = previous
        if bounds.right <= bounds.left or bounds.bottom <= bounds.top:
            return None
        style = self.user32.GetWindowLongW(hwnd, -16)
        return ForegroundWindowSnapshot(identifier, bounds, bool(self.user32.IsZoomed(hwnd)),
                                         style & 0x00C00000 == 0x00C00000)
