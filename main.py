"""Qt Widgets desktop pet. Run: python main.py"""

from __future__ import annotations

import sys

from dataclasses import replace
from math import floor, hypot
from time import monotonic
if sys.platform=="darwin":
    # Python monotonic on macOS uses mach_absolute_time, which pauses in sleep.
    from time import clock_gettime,CLOCK_MONOTONIC
    def monotonic():
        return clock_gettime(CLOCK_MONOTONIC)

from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QBitmap, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from pet_art import Frame, SIZE, get_frame
from pet_core import HitRegion, PetController, PetMode, PetState, Point, Rect
from screen_utils import ScreenInfo, capture_position, restore_position
from settings import CHARACTERS, OUTFITS, PetSettings, load_settings, save_settings
from platform_adapters import create_services,configure_window
from PySide6.QtWidgets import QMessageBox,QPushButton,QVBoxLayout
from fullscreen import FullscreenVisibility, is_fullscreen_on
from snowball_window import SnowballWindow
from pomodoro import PomodoroTimer
from pomodoro_dialog import PomodoroDialog

import character_assets as assets
from companion import Companion, clock, render_shift

from petting import HEAD
VERSION = "2.5.0"
PHASES = {"focus": "专注", "short_break": "短休", "long_break": "长休"}


def _work_area() -> Rect:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        raise RuntimeError("No display is available")
    area = screen.availableGeometry()
    return Rect(area.x(), area.y(), area.x() + area.width(), area.y() + area.height())


def _screens() -> list[ScreenInfo]:
    primary = QGuiApplication.primaryScreen()
    result = []
    for index, screen in enumerate(QGuiApplication.screens()):
        area = screen.availableGeometry()
        geometry = screen.geometry()
        identity=screen.name() or f"screen-{index}"
        if sys.platform=="darwin" and sum(s.name()==screen.name() for s in QGuiApplication.screens())>1:
            identity+=f"-{screen.serialNumber() or index}"
        result.append(ScreenInfo(identity, screen == primary,
                                 Rect(area.x(), area.y(), area.x() + area.width(), area.y() + area.height()),
                                 Point(geometry.x(), geometry.y()),
                                 Point(geometry.x(), geometry.y()), screen.devicePixelRatio(),
                                 Rect(geometry.x(), geometry.y(), geometry.x() + geometry.width(),
                                      geometry.y() + geometry.height())))
    return result


class PetWindow(Companion, QWidget):
    POINTER_ID = 0  # Qt mouse stream (single pointer in V0.1)

    def __init__(self, controller: PetController, settings: PetSettings, services=None) -> None:
        super().__init__()
        self.services=services or create_services()
        self.blocks=set()
        self.recovery=None
        self.controller = controller
        self.settings = settings
        self.tray: QSystemTrayIcon | None = None
        self.visibility = FullscreenVisibility(controller.config)
        self.tray_menu_open = False
        self.snowball_window: SnowballWindow | None = None
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint |
                            Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground)
        self.setFixedSize(*SIZE)
        self.effective_character=assets.select(settings.character)
        self._reported=set()
        self.frame: Frame = get_frame(PetState.IDLE, 0, character=self.effective_character)
        self._quitting = False
        self.touch_base=None
        self.effect=None
        screens = _screens()
        primary = next(s for s in screens if s.is_primary)
        self.controller.set_size_percent(settings.size_percent)
        self.controller.initialize_pet(primary.work_area)
        self.controller.set_screens(screens)
        chosen, position = restore_position(settings.saved_position, screens, self.controller.sprite_bounds)
        self.controller.active_screen_id = chosen.screen_id
        self.controller.work_area = chosen.work_area
        self.controller.anchor = position
        self.controller.set_mode(settings.mode)
        configure_window(self,"pet",self.services)
        self.windows = self.services.windows(int(self.winId()), chosen.work_area, chosen)
        self._candidate_windows = []
        self._next_candidate_ms = 0.0
        self._next_support_ms = 0.0
        app = QGuiApplication.instance()
        app.primaryScreenChanged.connect(self._screens_changed)
        app.screenAdded.connect(self._screens_changed)
        app.screenRemoved.connect(self._screens_changed)
        self._connected_screens = set()
        self._connect_screens()

        self.timer = QTimer(self)
        self.init_companion(VERSION)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)
        self._render()
        self.timer.start()
        self.fullscreen_timer = QTimer(self)
        self.fullscreen_timer.setInterval(controller.config.fullscreen_poll_ms)
        self.fullscreen_timer.timeout.connect(self.update_fullscreen_visibility)
        if self.services.caps.fullscreen:
            self.fullscreen_timer.start()
        self.guard=QTimer(self)
        self.guard.timeout.connect(self.check_menu)
        self.guard.start(500)
        self.pomodoro = PomodoroTimer()
        self.pomodoro.configure(settings.pomodoro)
        self.pom_dialog = None
        self.pom_menu = QMenu("番茄钟",self)
        self.pom_status = self.pom_menu.addAction("")
        self.pom_status.setEnabled(False)
        self.pom_menu.addSeparator()
        self.commands = {}
        for key, title in (("start", "开始"), ("pause", "暂停"), ("resume", "继续"), ("stop", "结束本段")):
            action = self.pom_menu.addAction(title)
            action.triggered.connect(lambda checked=False, op=key: self.pom_command(op))
            self.commands[key] = action
        self.pom_menu.addSeparator()
        self.pom_menu.addAction("设置…").triggered.connect(self.open_pomodoro_settings)
        self.pom_timer = QTimer(self)
        self.pom_timer.timeout.connect(self.refresh_pomodoro)
        self.pom_timer.start(controller.config.pomodoro_refresh_ms)
        self.pom_menu.aboutToShow.connect(self.refresh_pomodoro)
        self.refresh_pomodoro()

        self.disconnect_session=self.services.listen(self)

    def session(self,kind,blocked):
        (self.blocks.add if blocked else self.blocks.discard)(kind)
        self.monitor.locked=bool(self.blocks)
        self.lock_changed()

    def menu_ready(self):
        return bool(self.tray and self.tray.isVisible() and QSystemTrayIcon.isSystemTrayAvailable())

    def check_menu(self):
        if self._quitting: return
        if self.details: self.monitor.check()
        if not self.tray: return
        if self.menu_ready():
            if self.recovery: self.recovery.hide()
            return
        if self.click_through: self.set_click_through(False)
        if self.recovery is None:
            self.recovery=QWidget()
            self.recovery.setWindowTitle("小彗星 · 菜单栏不可用")
            layout=QVBoxLayout(self.recovery)
            for label,fn in [("显示角色",lambda:self.set_visible(True)),("恢复互动",lambda:self.set_click_through(False)),
                             ("重置位置",self.reset_position),("退出",QApplication.instance().quit)]:
                button=QPushButton(label)
                button.clicked.connect(fn)
                layout.addWidget(button)
        if not self.monitor.locked: self.recovery.show()

    def open_pomodoro_settings(self):
        if self.details: self.monitor.clear()
        if self.pom_dialog is None:
            self.pom_dialog = PomodoroDialog(self.settings.pomodoro)
            configure_window(self.pom_dialog,"dialog",self.services)
            self.pom_dialog.accepted.connect(lambda: self.apply_pomodoro_settings(self.pom_dialog.values()))
            self.pom_dialog.finished.connect(self._close_settings)
        self.pom_dialog.showNormal()
        self.pom_dialog.raise_()
        self.pom_dialog.activateWindow()

    def _close_settings(self):
        self.pom_dialog.deleteLater()
        self.pom_dialog = None

    def apply_pomodoro_settings(self, values):
        now = monotonic() * 1000
        self.update_pomodoro(now)
        self.pomodoro.configure(values)
        self._persist(replace(self.settings, pomodoro=values))
        self.update_pomodoro(now)

    def refresh_pomodoro(self):
        self.update_pomodoro(monotonic() * 1000)

    def pom_command(self, op, now_ms=None):
        now = monotonic() * 1000 if now_ms is None else now_ms
        if self.update_pomodoro(now) or not self.commands[op].isVisible():
            return
        if op=="start":
            self.clear_shift()
        getattr(self.pomodoro, op)(*(() if op == "stop" else (now,)))
        if op in ("pause", "stop"):
            self.controller.cancel_break_action()
        elif op == "start" and self.pomodoro.phase != "focus":
            self.on_break_started(self.pomodoro.phase)
        self.update_pomodoro(now)
        self._render()

    def on_break_started(self, phase):
        if self.visibility.effective_visible:
            self.controller.try_start_break_action(phase)

    def update_pomodoro(self, now_ms):
        timer = self.pomodoro
        event = timer.update(now_ms)
        ready = timer.status == "ready"
        self.controller.set_focus_active(timer.phase == "focus" and not ready)
        if event:
            self.controller.cancel_break_action()
            if event.phase == "focus" and self.visibility.effective_visible:
                self.controller.play_focus_celebration()
            self._render()
        prefix = ""
        if timer.last_completed_phase:
            prefix = "专注完成 · " if timer.last_completed_phase == "focus" else "休息结束 · "
        phase = PHASES[timer.phase]
        clock = timer.display(now_ms)
        status = "开始" if ready else ("已暂停 · " if timer.status == "paused" else "")
        label = f"{prefix}{status}{phase} · {clock}"
        self.pom_status.setText(f"{label}    已完成 {timer.completed_focus_count}/{timer.focuses_per_cycle}")
        self.commands["start"].setText(f"开始{phase} · {clock}")
        self.commands["start"].setVisible(ready)
        self.commands["stop"].setVisible(not ready)
        self.commands["pause"].setVisible(timer.status == "running")
        self.commands["resume"].setVisible(timer.status == "paused")
        if self.tray:
            self.tray.setToolTip(f"小彗星 · {label}")
        return event

    def _connect_screens(self) -> None:
        self._connected_screens.intersection_update(QGuiApplication.screens())
        for screen in QGuiApplication.screens():
            if screen in self._connected_screens:
                continue
            self._connected_screens.add(screen)
            screen.availableGeometryChanged.connect(self._screens_changed)
            screen.geometryChanged.connect(self._screens_changed)
            screen.logicalDotsPerInchChanged.connect(self._screens_changed)

    def _screen_info(self) -> ScreenInfo:
        return next(s for s in self.controller.screens
                    if s.screen_id == self.controller.active_screen_id)

    def _sync_adapter(self) -> None:
        info = self._screen_info()
        self.windows.work_area = info.work_area
        self.windows.screen_info = info

    def _screens_changed(self, *_args) -> None:
        if self._quitting: return
        self._candidate_windows=[]
        if hasattr(self.windows,"invalidate"):
            self.windows.invalidate()
            self.visibility.nonfullscreen_samples=0
            self.visibility.unknown_since_ms=None
        self.drop_capture()
        self.clear_shift()
        self.work.prev=None
        self._connect_screens()
        screens=_screens()
        self.controller.set_screens(screens)
        self._sync_adapter()
        self._next_support_ms = 0
        self._next_candidate_ms = 0
        self._render()
        self.update_fullscreen_visibility()

    def _tick(self) -> None:
        if not self.controller.visible:
            return
        now = clock()
        if self.controller.window_support is not None and now >= self._next_support_ms:
            support = self.controller.window_support
            snapshot=self.windows.read_window(support.window_id)
            if snapshot and hasattr(self.windows,"invalidate"):
                from platform_adapters.macos.coordinates import anchor_screen
                p=self.controller
                target=anchor_screen(p.screens,p.active_screen_id,snapshot.bounds.left+support.offset_x,snapshot.bounds.top)
                if target and target.screen_id!=p.active_screen_id:
                    p.clear_balance()
                    p.active_screen_id,p.work_area=target.screen_id,target.work_area
                    self._sync_adapter()
                    self.work.prev=None
                    self.update_fullscreen_visibility()
                    if not p.visible: return
            self.controller.update_window_support(snapshot,sampled_at_ms=now)
            self._next_support_ms = now + self.controller.config.support_refresh_ms
        if self.services.caps.ledge and self.controller.state == PetState.FALLING and self.controller.fall_can_land_on_window:
            if now >= self._next_candidate_ms:
                self._candidate_windows = self.windows.list_candidate_windows(self.controller.work_area)
                self._next_candidate_ms = now + self.controller.config.candidate_refresh_ms
        else:
            self._candidate_windows = []
        cursor = QCursor.pos()
        if self.controller.press and self.touch_base and sys.platform=="darwin" and not QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            self.drop_capture()
        if self.controller.press and self.touch_base:
            point=Point(cursor.x(),cursor.y())
            self.controller.advance_gesture(now,point,self.contact_zone(point))
        elif self.touch_base:
            self.drop_capture()
        self.controller.touch_pose(now)
        if self.shift and self.shift.sample(now)[0]=='done':
            self.finish_shift(self.shift.session_id,now)
        if self.sync_work_state():
            self.controller.last_tick_ms=now
            area=self._screen_info().geometry if self.details else self.controller.work_area
            self.work.tick(now,Point(cursor.x(),cursor.y()),area or self.controller.work_area,
                           self.controller.anchor,self.controller.size_percent/100)
            self.controller.ambient.update(now,False,self.work.idle_stage=="sleep")
        elif self.shift:
            self.controller.last_tick_ms=now
        else:
            self.controller.tick(now, Point(cursor.x(), cursor.y()), self._candidate_windows,
                                 self.windows.read_window)
        self._render()

    def render_dpr(self):
        return self._screen_info().scale if sys.platform=="darwin" else 1.0

    def _render(self) -> None:
        self.sync_character()
        working=self.sync_work_state()
        self.refresh_frame_interval()
        if not self.controller.visible or self._quitting:
            return
        dx=dy=0
        if self.shift:
            self.frame,dx,dy=render_shift(self,clock())
        else:
            self.frame = get_frame(PetState.SITTING if working else self.controller.state, self.controller.state_elapsed_ms,
                               self.controller.facing, self.controller.look_direction,
                               self.controller.size_percent,
                               reaction_region=self.controller.reaction_region,
                               touch_pose=self.controller.touch_pose(clock()) or self.controller.ambient.pose(clock()),
                               balancing=self.controller.balancing,
                               outfit=self.settings.outfit, character=self.effective_character,
                               work=self.work if working else None,dpr=self.render_dpr(),
                               celebration_ms=self.controller.celebration_ms,
                               break_action=self.controller.break_action,
                               progress=self.controller.break_progress,
                               reaction_from_sitting=self.controller.reaction_from_sitting)
        dimensions = (self.frame.hit_image.width(), self.frame.hit_image.height())
        if (self.width(), self.height()) != dimensions:
            self.setFixedSize(*dimensions)
        anchor = self.frame.anchor_in_frame
        pos = QPoint(round(self.controller.anchor.x + dx - anchor.x()),
                     round(self.controller.anchor.y + dy - anchor.y()))
        if self.pos() != pos:
            self.move(pos)
        # The one-bit silhouette is also the native window's hit region on Windows.
        # Transparent pixels are outside the window and the underlying app receives
        # the original mouse press, with no simulated forwarding.
        mask=QBitmap.fromImage(self.frame.hit_image.createAlphaMask())
        self.setMask(mask)
        self.visible_bounds=self.mask().boundingRect()
        self.sync_effect()
        self.sync_equipment(working)
        self.update()
        self._sync_snowball()

    def _sync_snowball(self) -> None:
        game = self.controller.snowball_round
        if game is None or not self.controller.visible:
            if self.snowball_window is not None:
                self.snowball_window.hide()
                self.snowball_window.deleteLater()
                self.snowball_window = None
        else:
            if self.snowball_window is None:
                self.snowball_window = SnowballWindow(self, self.controller.config.snowball_radius_px,
                                                       self._click_snowball)
            radius = self.controller.config.snowball_radius_px
            self.snowball_window.move(round(game.ball_x - radius),
                                       round(self.controller.work_area.bottom - radius * 2))
            self.snowball_window.show()
        action = getattr(self, "play_action", None)
        if action is not None:
            action.setText("结束玩雪球" if game else "玩雪球 · 请先回到地面" if self.controller.window_support else "玩雪球")
            action.setEnabled(not self.shift and not self.click_through and (game is not None or self.controller.can_start_snowball_round()))

    def _click_snowball(self) -> None:
        self.controller.click_snowball()
        self._render()

    def toggle_snowball(self) -> None:
        if self.shift or self.click_through:
            return
        if self.controller.snowball_round is not None:
            self.controller.cancel_snowball_round()
        elif not self.controller.start_snowball_round() and self.tray is not None:
            self.tray.showMessage("玩雪球", "现在无法放置雪球，请等角色回到地面或移到空旷处。")
        self._render()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawImage(0, 0, self.frame.image)

    @staticmethod
    def _point(event) -> Point:
        p = event.globalPosition()
        return Point(p.x(), p.y())

    def hit_test(self, screen_point: Point) -> bool:
        return self.hit_region_at(screen_point) is not None

    def hit_region_at(self, screen_point: Point) -> HitRegion | None:
        if self.click_through:
            return None
        local_y = screen_point.y - self.y()
        x = floor(screen_point.x - self.x())
        y = floor(local_y)
        if not (0 <= x < self.frame.hit_image.width() and 0 <= y < self.frame.hit_image.height()):
            return None
        if self.frame.hit_image.pixelColor(x, y).alpha() < 128:
            return None
        return HitRegion.HEAD if local_y < self.frame.head_split_y else HitRegion.BODY

    def sync_effect(self):
        from shift_window import Guest
        f=self.frame
        if f.silhouette is not None and not self.monitor.active and self.controller.visible and not self._quitting:
            from PySide6.QtGui import QRegion
            if self.effect is None:
                self.effect=Guest(self.services,"paint")
            g=self.effect
            g.image=f.image
            g.clip=QRegion(self.rect()).subtracted(self.mask())
            g.setGeometry(self.geometry())
            g.setWindowOpacity(self.windowOpacity())
            g.show()
            g.update()
        elif self.effect:
            self.effect.hide()
            self.effect.deleteLater()
            self.effect=None

    def drop_capture(self):
        self.controller.abort_touch()
        self.touch_base=None
        if self.mouseGrabber() is self:
            self.releaseMouse()
        if self.effect:
            self.effect.hide()

    def hit_zone_at(self,point):
        if not self.click_through:
            f=self.frame
            return f.zones.at(f.hit_image,floor(point.x-self.x()),floor(point.y-self.y()))

    def contact_zone(self,point):
        f=self.touch_base
        if not f:
            return self.hit_zone_at(point)
        a=self.controller.anchor
        x=floor(point.x-round(a.x-f.anchor_in_frame.x()))
        y=floor(point.y-round(a.y-f.anchor_in_frame.y()))
        for dx,dy in ((0,0),(4,0),(-4,0),(0,4),(0,-4)):
            zone=f.zones.at(f.hit_image,x+dx,y+dy)
            if zone in HEAD:
                return zone

    def mouseDoubleClickEvent(self,event):
        self.mousePressEvent(event)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            point = self._point(event)
            now=clock()
            if self.shift:
                self.clear_shift()
                self._render()
            zone=self.hit_zone_at(point)
            region=HitRegion.HEAD if zone in HEAD else HitRegion.BODY
            if self.controller.on_pointer_down(self.POINTER_ID,1,point,zone is not None,region,zone,now):
                self.touch_base=self.frame
                self._render()
                self.grabMouse()
                event.accept()
                return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        if self.controller.press is not None:
            old_screen = self.controller.active_screen_id
            point=self._point(event)
            self.controller.on_pointer_move(self.POINTER_ID,point,self.controller.screens,clock(),self.contact_zone(point))
            self._sync_adapter()
            if old_screen != self.controller.active_screen_id:
                self.update_fullscreen_visibility()
            self._render()
            event.accept()
        else:
            event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.controller.press is not None:
            point = self._point(event)
            result=self.controller.on_pointer_up(self.POINTER_ID,point,self.hit_test(point),
                                                  self.controller.screens,clock(),self.contact_zone(point))
            self.touch_base=None
            self._sync_adapter()
            self.update_fullscreen_visibility()
            self._render()
            if result=='drag':
                self.save_current_position()
            if self.services.caps.ledge and self.controller.visible and self.controller.state == PetState.FALLING and self.controller.fall_can_land_on_window:
                self._candidate_windows = self.windows.list_candidate_windows(self.controller.work_area)
                self._next_candidate_ms = clock() + self.controller.config.candidate_refresh_ms
            self.releaseMouse()
            self._render()
            event.accept()
        else:
            event.ignore()

    def event(self, event) -> bool:
        if event.type()==QEvent.Type.DevicePixelRatioChange and hasattr(self,"pom_timer") and not self._quitting:
            if not self.controller.press: QTimer.singleShot(0,self,self._screens_changed)
        if event.type() in (QEvent.Type.UngrabMouse, QEvent.Type.WindowDeactivate):
            if hasattr(self, "controller") and self.controller.press is not None:
                self.touch_base=None
                self.controller.cancel_pointer(self.POINTER_ID)
                self._render()
        return super().event(event)

    @property
    def requested_visible(self) -> bool:
        return self.visibility.requested_visible

    @property
    def fullscreen_suppressed(self) -> bool:
        return self.visibility.fullscreen_suppressed

    def set_visible(self, visible: bool) -> None:
        self.set_requested_visible(visible)

    def set_requested_visible(self, visible: bool) -> None:
        self.visibility.requested_visible = visible
        if visible:
            self.update_fullscreen_visibility()
            if self.fullscreen_suppressed and self.tray:
                self.tray.showMessage("小彗星","退出全屏后显示")
            return
        if self.controller.press is not None:
            self.controller.cancel_pointer(self.POINTER_ID)
            self.releaseMouse()
        self.drop_capture()
        self.clear_shift()
        self.controller.set_visible(False, self._screen_info().work_area)
        self.sync_work_state()
        self._sync_adapter()
        self._candidate_windows = []
        self.sync_equipment(False)
        self.timer.stop()
        self.hide()
        self._sync_snowball()

    def update_fullscreen_visibility(self) -> None:
        if self._quitting:
            return
        self.check_devices()
        snapshot = self.windows.read_foreground_window(self._screen_info()) if self.services.caps.fullscreen else None
        fullscreen = (is_fullscreen_on(self._screen_info(), snapshot,
                                       self.controller.config.fullscreen_edge_tolerance_px)
                      if snapshot is not None else None)
        self.visibility.sample(fullscreen, monotonic() * 1000, self.tray_menu_open)
        if self.visibility.effective_visible and not self.monitor.locked:
            if not self.controller.visible:
                support = self.controller.window_support
                window = self.windows.read_window(support.window_id) if support else None
                self.controller.resume_from_fullscreen(self._screen_info().work_area, window)
                self._next_support_ms = 0
                self._next_candidate_ms = 0
            if not self.timer.isActive() or not self.isVisible():
                self._render()
                self.show()
                self.timer.start()
        else:
            if self.controller.visible:
                self.clear_shift()
                self.drop_capture()
                self.controller.suspend_for_fullscreen()
                self.sync_work_state()
                self.releaseMouse()
                self._candidate_windows = []
            self.sync_equipment(False)
            self.timer.stop()
            self.hide()
            self._sync_snowball()

    def set_tray_menu_open(self, opened: bool) -> None:
        self.tray_menu_open = opened
        if opened:
            if self.details: self.monitor.clear()
            self.refresh_pomodoro()
            self.sync_work_state()
            self.sync_panel()
            self._sync_snowball()
        self.visibility.nonfullscreen_samples = 0
        if not opened:
            QTimer.singleShot(0, self.update_fullscreen_visibility)

    def _persist(self, settings: PetSettings) -> None:
        self.settings = settings
        for a,mode in zip(getattr(self,'mode_items',[]),(PetMode.ROAM,PetMode.STAY)):
            a.setChecked(settings.mode==mode)
        for a,size in zip(getattr(self,'size_items',[]),(75,100,125)):
            a.setChecked(settings.size_percent==size)
        self.sync_panel()
        try:
            save_settings(settings)
        except OSError as exc:
            if self.tray is not None:
                self.tray.showMessage("小彗星设置", f"本次更改未保存：{exc}",
                                      QSystemTrayIcon.MessageIcon.Warning)

    def save_current_position(self) -> None:
        if not _screens(): return
        saved = capture_position(self._screen_info(), self.controller.anchor,
                                 self.controller.sprite_bounds)
        self._persist(replace(self.settings, saved_position=saved))

    def set_mode(self, mode: PetMode) -> None:
        self.controller.set_mode(mode)
        self._persist(replace(self.settings, mode=mode))
        self._render()

    def set_size_percent(self, percent: int) -> None:
        self.drop_capture()
        self.clear_shift()
        self.work.prev=None
        self.controller.set_size_percent(percent)
        self._persist(replace(self.settings, size_percent=percent))
        self._render()

    def can_switch_character(self):
        return not (self.shift or self.controller.press or self.controller.state==PetState.DRAGGING)

    def sync_character(self):
        enabled=self.can_switch_character()
        for key,action in getattr(self,"character_actions",{}).items():
            if action.isEnabled()!=enabled:
                action.setEnabled(enabled)
            action.setChecked(key==self.effective_character)
        if self.panel:
            self.panel.sync_character(self.effective_character)

    def report_missing(self,key):
        if key not in self._reported and self.tray:
            self._reported.add(key)
            self.tray.showMessage("形象资源异常",f"{CHARACTERS[key]} 无法加载 {assets.BASE[key]}，当前使用{CHARACTERS[self.effective_character]}。")

    def set_character(self, character: str) -> None:
        if character not in CHARACTERS:
            raise ValueError("Unknown character")
        if not self.can_switch_character() or character==self.effective_character:
            self.sync_character()
            return
        if not assets.available(character):
            self.sync_character()
            self.report_missing(character)
            return
        self._reported.discard(character)
        self.controller.ambient.clear()
        self.effective_character=character
        self._persist(replace(self.settings, character=character))
        for key, action in getattr(self, "character_actions", {}).items():
            action.setChecked(key == character)
        if self.tray:
            portrait = get_frame(PetState.IDLE, 0, character=character).image
            icon=QIcon(QPixmap.fromImage(portrait))
            icon.setIsMask(sys.platform=="darwin")
            self.tray.setIcon(icon)
        self._render()

    def set_outfit(self, outfit: str) -> None:
        if self.shift:
            return
        if outfit not in OUTFITS:
            raise ValueError("Unknown outfit")
        self._persist(replace(self.settings, outfit=outfit))
        for value, action in getattr(self, "outfit_actions", {}).items():
            action.setChecked(value == outfit)
        self._render()

    def reset_position(self) -> None:
        self.drop_capture()
        self.clear_shift()
        primary = next(s for s in self.controller.screens if s.is_primary)
        if self.controller.press is not None:
            self.controller.cancel_pointer(self.POINTER_ID)
            self.releaseMouse()
        self.controller.reset_position(primary)
        self._sync_adapter()
        self.save_current_position()
        self.set_visible(True)
        self._render()

    def quit(self) -> None:
        if self._quitting: return
        self._quitting = True
        self.guard.stop()
        if self.recovery:
            self.recovery.close()
            self.recovery.deleteLater()
        self.disconnect_session()
        self.requested.clear()
        self.suspended.clear()
        self.drop_capture()
        self.sync_effect()
        self.clear_shift()
        self.sync_work_state()
        self.sync_equipment(False)
        self.monitor.shutdown()
        if self.panel:
            self.panel.close()
            self.panel.deleteLater()
        self.timer.stop()
        self.fullscreen_timer.stop()
        self.pom_timer.stop()
        if self.pom_dialog:
            self.pom_dialog.reject()
        self.controller.cancel_snowball_round()
        self._sync_snowball()
        if self.controller.press is not None:
            self.controller.cancel_pointer(self.POINTER_ID)
            self.releaseMouse()
        self.close()


def main() -> int:
    if "--check-art" in sys.argv:
        from character_assets import check_frames
        app=QApplication(sys.argv)
        return check_frames()
    app = QApplication(sys.argv)
    try:
        services=create_services()
        instance=services.instance()
    except (RuntimeError,OSError) as exc:
        QMessageBox.critical(None,"小彗星",f"{exc}。请检查系统与用户目录写入权限。")
        return 1
    if instance.already_running:
        instance.close()
        if sys.platform=="darwin":
            QMessageBox.information(None,"小彗星","小彗星已在运行，请查看菜单栏")
        return 0
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("小彗星桌宠")
    app.setApplicationVersion(VERSION)
    controller = PetController()
    settings=load_settings()
    try:
        assets.select(settings.character)
    except FileNotFoundError as exc:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(None,"小彗星",str(exc))
        instance.close()
        return 1
    window = PetWindow(controller, settings,services)

    tray = QSystemTrayIcon()
    icon_image = get_frame(PetState.IDLE, 0, character=window.effective_character).image
    icon=QIcon(QPixmap.fromImage(icon_image))
    icon.setIsMask(sys.platform=="darwin")
    tray.setIcon(icon)
    tray.setToolTip("小彗星桌宠")
    window.tray = tray
    menu = QMenu()
    window.attach_menu(menu)
    menu.addMenu(window.pom_menu)
    window.refresh_pomodoro()
    menu.aboutToShow.connect(lambda: window.set_tray_menu_open(True))
    menu.aboutToHide.connect(lambda: window.set_tray_menu_open(False))
    window.play_action = QAction("玩雪球", menu)
    window.play_action.triggered.connect(window.toggle_snowball)
    menu.addAction(window.play_action)
    menu.addSeparator()
    mode_group = QActionGroup(menu)
    mode_group.setExclusive(True)
    roam_action = QAction("自由活动", menu)
    stay_action = QAction("原地待着", menu)
    for action in (roam_action, stay_action):
        action.setCheckable(True)
        mode_group.addAction(action)
        menu.addAction(action)
    (roam_action if controller.mode == PetMode.ROAM else stay_action).setChecked(True)
    roam_action.triggered.connect(lambda: window.set_mode(PetMode.ROAM))
    stay_action.triggered.connect(lambda: window.set_mode(PetMode.STAY))
    menu.addSeparator()
    size_group = QActionGroup(menu)
    size_group.setExclusive(True)
    for percent in (75, 100, 125):
        action = QAction(f"大小 {percent}%", menu)
        action.setCheckable(True)
        action.setChecked(percent == controller.size_percent)
        size_group.addAction(action)
        action.triggered.connect(lambda _checked=False, value=percent: window.set_size_percent(value))
        menu.addAction(action)
    menu.addSeparator()
    window.mode_items=(roam_action,stay_action)
    window.size_items=size_group.actions()
    character_menu = menu.addMenu("切换形象")
    character_group = QActionGroup(character_menu)
    window.character_actions = {}
    for key, label in CHARACTERS.items():
        action = character_menu.addAction(label)
        action.setCheckable(True)
        action.setChecked(window.effective_character == key)
        character_group.addAction(action)
        window.character_actions[key] = action
        action.triggered.connect(lambda checked=False, value=key: window.set_character(value))
    outfit_menu = menu.addMenu("装扮")
    outfit_group = QActionGroup(outfit_menu)
    outfit_group.setExclusive(True)
    window.outfit_actions = {}
    for outfit, label in OUTFITS.items():
        action = QAction(label, outfit_menu)
        action.setCheckable(True)
        action.setChecked(window.settings.outfit == outfit)
        outfit_group.addAction(action)
        outfit_menu.addAction(action)
        window.outfit_actions[outfit] = action
        action.triggered.connect(lambda _checked=False, value=outfit: window.set_outfit(value))
    menu.addSeparator()
    show_action = QAction("显示角色", menu)
    hide_action = QAction("隐藏角色", menu)
    reset_action = QAction("重置位置", menu)
    quit_action = QAction("退出", menu)
    show_action.triggered.connect(lambda: window.set_visible(True))
    hide_action.triggered.connect(lambda: window.set_visible(False))
    reset_action.triggered.connect(window.reset_position)

    def quit_app() -> None:
        window.quit()
        tray.hide()
        app.quit()

    quit_action.triggered.connect(quit_app)
    menu.addAction(show_action)
    menu.addAction(hide_action)
    menu.addAction(reset_action)
    menu.addSeparator()
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.activated.connect(lambda reason: window.set_visible(True)
                   if reason == QSystemTrayIcon.ActivationReason.DoubleClick else None)
    tray.show()
    if settings.character!=window.effective_character:
        window.report_missing(settings.character)
    window.set_requested_visible(True)
    window.check_menu()
    app.aboutToQuit.connect(window.quit)
    try:
        return app.exec()
    finally:
        window.quit()
        tray.hide()
        instance.close()


if __name__ == "__main__":
    raise SystemExit(main())
