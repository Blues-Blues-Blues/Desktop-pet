import unittest

from pet_core import PetController, PetState, Point, Rect


class PetControllerTests(unittest.TestCase):
    def setUp(self):
        self.pet = PetController()
        self.pet.initialize_pet(Rect(0, 0, 800, 600))

    def press(self):
        p = self.pet.anchor
        self.assertTrue(self.pet.on_pointer_down(0, 1, p, True))
        return p

    def test_spawn_and_click_threshold(self):
        self.assertEqual(self.pet.anchor, Point(700, 600))
        p = self.press()
        self.pet.on_pointer_up(0, Point(p.x + 3, p.y))
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.pet.tick(0)
        self.pet.tick(50)
        self.assertEqual(self.pet.state, PetState.REACTING)
        for t in range(100, 501, 50):
            self.pet.tick(t)
        self.assertEqual(self.pet.state, PetState.IDLE)

    def test_final_release_position_starts_drag_without_click(self):
        p = self.press()
        self.pet.on_pointer_up(0, Point(p.x + 10, p.y))
        self.assertEqual(self.pet.state, PetState.LANDING)  # grab offset keeps ground anchor
        self.assertIsNone(self.pet.press)

    def test_drag_fall_landing_and_regrab(self):
        p = self.press()
        self.pet.on_pointer_move(0, Point(p.x + 10, p.y - 10))
        self.assertEqual(self.pet.state, PetState.DRAGGING)
        self.pet.on_pointer_move(0, Point(p.x - 200, p.y - 200))
        dropped = self.pet.anchor
        self.assertLess(dropped.y, 600)
        self.pet.on_pointer_up(0, Point(p.x - 200, p.y - 200))
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.pet.tick(0)
        self.pet.tick(50)
        self.assertGreater(self.pet.anchor.y, dropped.y)
        falling = self.pet.anchor
        self.assertTrue(self.pet.on_pointer_down(0, 1, falling, True))
        self.pet.on_pointer_move(0, Point(falling.x + 10, falling.y))
        self.assertEqual(self.pet.state, PetState.DRAGGING)
        self.assertEqual(self.pet.anchor, falling)
        self.pet.cancel_pointer(0)
        self.assertEqual(self.pet.state, PetState.FALLING)
        for t in range(100, 2001, 50):
            self.pet.tick(t)
        self.assertEqual(self.pet.anchor.y, 600)
        self.assertEqual(self.pet.state, PetState.IDLE)

    def test_drag_bounds_and_hidden_reset(self):
        p = self.press()
        self.pet.on_pointer_move(0, Point(p.x + 10, p.y))
        self.pet.on_pointer_move(0, Point(-10000, -10000))
        self.assertEqual(self.pet.anchor, Point(76, 171))
        self.pet.set_visible(False)
        self.assertIsNone(self.pet.press)
        self.assertEqual(self.pet.anchor.y, 600)
        self.assertEqual(self.pet.state, PetState.IDLE)
        self.pet.set_visible(True)
        self.assertTrue(self.pet.visible)

    def test_reaction_click_ignored_but_drag_allowed(self):
        p = self.press()
        self.pet.on_pointer_up(0, p)
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.press()
        self.pet.on_pointer_up(0, p)
        self.assertEqual(self.pet.state, PetState.REACTING)
        self.press()
        self.pet.on_pointer_move(0, Point(p.x + 10, p.y))
        self.assertEqual(self.pet.state, PetState.DRAGGING)


if __name__ == "__main__":
    unittest.main()
