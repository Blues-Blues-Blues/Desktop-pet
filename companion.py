"""Qt integration. Requested sources live only in this process."""
import random
from dataclasses import replace
from time import monotonic
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QCursor,QImage,QPainter
from PySide6.QtWidgets import QMenu,QMessageBox,QSystemTrayIcon
from input_monitor import InputMonitor
from pet_core import PetState,Point
from settings import CHARACTERS
import character_assets as assets
from shift_controller import ShiftSession,choose_target
from shift_window import render_shift,Guest
from work_controller import WorkController

def clock():
    return monotonic()*1000

class Companion:
    def init_companion(self,version):
        self.level=int(''.join(version.split('.')[:2]))
        self.work=WorkController()
        self.work.daily=self.level>=20
        self.work.coarse=self.settings.coarse_paws
        self.monitor=InputMonitor(self)
        self.requested=set()
        self.suspended=set()
        self.equipment=None
        self.warned=False
        self.shift=self.guest=self.gear=self.panel=None
        self.click_through=False
        self.error=''
        self.frame_pending=False
        self.work_menu=QMenu('工作模式')
        self.status=self.work_menu.addAction('同步已关闭')
        self.status.setEnabled(False)
        self.checks={}
        for code,title in [(6,'键盘同步'),(2,'鼠标同步'),(0,'仅左右爪')]:
            if code==2 and self.level<17:
                continue
            a=self.work_menu.addAction(title)
            a.setCheckable(True)
            a.triggered.connect(lambda on,k=code:self.toggle_source(k,on))
            self.checks[code]=a
        self.work_menu.addAction('停止工作').triggered.connect(self.stop_work)
        self.shift_menu=QMenu('换班')
        self.shift_menu.aboutToShow.connect(self.refresh_shift)
        self.setWindowOpacity(self.settings.opacity_percent/100)

    def attach_menu(self,menu):
        menu.addMenu(self.work_menu)
        if self.level>=19:
            menu.addMenu(self.shift_menu)
        if self.level>=18:
            menu.addAction('设置…').triggered.connect(self.open_panel)
        if self.level>=20:
            menu.addAction('恢复互动').triggered.connect(lambda:self.set_click_through(False))

    def open_panel(self):
        from settings_dialog import Panel
        if self.panel is None:
            self.panel=Panel(self)
        self.panel.sync()
        self.panel.showNormal()
        self.panel.raise_()
        self.panel.activateWindow()

    def toggle_source(self,k,on):
        if k==0:
            self.monitor.tokens.clear()
            self.work.reset_keys()
            self.work.coarse=on
            self._persist(replace(self.settings,coarse_paws=on))
        else:
            self.error=''
            self.suspended.discard(k)
            if on and not self.warned:
                on=QMessageBox.question(None,'工作同步','开启后会响应其他应用的键鼠操作，包括密码输入时的键位。不会保存输入。可选「仅左右爪」隐藏具体键位。右键托盘 → 工作模式 → 停止工作即可关闭。是否开启？')==QMessageBox.StandardButton.Yes
                self.warned=on
            if on:
                self.requested.add(k)
            else:
                self.requested.discard(k)
        self.update_gear()
        self._render()
        self.sync_panel()

    def stop_work(self):
        self.requested.clear()
        self.suspended.clear()
        self.error=''
        self.update_gear()
        self._render()
        self.sync_panel()

    def over_tray(self):
        return bool(self.tray and self.tray.geometry().contains(QCursor.pos()))

    def failed(self):
        self.requested.clear()
        self.error='读取设备失败，请重新开启'
        self.sync_work_state()

    def device_change(self,removed):
        self.work.reset_keys()
        self.work.reset_mouse()
        self.check_devices(force=True)

    def check_devices(self,force=False):
        if self.requested and (self.suspended or force) and self.monitor.api:
            self.suspended=self.requested-self.monitor.available()
            self.sync_work_state()

    def lock_changed(self):
        self.clear_shift()
        self._render()

    def request_frame(self):
        if self.timer.isActive() and self.timer.interval()<=33:
            return
        if not self.frame_pending:
            self.frame_pending=True
            QTimer.singleShot(0,self.input_frame)

    def input_frame(self):
        self.frame_pending=False
        if not self._quitting and self.monitor.active:
            self._tick()

    def sync_work_state(self):
        p=self.controller
        reason=''
        if self._quitting or self.monitor.locked or not p.visible:
            reason='已隐藏或锁屏'

        elif p.focus_active:
            reason='专注中，已暂停同步'
        elif self.shift:
            reason='正在换班'
        elif (p.press or p.release_pose or p.balancing or p.snowball_round or p.break_action or
              p.celebration_ms is not None or p.state in (PetState.FALLING,PetState.DRAGGING,
              PetState.LANDING,PetState.REACTING,PetState.POUNCING)):
            reason='动作中，已暂停同步'
        wanted=set() if reason else self.requested-self.suspended
        for k in (6,2):
            if (k in wanted)!=(k in self.monitor.active):
                try:
                    self.monitor.switch(k,k in wanted)
                except OSError as exc:
                    self.requested.discard(k)
                    wanted.discard(k)
                    self.error=str(exc)+'，请重试'
        was=self.work.keyboard or self.work.mouse
        self.work.sources(6 in wanted,2 in wanted,clock())
        if was and not wanted and not p.window_support and p.state in (PetState.IDLE,PetState.SITTING) and not (p.press or self.shift or p.break_action or p.snowball_round or p.celebration_ms is not None):
            p.set_state(PetState.IDLE)
        self.work.ledge=bool(p.window_support)
        self.work.sleep=self.settings.sleep_after_s
        if wanted:
            if p.state not in (PetState.SITTING,PetState.IDLE):
                p.set_state(PetState.IDLE)
            p.look_direction=0
        self.status.setText(self.error or ((reason or ('等待设备重新连接' if self.suspended else '同步中')) if self.requested else '同步已关闭'))
        for k,a in self.checks.items():
            a.setChecked(k in self.requested if k else self.work.coarse)
        return bool(wanted)

    def candidates(self):
        return {key:title for key,title in CHARACTERS.items()
                if key!=self.effective_character and assets.available(key)}

    def can_start_shift(self):
        p=self.controller
        if self.shift:
            return '正在换班'
        if not p.visible or self.monitor.locked or self.click_through:
            return '请先显示角色并恢复互动'
        if p.press or p.release_pose:
            return '松开鼠标后再换班'
        if p.focus_active:
            return '专注中，暂不能换班'
        if p.window_support or p.anchor.y!=p.work_area.bottom:
            return '请先把小彗星放回地面'
        if p.press or p.snowball_round or p.break_action or p.celebration_ms is not None or p.state not in (PetState.IDLE,PetState.SITTING):
            return '请等当前动作结束'
        if not self.candidates():
            return '没有可用的接班形象'
        return ''

    def refresh_shift(self):
        m=self.shift_menu
        m.clear()
        if self.shift:
            m.addAction('正在换班 · 取消换班').triggered.connect(self.clear_shift)
            return
        reason=self.can_start_shift()
        if reason:
            m.addAction(reason).setEnabled(False)
        sub=m.addMenu('指定接班形象')
        sub.setEnabled(not reason)
        for key,label in self.candidates().items():
            sub.addAction(label).triggered.connect(lambda _,k=key:self.start_shift(k))
        a=m.addAction('随机换班')
        a.setEnabled(not reason)
        a.triggered.connect(lambda:self.start_shift(choose_target(self.effective_character,self.candidates(),random)))

    def start_shift(self,target):
        if self.level<19 or self.can_start_shift() or target not in self.candidates():
            return
        self.controller.ambient.clear()
        if self.monitor.active:
            from work_art import devices
            g=self.gear=Guest()
            g.image=QImage(self.frame.image.size(),QImage.Format.Format_ARGB32)
            g.image.fill(0)
            painter=QPainter(g.image)
            scale=self.controller.size_percent/100
            painter.scale(scale,scale)
            devices(painter,self.work)
            painter.end()
            g.clip=g.image.rect()
            g.setGeometry(self.geometry())
            g.setWindowOpacity(self.windowOpacity())
            g.show()
        self.shift=ShiftSession.plan(self.controller,self.effective_character,target,clock(),self.settings.outfit)
        self.sync_panel()
        self._render()

    def finish_shift(self,session_id,now=None):
        s=self.shift
        if not s or s.session_id!=session_id or s.committed:
            return
        if s.sample(clock() if now is None else now)[0]!='done':
            return
        s.committed=True
        self.clear_shift()
        self.set_character(s.target)

    def update_gear(self):
        if not self.gear:
            return
        k,m=6 in self.requested,2 in self.requested
        if not k and not m:
            self.gear.hide()
            self.gear.deleteLater()
            self.gear=None
            return
        from work_art import devices
        from copy import copy
        frozen=copy(self.work)
        frozen.keyboard,frozen.mouse,frozen.open=k,m,1
        self.gear.image.fill(0)
        painter=QPainter(self.gear.image)
        painter.scale(self.shift.scale,self.shift.scale)
        devices(painter,frozen)
        painter.end()
        self.gear.update()

    def clear_shift(self,*args):
        if not self.shift:
            return
        self.shift=None
        for item in (self.guest,self.gear):
            if item:
                item.hide()
                item.deleteLater()
        self.guest=self.gear=None
        self.setWindowOpacity(self.settings.opacity_percent/100)
        self.sync_panel()

    def sync_panel(self):
        self.sync_character()
        if self.panel:
            self.panel.sync()
        for a in getattr(self,'outfit_actions',{}).values():
            a.setEnabled(not self.shift)

    def set_click_through(self,on):
        if on and (not self.tray or not QSystemTrayIcon.isSystemTrayAvailable()):
            on=False
        if on:
            self.drop_capture()
            self.clear_shift()
            self.controller.cancel_snowball_round()
            self.tray.showMessage('已开启完全穿透','右键托盘选择「恢复互动」即可关闭。')
        self.click_through=on
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,on)
        if self.monitor.api:
            import ctypes
            hwnd=ctypes.c_void_p(int(self.winId()))
            api=self.monitor.api
            style=api.GetWindowLongW(hwnd,-20)
            api.SetWindowLongW(hwnd,-20,(style|0x80020) if on else (style & ~0x20))
        self.update_gear()
        self._render()
        self.sync_panel()

    def refresh_frame_interval(self):
        p=self.controller
        w=self.work
        active=p.ambient.action or p.ambient.ears is not None or p.ambient.dream is not None or self.shift or p.release_pose or p.press or p.balancing or p.break_action or p.celebration_ms is not None or p.snowball_round or p.state not in (PetState.SITTING,PetState.IDLE)
        interval=33 if self.settings.low_power else 16
        if not active and self.level>=20:
            if self.monitor.active and w.doze>=1 and w.idle_stage=='sleep':
                interval=100
            elif not self.monitor.active or (w.relaxed and w.idle_stage=='awake' and not w.doze):
                interval=67
        if self.level<20:
            interval=16
        if self.timer.interval()!=interval:
            self.timer.setInterval(interval)


    def sync_equipment(self,working):
        if not working:
            if self.equipment:
                self.equipment.hide()
                self.equipment.deleteLater()
                self.equipment=None
            return
        from work_art import devices
        if self.equipment is None:
            self.equipment=Guest()
            self.equipment.setGeometry(self.geometry())
            self.equipment.show()
            self.raise_()
        g=self.equipment
        g.image=QImage(self.frame.image.size(),QImage.Format.Format_ARGB32)
        g.image.fill(0)
        painter=QPainter(g.image)
        scale=self.controller.size_percent/100
        painter.scale(scale,scale)
        devices(painter,self.work)
        painter.end()
        from PySide6.QtGui import QRegion
        g.clip=QRegion(g.image.rect()).subtracted(self.mask())
        g.setGeometry(self.geometry())
        g.setWindowOpacity(self.windowOpacity())
        g.update()
