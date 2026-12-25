import os
import unittest
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from main import QApplication, PetWindow, PetSettings
from pomodoro import PomodoroTimer
from pet_core import PetController, PetState, PetMode, Rect, Point, HitRegion


class FocusTests(unittest.TestCase):
    def test_fractional_start(self):
        t = PomodoroTimer()
        for now in (1234567.123456789, 1048575.2, 8000000.000000001):
            t.start(now)
            self.assertEqual(t.display(now), "25:00")
            t.stop()

    def test_deadline(self):
        t = PomodoroTimer()
        t.start(0)
        t.start(100)
        self.assertEqual(t.display(999), '25:00')
        t.pause(600000)
        t.pause(700000)
        self.assertEqual(t.display(9000000), '15:00')
        t.resume(9000000)
        t.resume(9000100)
        self.assertEqual(t.display(9899999), '00:01')
        self.assertEqual(t.update(99999999).phase, 'focus')
        self.assertIsNone(t.update(99999999))
        self.assertEqual(t.completed_focus_count, 1)

    def test_cycle(self):
        t = PomodoroTimer(100, 50, 75)
        for i in range(1, 5):
            t.start(i*500)
            t.update(i*500+100)
            self.assertEqual(t.status, 'ready')
            self.assertEqual(t.phase, 'short_break' if i < 4 else 'long_break')
            t.start(i*500+110)
            t.stop()
            self.assertEqual(t.completed_focus_count, i)
            t.start(i*500+200)
            t.update(i*500+300)
            self.assertEqual(t.phase, 'focus')
        self.assertEqual(t.completed_focus_count, 0)

    def test_quiet(self):
        p = PetController()
        p.initialize_pet(Rect(0,0,900,700))
        p.start_snowball_round()
        p.set_focus_active(True)
        self.assertIsNone(p.snowball_round)
        self.assertFalse(p.start_snowball_round())
        for i in range(200):
            p.tick(i*50, p.anchor)
        self.assertEqual((p.state,p.look_direction), (PetState.IDLE,0))
        p.set_mode(PetMode.STAY)
        p.set_focus_active(False)
        self.assertTrue(p.play_focus_celebration())
        for i in range(201,216):
            p.tick(i*50)
        self.assertIsNone(p.celebration_ms)
        self.assertTrue(p.start_snowball_round())


class FocusWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.p = PetController()
        self.w = PetWindow(self.p, PetSettings())
        self.addCleanup(self.w.quit)
        self.w.pomodoro = PomodoroTimer(100, 50, 75)

    def test_hidden_and_deadline_race(self):
        w = self.w
        w.pom_command("start", 10)
        w.set_requested_visible(False)
        w.pom_command("stop", 110)
        self.assertIsNone(self.p.celebration_ms)
        self.assertIn("专注完成 · 开始短休", w.pom_status.text())
        self.assertIn("1/4", w.pom_status.text())
        self.assertIsNone(w.update_pomodoro(120))
        self.assertEqual(w.pomodoro.status, "ready")

    def test_interaction_while_paused_and_rest(self):
        w, p = self.w, self.p
        w.pom_command("start", 0)
        w.pom_command("pause", 10)
        self.assertTrue(p.focus_active)
        self.assertFalse(p.start_snowball_round())
        p.on_pointer_down(1, 1, p.anchor, True, HitRegion.HEAD)
        p.on_pointer_up(1, p.anchor)
        self.assertEqual(p.state, PetState.REACTING)
        p.on_pointer_down(1, 1, p.anchor, True)
        p.on_pointer_move(1, Point(p.anchor.x, p.anchor.y - 20))
        self.assertEqual(p.state, PetState.DRAGGING)
        p.on_pointer_up(1, Point(p.anchor.x, p.anchor.y - 80))
        self.assertEqual(p.state, PetState.FALLING)
        for i in range(40):
            p.tick(50 * i)
        self.assertEqual(p.state, PetState.IDLE)
        with patch("main.save_settings") as save:
            w.set_mode(PetMode.STAY)
            self.assertEqual(save.call_args.args[0].mode, PetMode.STAY)
            w.set_size_percent(75)
            with patch.object(w.windows, "read_foreground_window", return_value=None):
                w.reset_position()
        self.assertEqual(w.pomodoro.remaining_ms(5000), 90)
        w.pom_command("resume", 5000)
        w.update_pomodoro(5090)
        self.assertEqual(p.celebration_ms, 0)
        p.last_tick_ms = 5100
        p.tick(5150)
        w.update_pomodoro(5150)
        self.assertEqual(p.celebration_ms, 50)
        self.assertIsNone(p.next_walk_delay_ms)
        w.pom_command("start", 5160)
        self.assertTrue(p.start_snowball_round())

    def test_busy_completion(self):
        for state in (PetState.REACTING, PetState.DRAGGING, PetState.FALLING, PetState.LANDING):
            self.w.pomodoro = PomodoroTimer(10)
            self.w.pom_command("start", 0)
            self.p.set_state(state)
            self.w.update_pomodoro(10)
            self.assertEqual(self.p.state, state)
            self.assertIsNone(self.p.celebration_ms)
