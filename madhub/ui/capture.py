"""Captura de teclas y diálogos para funciones con parámetros."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QPushButton,
    QSpinBox, QVBoxLayout, QWidget,
)

from .. import keys
from .widgets import ComboBox, label

# Respaldo cuando el sistema no da la posición física de la tecla.
_QT_KEYS = {
    **{Qt.Key(Qt.Key_A.value + i): 4 + i for i in range(26)},
    **{Qt.Key(Qt.Key_1.value + i): 30 + i for i in range(9)}, Qt.Key_0: 39,
    **{Qt.Key(Qt.Key_F1.value + i): 58 + i for i in range(12)},
    Qt.Key_Return: 40, Qt.Key_Enter: 88, Qt.Key_Escape: 41, Qt.Key_Backspace: 42, Qt.Key_Tab: 43,
    Qt.Key_Backtab: 43, Qt.Key_Space: 44, Qt.Key_CapsLock: 57, Qt.Key_Print: 70,
    Qt.Key_ScrollLock: 71, Qt.Key_Pause: 72, Qt.Key_Insert: 73, Qt.Key_Home: 74,
    Qt.Key_PageUp: 75, Qt.Key_Delete: 76, Qt.Key_End: 77, Qt.Key_PageDown: 78, Qt.Key_Right: 79,
    Qt.Key_Left: 80, Qt.Key_Down: 81, Qt.Key_Up: 82, Qt.Key_NumLock: 83, Qt.Key_Menu: 101,
    Qt.Key_Control: 224, Qt.Key_Shift: 225, Qt.Key_Alt: 226, Qt.Key_Meta: 227, Qt.Key_AltGr: 230,
}


def hid_code(event: QKeyEvent) -> int | None:
    if sys.platform == "win32":
        code = keys.from_scancode(event.nativeScanCode(), event.nativeVirtualKey())
        if code:
            return code
    return _QT_KEYS.get(event.key())


def key_label(event: QKeyEvent, code: int) -> str:
    """El nombre según el teclado de la persona: en español, HID 51 es la Ñ."""
    printable = code < 30 or 45 <= code <= 56 or code == 100
    if printable and 0x21 <= event.key() < 0x10000:
        return chr(event.key()).upper()
    return keys.HID_NAMES[code]


class KeyButton(QPushButton):
    """Se pulsa y espera una tecla."""

    captured = Signal(int, str)

    def __init__(self, allow_modifiers: bool):
        super().__init__("Haz clic y pulsa una tecla")
        self._allow_modifiers = allow_modifiers
        self._waiting = False
        self.setMinimumWidth(230)
        self.clicked.connect(self._start)

    def _start(self) -> None:
        self._waiting = True
        self.setText("Pulsa una tecla…")
        self.grabKeyboard()

    def _stop(self) -> None:
        if self._waiting:
            self._waiting = False
            self.releaseKeyboard()

    def event(self, event) -> bool:
        if self._waiting and event.type() in (QEvent.KeyPress, QEvent.ShortcutOverride):
            event.accept()
            if event.type() == QEvent.KeyPress:
                self._take(event)
            return True
        return super().event(event)

    def _take(self, event: QKeyEvent) -> None:
        code = hid_code(event)
        if code is None:
            self.setText("Esa tecla no se admite; prueba otra")
        elif keys.is_modifier(code) and not self._allow_modifiers:
            self.setText("Marca abajo los modificadores y pulsa otra tecla")
        else:
            text = key_label(event, code)
            self._stop()
            self.setText(text)
            self.captured.emit(code, text)

    def hideEvent(self, event) -> None:
        self._stop()
        super().hideEvent(event)

    def focusOutEvent(self, event) -> None:
        if self._waiting:
            self._stop()
            self.setText("Haz clic y pulsa una tecla")
        super().focusOutEvent(event)


class FormDialog(QDialog):
    def __init__(self, parent, title: str, hint: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(380)
        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(14)
        if hint:
            box.addWidget(label(hint, "muted", wrap=True))
        self.form = QFormLayout()
        self.form.setVerticalSpacing(12)
        self.form.setHorizontalSpacing(16)
        box.addLayout(self.form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.accept_button = self.buttons.button(QDialogButtonBox.Ok)
        self.accept_button.setText("Aceptar")
        self.accept_button.setObjectName("primary")
        self.buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        box.addWidget(self.buttons)


class SpinBox(QSpinBox):
    """Como los deslizadores, ignora la rueda."""

    def wheelEvent(self, event) -> None:
        event.ignore()


def spin(low: int, high: int, value: int, suffix: str = "") -> QSpinBox:
    widget = SpinBox()
    widget.setRange(low, high)
    widget.setValue(value)
    widget.setSuffix(suffix)
    return widget


class ComboDialog(FormDialog):
    """Tecla suelta o combinación."""

    def __init__(self, parent, current: dict):
        super().__init__(parent, "Tecla o combinación")
        self._code, self._label = None, ""
        self.key = KeyButton(allow_modifiers=False)
        self.key.captured.connect(self._on_key)
        self.form.addRow("Tecla", self.key)
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        self.modifiers = []
        for name, bit in keys.MODIFIERS:
            box = QCheckBox(name)
            self.modifiers.append((box, bit))
            layout.addWidget(box)
        self.form.addRow("Con", row)
        code = current["code"]
        if code[0] == keys.COMBO and code[2]:
            text = current.get("label") or keys.HID_NAMES.get(code[2], str(code[2]))
            self.key.setText(text)
            self._on_key(code[2], text)
            for box, bit in self.modifiers:
                box.setChecked(bool(code[1] & bit))
        self.accept_button.setEnabled(self._code is not None)

    def _on_key(self, code: int, text: str) -> None:
        self._code, self._label = code, text
        self.accept_button.setEnabled(True)

    def result_button(self) -> dict:
        mask = sum(bit for box, bit in self.modifiers if box.isChecked())
        return {"code": [keys.COMBO, mask, self._code], "label": self._label}


class FireDialog(FormDialog):
    def __init__(self, parent, current: dict):
        super().__init__(parent, "Disparo rápido",
                         "Repite el clic izquierdo. Cuanto menor es el intervalo, más rápido "
                         "dispara. Con 0 repeticiones, dispara mientras mantengas el botón.")
        code = current["code"] if current["code"][0] == keys.FIRE else [0, 50, 0]
        self.interval = spin(5, 255, code[1], " ms")
        self.count = spin(0, 255, code[2])
        self.form.addRow("Intervalo", self.interval)
        self.form.addRow("Repeticiones", self.count)

    def result_button(self) -> dict:
        return {"code": [keys.FIRE, self.interval.value(), self.count.value()]}


class KeyDialog(FormDialog):
    """Inserta una tecla en una macro."""

    def __init__(self, parent):
        super().__init__(parent, "Insertar tecla")
        self.code, self.label = None, ""
        self.key = KeyButton(allow_modifiers=True)
        self.key.captured.connect(self._on_key)
        self.form.addRow("Tecla", self.key)
        self.accept_button.setEnabled(False)

    def _on_key(self, code: int, text: str) -> None:
        self.code, self.label = code, text
        self.accept_button.setEnabled(True)


class MoveDialog(FormDialog):
    """Inserta un movimiento del cursor en una macro."""

    def __init__(self, parent):
        super().__init__(parent, "Mover el cursor")
        self.direction = ComboBox()
        for name, axis, sign in (("Izquierda", "x", -1), ("Derecha", "x", 1),
                                 ("Arriba", "y", -1), ("Abajo", "y", 1)):
            self.direction.addItem(name, (axis, sign))
        self.amount = spin(1, 127, 10)
        self.form.addRow("Hacia", self.direction)
        self.form.addRow("Distancia (1–127)", self.amount)

    def result_event(self) -> dict:
        axis, sign = self.direction.currentData()
        return {"type": "move", "axis": axis, "value": sign * self.amount.value(), "delay": 0}
