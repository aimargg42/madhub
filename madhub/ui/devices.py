"""Bloque desplegable de un dispositivo en el menú lateral."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from . import theme
from .widgets import label


class DeviceIcon(QWidget):
    def __init__(self, kind: str):
        super().__init__()
        self.kind = kind
        self.active = False
        self.setFixedSize(34, 34)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor(theme.ACCENT if self.active else theme.TEXT)
        painter.setPen(QPen(color, 2))
        if self.kind == "mouse":
            painter.drawRoundedRect(QRectF(8, 3, 18, 28), 9, 9)
            painter.drawLine(QPointF(17, 9), QPointF(17, 14))
            return
        painter.drawRoundedRect(QRectF(2, 8, 30, 19), 4, 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(color)
        for y in (12.5, 17):
            for x in range(6, 28, 5):
                painter.drawRect(QRectF(x, y, 2.5, 2.5))
        painter.drawRect(QRectF(11, 21.5, 12, 2.5))


class Chevron(QWidget):
    def __init__(self):
        super().__init__()
        self.is_open = True
        self.setFixedSize(16, 16)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(theme.MUTED), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        points = [(3, 5.5), (8, 10.5), (13, 5.5)] if self.is_open else [(5.5, 3), (10.5, 8), (5.5, 13)]
        path = QPainterPath(QPointF(*points[0]))
        for point in points[1:]:
            path.lineTo(*point)
        painter.drawPath(path)


class DeviceSection(QFrame):
    toggled = Signal(bool)

    def __init__(self, name: str, kind: str, extra: QWidget | None = None):
        super().__init__()
        self.setObjectName("device")
        self.name = name
        self.is_open = True
        box = QVBoxLayout(self)
        box.setContentsMargins(1, 1, 1, 1)
        box.setSpacing(0)
        self.header = QPushButton()
        self.header.setObjectName("deviceHeader")
        self.header.setFixedHeight(66)
        self.header.setCursor(Qt.PointingHandCursor)
        self.header.clicked.connect(self._on_click)
        row = QHBoxLayout(self.header)
        row.setContentsMargins(12, 8, 12, 8)
        row.setSpacing(10)
        self.icon = DeviceIcon(kind)
        row.addWidget(self.icon)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        first = QHBoxLayout()
        first.addWidget(label(name, "deviceName"))
        if extra:
            first.addSpacing(8)
            first.addWidget(extra)
        first.addStretch(1)
        texts.addLayout(first)
        self.status = label("", "deviceStatus")
        texts.addWidget(self.status)
        row.addLayout(texts, 1)
        self.chevron = Chevron()
        row.addWidget(self.chevron)
        for widget in self.header.findChildren(QWidget):
            widget.setAttribute(Qt.WA_TransparentForMouseEvents)
        box.addWidget(self.header)
        self.body = QWidget()
        self.body.setObjectName("clear")
        self._pages = QVBoxLayout(self.body)
        self._pages.setContentsMargins(8, 0, 8, 8)
        self._pages.setSpacing(2)
        box.addWidget(self.body)

    def add(self, widget: QWidget) -> None:
        self._pages.addWidget(widget)

    def _on_click(self) -> None:
        self.set_open(not self.is_open)
        self.toggled.emit(self.is_open)

    def set_open(self, is_open: bool) -> None:
        self.is_open = self.chevron.is_open = is_open
        self.body.setVisible(is_open)
        self.chevron.update()
        self._describe()

    def set_current(self, current: bool) -> None:
        self.icon.active = current
        self.icon.update()
        self.setProperty("current", current)
        self.style().unpolish(self)
        self.style().polish(self)

    def set_status(self, text: str, connected: bool) -> None:
        color = theme.OK if connected else theme.BAD
        self._status = text
        self.status.setText(f'<span style="color:{color}">●</span> {text}')
        self._describe()

    def _describe(self) -> None:
        state = "desplegado" if self.is_open else "plegado"
        self.header.setAccessibleName(f"{self.name}, {getattr(self, '_status', '')}, {state}")
