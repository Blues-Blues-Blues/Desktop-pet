import os
import unittest
from itertools import product
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from main import QApplication, PetWindow
from pet_art import get_frame
from pet_core import (HitRegion, PetController, PetMode, PetState, Point, Rect,
                      WindowId, WindowSnapshot, WindowSupport)
from settings import OUTFITS, PetSettings
from pomodoro import PomodoroTimer
from fullscreen import ForegroundWindowSnapshot


class BreakTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_window(self, count=0):
        w = PetWindow(PetController(), PetSettings())
        self.addCleanup(w.quit)
        w.pomodoro = PomodoroTimer(50, 100, 120)
        w.pomodoro.completed_focus_count = count
        w.pom_command("start", 0)
        return w

    def test_frames(self):
        for state, facing, size, outfit, action in product(
                (PetState.IDLE, PetState.SITTING), (-1, 1), (75, 100, 125),
                OUTFITS, ("stretch", "yawn")):
            def draw(progress, name=action):
                return get_frame(state, 0, facing, size_percent=size, outfit=outfit,
                                 break_action=name, progress=progress)
            base = draw(0, None)
            for progress in (-1, 0, 1, 2):
                self.assertEqual(draw(progress).image, base.image)
            frame = draw(.5)
            self.assertNotEqual(frame.image, base.image)
            self.assertEqual(frame.anchor_in_frame, base.anchor_in_frame)
            self.assertNotEqual(frame.head_split_y, base.head_split_y)
            self.assertEqual(frame.image.pixelColor(0, 0).alpha(), 0)

    def test_start_and_restart(self):
        for count, action in ((0, "stretch"), (3, "yawn")):
            w = self.make_window(count)
            p = w.controller
            w.pom_command("start", 50)  # deadline wins
            self.assertEqual(p.celebration_ms, 0)
            self.assertIsNone(p.break_action)
            w.pom_command("start", 51)
            self.assertEqual(p.break_action, action)
            self.assertIsNone(p.celebration_ms)
            p.tick_break_action(25)
            w.pom_command("start", 52)
            self.assertEqual(p.break_action_elapsed_ms, 25)
            w.pom_command("pause", 53)
            w.pom_command("resume", 54)
            w.update_pomodoro(55)
            self.assertIsNone(p.break_action)
            w.pom_command("stop", 56)
            w.pom_command("start", 57)
            self.assertEqual(p.break_action, action)
            w.update_pomodoro(200)
            self.assertIsNone(p.break_action)
            self.assertEqual((w.pomodoro.phase, w.pomodoro.status), ("focus", "ready"))
            self.assertIn("休息结束", w.pom_status.text())

    def test_wait_and_finish(self):
        w = self.make_window()
        p = w.controller
        p.set_mode(PetMode.STAY)
        w.update_pomodoro(50)
        for i in range(17):
            p.tick(i * 50)
        self.assertIsNone(p.celebration_ms)
        self.assertIsNone(p.break_action)
        w.pom_command("start", 51)
        with patch("main.save_settings"):
            w.set_outfit("christmas")
        self.assertEqual(p.break_action, "stretch")
        for i in range(17, 61):
            p.tick(i * 50, p.anchor)
        self.assertIsNone(p.break_action)
        self.assertIsNone(p.next_walk_delay_ms)
        w.update_pomodoro(70)
        self.assertIsNone(p.break_action)

    def test_hidden_fullscreen_game(self):
        for case in ("hide", "full", "game"):
            w = self.make_window()
            p = w.controller
            from dataclasses import replace
            w.services.caps=replace(w.services.caps,fullscreen=True)
            with patch.object(w.windows, "read_foreground_window") as read:
                screen = w._screen_info()
                read.return_value = ForegroundWindowSnapshot(WindowId(1, 2), screen.geometry)
                if case == "hide":
                    w.set_requested_visible(False)
                elif case == "full":
                    w.update_fullscreen_visibility()
                w.update_pomodoro(50)
                if case == "game":
                    self.assertTrue(p.start_snowball_round())
                else:
                    self.assertFalse(p.visible)
                    self.assertIsNone(p.celebration_ms)
                w.pom_command("start", 51)
                p.cancel_snowball_round()
                read.return_value = ForegroundWindowSnapshot(WindowId(1, 2), Rect(0,0,10,10))
                w.set_requested_visible(True)
                w.update_fullscreen_visibility()
                w.update_pomodoro(60)
                self.assertTrue(p.visible)
                self.assertIsNone(p.break_action)
                self.assertEqual(w.pomodoro.remaining_ms(60), 91)

    def test_interrupt(self):
        for case in ("head", "drag", "ball", "size", "hide", "reset", "full", "screen"):
            w = self.make_window()
            p = w.controller
            w.update_pomodoro(50)
            w.pom_command("start", 51)
            self.assertEqual(p.break_action, "stretch")
            if case in ("head", "drag"):
                p.on_pointer_down(1, 1, p.anchor, True, HitRegion.HEAD)
                if case == "drag":
                    p.on_pointer_move(1, Point(p.anchor.x, p.anchor.y - 50))
                    self.assertEqual(p.state, PetState.DRAGGING)
                else:
                    p.on_pointer_up(1, p.anchor)
                    self.assertEqual(p.reaction_region, HitRegion.HEAD)
            elif case == "ball":
                self.assertTrue(p.start_snowball_round())
            elif case == "size":
                p.set_size_percent(75)
            elif case == "reset":
                p.reset_position(w._screen_info())
            elif case == "full":
                p.suspend_for_fullscreen()
            elif case == "screen":
                p.set_work_area(Rect(0, 0, 900, 700))
            else:
                p.set_visible(False)
            self.assertIsNone(p.break_action, case)
            self.assertEqual(w.pomodoro.completed_focus_count, 1)
            self.assertEqual(w.pomodoro.remaining_ms(61), 90)

    def test_support(self):
        for count in (0, 3):
            w = self.make_window(count)
            p = w.controller
            p.work_area = Rect(0, 0, 1100, 800)
            def snap(x):
                return WindowSnapshot(WindowId(1, 2), Rect(x, 320, x+550, 650), 0)
            p.window_support = WindowSupport(snap(0).window_id, 200, snap(0).bounds)
            p.set_state(PetState.SITTING)
            p.update_window_support(snap(0), sampled_at_ms=0)
            w.update_pomodoro(50)
            w.pom_command("start", 51)
            p.update_window_support(snap(4), sampled_at_ms=50)
            self.assertEqual(p.anchor, Point(204, 320))
            self.assertEqual(p.break_action, "yawn" if count else "stretch")
            if count:
                p.update_window_support(snap(120), sampled_at_ms=100)
                self.assertTrue(p.balancing)
                self.assertIsNone(p.break_action)
            p.update_window_support(None)
            self.assertIsNone(p.break_action)
            self.assertIsNone(p.window_support)
            self.assertEqual(p.state, PetState.FALLING)
            self.assertEqual(w.pomodoro.completed_focus_count, count+1)
            self.assertEqual(w.pomodoro.status, "running")

