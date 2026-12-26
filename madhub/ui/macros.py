"""Página de macros: lista, grabación y edición."""

from __future__ import annotations

import copy
import time
import uuid

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QMenu,
    QMessageBox, QTableWidget, QTableWidgetItem, QToolButton, QWidget,
)

from .. import keys, protocol as p
from .capture import KeyDialog, MoveDialog, hid_code, key_label, spin
from .pages import Page, confirm
from .widgets import Panel, Segmented, button, label

MOUSE_CODES = {Qt.LeftButton: 240, Qt.RightButton: 241, Qt.MiddleButton: 242,
               Qt.BackButton: 243, Qt.ForwardButton: 244}


class RecordPad(Panel):
    """Zona que escucha el teclado y los clics mientras se graba."""

    recorded = Signal(dict)

    def __init__(self):
        super().__init__("Grabando", "Pulsa las teclas que quieras. Los clics cuentan si los haces "
                                     "dentro de este recuadro.")
        self.setObjectName("pad")
        self.setMinimumHeight(110)
        self._last = 0.0
        self._held: dict[int, str | None] = {}

    def start(self) -> None:
        self._last, self._held = 0.0, {}
        self.show()
        self.grabKeyboard()

    def stop(self) -> None:
        if self.isVisible():
            self.releaseKeyboard()
            # Nada debe quedarse pulsado al terminar la macro.
            for code, text in list(self._held.items()):
                self._record("up", code, text)
            self.hide()

    def _record(self, kind: str, code: int, text: str | None = None) -> None:
        if kind == "down":
            self._held[code] = text
        elif code not in self._held:
            return
        else:
            del self._held[code]
        now = time.monotonic()
        delay = min(p.MAX_DELAY, round((now - self._last) * 1000)) if self._last else 0
        self._last = now
        event = {"type": kind, "code": code, "delay": delay}
        if text:
            event["label"] = text
        self.recorded.emit(event)

    def event(self, event) -> bool:
        kind = event.type()
        if kind == QEvent.ShortcutOverride:
            event.accept()
            return True
        if kind in (QEvent.KeyPress, QEvent.KeyRelease):
            code = hid_code(event)
            if code and not event.isAutoRepeat():
                pressed = kind == QEvent.KeyPress
                text = key_label(event, code) if pressed else self._held.get(code)
                self._record("down" if pressed else "up", code, text)
            return True
        if kind in (QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.MouseButtonRelease):
            code = MOUSE_CODES.get(event.button())
            if code:
                self._record("up" if kind == QEvent.MouseButtonRelease else "down", code)
            return True
        return super().event(event)


def describe_event(event: dict) -> tuple[str, str]:
    kind = event["type"]
    if kind == "wheel":
        return "Girar rueda", "Arriba" if event["value"] > 0 else "Abajo"
    if kind == "move":
        names = ("Izquierda", "Derecha") if event["axis"] == "x" else ("Arriba", "Abajo")
        return "Mover cursor", f"{names[event['value'] > 0]} {abs(event['value'])}"
    text = event.get("label") or keys.HID_NAMES[event["code"]]
    return "Pulsar" if kind == "down" else "Soltar", text


class MacrosPage(Page):
    title = "Macros"
    REPEAT_HINT = "Al pulsar el botón, la macro se repite"
    MODES = [(2, "Un número de veces"), (1, "Hasta soltarlo"), (4, "Hasta pulsar otra tecla")]
    FULL = f"En el ratón caben {p.MACRO_MAX_EVENTS} acciones por macro."
    DELETE = " Los botones que la usan volverán a su función normal."

    def __init__(self, controller):
        super().__init__(controller)
        self.macro: dict | None = None
        self.dirty = False
        self._recording_at = 0
        row = QHBoxLayout()
        row.setSpacing(14)
        self.box.addLayout(row, 1)

        left = Panel("Tus macros")
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._on_pick)
        left.box.addWidget(self.list, 1)
        left.box.addWidget(button("Nueva macro", self.new, "primary"))
        row.addWidget(left, 2)

        self.editor = Panel()
        row.addWidget(self.editor, 5)
        top = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setPlaceholderText("Nombre de la macro")
        self.name.setMaxLength(40)
        self.name.textEdited.connect(self._touch)
        top.addWidget(self.name, 1)
        self.record = button("Grabar", self.toggle_recording)
        top.addWidget(self.record)
        self.insert = QToolButton()
        self.insert.setText("Insertar ▾")
        self.insert.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.insert)
        menu.addAction("Tecla…", self._insert_key)
        for code in (240, 241, 242, 243, 244):
            menu.addAction(keys.HID_NAMES[code], lambda c=code: self._insert(self._press(c)))
        menu.addSeparator()
        menu.addAction("Mover el cursor…", self._insert_move)
        menu.addAction("Rueda arriba", lambda: self._insert([{"type": "wheel", "value": 1, "delay": 50}]))
        menu.addAction("Rueda abajo", lambda: self._insert([{"type": "wheel", "value": -1, "delay": 50}]))
        self.insert.setMenu(menu)
        top.addWidget(self.insert)
        self.editor.box.addLayout(top)

        self.pad = RecordPad()
        self.pad.recorded.connect(self._on_recorded)
        self.pad.hide()
        self.editor.box.addWidget(self.pad)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Espera antes", "Acción", "Tecla o valor"])
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._update_tools)
        self.editor.box.addWidget(self.table, 1)

        self.tools = QWidget()
        tools = QHBoxLayout(self.tools)
        tools.setContentsMargins(0, 0, 0, 0)
        self.up = button("Subir", lambda: self._move(-1))
        self.down = button("Bajar", lambda: self._move(1))
        self.remove = button("Quitar", self._remove)
        self.clear = button("Vaciar", self._clear)
        for widget in (self.up, self.down, self.remove, self.clear):
            tools.addWidget(widget)
        tools.addStretch(1)
        self.count = label("", "muted")
        tools.addWidget(self.count)
        self.editor.box.addWidget(self.tools)

        self.editor.box.addWidget(label(self.REPEAT_HINT, "muted", wrap=True))
        repeat = QHBoxLayout()
        self.mode = Segmented()
        self.mode.set_options(self.MODES)
        self.mode.picked.connect(self._on_mode)
        repeat.addWidget(self.mode, 1)
        self.repeat = spin(1, 255, 1, " vez")
        self.repeat.setFixedWidth(90)
        self.repeat.valueChanged.connect(self._on_repeat)
        repeat.addWidget(self.repeat)
        self.editor.box.addLayout(repeat)

        bottom = QHBoxLayout()
        self.delete = button("Eliminar macro…", self._delete, "danger")
        bottom.addWidget(self.delete)
        bottom.addStretch(1)
        self.save = button("Guardar macro", self.save_macro, "primary")
        bottom.addWidget(self.save)
        self.editor.box.addLayout(bottom)
        self._load(None)

    # ---- lista ----

    def refresh(self) -> None:
        wanted = [(m["id"], m["name"]) for m in self.c.store.macros]
        shown = [(self.list.item(i).data(Qt.UserRole), self.list.item(i).text())
                 for i in range(self.list.count())]
        if wanted == shown:
            return
        self.list.blockSignals(True)
        self.list.clear()
        for macro_id, name in wanted:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, macro_id)
            self.list.addItem(item)
        self._mark()
        self.list.blockSignals(False)
        if self.macro is None and self.list.count():
            self.list.setCurrentRow(0)

    def _mark(self) -> None:
        """Señala en la lista la macro abierta."""
        current = self.macro["id"] if self.macro else None
        rows = [i for i in range(self.list.count()) if self.list.item(i).data(Qt.UserRole) == current]
        self.list.setCurrentRow(rows[0] if rows else -1)

    def _on_pick(self, row: int) -> None:
        if row < 0:
            return
        macro_id = self.list.item(row).data(Qt.UserRole)
        if self.macro and macro_id == self.macro["id"]:
            return
        if self.leave():
            self._load(copy.deepcopy(self.c.store.macro(macro_id)))
        else:
            self.list.blockSignals(True)
            self._mark()
            self.list.blockSignals(False)

    def leave(self) -> bool:
        """False si la persona prefiere seguir editando."""
        self.stop_recording()
        if not self.dirty:
            return True
        box = QMessageBox(QMessageBox.Question, "Macro sin guardar",
                          "Esta macro tiene cambios sin guardar.", parent=self.window())
        save = box.addButton("Guardar", QMessageBox.AcceptRole)
        discard = box.addButton("Descartar", QMessageBox.DestructiveRole)
        box.addButton("Seguir editando", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is save:
            return self.save_macro()
        if box.clickedButton() is discard:
            self._load(copy.deepcopy(self.c.store.macro(self.macro["id"])))
            return True
        return False

    def new(self) -> None:
        if not self.leave():
            return
        self._load({"id": uuid.uuid4().hex, "name": f"Macro {len(self.c.store.macros) + 1}",
                    "events": [], "mode": 2, "repeat": 1})
        self.list.blockSignals(True)
        self._mark()
        self.list.blockSignals(False)
        self.name.setFocus()
        self.name.selectAll()

    # ---- editor ----

    def _load(self, macro: dict | None) -> None:
        self.macro = macro
        self.dirty = False
        self.editor.setEnabled(macro is not None)
        self.name.setText(macro["name"] if macro else "")
        self.mode.set_value(macro["mode"] if macro else 2)
        self.repeat.blockSignals(True)
        self.repeat.setValue(macro["repeat"] if macro else 1)
        self.repeat.blockSignals(False)
        self._sync_repeat()
        self._fill()

    def _touch(self, *_args) -> None:
        self.dirty = True
        self._update_tools()

    def _sync_repeat(self) -> None:
        self.repeat.setVisible(self.macro is not None and self.macro["mode"] == 2)
        self.repeat.setSuffix(" vez" if self.repeat.value() == 1 else " veces")

    def _on_mode(self, mode: int) -> None:
        self.macro["mode"] = mode
        self._sync_repeat()
        self._touch()

    def _on_repeat(self, value: int) -> None:
        self.macro["repeat"] = value
        self._sync_repeat()
        self._touch()

    def _events(self) -> list[dict]:
        return self.macro["events"] if self.macro else []

    def _fill(self, select: int = -1) -> None:
        events = self._events()
        self.table.setRowCount(0)
        self.table.setRowCount(len(events))
        for i, event in enumerate(events):
            wait = spin(0, p.MAX_DELAY, event["delay"], " ms")
            wait.valueChanged.connect(lambda value, e=event: self._on_wait(e, value))
            # La primera acción es inmediata: el ratón no guarda esa espera.
            wait.setEnabled(i > 0)
            # Si tomara el foco solo, cambiaría la fila seleccionada.
            wait.setFocusPolicy(Qt.ClickFocus)
            self.table.setCellWidget(i, 0, wait)
            for column, text in enumerate(describe_event(event), 1):
                self.table.setItem(i, column, QTableWidgetItem(text))
        if 0 <= select < len(events):
            self.table.selectRow(select)
        self._update_tools()

    def _on_wait(self, event: dict, value: int) -> None:
        event["delay"] = value
        self._touch()

    def _rows(self) -> list[int]:
        return sorted({index.row() for index in self.table.selectionModel().selectedRows()})

    def _update_tools(self) -> None:
        rows, total = self._rows(), len(self._events())
        idle = not self.pad.isVisible()
        self.up.setEnabled(idle and len(rows) == 1 and rows[0] > 0)
        self.down.setEnabled(idle and len(rows) == 1 and rows[0] < total - 1)
        self.remove.setEnabled(idle and bool(rows))
        self.clear.setEnabled(idle and total > 0)
        self.insert.setEnabled(idle)
        self.save.setEnabled(idle and self.dirty and total > 0 and bool(self.name.text().strip()))
        self.count.setText(f"{total} de {p.MACRO_MAX_EVENTS} acciones" if self.macro else "")

    def _add(self, events: list[dict], position: int) -> bool:
        merged = self._events()[:position] + events + self._events()[position:]
        if not p.macro_fits(merged):
            return False
        self.macro["events"] = merged
        self.dirty = True
        return True

    def _insert(self, events: list[dict]) -> None:
        rows = self._rows()
        position = rows[-1] + 1 if rows else len(self._events())
        if self._add(events, position):
            self._fill(position + len(events) - 1)
        else:
            QMessageBox.information(self.window(), "Macro llena", self.FULL)

    @staticmethod
    def _press(code: int, text: str | None = None) -> list[dict]:
        extra = {"label": text} if text else {}
        return [{"type": kind, "code": code, "delay": 50, **extra} for kind in ("down", "up")]

    def _insert_key(self) -> None:
        dialog = KeyDialog(self.window())
        if dialog.exec():
            self._insert(self._press(dialog.code, dialog.label))

    def _insert_move(self) -> None:
        dialog = MoveDialog(self.window())
        if dialog.exec():
            self._insert([dialog.result_event()])

    def _move(self, step: int) -> None:
        row, events = self._rows()[0], self._events()
        events[row], events[row + step] = events[row + step], events[row]
        self.dirty = True
        self._fill(row + step)

    def _remove(self) -> None:
        rows = self._rows()
        self.macro["events"] = [e for i, e in enumerate(self._events()) if i not in rows]
        self.dirty = True
        self._fill(min(rows[0], len(self._events()) - 1))

    def _clear(self) -> None:
        self.macro["events"] = []
        self.dirty = True
        self._fill()

    # ---- grabación ----

    def toggle_recording(self) -> None:
        if self.pad.isVisible():
            self.stop_recording()
            return
        rows = self._rows()
        self._recording_at = rows[-1] + 1 if rows else len(self._events())
        self.record.setText("Detener")
        self._style_record("recording")
        self.pad.start()
        self._update_tools()

    def stop_recording(self) -> None:
        if self.pad.isVisible():
            self.record.setFocus()
            self.pad.stop()
            self.record.setText("Grabar")
            self._style_record("")
            self._fill(self._recording_at - 1)

    def _style_record(self, name: str) -> None:
        self.record.setObjectName(name)
        self.record.style().unpolish(self.record)
        self.record.style().polish(self.record)

    def _on_recorded(self, event: dict) -> None:
        if self._add([event], self._recording_at):
            self._recording_at += 1
            self._fill(self._recording_at - 1)
            self.table.scrollToItem(self.table.item(self._recording_at - 1, 1))

    # ---- guardar y borrar ----

    def save_macro(self) -> bool:
        self.stop_recording()
        if not self.name.text().strip() or not self._events():
            QMessageBox.information(self.window(), "Falta algo",
                                    "La macro necesita un nombre y al menos una acción.")
            return False
        self.macro["name"] = self.name.text().strip()
        self.dirty = False
        self.c.save_macro(copy.deepcopy(self.macro))
        self.list.blockSignals(True)
        self._mark()
        self.list.blockSignals(False)
        self._update_tools()
        return True

    def _delete(self) -> None:
        saved = self.c.store.macro(self.macro["id"])
        users = self.c.store.macro_users(self.macro["id"])
        text = f"Se eliminará «{self.macro['name']}»."
        if users:
            text += self.DELETE
        if (saved or self._events()) and not confirm(self.window(), "Eliminar macro", text, "Eliminar"):
            return
        self.stop_recording()
        macro_id = self.macro["id"]
        self._load(None)
        if saved:
            self.c.delete_macro(macro_id)
        self.refresh()

    def hideEvent(self, event) -> None:
        self.stop_recording()
        super().hideEvent(event)
