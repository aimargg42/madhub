"""Asistente que averigua qué posición de color tiene una tecla.

Todas las teclas están siempre encendidas: en cada paso, el color de una tecla es una cifra
de su posición, así que cuatro respuestas bastan para conocerla sin esperas.
"""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from .. import kb_layout as layout
from ..kb_store import key_name
from ..keyboard import Keyboard
from .keyboard_view import KeyboardView
from .widgets import button, label

COLORS = [("Rojo", "#ff0000"), ("Verde", "#00ff00"), ("Azul", "#0000ff"), ("Blanco", "#ffffff")]
BASE = len(COLORS)
STEPS = 4                       # 4 colores en 4 pasos distinguen hasta 256 posiciones
KNOWN = "#2f6b4d"


def step_colors(step: int) -> dict[int, str]:
    return {led: COLORS[led // BASE ** step % BASE][1] for led in range(layout.LED_COUNT)}


class FitDialog(QDialog):
    def __init__(self, parent, keyboard: Keyboard):
        super().__init__(parent)
        self.kb = keyboard
        self.setWindowTitle("Ajustar teclas")
        self.resize(780, 480)
        self.key: int | None = None
        self.step = 0                           # al llegar a STEPS se comprueba el resultado
        self.led = 0
        self.skipped: set[int] = set()
        self._before = dict(keyboard.light) if keyboard.light else None
        self._ended = False

        box = QVBoxLayout(self)
        box.setContentsMargins(20, 18, 20, 18)
        box.setSpacing(14)
        self.question = label("", "title", wrap=True)
        box.addWidget(self.question)
        self.text = label("", "muted", wrap=True)
        box.addWidget(self.text)

        self.answers = QWidget()
        row = QHBoxLayout(self.answers)
        row.setContentsMargins(0, 0, 0, 0)
        self.colors = []
        for i, (name, color) in enumerate(COLORS):
            widget = QPushButton(name)
            widget.setMinimumHeight(44)
            text = "#ffffff" if color == "#0000ff" else "#101010"
            widget.setStyleSheet(f"QPushButton {{ background: {color}; color: {text}; font-weight: 700; }}"
                                 "QPushButton:disabled { background: #29292f; color: #6a6a73; }")
            widget.clicked.connect(lambda _=False, digit=i: self.answer(digit))
            row.addWidget(widget, 1)
            self.colors.append(widget)
        self.none = button("Está apagada", self.skip)
        self.none.setMinimumHeight(44)
        row.addWidget(self.none)
        box.addWidget(self.answers)

        self.check = QWidget()
        row = QHBoxLayout(self.check)
        row.setContentsMargins(0, 0, 0, 0)
        self.yes = button("Sí, es esa", self.confirm, "primary")
        self.no = button("No, repetir", lambda: self.ask(self.key))
        for widget in (self.yes, self.no):
            widget.setMinimumHeight(44)
            row.addWidget(widget, 1)
        box.addWidget(self.check)

        self.view = KeyboardView()
        self.view.picked.connect(self.ask)
        box.addWidget(self.view, 1)
        row = QHBoxLayout()
        row.addWidget(label("Haz clic en una tecla del dibujo para ajustarla.",
                            "muted", wrap=True), 1)
        row.addWidget(button("Cerrar", self.accept))
        box.addLayout(row)
        for widget in self.findChildren(QPushButton):
            widget.setAutoDefault(False)

        keyboard.probed.connect(self._on_probed)
        keyboard.changed.connect(self._on_changed)
        self.next()

    def next(self) -> None:
        """La siguiente tecla sin ajustar."""
        missing = [code for code in self.kb.store.missing() if code not in self.skipped]
        self.ask(missing[0] if missing else None)

    def ask(self, code: int | None) -> None:
        self.key, self.step, self.led = code, 0, 0
        self._show()

    def answer(self, digit: int) -> None:
        self.led += digit * BASE ** self.step
        self.step += 1
        if self.step == STEPS and self.led >= layout.LED_COUNT:
            self.ask(self.key)
            self.text.setText("Esa combinación de colores no puede ser. Vamos a repetirla.")
        else:
            self._show()

    def confirm(self) -> None:
        self.skipped.discard(self.key)
        self.kb.save_fit(self.key, self.led)
        self.next()

    def skip(self) -> None:
        self.skipped.add(self.key)
        self.next()

    def _show(self) -> None:
        asking = self.key is not None and self.step < STEPS
        checking = self.key is not None and not asking
        self.answers.setVisible(asking)
        self.check.setVisible(checking)
        missing = self.kb.store.missing()
        self.view.show_keys(colors={code: KNOWN for code in layout.BY_CODE if code not in missing},
                            selected=self.key)
        self._enable(False)
        if self.key is None:
            self.question.setText("Todas las teclas están ajustadas" if not missing
                                  else "No queda ninguna tecla por probar")
            self.text.setText("Si alguna tiene la luz cambiada, haz clic en ella en el dibujo." if not missing else
                              "Sin ajustar: " + ", ".join(map(key_name, missing)))
            self.kb.probe(self.kb.store.probe_all())
            return
        name = key_name(self.key)
        if asking:
            self.question.setText(f"¿De qué color ves la tecla «{name}»?")
            self.text.setText(f"Mírala en el teclado y pulsa aquí su color. Paso {self.step + 1} de {STEPS}.")
            self.kb.probe(step_colors(self.step))
        else:
            self.question.setText(f"¿Se ha encendido solo «{name}»?")
            self.text.setText("Las demás teclas deben estar apagadas.")
            self.kb.probe({self.led: "#ffffff"})

    def _enable(self, on: bool) -> None:
        """Solo se responde cuando el teclado ya muestra lo que se pregunta."""
        for widget in (*self.colors, self.none, self.yes, self.no):
            widget.setEnabled(on)

    def _on_probed(self, ok: bool) -> None:
        if self._ended:
            return
        if ok:
            self._enable(True)
        elif self.kb.connected:
            self._show()

    def _on_changed(self) -> None:
        if not self._ended and not self.kb.connected:
            self.reject()

    def done(self, result: int) -> None:
        if not self._ended:
            self._ended = True
            self.kb.end_probe(self._before)
            super().done(result)
