import unittest
from PySide6.QtCore import Qt
from pet_art import get_frame
from pet_core import PetState
from motion_art import WALK_MS


class AnimationTests(unittest.TestCase):
    def test_walk_cycle_and_mirror(self):
        def frame(t, facing=1):
            return get_frame(PetState.WALKING, t, facing, outfit="christmas").image
        self.assertEqual(frame(0), frame(WALK_MS))
        frames = [frame(t) for t in range(0, WALK_MS, 30)]
        for i, image in enumerate(frames):
            self.assertNotEqual(image, frames[i-1])
            self.assertEqual(image.flipped(Qt.Orientation.Horizontal), frame(i*30, -1))

    def test_scarf_stays_below_walking_muzzle(self):
        for t in range(0, WALK_MS, 60):
            for size in (75,100,125):
                def face(outfit):
                    img = get_frame(PetState.WALKING,t,size_percent=size,outfit=outfit).image
                    return img.copy(*(round(x*size/100) for x in (118,92,34,25)))
                self.assertEqual(face("none"),face("red_scarf"))

    def test_intermediate_frames(self):
        for state, times in ((PetState.IDLE,(1400,1430,1460,1490)),
                             (PetState.REACTING,(20,50,80,120)),
                             (PetState.STRETCHING,(30,90,150,210))):
            frames = [get_frame(state,t).image for t in times]
            for i, image in enumerate(frames):
                self.assertNotIn(image,frames[:i])

