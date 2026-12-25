import unittest
from dataclasses import replace

from fullscreen import ForegroundWindowSnapshot, FullscreenVisibility, is_fullscreen_on
from pet_core import (Config, HitRegion, PetController, PetMode, PetState, Point, Rect,
                      WindowId, WindowSnapshot, WindowSupport)
from screen_utils import ScreenInfo


SCREEN = ScreenInfo("main", True, Rect(0, 0, 800, 560), Point(0, 0), Point(0, 0),
                    1, Rect(0, 0, 800, 600))


class SnowballTests(unittest.TestCase):
    def setUp(self):
        self.pet = PetController()
        self.pet.initialize_pet(SCREEN.work_area)
        self.pet.set_screens([SCREEN])

    def test_complete_round_in_both_modes_near_both_edges(self):
        for mode in PetMode:
            for x in (76, 400, 724):
                self.pet.anchor = Point(x, 560)
                self.pet.set_mode(mode)
                self.assertTrue(self.pet.start_snowball_round())
                self.assertFalse(self.pet.start_snowball_round())
                game = self.pet.snowball_round
                self.pet.click_snowball()
                target = game.roll_target_x
                self.pet.click_snowball()
                self.assertEqual(game.roll_target_x, target)
                seen = set()
                previous_ball_x = game.ball_x
                for _ in range(400):
                    seen.add(game.phase)
                    self.pet.tick_snowball(16)
                    self.assertGreaterEqual(game.ball_x, 14)
                    self.assertLessEqual(game.ball_x, 786)
                    self.assertGreaterEqual((game.ball_x - previous_ball_x) * game.direction, 0)
                    previous_ball_x = game.ball_x
                    self.assertEqual(self.pet.anchor.y, 560)
                    if self.pet.snowball_round is None:
                        break
                self.assertIsNone(self.pet.snowball_round)
                self.assertEqual(seen, {"chasing", "pouncing"})
                self.assertEqual(self.pet.state, PetState.IDLE)
                self.assertEqual(self.pet.mode, mode)

    def test_unavailable_and_no_room_and_timeout(self):
        for state in (PetState.DRAGGING, PetState.FALLING, PetState.REACTING, PetState.LANDING):
            self.pet.set_state(state)
            self.assertFalse(self.pet.start_snowball_round())
        self.pet.set_state(PetState.IDLE)
        self.assertTrue(self.pet.start_snowball_round())
        self.pet.tick_snowball(15000)
        self.assertIsNone(self.pet.snowball_round)
        self.pet.set_work_area(Rect(0, 0, 170, 560))
        self.pet.anchor = Point(85, 560)
        self.assertFalse(self.pet.start_snowball_round())

    def test_press_pause_miss_cancel_click_and_drag(self):
        self.pet.start_snowball_round()
        self.pet.click_snowball()
        point = self.pet.anchor
        self.pet.on_pointer_down(0, 1, point, True, HitRegion.HEAD)
        ball = self.pet.snowball_round.ball_x
        self.pet.tick_snowball(100)
        self.assertEqual(self.pet.snowball_round.ball_x, ball)
        self.pet.cancel_pointer(0)
        self.pet.tick_snowball(50)
        self.assertNotEqual(self.pet.snowball_round.ball_x, ball)
        point = self.pet.anchor
        self.pet.on_pointer_down(0, 1, point, True, HitRegion.HEAD)
        self.pet.on_pointer_up(0, point, False)
        self.assertIsNotNone(self.pet.snowball_round)
        self.pet.on_pointer_down(0, 1, point, True, HitRegion.HEAD)
        self.pet.on_pointer_up(0, point, True)
        self.assertIsNone(self.pet.snowball_round)
        self.assertEqual(self.pet.reaction_region, HitRegion.HEAD)
        self.pet.cancel_snowball_round()
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.pet.set_state(PetState.IDLE)
        self.pet.start_snowball_round()
        self.pet.on_pointer_down(0, 1, point, True)
        self.pet.on_pointer_move(0, Point(point.x + 10, point.y - 10))
        self.assertIsNone(self.pet.snowball_round)
        self.assertEqual(self.pet.state, PetState.DRAGGING)
        self.pet.cancel_snowball_round()
        self.assertEqual(self.pet.state, PetState.DRAGGING)

    def test_all_settings_and_screen_changes_cleanup(self):
        operations = [lambda: self.pet.set_mode(PetMode.STAY),
                      lambda: self.pet.set_size_percent(125),
                      lambda: self.pet.set_visible(False),
                      lambda: self.pet.set_work_area(SCREEN.work_area),
                      lambda: self.pet.reset_position(SCREEN),
                      lambda: self.pet.set_screens([SCREEN]),
                      lambda: self.pet.suspend_for_fullscreen()]
        for operation in operations:
            self.setUp()
            self.assertTrue(self.pet.start_snowball_round())
            operation()
            self.assertIsNone(self.pet.snowball_round)
            self.pet.cancel_snowball_round()


class FullscreenTests(unittest.TestCase):
    def test_geometry_maximized_captionless_other_screen_and_exclusions(self):
        snapshot = ForegroundWindowSnapshot(WindowId(1, 2), Rect(0, 0, 800, 600))
        self.assertTrue(is_fullscreen_on(SCREEN, snapshot))
        self.assertTrue(is_fullscreen_on(SCREEN, replace(snapshot, maximized=True)))
        self.assertFalse(is_fullscreen_on(SCREEN, replace(snapshot, maximized=True, has_caption=True)))
        self.assertFalse(is_fullscreen_on(SCREEN, replace(snapshot, excluded=True)))
        self.assertFalse(is_fullscreen_on(SCREEN, replace(snapshot, bounds=Rect(800, 0, 1600, 600))))
        self.assertFalse(is_fullscreen_on(SCREEN, replace(snapshot, bounds=SCREEN.work_area)))

    def test_samples_unknown_timeout_and_tray_menu(self):
        policy = FullscreenVisibility(Config())
        policy.sample(True, 0)
        self.assertTrue(policy.fullscreen_suppressed)
        policy.sample(None, 200)
        policy.sample(None, 1000)
        self.assertTrue(policy.fullscreen_suppressed)
        policy.sample(False, 1100, menu_open=True)
        policy.sample(False, 1200, menu_open=True)
        self.assertTrue(policy.fullscreen_suppressed)
        policy.sample(False, 1400)
        policy.sample(None, 1450)
        policy.sample(False, 1500)
        self.assertTrue(policy.fullscreen_suppressed)
        policy.sample(False, 1700)
        self.assertFalse(policy.fullscreen_suppressed)
        policy.sample(True, 1800)
        for time in (2000, 2200, 2400, 2600, 2800, 3000, 3200):
            policy.sample(None, time)
        self.assertFalse(policy.fullscreen_suppressed)

    def test_requested_visibility_combinations(self):
        policy = FullscreenVisibility(Config())
        for requested in (True, False):
            for suppressed in (True, False):
                policy.requested_visible = requested
                policy.fullscreen_suppressed = suppressed
                self.assertEqual(policy.effective_visible, requested and not suppressed)

    def test_suspend_preserves_support_restore_valid_or_missing_and_resets_clock(self):
        for valid in (True, False):
            pet = PetController()
            pet.initialize_pet(SCREEN.work_area)
            bounds = Rect(100, 300, 600, 500)
            pet.window_support = WindowSupport(WindowId(1, 2), 150, bounds)
            pet.anchor = Point(250, 300)
            pet.set_state(PetState.SITTING)
            pet.suspend_for_fullscreen()
            pet.tick(50000)
            self.assertEqual(pet.anchor, Point(250, 300))
            self.assertIsNotNone(pet.window_support)
            snapshot = WindowSnapshot(WindowId(1, 2), Rect(200, 320, 700, 520), 0)
            pet.resume_from_fullscreen(SCREEN.work_area, snapshot if valid else None)
            self.assertTrue(pet.visible)
            self.assertIsNone(pet.last_tick_ms)
            if valid:
                self.assertEqual(pet.anchor, Point(350, 320))
                self.assertEqual(pet.state, PetState.SITTING)
            else:
                self.assertEqual(pet.state, PetState.FALLING)
                self.assertFalse(pet.fall_can_land_on_window)


if __name__ == "__main__":
    unittest.main()
