"""Generate a local contact sheet for checking V1.1 poses, without a desktop."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtGui import QColor, QImage, QPainter
from pet_art import get_frame
from pet_core import HitRegion, PetState

poses = [
    (PetState.IDLE, {}),
    (PetState.REACTING, {"reaction_region": HitRegion.HEAD}),
    (PetState.REACTING, {"reaction_region": HitRegion.BODY}),
    (PetState.SITTING, {}),
    (PetState.SITTING, {"balancing": True}),
    (PetState.REACTING, {"reaction_region": HitRegion.HEAD, "reaction_from_sitting": True}),
    (PetState.WALKING, {"facing": -1}),
    (PetState.DRAGGING, {}),
    (PetState.LANDING, {}),
]
canvas = QImage(540, 570, QImage.Format.Format_ARGB32)
canvas.fill(QColor("#f0e8dc"))
painter = QPainter(canvas)
for i, (state, options) in enumerate(poses):
    painter.drawImage((i % 3) * 180, (i // 3) * 190,
                      get_frame(state, 100, outfit="red_scarf", **options).image)
painter.end()
destination = Path(__file__).resolve().parents[1] / "build" / "v11-poses.png"
destination.parent.mkdir(parents=True, exist_ok=True)
canvas.save(str(destination))
print(destination)
