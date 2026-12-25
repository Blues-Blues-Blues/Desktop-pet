import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fullscreen import ForegroundWindowSnapshot
from main import PetWindow
from pet_art import get_frame
from pet_core import PetController, PetState, Rect, WindowId
from settings import PetSettings


class WindowIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from platform_adapters.base import Services,Capabilities,DesktopOnly,NoInput
        self.window = PetWindow(PetController(), PetSettings(), Services(Capabilities(True,True),None,DesktopOnly,NoInput,lambda w,on:True))
        self.window.timer.stop()
        self.window.fullscreen_timer.stop()

    def tearDown(self):
        self.window.quit()

    def test_ball_mask_no_focus_click_cleanup_and_pounce_pose(self):
        window = self.window
        window.toggle_snowball()
        ball = window.snowball_window
        self.assertIsNotNone(ball)
        self.assertFalse(ball.mask().contains(QPoint(0, 0)))
        self.assertTrue(ball.mask().contains(QPoint(14, 14)))
        self.assertTrue(ball.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        QTest.mouseClick(ball, Qt.MouseButton.LeftButton, pos=QPoint(14, 14))
        self.assertEqual(window.controller.snowball_round.phase, "chasing")
        window.controller.cancel_snowball_round()
        window._render()
        self.assertIsNone(window.snowball_window)
        idle = get_frame(PetState.IDLE, 110)
        pounce = get_frame(PetState.POUNCING, 110)
        self.assertNotEqual(idle.image, pounce.image)
        self.assertEqual(idle.anchor_in_frame, pounce.anchor_in_frame)

    def test_fullscreen_timer_visibility_and_user_choice(self):
        window = self.window
        screen = window._screen_info()
        full = ForegroundWindowSnapshot(WindowId(100, 200), screen.geometry)
        normal = ForegroundWindowSnapshot(WindowId(100, 200), Rect(0, 0, 200, 100))
        window.toggle_snowball()
        with patch.object(window.windows, "read_foreground_window", return_value=full):
            window.update_fullscreen_visibility()
            self.assertTrue(window.fullscreen_suppressed)
            self.assertFalse(window.controller.visible)
            self.assertIsNone(window.snowball_window)
            self.assertIsNone(window.controller.snowball_round)
            self.assertFalse(window.timer.isActive())
            self.assertFalse(window.isVisible())
            window.set_requested_visible(True)
            self.assertFalse(window.isVisible())
            window.set_requested_visible(False)
        with patch.object(window.windows, "read_foreground_window", return_value=normal):
            window.update_fullscreen_visibility()
            window.update_fullscreen_visibility()
            self.assertFalse(window.fullscreen_suppressed)
            self.assertFalse(window.isVisible())
            window.set_requested_visible(True)
            self.assertTrue(window.controller.visible)
            self.assertTrue(window.isVisible())
            self.assertTrue(window.timer.isActive())

    def test_menu_defers_restore(self):
        window = self.window
        window.visibility.fullscreen_suppressed = True
        window.controller.suspend_for_fullscreen()
        snapshot = ForegroundWindowSnapshot(WindowId(1, 2), Rect(0, 0, 20, 20))
        with patch.object(window.windows, "read_foreground_window", return_value=snapshot):
            window.set_tray_menu_open(True)
            for _ in range(3): window.update_fullscreen_visibility()
            self.assertTrue(window.fullscreen_suppressed)
            window.set_tray_menu_open(False)
            window.update_fullscreen_visibility()
            window.update_fullscreen_visibility()
            self.assertFalse(window.fullscreen_suppressed)

    def test_hidden_ticks_do_not_query_support_or_enumerate_windows(self):
        window = self.window
        window.controller.suspend_for_fullscreen()
        with patch.object(window.windows, "read_window") as read, \
                patch.object(window.windows, "list_candidate_windows") as enumerate_windows:
            window._tick()
            read.assert_not_called()
            enumerate_windows.assert_not_called()
