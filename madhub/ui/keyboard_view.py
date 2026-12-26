"""Dibujo del teclado."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QToolTip, QWidget

from .. import kb_layout as layout
from . import theme

GAP = 0.05                      # en anchos de tecla
MARGIN = 0.22
OFF = QColor("#2c2c33")
SHORT = {"Retroceso": "⌫", "Bloq Mayús": "Bloq May", "Mayús der.": "Mayús", "Ctrl der.": "Ctrl"}


def key_shape(key: layout.Key) -> QPainterPath:
    path = QPainterPath()
    rect = QRectF(key.x, key.row, key.width, 1).adjusted(GAP, GAP, -GAP, -GAP)
    path.addRoundedRect(rect, 0.12, 0.12)
    if key.code == 40:          # el Intro español ocupa dos filas
        lower = QPainterPath()
        lower.addRoundedRect(QRectF(key.x + 0.25, key.row, key.width - 0.25, 2)
                             .adjusted(GAP, GAP, -GAP, -GAP), 0.12, 0.12)
        path = path.united(lower)
    return path


class KeyboardView(QWidget):
    """Se elige una tecla con un clic; con ``drag``, también pasando por encima."""

    picked = Signal(int)
    stroke = Signal()           # empieza un clic, antes de la primera tecla

    def __init__(self, drag: bool = False):
        super().__init__()
        self.drag = drag
        self.colors: dict[int, str] = {}
        self.marks: dict[int, str] = {}         # tecla -> texto pequeño debajo del nombre
        self.tips: dict[int, str] = {}
        self.selected: int | None = None
        self._hover: int | None = None
        self._last: int | None = None
        self._shapes = {key.code: key_shape(key) for key in layout.KEYS}
        self.setMouseTracking(True)
        self.setMinimumSize(560, 185)
        policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def sizeHint(self) -> QSize:
        return QSize(800, self.heightForWidth(800))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return round(width * (layout.HEIGHT + 2 * MARGIN) / (layout.WIDTH + 2 * MARGIN))

    def show_keys(self, colors=None, marks=None, selected=None, tips=None) -> None:
        self.colors, self.marks = dict(colors or {}), dict(marks or {})
        self.selected, self.tips = selected, dict(tips or {})
        self.update()

    def _transform(self) -> tuple[float, float, float]:
        scale = min(self.width() / (layout.WIDTH + 2 * MARGIN),
                    self.height() / (layout.HEIGHT + 2 * MARGIN))
        return (scale, (self.width() - layout.WIDTH * scale) / 2,
                (self.height() - layout.HEIGHT * scale) / 2)

    def center(self, code: int) -> QPointF:
        """Centro de una tecla en el control."""
        scale, dx, dy = self._transform()
        key = layout.BY_CODE[code]
        return QPointF(dx + (key.x + key.width / 2) * scale, dy + (key.row + 0.5) * scale)

    def _at(self, position) -> int | None:
        scale, dx, dy = self._transform()
        point = QPointF((position.x() - dx) / scale, (position.y() - dy) / scale)
        return next((code for code, shape in self._shapes.items() if shape.contains(point)), None)

    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.LeftButton:
            return
        self._last = self._at(event.position())
        if self._last is not None:
            self.stroke.emit()
            self.picked.emit(self._last)

    def mouseMoveEvent(self, event) -> None:
        code = self._at(event.position())
        if code != self._hover:
            self._hover = code
            self.setCursor(Qt.ArrowCursor if code is None else Qt.PointingHandCursor)
            QToolTip.showText(event.globalPosition().toPoint(), self.tips.get(code, ""), self)
            self.update()
        if self.drag and event.buttons() & Qt.LeftButton and code not in (None, self._last):
            if self._last is None:
                self.stroke.emit()
            self._last = code
            self.picked.emit(code)

    def leaveEvent(self, _event) -> None:
        self._hover = None
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        scale, dx, dy = self._transform()
        painter.translate(dx, dy)
        painter.scale(scale, scale)
        painter.setPen(QPen(QColor(theme.LINE), 1.5 / scale))
        painter.setBrush(QColor(theme.SIDE))
        painter.drawRoundedRect(QRectF(0, 0, layout.WIDTH, layout.HEIGHT)
                                .adjusted(-MARGIN * .8, -MARGIN * .8, MARGIN * .8, MARGIN * .8), .3, .3)
        for key in layout.KEYS:
            fill = QColor(self.colors.get(key.code, OFF))
            hover = key.code == self._hover
            if key.code == self.selected:
                pen = QPen(QColor(theme.ACCENT), 3 / scale)
            else:
                pen = QPen(QColor("#8a8a96" if hover else "#45454e"), (2 if hover else 1) / scale)
            painter.setPen(pen)
            painter.setBrush(fill)
            painter.drawPath(self._shapes[key.code])

        painter.resetTransform()
        font = QFont(self.font())
        for key in layout.KEYS:
            fill = QColor(self.colors.get(key.code, OFF))
            light = 0.299 * fill.red() + 0.587 * fill.green() + 0.114 * fill.blue() > 140
            mark = self.marks.get(key.code)
            area = QRectF(dx + (key.x + GAP) * scale, dy + (key.row + GAP) * scale,
                          (key.width - 2 * GAP) * scale, (1 - 2 * GAP) * scale)
            text = SHORT.get(key.label, key.label)
            top = area.adjusted(2, 2, -2, -area.height() * 0.42) if mark else area.adjusted(2, 0, -2, 0)
            painter.setPen(QColor(theme.ON_ACCENT if light else theme.TEXT))
            self._text(painter, font, top, text, scale * (0.34 if len(text) == 1 else 0.24))
            if mark:
                painter.setPen(QColor(theme.ACCENT))
                self._text(painter, font, area.adjusted(2, area.height() * 0.5, -2, -2), mark, scale * 0.22)

    @staticmethod
    def _text(painter, font, area, text, pixels) -> None:
        """Encoge el texto hasta que quepa y, si aun así no cabe, lo recorta."""
        for size in range(max(8, round(pixels)), 7, -1):
            font.setPixelSize(size)
            painter.setFont(font)
            if painter.fontMetrics().horizontalAdvance(text) <= area.width():
                break
        text = painter.fontMetrics().elidedText(text, Qt.ElideRight, int(area.width()) + 1)
        painter.drawText(area, Qt.AlignCenter, text)
