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
        from platform_adapters import configure_window
        configure_window(self,"prop",owner.services)
        self.clicked = clicked
        side = round(radius * 2)
        self.setFixedSize(side, side)
        dpr=owner.render_dpr()
        self.image = QImage(round(side*dpr), round(side*dpr), QImage.Format.Format_ARGB32_Premultiplied)
        self.image.setDevicePixelRatio(dpr)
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
        mask=self.image.scaled(side,side)
        mask.setDevicePixelRatio(1)
        self.setMask(QBitmap.fromImage(mask.createAlphaMask()))

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.drawImage(0, 0, self.image)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked()
            event.accept()
        else:
            event.ignore()
