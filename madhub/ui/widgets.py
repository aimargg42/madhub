"""Controles propios de la ventana."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLayout, QPushButton, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from . import theme

PRESET_COLORS = [
    ("Amarillo MadKat", "#feed00"), ("Rojo", "#ff0000"), ("Naranja", "#ff7a00"),
    ("Verde", "#00ff00"), ("Turquesa", "#00d2a0"), ("Cian", "#00ffff"), ("Azul", "#0000ff"),
    ("Morado", "#9b30ff"), ("Magenta", "#ff00ff"), ("Rosa", "#ff69b4"), ("Blanco", "#ffffff"),
]


def label(text: str, name: str = "", wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def button(text: str, on_click=None, name: str = "") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    if on_click:
        widget.clicked.connect(lambda: on_click())
    return widget


class Panel(QFrame):
    """Tarjeta con título y contenido en vertical."""

    def __init__(self, title: str = "", hint: str = ""):
        super().__init__()
        self.setObjectName("panel")
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(18, 16, 18, 18)
        self.box.setSpacing(12)
        if title:
            self.box.addWidget(label(title, "section"))
        if hint:
            self.box.addWidget(label(hint, "muted", wrap=True))


class Segmented(QWidget):
    """Fila de opciones excluyentes."""

    picked = Signal(object)

    def __init__(self):
        super().__init__()
        self._group = QButtonGroup(self)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(6)
        self._options: tuple = ()
        self._buttons: dict = {}

    def set_options(self, options) -> None:
        options = tuple(options)
        if options == self._options:
            return
        self._options = options
        for widget in self._buttons.values():
            self._group.removeButton(widget)
            widget.deleteLater()
        while self._row.count():
            self._row.takeAt(0)
        self._buttons = {}
        for value, text in options:
            widget = QPushButton(text)
            widget.setCheckable(True)
            widget.clicked.connect(lambda _=False, v=value: self.picked.emit(v))
            self._group.addButton(widget)
            self._row.addWidget(widget)
            self._buttons[value] = widget
        self._row.addStretch(1)

    def set_value(self, value) -> None:
        if value in self._buttons:
            self._buttons[value].setChecked(True)
        elif self._group.checkedButton():
            self._group.setExclusive(False)
            self._group.checkedButton().setChecked(False)
            self._group.setExclusive(True)


class Switch(QCheckBox):
    """Interruptor. Se maneja igual que una casilla, también con el teclado."""

    def __init__(self, text: str):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(28)

    def sizeHint(self) -> QSize:
        return QSize(56 + self.fontMetrics().horizontalAdvance(self.text()), 28)

    def hitButton(self, pos) -> bool:
        return self.rect().contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        track = QRectF(1, self.height() / 2 - 10, 38, 20)
        on = self.isChecked()
        painter.setPen(QPen(QColor(theme.TEXT if self.hasFocus() else theme.LINE), 1))
        painter.setBrush(QColor(theme.ACCENT if on else theme.RAISED))
        painter.drawRoundedRect(track, 10, 10)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.ON_ACCENT if on else theme.MUTED))
        painter.drawEllipse(QPointF(track.right() - 10 if on else track.left() + 10, track.center().y()), 6, 6)
        painter.setPen(QColor(theme.TEXT if self.isEnabled() else theme.MUTED))
        painter.drawText(self.rect().adjusted(50, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, self.text())


class ComboBox(QComboBox):
    """Con flecha propia: la hoja de estilos quita la del sistema."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(theme.MUTED), 1.6))
        x, y = self.width() - 16, self.height() / 2
        painter.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class Slider(QSlider):
    """No cambia con la rueda, para no tocar un ajuste al desplazar la página."""

    def wheelEvent(self, event) -> None:
        event.ignore()


class ValueSlider(QWidget):
    """Deslizador que solo avisa al soltarlo, para no saturar al ratón."""

    committed = Signal(int)

    def __init__(self, low: int, high: int, text=str):
        super().__init__()
        self._text = text
        self.slider = Slider(Qt.Horizontal)
        self.slider.setRange(low, high)
        self.slider.setPageStep(1)
        self.slider.setMinimumHeight(24)
        self.value_label = QLabel()
        self.value_label.setMinimumWidth(80)
        self.value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.slider, 1)
        row.addWidget(self.value_label)
        self.slider.valueChanged.connect(self._on_change)
        self.slider.sliderReleased.connect(lambda: self.committed.emit(self.slider.value()))

    def _on_change(self, value: int) -> None:
        self.value_label.setText(self._text(value))
        if not self.slider.isSliderDown() and not self.slider.signalsBlocked():
            self.committed.emit(value)

    def set_value(self, value: int) -> None:
        if self.slider.isSliderDown():
            return
        self.slider.blockSignals(True)
        self.slider.setValue(value)
        self.slider.blockSignals(False)
        self.value_label.setText(self._text(self.slider.value()))


class Swatch(QAbstractButton):
    def __init__(self, color: str, name: str = "", size: int = 30):
        super().__init__()
        self.color = color
        self.setFixedSize(size, size)
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(name or color)
        self.setAccessibleName(name or color)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        marked = self.isChecked() or self.hasFocus()
        painter.setPen(QPen(QColor(theme.TEXT if marked else theme.LINE), 2))
        painter.setBrush(QColor(self.color))
        inset = 2 if marked else 3
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), 7, 7)


def ask_color(parent, current: str) -> str | None:
    dialog = QColorDialog(QColor(current), parent)
    dialog.setWindowTitle("Elegir color")
    dialog.setOption(QColorDialog.DontUseNativeDialog)
    return dialog.selectedColor().name() if dialog.exec() else None


class ColorRow(QWidget):
    """Colores rápidos y uno personalizado."""

    picked = Signal(str)

    def __init__(self, columns: int = len(PRESET_COLORS)):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(6)
        self._swatches = []
        self._value = "#ffffff"
        for i, (name, color) in enumerate(PRESET_COLORS):
            swatch = Swatch(color, name)
            swatch.clicked.connect(lambda _=False, c=color: self.picked.emit(c))
            grid.addWidget(swatch, i // columns, i % columns)
            self._swatches.append(swatch)
        rows = (len(PRESET_COLORS) - 1) // columns
        if columns >= len(PRESET_COLORS):
            grid.addWidget(button("Otro color…", self._custom), 0, columns)
            grid.setColumnStretch(columns + 1, 1)
        else:
            grid.addWidget(button("Otro color…", self._custom), rows + 1, 0, 1, columns)

    def set_value(self, color: str) -> None:
        self._value = color
        for swatch in self._swatches:
            swatch.setChecked(swatch.color == color)

    def _custom(self) -> None:
        color = ask_color(self.window(), self._value)
        if color:
            self.picked.emit(color)


class ColorPopup(QFrame):
    """Los mismos colores, en una ventanita junto al botón."""

    picked = Signal(str)

    def __init__(self, parent, current: str):
        super().__init__(parent, Qt.Popup)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setObjectName("panel")
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 12, 12, 12)
        row = ColorRow(columns=4)
        row.set_value(current)
        row.picked.connect(self._on_pick)
        box.addWidget(row)

    def _on_pick(self, color: str) -> None:
        self.picked.emit(color)
        self.close()


class Battery(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(40, 20)
        self.level: int | None = None
        self.stale = True

    def set_state(self, level, stale: bool) -> None:
        self.level, self.stale = level, stale
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor(theme.MUTED), 1.5))
        painter.drawRoundedRect(QRectF(1, 2, 33, 16), 4, 4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.MUTED))
        painter.drawRoundedRect(QRectF(35.5, 7, 3, 6), 1, 1)
        if self.level is not None:
            painter.setBrush(battery_color(self.level, self.stale))
            painter.drawRoundedRect(QRectF(4, 5, max(2.0, 27 * self.level / 100), 10), 2, 2)


def battery_color(level: int, stale: bool) -> QColor:
    color = QColor(theme.BAD if level <= 15 else theme.WARN if level <= 40 else theme.OK)
    return color.darker(170) if stale else color


def tray_icon(level: int | None, stale: bool, charging: bool) -> QIcon:
    """Pila con el porcentaje dentro, legible a 16 px."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#646464") if level is None else battery_color(level, stale).darker(120))
    painter.drawRoundedRect(QRectF(1, 10, 57, 44), 8, 8)
    painter.drawRoundedRect(QRectF(58, 24, 5, 16), 2, 2)
    text = "?" if level is None else str(level)
    font = QFont("Segoe UI")
    font.setBold(True)
    font.setPixelSize(38 if len(text) < 3 else 29)
    painter.setFont(font)
    painter.setPen(QColor("white"))
    painter.drawText(QRectF(1, 9, 57, 44), Qt.AlignCenter, text)
    if charging:
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#1e1e23"))
        painter.drawEllipse(QPointF(12, 12), 12, 12)
        bolt = QPainterPath()
        points = [(13.5, 4), (7, 13), (11.5, 13), (10.5, 20), (17, 11), (12.5, 11)]
        bolt.moveTo(*points[0])
        for point in points[1:]:
            bolt.lineTo(*point)
        painter.setBrush(QColor("#ffcd28"))
        painter.drawPath(bolt)
    painter.end()
    return QIcon(pixmap)


class MouseView(QWidget):
    """Dibujo del ratón con sus seis botones; se elige uno haciendo clic."""

    picked = Signal(int)
    W, H = 330, 470

    # Número -> (posición de la etiqueta, punto del ratón que señala)
    TAGS = [((22, 118), (118, 118)), ((308, 78), (212, 78)), ((308, 126), (165, 126)),
            ((22, 196), (67, 196)), ((22, 252), (66, 252)), ((308, 236), (165, 236))]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(260, 370)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.selected = 0
        self._hover = -1
        self._shapes = self._build()

    def _build(self) -> list[QPainterPath]:
        self._body = QPainterPath()
        self._body.moveTo(165, 24)
        self._body.cubicTo(212, 24, 250, 42, 257, 66)
        self._body.cubicTo(264, 130, 250, 190, 260, 260)
        self._body.cubicTo(272, 370, 236, 446, 165, 446)
        self._body.cubicTo(94, 446, 58, 370, 70, 260)
        self._body.cubicTo(80, 190, 66, 130, 73, 66)
        self._body.cubicTo(80, 42, 118, 24, 165, 24)

        def cut(x, y, w, h):
            area = QPainterPath()
            area.addRect(x, y, w, h)
            return self._body.intersected(area)

        def rounded(x, y, w, h, r):
            path = QPainterPath()
            path.addRoundedRect(QRectF(x, y, w, h), r, r)
            return path

        logo = QPainterPath()
        for i, point in enumerate([(147, 228), (183, 228), (165, 247)]):
            logo.lineTo(*point) if i else logo.moveTo(*point)
        logo.closeSubpath()
        wheel_gap = rounded(146, 20, 38, 150, 16)
        return [cut(60, 20, 103, 172).subtracted(wheel_gap), cut(167, 20, 103, 172).subtracted(wheel_gap),
                rounded(153, 88, 24, 66, 11), rounded(64, 172, 10, 48, 5), rounded(62, 226, 10, 52, 5),
                logo]

    def _transform(self) -> tuple[float, float, float]:
        scale = min(self.width() / self.W, self.height() / self.H)
        return scale, (self.width() - self.W * scale) / 2, (self.height() - self.H * scale) / 2

    def _at(self, position) -> int:
        scale, dx, dy = self._transform()
        point = QPointF((position.x() - dx) / scale, (position.y() - dy) / scale)
        for i, (tag, _) in enumerate(self.TAGS):
            if (point - QPointF(*tag)).manhattanLength() < 20:
                return i
        for i in (2, 5, 3, 4, 0, 1):  # primero las piezas pequeñas
            if self._shapes[i].boundingRect().adjusted(-4, -4, 4, 4).contains(point):
                return i
        return -1

    def select(self, index: int) -> None:
        self.selected = index
        self.update()

    def mouseMoveEvent(self, event) -> None:
        self._hover = self._at(event.position())
        self.setCursor(Qt.PointingHandCursor if self._hover >= 0 else Qt.ArrowCursor)
        self.update()

    def leaveEvent(self, _event) -> None:
        self._hover = -1
        self.update()

    def mousePressEvent(self, event) -> None:
        index = self._at(event.position())
        if index >= 0:
            self.picked.emit(index)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        scale, dx, dy = self._transform()
        painter.translate(dx, dy)
        painter.scale(scale, scale)
        edge = QPen(QColor("#4a4a53"), 1.5)
        painter.setPen(edge)
        painter.setBrush(QColor("#232328"))
        painter.drawPath(self._body)
        self._paint_mesh(painter)
        for i, shape in enumerate(self._shapes):
            if i == self.selected:
                fill = QColor(theme.ACCENT)
            elif i == self._hover:
                fill = QColor("#5b5820")
            else:
                fill = QColor("#33333a" if i < 2 else "#4b4b55")
            painter.setPen(edge)
            painter.setBrush(fill)
            painter.drawPath(shape)
        font = QFont(self.font())
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        for i, (tag, target) in enumerate(self.TAGS):
            chosen = i == self.selected
            tag, target = QPointF(*tag), QPointF(*target)
            side = 13 if tag.x() < target.x() else -13
            painter.setPen(QPen(QColor(theme.ACCENT if chosen else "#6d6d78"), 1.3))
            painter.drawLine(QPointF(tag.x() + side, tag.y()), target)
            painter.setBrush(QColor(theme.ACCENT if chosen else theme.RAISED))
            painter.drawEllipse(tag, 13, 13)
            painter.setPen(QColor(theme.ON_ACCENT if chosen else theme.TEXT))
            painter.drawText(QRectF(tag.x() - 13, tag.y() - 13, 26, 26), Qt.AlignCenter, str(i + 1))

    def _paint_mesh(self, painter: QPainter) -> None:
        painter.save()
        inner = QPainterPath()
        inner.addRoundedRect(QRectF(88, 268, 154, 160), 62, 62)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#17171a"))
        painter.drawPath(inner)
        painter.setClipPath(inner)
        painter.setPen(QPen(QColor("#34343b"), 7))
        for x in range(-80, 420, 44):
            painter.drawLine(x, 260, x + 100, 440)
            painter.drawLine(x + 100, 260, x, 440)
        painter.restore()


def clear_layout(layout: QLayout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())
