"""Render snapshots from the same QPainter frames used by PetWindow."""
from pathlib import Path
import sys

from PySide6.QtGui import QImage, QPainter, QColor

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from pet_art import get_frame, SIZE
from pet_core import PetState


def preview():
    width, height = SIZE
    image = QImage(width * 5, height * 4, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    for row in range(4):
        sitting = row % 2 == 1
        y = row * height
        painter.fillRect(0, y, image.width(), height, QColor("#eaf4f2" if row < 2 else "#f8f0df"))
        for col, progress in enumerate([0, .15, .5, .85, 1]):
            frame = get_frame(PetState.SITTING if sitting else PetState.IDLE, 0,
                              facing=-1 if sitting else 1,
                              outfit=["none", "christmas", "santa_hat", "red_scarf"][row],
                              break_action="stretch" if row < 2 else "yawn", progress=progress)
            if sitting:
                painter.fillRect(col * width, y + frame.anchor_in_frame.y(), width, 4, QColor("#769493"))
            painter.drawImage(col * width, y, frame.image)
    painter.end()
    output = root / "build" / "v15-poses.png"
    output.parent.mkdir(exist_ok=True)
    if not image.save(str(output)):
        raise OSError(output)
    print(output)


if __name__ == "__main__":
    preview()

