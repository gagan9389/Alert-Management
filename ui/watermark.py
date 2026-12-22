from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget


class Watermark(QWidget):
    """Translucent diagonal watermark overlay."""

    def __init__(self, parent, text: str = "ALERT MONITOR") -> None:
        super().__init__(parent)
        self.text = text

        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)

        self.setGeometry(parent.rect())
        parent.installEventFilter(self)
        self.show()
        self.raise_()

    def eventFilter(self, obj, event):
        if obj is self.parentWidget() and event.type() == event.Type.Resize:
            self.setGeometry(obj.rect())
        return super().eventFilter(obj, event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)

        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(-25)

        font = QFont("Segoe UI", 48, QFont.Bold)
        painter.setFont(font)
        painter.setPen(QColor(130, 170, 255, 25))
        painter.drawText(
            self.rect().translated(-self.width() // 2, -self.height() // 2),
            Qt.AlignCenter,
            self.text,
        )
