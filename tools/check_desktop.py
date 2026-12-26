"""Windows-only native integration check. Briefly displays a test window in fullscreen."""
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

from PySide6.QtWidgets import QApplication, QWidget
from PySide6.QtTest import QTest

if __name__ == "__main__" and "--carrier" in sys.argv:
    app = QApplication([])
    host = QWidget()
    overlay = QWidget()
    overlay.setWindowTitle("Little Comet - fullscreen test")
    host.setWindowTitle("Little Comet - window test")
    host.setGeometry(130, 350, 520, 180)
    for cmd in sys.stdin:
        cmd = cmd.strip()
        if cmd == "quit":
            break
        if cmd == "move":
            host.move(host.x() + 12, host.y() + 6)
        elif cmd == "full":
            overlay.showFullScreen()
            overlay.activateWindow()
        else:
            overlay.hide()
            host.showNormal()
            host.activateWindow()
        QTest.qWait(160)
        print(int(host.winId()), os.getpid(), flush=True)
    sys.exit(0)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main import PetWindow, PetSettings, PetController, QSystemTrayIcon, QMenu, QIcon, QPixmap, VERSION
from pet_core import Point, PetState, WindowId


def check(child):
    def show(cmd):
        print(cmd, file=child.stdin, flush=True)
        hwnd, pid = map(int, child.stdout.readline().split())
        QTest.qWait(60)
        return WindowId(hwnd, pid)

    def capture(name):
        folder=Path(__file__).resolve().parents[1]/"build"/VERSION
        folder.mkdir(parents=True,exist_ok=True)
        # Render only test widgets, never grab the desktop.
        if name=="menu":
            menu.ensurePolished()
            menu.adjustSize()
            menu.grab().save(str(folder/"menu.png"))
        elif w.isVisible():
            w.grab().save(str(folder/(name+".png")))

    p = PetController()
    w = PetWindow(p, PetSettings())
    tray = QSystemTrayIcon(QIcon(QPixmap.fromImage(w.frame.image)))
    menu = QMenu()
    w.attach_menu(menu)
    menu.addMenu(w.pom_menu)
    tray.setContextMenu(menu)
    w.tray = tray
    tray.show()
    try:
        w.set_requested_visible(True)
        assert tray.isSystemTrayAvailable() and tray.isVisible()
        assert not w.monitor.active
        print("DPI", [s.devicePixelRatio() for s in app.screens()],flush=True)
        if w.level>=18:
            from unittest.mock import patch
            with patch("main.save_settings") as save:
                w.open_panel()
                box=w.panel.controls["character"]
                box.activated.emit(box.findData("huling"))
                assert w.effective_character=="huling"
                w.panel.close()
                w.set_requested_visible(False)
                w.set_character("comet")
                assert not w.isVisible() and save.call_count==2
                w.set_requested_visible(True)
                print("panel + hidden switch OK",flush=True)
        if w.level>=20:
            import ctypes as c
            w.set_click_through(True)
            assert w.click_through and w.monitor.api.GetWindowLongW(c.c_void_p(int(w.winId())),-20)&32
            w.set_click_through(False)
            assert not w.click_through and not (w.monitor.api.GetWindowLongW(c.c_void_p(int(w.winId())),-20)&32)
            w.open_panel()
            w.panel.close()
            print("transparent style and recovery OK",flush=True)
        if w.level>=19:
            w.start_shift("huling")
            w.shift.started_ms-=1800
            w._tick()
            assert w.guest and w.guest.isVisible()
            w.clear_shift()
            w._tick()
            assert not w.guest and w.settings.outfit=="none"
            print("guest cleanup OK",flush=True)
        w.toggle_snowball()
        assert w.snowball_window.isVisible()
        w.commands["start"].trigger()
        assert not w.snowball_window and "25:00" in tray.toolTip()
        w.commands["pause"].trigger()
        left = w.pomodoro.remaining_ms(0)
        QTest.qWait(400)
        assert left == w.pomodoro.remaining_ms(monotonic()*1000)
        w.commands["resume"].trigger()
        QTest.qWait(100)
        assert left > w.pomodoro.remaining_ms(monotonic()*1000)
        w.commands["stop"].trigger()
        assert w.pomodoro.completed_focus_count == 0 and "25:00" in w.pom_status.text()
        print(VERSION, "tray, ball and clock OK", flush=True)
        w.commands["start"].trigger()
        identifier = show("normal")
        target = w.windows.read_window(identifier)
        assert target, identifier
        p.anchor = Point(target.bounds.left + 230, target.bounds.top - 1)
        p.set_state(PetState.FALLING)
        p.fall_can_land_on_window = True
        p.update_fall(.05, [target], w.windows.read_window)
        QTest.qWait(370)
        assert p.state == PetState.SITTING and p.window_support
        old = p.anchor
        show("move")
        QTest.qWait(180)
        assert p.anchor.x > old.x and p.anchor.y > old.y and p.window_support
        capture("ledge")
        capture("menu")
        print("native ledge OK", old, p.anchor, flush=True)
        show("full")
        w.update_fullscreen_visibility()
        if w.level>=18:
            with patch("main.save_settings"):
                w.set_character("huling")
                assert not w.isVisible()
                w.set_character("comet")
        assert w.fullscreen_suppressed and not w.isVisible(), w.windows.read_foreground_window(w._screen_info())
        w.update_pomodoro(w.pomodoro.deadline_ms)
        assert p.celebration_ms is None and w.pomodoro.completed_focus_count == 1
        show("normal")
        for _ in range(2):
            w.update_fullscreen_visibility()
        assert w.isVisible() and p.window_support, (w.isVisible(), p.state, p.window_support)
        capture("restored")
        print("fullscreen suppression, deadline and recovery OK", flush=True)
        if hasattr(p, "break_action"):
            w.commands["start"].trigger()
            assert p.break_action == "stretch"
            show("move")
            assert p.break_action == "stretch" and p.window_support
            print("seated stretch OK", flush=True)
    finally:
        tray.hide()
        w.quit()


if __name__ == "__main__":
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    with subprocess.Popen([sys.executable, "-B", __file__, "--carrier"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as child:
        try:
            check(child)
        finally:
            print("quit", file=child.stdin, flush=True)

