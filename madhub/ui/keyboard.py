"""Página de iluminación del teclado."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QHBoxLayout, QPushButton, QWidget

from .. import kb_protocol as k
from ..keyboard import Keyboard
from . import theme
from .pages import Page
from .widgets import ComboBox, Panel, Swatch, ValueSlider

RAINBOW = ["#ff0000", "#ffff00", "#00ff00", "#00ffff", "#0000ff", "#ff00ff"]


class RainbowSwatch(Swatch):
    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        marked = self.isChecked() or self.hasFocus()
        fill = QLinearGradient(QPointF(0, 0), QPointF(self.width(), self.height()))
        for i, color in enumerate(RAINBOW):
            fill.setColorAt(i / (len(RAINBOW) - 1), QColor(color))
        painter.setPen(QPen(QColor(theme.TEXT if marked else theme.LINE), 2))
        painter.setBrush(QBrush(fill))
        inset = 2 if marked else 3
        painter.drawRoundedRect(QRectF(self.rect()).adjusted(inset, inset, -inset, -inset), 7, 7)


class KeyboardLightPage(Page):
    title = "Iluminación"

    def __init__(self, keyboard: Keyboard, open_colors):
        super().__init__(None)
        self.kb = keyboard
        self._open_colors = open_colors
        self.offline = Panel("Conecta el KatBoard", "No detecto el teclado. Conéctalo por USB y "
                                                    "sus ajustes aparecerán aquí en unos segundos.")
        self.box.addWidget(self.offline)

        self.body = QWidget()
        self.body.setObjectName("clear")
        body = QGridLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(14)
        self.box.addWidget(self.body)

        panel = Panel("Efecto", "También ves aquí los cambios que hagas con las teclas Fn.")
        grid = QGridLayout()
        grid.setSpacing(8)
        self._group = QButtonGroup(self)
        self.effects = {}
        for i, (effect, info) in enumerate(k.EFFECTS.items()):
            widget = QPushButton(info[0])
            widget.setCheckable(True)
            widget.setMinimumHeight(38)
            widget.clicked.connect(lambda _=False, e=effect: self._pick(effect=e))
            self._group.addButton(widget)
            grid.addWidget(widget, i // 5, i % 5)
            self.effects[effect] = widget
        panel.box.addLayout(grid)
        self.custom = QPushButton("Color por tecla…")
        self.custom.setCheckable(True)
        self.custom.setMinimumHeight(38)
        self.custom.clicked.connect(self._pick_custom)
        self._group.addButton(self.custom)
        panel.box.addWidget(self.custom)
        body.addWidget(panel, 0, 0, 1, 2)

        self.color_panel = Panel("Color")
        self.colors = QWidget()
        row = QHBoxLayout(self.colors)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.swatches = []
        for i, (name, color) in enumerate(k.COLORS):
            swatch = Swatch(color, name) if color else RainbowSwatch("", name)
            swatch.clicked.connect(lambda _=False, c=i: self._pick(color=c))
            row.addWidget(swatch)
            self.swatches.append(swatch)
        row.addStretch(1)
        self.color_panel.box.addWidget(self.colors)
        self.gradient = ComboBox()
        self.gradient.addItems(k.GRADIENTS)
        self.gradient.activated.connect(lambda i: self._pick(color=i))
        self.color_panel.box.addWidget(self.gradient)
        body.addWidget(self.color_panel, 1, 0, 1, 2)

        panel = self.bright_panel = Panel("Brillo")
        self.brightness = ValueSlider(
            0, k.BRIGHTNESS_MAX, lambda v: f"{v} de {k.BRIGHTNESS_MAX}" if v else "Apagado")
        self.brightness.committed.connect(lambda v: self._pick(brightness=v))
        panel.box.addWidget(self.brightness)
        panel.box.addStretch(1)
        body.addWidget(panel, 2, 0)
        self.speed_panel = Panel("Velocidad")
        self.speed = ValueSlider(0, k.SPEED_MAX, lambda v: f"{v + 1} de {k.SPEED_MAX + 1}")
        self.speed.committed.connect(lambda v: self._pick(speed=v))
        self.speed_panel.box.addWidget(self.speed)
        self.speed_panel.box.addStretch(1)
        body.addWidget(self.speed_panel, 2, 1)
        body.setColumnStretch(0, 1)
        body.setColumnStretch(1, 1)
        self.box.addStretch(1)

    def _pick(self, **values) -> None:
        self.kb.set(**values)
        self.refresh()          # un clic en la opción ya elegida no debe desmarcarla

    def _pick_custom(self) -> None:
        if self.kb.store.colors and not self.kb.is_custom:
            self.kb.use_colors()
        self.refresh()
        self._open_colors()

    def refresh(self) -> None:
        light = self.kb.light
        ready = self.kb.connected and light is not None
        self.offline.setVisible(not ready)
        self.body.setVisible(ready)
        if not ready:
            return
        effect = light["effect"]
        if effect in self.effects:
            self.effects[effect].setChecked(True)
        elif self.kb.is_custom:
            self.custom.setChecked(True)
        elif self._group.checkedButton():
            self._group.setExclusive(False)
            self._group.checkedButton().setChecked(False)
            self._group.setExclusive(True)
        _, speed, color = k.EFFECTS.get(effect, ("", True, True))
        if self.kb.is_custom:
            speed = color = False
        self.bright_panel.setVisible(not self.kb.is_custom)
        self.speed_panel.setVisible(speed)
        self.color_panel.setVisible(color)
        self.colors.setVisible(effect != k.FLOAT)
        self.gradient.setVisible(effect == k.FLOAT)
        for i, swatch in enumerate(self.swatches):
            swatch.setChecked(i == light["color"])
        self.gradient.setCurrentIndex(light["color"])
        self.brightness.set_value(light["brightness"])
        self.speed.set_value(light["speed"])
