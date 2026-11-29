"""Windows Qt Widgets desktop pet. Run: python main.py"""

from __future__ import annotations

import sys
from time import monotonic

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QBitmap, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from pet_art import Frame, SIZE, get_frame
from pet_core import PetController, PetMode, PetState, Point, Rect
from windows_adapter import WindowAdapter


def _work_area() -> Rect:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        raise RuntimeError("No display is available")
    area = screen.availableGeometry()
    return Rect(area.x(), area.y(), area.x() + area.width(), area.y() + area.height())


class PetWindow(QWidget):
    POINTER_ID = 0  # Qt mouse stream (single pointer in V0.1)

    def __init__(self, controller: PetController) -> None:
        super().__init__()
        self.controller = controller
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFixedSize(*SIZE)
        self.frame: Frame = get_frame(PetState.IDLE, 0)
        self._quitting = False
        self.controller.initialize_pet(_work_area())
        self.windows = WindowAdapter(int(self.winId()), self.controller.work_area)
        self._candidate_windows = []
        self._next_candidate_ms = 0.0
        self._next_support_ms = 0.0
        QGuiApplication.primaryScreen().availableGeometryChanged.connect(self._work_area_changed)

        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self._render()
        self.timer.start()

    def _work_area_changed(self, _area: QRect) -> None:
        area = _work_area()
        self.windows.work_area = area
        self.controller.set_work_area(area)
        self._next_support_ms = 0
        self._next_candidate_ms = 0
        self._render()

    def _tick(self) -> None:
        now = monotonic() * 1000
        if self.controller.window_support is not None and now >= self._next_support_ms:
            support = self.controller.window_support
            self.controller.update_window_support(self.windows.read_window(support.window_id))
            self._next_support_ms = now + self.controller.config.support_refresh_ms
        if self.controller.state == PetState.FALLING and self.controller.fall_can_land_on_window:
            if now >= self._next_candidate_ms:
                self._candidate_windows = self.windows.list_candidate_windows(self.controller.work_area)
                self._next_candidate_ms = now + self.controller.config.candidate_refresh_ms
        else:
            self._candidate_windows = []
        cursor = QCursor.pos()
        self.controller.tick(now, Point(cursor.x(), cursor.y()), self._candidate_windows,
                             self.windows.read_window)
        self._render()

    def _render(self) -> None:
        self.frame = get_frame(self.controller.state, self.controller.state_elapsed_ms,
                               self.controller.facing, self.controller.look_direction)
        anchor = self.frame.anchor_in_frame
        pos = QPoint(round(self.controller.anchor.x - anchor.x()),
                     round(self.controller.anchor.y - anchor.y()))
        if self.pos() != pos:
            self.move(pos)
        # The one-bit silhouette is also the native window's hit region on Windows.
        # Transparent pixels are outside the window and the underlying app receives
        # the original mouse press, with no simulated forwarding.
        self.setMask(QBitmap.fromImage(self.frame.image.createAlphaMask()))
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawImage(0, 0, self.frame.image)

    @staticmethod
    def _point(event) -> Point:
        p = event.globalPosition()
        return Point(p.x(), p.y())

    def hit_test(self, screen_point: Point) -> bool:
        x = round(screen_point.x - self.x())
        y = round(screen_point.y - self.y())
        if not (0 <= x < self.frame.image.width() and 0 <= y < self.frame.image.height()):
            return False
        return self.frame.image.pixelColor(x, y).alpha() >= 128

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            point = self._point(event)
            if self.controller.on_pointer_down(self.POINTER_ID, 1, point, self.hit_test(point)):
                self.grabMouse()
                event.accept()
                return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        if self.controller.press is not None:
            self.controller.on_pointer_move(self.POINTER_ID, self._point(event))
            self._render()
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.controller.press is not None:
            point = self._point(event)
            self.controller.on_pointer_up(self.POINTER_ID, point, self.hit_test(point))
            if self.controller.state == PetState.FALLING and self.controller.fall_can_land_on_window:
                self._candidate_windows = self.windows.list_candidate_windows(self.controller.work_area)
                self._next_candidate_ms = monotonic() * 1000 + self.controller.config.candidate_refresh_ms
            self.releaseMouse()
            self._render()
            event.accept()
        else:
            event.ignore()

    def event(self, event) -> bool:
        if event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.WindowDeactivate):
            if hasattr(self, "controller") and self.controller.press is not None:
                self.controller.cancel_pointer(self.POINTER_ID)
                self._render()
        return super().event(event)

    def set_visible(self, visible: bool) -> None:
        if self.controller.press is not None:
            self.controller.cancel_pointer(self.POINTER_ID)
            self.releaseMouse()
        self.controller.set_visible(visible, _work_area())
        self.windows.work_area = self.controller.work_area
        self._candidate_windows = []
        if visible:
            self._render()
            self.show()
            self.timer.start()
        else:
            self.timer.stop()
            self.hide()

    def quit(self) -> None:
        self._quitting = True
        self.timer.stop()
        if self.controller.press is not None:
            self.controller.cancel_pointer(self.POINTER_ID)
            self.releaseMouse()
        self.close()


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("小彗星桌宠")
    controller = PetController()
    window = PetWindow(controller)

    tray = QSystemTrayIcon()
    icon_image = get_frame(PetState.IDLE, 0).image
    tray.setIcon(QIcon(QPixmap.fromImage(icon_image)))
    tray.setToolTip("小彗星桌宠")
    menu = QMenu()
    mode_group = QActionGroup(menu)
    mode_group.setExclusive(True)
    roam_action = QAction("自由活动", menu)
    stay_action = QAction("原地待着", menu)
    for action in (roam_action, stay_action):
        action.setCheckable(True)
        mode_group.addAction(action)
        menu.addAction(action)
    roam_action.setChecked(True)
    roam_action.triggered.connect(lambda: (controller.set_mode(PetMode.ROAM), window._render()))
    stay_action.triggered.connect(lambda: (controller.set_mode(PetMode.STAY), window._render()))
    menu.addSeparator()
    show_action = QAction("显示角色", menu)
    hide_action = QAction("隐藏角色", menu)
    quit_action = QAction("退出", menu)
    show_action.triggered.connect(lambda: window.set_visible(True))
    hide_action.triggered.connect(lambda: window.set_visible(False))

    def quit_app() -> None:
        window.quit()
        tray.hide()
        app.quit()

    quit_action.triggered.connect(quit_app)
    menu.addAction(show_action)
    menu.addAction(hide_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: window.set_visible(True)
                   if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
    tray.show()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
