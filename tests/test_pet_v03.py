import unittest

from pet_core import (PetController, PetMode, PetState, Point, Rect,
                      WindowId, WindowSnapshot, WindowSupport)


def window(hwnd, left, top, right, z=0):
    return WindowSnapshot(WindowId(hwnd, hwnd + 100), Rect(left, top, right, 550), z)


class WindowInteractionTests(unittest.TestCase):
    def setUp(self):
        self.pet = PetController()
        self.pet.initialize_pet(Rect(0, 0, 800, 600))
        self.pet.anchor = Point(300, 200)

    def test_crossed_ledge_order_and_invalid_x(self):
        lower = window(1, 200, 360, 500)
        upper_back = window(2, 200, 300, 500, 2)
        upper_front = window(3, 200, 300, 500, 0)
        picked = self.pet.select_window_landing(280, 400, 300,
                                                 [lower, upper_back, upper_front])
        self.assertEqual(picked, upper_front)
        self.assertIsNone(self.pet.select_window_landing(310, 400, 300, [upper_front]))
        self.assertIsNone(self.pet.select_window_landing(280, 400, 190, [upper_front]))

    def test_fast_fall_lands_and_sits_then_clicks(self):
        ledge = window(1, 200, 230, 500)
        self.pet.set_state(PetState.FALLING)
        self.pet.fall_can_land_on_window = True
        self.pet.velocity_y = 1000
        self.pet.update_fall(0.05, [ledge], lambda _id: ledge)
        self.assertEqual(self.pet.anchor, Point(300, 230))
        self.assertEqual(self.pet.state, PetState.LANDING)
        self.assertIsNotNone(self.pet.window_support)
        self.pet.tick(0)
        for t in range(50, 251, 50):
            self.pet.tick(t)
        self.assertEqual(self.pet.state, PetState.SITTING)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True)
        self.pet.on_pointer_up(0, self.pet.anchor, True)
        self.assertEqual(self.pet.state, PetState.REACTING)
        for t in range(300, 751, 50):
            self.pet.tick(t)
        self.assertEqual(self.pet.state, PetState.SITTING)
        self.assertEqual(self.pet.anchor.y, 230)

    def test_revalidation_and_detach_only_falls_to_ground(self):
        ledge = window(1, 200, 230, 500)
        self.pet.set_state(PetState.FALLING)
        self.pet.fall_can_land_on_window = True
        self.pet.update_fall(0.2, [ledge], lambda _id: None)
        self.assertIsNone(self.pet.window_support)
        self.pet.anchor = Point(300, 230)
        self.pet.window_support = WindowSupport(ledge.window_id, 100, ledge.bounds)
        self.pet.set_state(PetState.SITTING)
        self.pet.update_window_support(None)
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.assertFalse(self.pet.fall_can_land_on_window)
        self.pet.update_fall(1, [window(2, 200, 300, 500)])
        self.assertIsNone(self.pet.window_support)
        self.assertEqual(self.pet.anchor.y, 600)

    def test_follow_resize_clamps_offset_and_mode_preserves_support(self):
        original = window(1, 200, 300, 500)
        self.pet.anchor = Point(450, 300)
        self.pet.window_support = WindowSupport(original.window_id, 250, original.bounds)
        self.pet.set_state(PetState.SITTING)
        resized = window(1, 300, 320, 520)
        self.pet.update_window_support(resized)
        self.assertEqual(self.pet.anchor, Point(432, 320))
        self.assertEqual(self.pet.window_support.offset_x, 132)
        self.pet.set_mode(PetMode.STAY)
        self.assertEqual(self.pet.state, PetState.SITTING)
        self.assertIsNotNone(self.pet.window_support)
        self.pet.set_mode(PetMode.ROAM)
        self.assertEqual(self.pet.state, PetState.SITTING)
        self.pet.set_visible(False)
        self.assertIsNone(self.pet.window_support)
        self.assertEqual(self.pet.anchor.y, 600)

    def test_drag_cancel_cannot_land_on_window(self):
        ledge = window(1, 200, 300, 500)
        self.pet.anchor = Point(300, 300)
        self.pet.window_support = WindowSupport(ledge.window_id, 100, ledge.bounds)
        self.pet.set_state(PetState.SITTING)
        self.pet.on_pointer_down(0, 1, self.pet.anchor, True)
        self.pet.on_pointer_move(0, Point(310, 290))
        self.pet.on_pointer_move(0, Point(310, 200))
        self.assertIsNone(self.pet.window_support)
        self.pet.cancel_pointer(0)
        self.assertEqual(self.pet.state, PetState.FALLING)
        self.assertFalse(self.pet.fall_can_land_on_window)


if __name__ == "__main__":
    unittest.main()
