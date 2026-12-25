"""A focus-free, circular hit region for the one active snowball."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QBitmap, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget


class SnowballWindow(QWidget):
    def __init__(self, owner: QWidget, radius: float, clicked) -> None:
        super().__init__(owner, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clicked = clicked
        side = round(radius * 2)
        self.setFixedSize(side, side)
        self.image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
        self.image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(self.image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#a4cbdc"), 1.5))
        painter.setBrush(QColor("#ecf8ff"))
        painter.drawEllipse(1, 1, side - 2, side - 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(5, 4, side // 3, side // 3)
        painter.end()
        self.setMask(QBitmap.fromImage(self.image.createAlphaMask()))

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawImage(0, 0, self.image)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked()
            event.accept()
        else:
            event.ignore()
