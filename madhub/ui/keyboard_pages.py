"""Color por tecla, cambio de teclas y macros del teclado."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QPushButton, QWidget

from .. import kb_layout as layout, kb_protocol as k, protocol as p
from ..kb_store import MEDIA, key_name
from ..keyboard import Keyboard
from .fit import FitDialog
from .keyboard_view import KeyboardView
from .macros import MacrosPage
from .pages import Page, confirm
from .widgets import ColorRow, Panel, Segmented, button, clear_layout, label


class KeyColorsPage(Page):
    title = "Color por tecla"

    def __init__(self, keyboard: Keyboard):
        super().__init__(None)
        self.kb = keyboard
        self.color = "#feed00"
        self.erasing = False
        self._undo: list[dict] = []

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        line = QHBoxLayout(self.banner)
        line.setContentsMargins(16, 12, 12, 12)
        self.missing = label("", wrap=True)
        line.addWidget(self.missing, 1)
        self.fit = button("Ajustar teclas…", self.open_fit)
        line.addWidget(self.fit)
        self.box.addWidget(self.banner)

        self.state = Panel()
        row = QHBoxLayout()
        self.state_text = label("", wrap=True)
        row.addWidget(self.state_text, 1)
        self.use = button("Mostrar mis colores", self.kb.use_colors, "primary")
        row.addWidget(self.use)
        self.state.box.addLayout(row)
        self.box.addWidget(self.state)

        panel = Panel("Pinta el teclado", "Elige un color y haz clic en las teclas, o pasa por encima "
                                          "con el botón pulsado. Las que no pintes quedan apagadas.")
        tools = QHBoxLayout()
        self.palette_row = ColorRow()
        self.palette_row.picked.connect(self._pick_color)
        tools.addWidget(self.palette_row, 1)
        self.eraser = QPushButton("Borrar")
        self.eraser.setCheckable(True)
        self.eraser.clicked.connect(self._pick_eraser)
        tools.addWidget(self.eraser)
        panel.box.addLayout(tools)
        self.view = KeyboardView(drag=True)
        self.view.stroke.connect(self._remember)
        self.view.picked.connect(lambda code: self.kb.paint([code], None if self.erasing else self.color))
        panel.box.addWidget(self.view)
        row = QHBoxLayout()
        row.addWidget(button("Pintar todas", lambda: self._all(self.color)))
        row.addWidget(button("Apagar todas", lambda: self._all(None)))
        self.undo = button("Deshacer", self._on_undo)
        row.addWidget(self.undo)
        row.addStretch(1)
        self.refit = button("Ajustar teclas…", self.open_fit)
        row.addWidget(self.refit)
        panel.box.addLayout(row)
        self.box.addWidget(panel)
        self.box.addStretch(1)

    def _pick_color(self, color: str) -> None:
        self.color, self.erasing = color, False
        self.refresh()

    def _pick_eraser(self) -> None:
        self.erasing = self.eraser.isChecked()
        self.refresh()

    def _remember(self) -> None:
        self._undo = [*self._undo[-29:], dict(self.kb.store.colors)]

    def _all(self, color: str | None) -> None:
        self._remember()
        self.kb.replace_colors(dict.fromkeys(layout.BY_CODE, color) if color else {})

    def _on_undo(self) -> None:
        self.kb.replace_colors(self._undo.pop())

    def open_fit(self) -> None:
        FitDialog(self.window(), self.kb).exec()

    def refresh(self) -> None:
        kb = self.kb
        ready = kb.connected and kb.light is not None
        missing = kb.store.missing()
        self.missing.setText("Falta saber qué luz corresponde a estas teclas: "
                             + ", ".join(map(key_name, missing)) + ". Se ajustan en un minuto.")
        self.banner.setVisible(ready and bool(missing))
        self.refit.setVisible(ready and not missing)
        self.state.setVisible(not ready or not kb.is_custom)
        self.use.setVisible(ready and bool(kb.store.colors))
        if not ready:
            self.state_text.setText("Teclado no detectado. Puedes pintar igualmente y mostrar tus "
                                    "colores cuando lo conectes.")
        elif not kb.is_on:
            self.state_text.setText("Las luces están apagadas. Al pintar una tecla se encenderán tus colores.")
        else:
            name = k.EFFECTS.get(kb.light["effect"], ("otro",))[0]
            self.state_text.setText(f"El teclado muestra ahora el efecto «{name}». Al pintar una tecla "
                                    "pasará a tus colores.")
        self.palette_row.set_value("" if self.erasing else self.color)
        self.eraser.setChecked(self.erasing)
        self.undo.setEnabled(bool(self._undo))
        tips = {}
        for code in layout.BY_CODE:
            if kb.store.led(code) is None:
                tips[code] = "Falta localizar la luz de esta tecla: usa «Ajustar teclas»."
        self.view.show_keys(colors=kb.store.colors, tips=tips)


def _named(codes) -> list[tuple[int, str]]:
    return [(code, key_name(code)) for code in codes]


GROUPS = [
    ("Macros", []),
    ("Letras", _named([*range(4, 30), 51, 50])),
    ("Números", _named([*range(30, 40), 45, 46, 47, 48, 52, 53, 54, 55, 56, 100])),
    ("Edición", _named([41, 43, 44, 40, 42, 76, 73, 74, 77, 75, 78, 80, 82, 81, 79, 70, 71, 72, 101, 57])),
    ("F1 a F12", _named(range(58, 70))),
    ("Modificadores", _named([224, 225, 226, 227, 228, 229, 230, 231])),
    ("Multimedia", list(MEDIA.items())),
]


class KeysPage(Page):
    title = "Teclas"
    COLUMNS = 7

    def __init__(self, keyboard: Keyboard, open_macros):
        super().__init__(None)
        self.kb = keyboard
        self._open_macros = open_macros
        self.selected = 57
        self.group = 0
        self._shown = None
        self.options: dict[object, QPushButton] = {}

        panel = Panel("Elige una tecla", "Las cambiadas llevan debajo su función nueva.")
        self.view = KeyboardView()
        self.view.picked.connect(self.select)
        panel.box.addWidget(self.view)
        row = QHBoxLayout()
        self.summary = label("", "muted", wrap=True)
        row.addWidget(self.summary, 1)
        self.resend = button("Volver a enviar", self.kb.resend_keys)
        self.resend.setToolTip("Por si el teclado ha perdido los cambios")
        row.addWidget(self.resend)
        self.reset = button("Restablecer todas…", self._reset, "danger")
        row.addWidget(self.reset)
        panel.box.addLayout(row)
        self.box.addWidget(panel)

        self.editor = Panel()
        row = QHBoxLayout()
        self.current = label("", "section", wrap=True)
        row.addWidget(self.current, 1)
        self.normal = button("Función normal", lambda: self.kb.assign(self.selected, None))
        row.addWidget(self.normal)
        self.editor.box.addLayout(row)
        self.groups = Segmented()
        self.groups.set_options(enumerate(name for name, _ in GROUPS))
        self.groups.picked.connect(self._pick_group)
        self.editor.box.addWidget(self.groups)
        self.hint = label("", "muted", wrap=True)
        self.editor.box.addWidget(self.hint)
        self.choices = QWidget()
        self.grid = QGridLayout(self.choices)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(6)
        self.editor.box.addWidget(self.choices)
        self.box.addWidget(self.editor)
        self.box.addStretch(1)

    def select(self, code: int) -> None:
        self.selected = code
        self.refresh()

    def _pick_group(self, group: int) -> None:
        self.group = group
        self.refresh()

    def _reset(self) -> None:
        if confirm(self.window(), "Restablecer teclas",
                   "Todas las teclas volverán a su función normal. Las macros no se borran.", "Restablecer"):
            self.kb.reset_keys()

    def _describe(self, source: int) -> str:
        entry = self.kb.store.keys.get(source)
        if not entry:
            return ""
        if "macro" in entry:
            return self.kb.store.macro(entry["macro"])["name"]
        return MEDIA[entry["media"]] if "media" in entry else key_name(entry["code"])

    def refresh(self) -> None:
        store = self.kb.store
        marks = {code: self._describe(code) for code in store.keys}
        self.view.show_keys(marks=marks, selected=self.selected, tips=marks)
        total, pending = len(store.keys), len(store.pending)
        text = "Ninguna tecla cambiada." if not total else f"{total} teclas cambiadas."
        if total == 1:
            text = "1 tecla cambiada."
        if pending and not self.kb.connected:
            text += " Los cambios se enviarán cuando conectes el teclado."
        self.summary.setText(text)
        self.resend.setEnabled(self.kb.connected and total > 0)
        self.reset.setEnabled(total > 0)

        name, entry = key_name(self.selected), store.keys.get(self.selected)
        fixed = self.selected == layout.FN
        if fixed:
            self.current.setText("Fn la gestiona el propio teclado y no se puede cambiar")
        elif entry:
            self.current.setText(f"{name}: {'macro ' if 'macro' in entry else ''}"
                                 f"«{self._describe(self.selected)}»")
        else:
            self.current.setText(f"{name}: función normal")
        self.normal.setVisible(entry is not None)
        self.groups.setVisible(not fixed)
        self.choices.setVisible(not fixed)
        self.groups.set_value(self.group)
        self._fill()
        self.hint.setVisible(not fixed and bool(self.hint.text()))
        value = None
        if entry:
            value = entry.get("macro") or entry.get("media") or entry.get("code")
        for option, widget in self.options.items():
            widget.setChecked(option == value)

    def _fill(self) -> None:
        title, items = GROUPS[self.group]
        macros = title == "Macros"
        if macros:
            items = [(m["id"], m["name"]) for m in self.kb.store.macros]
        shown = (title, tuple(items))
        if shown == self._shown:
            return
        self._shown = shown
        clear_layout(self.grid)
        self.options = {}
        columns = 4 if macros or title == "Multimedia" else self.COLUMNS
        for i, (value, text) in enumerate(items):
            widget = QPushButton(text.replace("&", "&&"))
            widget.setCheckable(True)
            if macros:
                action = self.kb.assign_macro
            elif title == "Multimedia":
                action = self.kb.assign_media
            else:
                action = self.kb.assign
            widget.clicked.connect(lambda _=False, v=value, a=action: a(self.selected, v))
            self.grid.addWidget(widget, i // columns, i % columns)
            self.options[value] = widget
        if macros:
            self.grid.addWidget(button("Crear una macro…" if not items else "Editar macros…",
                                       self._open_macros), len(items) // columns, len(items) % columns)
        for column in range(self.COLUMNS):
            self.grid.setColumnStretch(column, 1 if column < columns else 0)
        self.hint.setText({
            "Macros": "Las macros funcionan mientras MadHub esté abierto, también en la bandeja.",
            "Multimedia": "Las ejecuta MadHub: funcionan mientras esté abierto, también en la bandeja.",
        }.get(title, ""))


class KeyboardMacrosPage(MacrosPage):
    REPEAT_HINT = "Al pulsar la tecla, la macro se repite"
    MODES = [(2, "Un número de veces"), (1, "Hasta soltarla"), (4, "Hasta volver a pulsarla")]
    FULL = f"Caben {p.MACRO_MAX_EVENTS} acciones por macro."
    DELETE = " Las teclas que la usan volverán a su función normal."

    def __init__(self, keyboard: Keyboard, open_keys):
        super().__init__(keyboard)
        note = QFrame()
        note.setObjectName("panel")
        row = QHBoxLayout(note)
        row.setContentsMargins(18, 12, 12, 12)
        row.addWidget(label("Las reproduce MadHub: funcionan mientras esté abierto, también en la "
                            "bandeja. Para usarlas, ponlas en una tecla.", "muted", wrap=True), 1)
        row.addWidget(button("Poner en una tecla", open_keys))
        self.box.insertWidget(0, note)
