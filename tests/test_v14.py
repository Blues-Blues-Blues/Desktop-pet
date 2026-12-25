import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from main import QApplication, PetWindow, PetController
from settings import PomodoroSettings as Times, load_settings, parse_pomodoro
from pet_core import Point
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"prefs.json"
        self.path.write_text('{"mode":"stay","outfit":"christmas","size_percent":75,"saved_position":{"screen_id":"old","horizontal_ratio":0.5}}')
        patcher = patch("settings.settings_path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.w = PetWindow(PetController(), load_settings())
        self.addCleanup(self.w.quit)

    def test_form(self):
        w = self.w
        self.assertEqual(w.settings.pomodoro, Times())
        w.set_requested_visible(False)
        w.open_pomodoro_settings()
        d = w.pom_dialog
        w.open_pomodoro_settings()
        self.assertIs(w.pom_dialog, d)
        d.fill(Times(99,31,0))
        self.assertEqual(d.values(), Times(90,30,1))
        self.assertFalse(d.save.isEnabled())
        d.fill(Times(40,8,8))
        self.assertTrue(d.save.isEnabled())
        d.fill(Times(40,8,20))
        w.set_outfit("red_scarf")
        w.controller.anchor = Point(200,w.controller.work_area.bottom)
        w.save_current_position()
        d.save.click()
        saved = load_settings()
        self.assertEqual(saved.pomodoro, Times(40,8,20))
        self.assertEqual(saved.outfit,"red_scarf")
        self.assertNotEqual(saved.saved_position.screen_id,"old")
        self.assertEqual((saved.size_percent,saved.mode.value),(75,"stay"))
        w.open_pomodoro_settings()
        w.pom_dialog.fill(Times())
        w.pom_dialog.reject()
        self.assertEqual(load_settings(),saved)
        self.assertFalse(w.controller.visible)
        other = PetWindow(PetController(),saved)
        self.addCleanup(other.quit)
        self.assertEqual(other.pomodoro.display(0),"40:00")
        self.assertEqual(other.pomodoro.completed_focus_count,0)

    def test_validation(self):
        self.assertEqual(parse_pomodoro(dict(focus_minutes=45, short_break_minutes=22,long_break_minutes=True)),Times(45,5,15))
        for bad in (False,0,91,3.5,"40"):
            self.assertEqual(parse_pomodoro(dict(focus_minutes=bad,long_break_minutes=22)),Times(25,5,22))

    def test_ready_reset_cancel_and_close(self):
        w = self.w
        self.assertEqual(w.settings.saved_position.horizontal_ratio, .5)
        self.assertEqual(w.settings.outfit, "christmas")
        w.pom_command("start", 0)
        w.update_pomodoro(1500000)
        w.apply_pomodoro_settings(Times(40, 8, 20))
        self.assertIn("专注完成 · 开始短休 · 08:00", w.pom_status.text())
        self.assertEqual(w.pomodoro.completed_focus_count, 1)
        for mode in ("取消", "Esc", "关闭"):
            w.open_pomodoro_settings()
            dialog = w.pom_dialog
            buttons = {b.text(): b for b in dialog.findChildren(QPushButton)}
            self.assertEqual(dialog.values(), Times(40, 8, 20))
            buttons["恢复默认"].click()
            self.assertEqual(dialog.values(), Times())
            if mode == "取消":
                buttons["取消"].click()
            elif mode == "Esc":
                QTest.keyClick(dialog, Qt.Key.Key_Escape)
            else:
                dialog.close()
            self.assertIsNone(w.pom_dialog)
            self.assertEqual(load_settings().pomodoro, Times(40, 8, 20))
        w.pom_command("start", 0)
        self.assertEqual(w.pomodoro.active_duration_ms, 480000)
        w.pom_command("pause", 1000)
        w.apply_pomodoro_settings(Times(45, 10, 20))
        w.pom_command("stop", 2000)
        self.assertEqual(w.pomodoro.display(2000), "10:00")
        w.pom_command("start", 3000)
        self.assertEqual(w.pomodoro.active_duration_ms, 600000)

    def test_deadline_and_failure(self):
        w = self.w
        t = w.pomodoro
        w.pom_command("start",0)
        with patch("main.monotonic",return_value=600):
            w.apply_pomodoro_settings(Times(40,8,20))
            self.assertEqual(t.display(600000),"15:00")
            w.pom_command("pause",600000)
            w.apply_pomodoro_settings(Times(50,9,22))
            self.assertEqual((t.active_duration_ms,t.display(9999999)),(1500000,"15:00"))
        w.pom_command("resume",700000)
        before = load_settings()
        with patch("main.monotonic",return_value=1600), patch("settings.os.replace",side_effect=OSError):
            w.apply_pomodoro_settings(Times(30,7,18))
        self.assertEqual(load_settings(),before)
        self.assertEqual((t.completed_focus_count,t.phase,t.display(0)),(1,"short_break","07:00"))
        w.pom_command("start",1600001)
        self.assertEqual(t.active_duration_ms,420000)
