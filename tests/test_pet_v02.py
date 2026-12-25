import unittest
from random import Random

from pet_core import Config, PetController, PetMode, PetState, Point, Rect


FAST = Config(ambient_enabled=False, idle_before_walk_ms=(100, 100), walk_distance_px=(20, 20),
              walk_speed_px_per_sec=200, sit_duration_ms=(100, 100),
              stretch_duration_ms=150, nap_duration_ms=150)


class AutonomousTests(unittest.TestCase):
    def setUp(self):
        self.pet = PetController(FAST, Random(2))
        self.pet.initialize_pet(Rect(0, 0, 800, 600))

    def advance(self, start, end, cursor=None):
        for t in range(start, end + 1, 50):
            self.pet.tick(t, cursor)

    def test_two_cycles_alternate_rest_actions(self):
        seen = []
        self.pet.tick(0)
        for t in range(50, 2001, 50):
            self.pet.tick(t)
            if not seen or seen[-1] != self.pet.state:
                seen.append(self.pet.state)
            self.assertEqual(self.pet.anchor.y, 600)
            self.assertGreaterEqual(self.pet.anchor.x, 76)
            self.assertLessEqual(self.pet.anchor.x, 724)
            if PetState.NAPPING in seen:
                break
        self.assertIn(PetState.WALKING, seen)
        self.assertEqual(seen.count(PetState.SITTING), 2)
        self.assertLess(seen.index(PetState.STRETCHING), seen.index(PetState.NAPPING))

    def test_edge_walk_chooses_available_side_and_stops(self):
        self.pet.anchor = Point(724, 600)
        self.pet.facing = 1
        self.pet.start_walk()
        self.assertEqual(self.pet.facing, -1)
        self.assertEqual(self.pet.walk_target_x, 704)
        self.pet.update_walk(1)
        self.assertEqual(self.pet.anchor, Point(704, 600))
        self.assertEqual(self.pet.state, PetState.SITTING)

    def test_look_hysteresis_and_stay(self):
        self.pet.config = Config()
        self.pet.set_state(PetState.IDLE)
        center = Point(self.pet.anchor.x, self.pet.anchor.y - 85.5)
        self.pet.tick(0, Point(center.x - 100, center.y))
        self.pet.tick(50, Point(center.x - 100, center.y))
        self.assertEqual(self.pet.look_direction, -1)
        self.pet.tick(100, Point(center.x - 125, center.y))
        self.assertEqual(self.pet.look_direction, -1)
        self.pet.tick(150, Point(center.x - 150, center.y))
        self.assertEqual(self.pet.look_direction, 0)
        self.pet.set_mode(PetMode.STAY)
        self.pet.tick(200, Point(center.x - 20, center.y))
        self.assertEqual(self.pet.look_direction, 0)

    def test_press_pauses_and_miss_resumes_then_click_interrupts(self):
        self.pet.tick(0)
        self.pet.tick(50)
        p = self.pet.anchor
        self.assertTrue(self.pet.on_pointer_down(0, 1, p, True))
        self.advance(100, 600)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.assertEqual(self.pet.state_elapsed_ms, 50)
        self.pet.on_pointer_up(0, p, False)
        self.pet.tick(650)
        self.assertEqual(self.pet.state, PetState.WALKING)
        moving = self.pet.anchor
        self.pet.on_pointer_down(0, 1, moving, True)
        self.advance(700, 900)
        self.assertEqual(self.pet.anchor, moving)
        self.pet.on_pointer_up(0, moving, True)
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.assertIsNone(self.pet.walk_target_x)

    def test_mode_switch_stops_and_hidden_mode_persists(self):
        self.pet.start_walk()
        self.pet.update_walk(0.05)
        x = self.pet.anchor.x
        self.pet.set_mode(PetMode.STAY)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.assertEqual(self.pet.anchor.x, x)
        self.assertIsNone(self.pet.walk_target_x)
        self.pet.tick(0)
        self.advance(50, 500)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.pet.set_visible(False)
        self.pet.set_visible(True)
        self.assertEqual(self.pet.mode, PetMode.STAY)
        self.pet.set_mode(PetMode.ROAM)
        self.advance(550, 700)
        self.assertEqual(self.pet.state, PetState.WALKING)

    def test_rest_click_and_nap_drag_keep_v01_fall(self):
        self.pet.set_state(PetState.SITTING)
        p = self.pet.anchor
        self.pet.on_pointer_down(0, 1, p, True)
        self.pet.on_pointer_up(0, p, True)
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.pet.set_state(PetState.NAPPING)
        self.pet.on_pointer_down(0, 1, p, True)
        self.pet.on_pointer_move(0, Point(p.x - 10, p.y - 10))
        self.pet.on_pointer_move(0, Point(p.x - 70, p.y - 100))
        self.assertEqual(self.pet.state, PetState.DRAGGING)
        self.pet.on_pointer_up(0, Point(p.x - 70, p.y - 100), False)
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.pet.set_mode(PetMode.STAY)
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.pet.tick(0)
        self.advance(50, 1200)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.assertEqual(self.pet.anchor.y, 600)


if __name__ == "__main__":
    unittest.main()
