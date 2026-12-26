"""Páginas de botones, DPI, rendimiento, iluminación y ajustes."""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup, QGridLayout, QHBoxLayout, QLineEdit, QMessageBox, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from .. import __version__, keys, protocol as p, system
from ..controller import ALL_PARTS, Controller
from ..store import data_dir
from .capture import ComboDialog, FireDialog, spin
from .widgets import (
    ColorPopup, ColorRow, MouseView, Panel, Segmented, Swatch, Switch, ValueSlider, button,
    clear_layout, label,
)


def confirm(parent, title: str, text: str, action: str) -> bool:
    box = QMessageBox(QMessageBox.Warning, title, text, parent=parent)
    yes = box.addButton(action, QMessageBox.AcceptRole)
    box.setDefaultButton(box.addButton("Cancelar", QMessageBox.RejectRole))
    box.exec()
    return box.clickedButton() is yes


class Page(QWidget):
    title = ""
    nav = ""           # texto del menú, si no es el título

    def __init__(self, controller: Controller):
        super().__init__()
        self.setObjectName("page")
        self.c = controller
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(14)

    def refresh(self) -> None:
        """Muestra el perfil y el estado actuales."""


class ButtonsPage(Page):
    title = "Botones"

    def __init__(self, controller, open_macros):
        super().__init__(controller)
        self._open_macros = open_macros
        self._shown = None
        self.index = 0
        row = QHBoxLayout()
        row.setSpacing(14)
        self.box.addLayout(row, 1)

        self.mouse = MouseView()
        self.mouse.picked.connect(self.select)
        row.addWidget(self.mouse, 3)

        column = QVBoxLayout()
        column.setSpacing(8)
        column.addStretch(1)
        self._group = QButtonGroup(self)
        self.rows = []
        for i in range(p.BUTTON_COUNT):
            widget = QPushButton()
            widget.setObjectName("key")
            widget.setCheckable(True)
            widget.setMinimumWidth(220)
            widget.clicked.connect(lambda _=False, n=i: self.select(n))
            self._group.addButton(widget)
            self.rows.append(widget)
            column.addWidget(widget)
        column.addStretch(1)
        row.addLayout(column, 2)

        panel = Panel()
        self.heading = label("", "section")
        panel.box.addWidget(self.heading)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar función…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._fill)
        panel.box.addWidget(self.search)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("clear")
        self.functions = QVBoxLayout(inner)
        self.functions.setContentsMargins(0, 0, 8, 0)
        self.functions.setSpacing(8)
        scroll.setWidget(inner)
        scroll.viewport().setAutoFillBackground(False)
        panel.box.addWidget(scroll, 1)
        row.addWidget(panel, 4)

    def select(self, index: int) -> None:
        self.index = index
        self.refresh()

    def refresh(self) -> None:
        buttons, macros = self.c.profile["buttons"], self.c.store.macros
        for i, widget in enumerate(self.rows):
            widget.setText(f"{i + 1}    {keys.describe(buttons[i], macros)}")
            widget.setChecked(i == self.index)
        self.mouse.select(self.index)
        self.heading.setText(f"Función del botón {self.index + 1}")
        shown = (self.index, repr(buttons[self.index]), [(m["id"], m["name"]) for m in macros])
        if shown != self._shown:
            self._shown = shown
            self._fill()

    def _fill(self) -> None:
        clear_layout(self.functions)
        query = self.search.text().strip().lower()
        current = self.c.profile["buttons"][self.index]
        custom = [
            ("Combinación…", current["code"][0] == keys.COMBO
             and tuple(current["code"]) not in keys.NAMES, lambda: self._dialog(ComboDialog)),
            ("Disparo rápido…", current["code"][0] == keys.FIRE and current["code"] != [48, 50, 3],
             lambda: self._dialog(FireDialog)),
        ]
        macros = [(m["name"], current.get("macro") == m["id"],
                   lambda m=m: self._assign(self.c.macro_button(self.index, m)))
                  for m in self.c.store.macros]
        macros.append(("Editar macros…", False, self._open_macros))
        groups = [("Teclado y disparo", custom), ("Macros", macros)]
        for name, items in keys.FUNCTIONS:
            groups.insert(-2 if name == "Ratón" else len(groups), (name, [
                (text, current["code"] == code, lambda code=code: self._assign({"code": list(code)}))
                for text, code in items]))
        found = False
        for name, items in groups:
            items = [x for x in items if query in x[0].lower() or query in name.lower()]
            if not items:
                continue
            found = True
            self.functions.addWidget(label(name, "muted"))
            grid = QGridLayout()
            grid.setSpacing(6)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            for i, (text, active, action) in enumerate(items):
                widget = button(text, action, "key")
                widget.setCheckable(True)
                widget.setChecked(active)
                widget.setToolTip(text)
                widget.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
                widget.clicked.connect(lambda _=False, w=widget, a=active: w.setChecked(a))
                grid.addWidget(widget, i // 2, i % 2)
            self.functions.addLayout(grid)
        if not found:
            self.functions.addWidget(label("No hay ninguna función con ese nombre.", "muted"))
        self.functions.addStretch(1)

    def _dialog(self, kind) -> None:
        dialog = kind(self.window(), self.c.profile["buttons"][self.index])
        if dialog.exec():
            self._assign(dialog.result_button())

    def _assign(self, value: dict) -> None:
        if not self.c.set_button(self.index, value):
            QMessageBox.information(
                self.window(), "Hace falta un clic izquierdo",
                "Este es el único botón con clic izquierdo. Asigna antes el clic "
                "izquierdo a otro botón.")


class DpiPage(Page):
    title = "DPI"

    def __init__(self, controller):
        super().__init__(controller)
        panel = Panel("Niveles", "Marca el nivel que quieres usar. El botón DPI del ratón los "
                                 "recorre en este orden y parpadea con su color.")
        row = QHBoxLayout()
        row.setSpacing(10)
        self._group = QButtonGroup(self)
        self.uses, self.values, self.swatches = [], [], []
        for i in range(p.DPI_LEVELS):
            column = QVBoxLayout()
            column.setSpacing(8)
            use = QPushButton(f"Nivel {i + 1}")
            use.setCheckable(True)
            use.clicked.connect(lambda _=False, n=i: self.c.set_level(n))
            self._group.addButton(use)
            value = spin(p.DPI_MIN, 26000, 800)
            value.setSingleStep(p.DPI_STEP)
            value.setAlignment(Qt.AlignCenter)
            value.setKeyboardTracking(False)
            value.setAccessibleName(f"DPI del nivel {i + 1}")
            value.editingFinished.connect(lambda n=i: self._on_value(n))
            swatch = Swatch("#ffffff", f"Color del nivel {i + 1}", 34)
            swatch.setCheckable(False)
            swatch.clicked.connect(lambda _=False, n=i: self._pick_color(n))
            column.addWidget(use)
            column.addWidget(value)
            column.addWidget(swatch, 0, Qt.AlignHCenter)
            row.addLayout(column, 1)
            self.uses.append(use)
            self.values.append(value)
            self.swatches.append(swatch)
        panel.box.addLayout(row)
        self.box.addWidget(panel)

        panel = Panel()
        self.heading = label("", "section")
        panel.box.addWidget(self.heading)
        # Escala logarítmica: entre 400 y 3200 hace falta más precisión que arriba.
        self.slider = ValueSlider(0, 1000, lambda v: f"{self._to_dpi(v)} DPI")
        self.slider.slider.setPageStep(25)
        self.slider.slider.setSingleStep(5)
        self.slider.committed.connect(self._on_slider)
        panel.box.addWidget(self.slider)
        self.box.addWidget(panel)
        self.box.addStretch(1)

    def _to_dpi(self, position: int) -> int:
        ratio = p.max_dpi(self.c.sensor) / p.DPI_MIN
        value = p.DPI_MIN * ratio ** (position / 1000)
        step = 50 if value < 3000 else 100 if value < 8000 else 500
        return min(round(value / step) * step, p.max_dpi(self.c.sensor))

    def _to_position(self, dpi: int) -> int:
        ratio = p.max_dpi(self.c.sensor) / p.DPI_MIN
        return round(1000 * math.log(max(dpi, p.DPI_MIN) / p.DPI_MIN) / math.log(ratio))

    def refresh(self) -> None:
        dpi = self.c.profile["dpi"]
        top = p.max_dpi(self.c.sensor)
        for i, value in enumerate(self.values):
            self.uses[i].setChecked(i == dpi["active"])
            if value.maximum() != top:
                value.setMaximum(top)
            if value.value() != dpi["levels"][i] and not value.lineEdit().isModified():
                value.setValue(dpi["levels"][i])
            if self.swatches[i].color != dpi["colors"][i]:
                self.swatches[i].color = dpi["colors"][i]
                self.swatches[i].update()
        level = dpi["levels"][dpi["active"]]
        self.heading.setText(f"Sensibilidad del nivel {dpi['active'] + 1}")
        self.slider.set_value(self._to_position(level))
        if not self.slider.slider.isSliderDown():
            self.slider.value_label.setText(f"{level} DPI")

    def _on_value(self, index: int) -> None:
        value = self.values[index].value()
        rounded = value // p.DPI_STEP * p.DPI_STEP
        self.values[index].setValue(rounded)
        self.values[index].lineEdit().setModified(False)
        if rounded != self.c.profile["dpi"]["levels"][index]:
            self.c.set_dpi(index, rounded)

    def _on_slider(self, position: int) -> None:
        dpi = self.c.profile["dpi"]
        value = self._to_dpi(position)
        if value != dpi["levels"][dpi["active"]]:
            self.values[dpi["active"]].setValue(value)
            self.c.set_dpi(dpi["active"], value)

    def _pick_color(self, index: int) -> None:
        popup = ColorPopup(self, self.c.profile["dpi"]["colors"][index])
        popup.picked.connect(lambda color: self.c.set_dpi_color(index, color))
        popup.move(self.swatches[index].mapToGlobal(self.swatches[index].rect().bottomLeft()))
        popup.show()


class PerformancePage(Page):
    title = "Rendimiento"

    def __init__(self, controller):
        super().__init__(controller)
        panel = Panel("Tasa de sondeo", "Veces por segundo que el ratón informa al PC. Las tasas "
                                        "altas gastan más batería.")
        self.rate = Segmented()
        self.rate.picked.connect(lambda v: self.c.update("performance", "rate", rate=v))
        panel.box.addWidget(self.rate)
        self.box.addWidget(panel)

        row = QHBoxLayout()
        row.setSpacing(14)
        panel = Panel("Altura de despegue (LOD)", "Altura a la que deja de leer al levantarlo.")
        self.lod = Segmented()
        self.lod.set_options([(1, "1 mm"), (2, "2 mm")])
        self.lod.picked.connect(lambda v: self.c.update("performance", "lod", lod=v))
        panel.box.addWidget(self.lod)
        panel.box.addStretch(1)
        row.addWidget(panel, 1)
        panel = Panel("Suspensión", "Tiempo sin usarlo hasta que se duerme.")
        self.sleep = ValueSlider(1, p.SLEEP_MAX, lambda v: f"{v} minuto{'s' if v > 1 else ''}")
        self.sleep.committed.connect(self._on_sleep)
        panel.box.addWidget(self.sleep)
        panel.box.addStretch(1)
        row.addWidget(panel, 1)
        self.box.addLayout(row)

        panel = Panel("Sensor")
        self.switches = {}
        for name, text, hint in (
            ("motion_sync", "Sincronización de movimiento",
             "Alinea las lecturas del sensor con los envíos al PC."),
            ("angle_snap", "Corrección de ángulo", "Endereza los trazos casi rectos."),
            ("ripple", "Control de ondulación", "Suaviza el temblor del cursor a DPI altos."),
        ):
            switch = Switch(text)
            switch.clicked.connect(
                lambda on, n=name: self.c.update("performance", "sensor", **{n: on}))
            panel.box.addWidget(switch)
            note = label(hint, "muted", wrap=True)
            note.setContentsMargins(50, 0, 0, 4)
            panel.box.addWidget(note)
            self.switches[name] = switch
        self.box.addWidget(panel)
        self.box.addStretch(1)

    def _on_sleep(self, minutes: int) -> None:
        if minutes != self.c.profile["performance"]["sleep"]:
            self.c.update("performance", "sleep", sleep=minutes)

    def refresh(self) -> None:
        perf = self.c.profile["performance"]
        self.rate.set_options([(v, f"{p.RATES[v]} Hz") for v in p.rates_for(self.c.max_rate)])
        self.rate.set_value(perf["rate"])
        self.lod.set_value(perf["lod"])
        self.sleep.set_value(perf["sleep"])
        for name, switch in self.switches.items():
            switch.setChecked(perf[name])


class LightPage(Page):
    title = "Iluminación"

    def __init__(self, controller):
        super().__init__(controller)
        panel = Panel("Efecto")
        grid = QGridLayout()
        grid.setSpacing(8)
        self._group = QButtonGroup(self)
        self.modes = {}
        for i, (mode, info) in enumerate(p.LIGHT_MODES.items()):
            widget = QPushButton(info[0])
            widget.setCheckable(True)
            widget.setMinimumHeight(44)
            widget.clicked.connect(lambda _=False, m=mode: self._set(mode=m))
            self._group.addButton(widget)
            grid.addWidget(widget, i // 4, i % 4)
            self.modes[mode] = widget
        panel.box.addLayout(grid)
        self.box.addWidget(panel)

        self.color_panel = Panel("Color")
        self.color = ColorRow()
        self.color.picked.connect(lambda c: self._set(color=c))
        self.color_panel.box.addWidget(self.color)
        self.box.addWidget(self.color_panel)

        self.bright_panel = Panel("Brillo")
        self.brightness = ValueSlider(1, 4, lambda v: f"{v} de 4")
        self.brightness.committed.connect(lambda v: self._set(brightness=v))
        self.bright_panel.box.addWidget(self.brightness)
        self.speed_panel = Panel("Velocidad")
        self.speed = ValueSlider(1, 3, lambda v: f"{v} de 3")
        self.speed.committed.connect(lambda v: self._set(speed=v))
        self.speed_panel.box.addWidget(self.speed)
        row = QHBoxLayout()
        row.setSpacing(14)
        row.addWidget(self.bright_panel, 1)
        row.addWidget(self.speed_panel, 1)
        self.box.addLayout(row)

        self.direction_panel = Panel("Dirección")
        self.direction = Segmented()
        self.direction.set_options([(0, "Adelante"), (1, "Atrás")])
        self.direction.picked.connect(lambda v: self._set(direction=v))
        self.direction_panel.box.addWidget(self.direction)
        self.box.addWidget(self.direction_panel)
        self.box.addStretch(1)

    def _set(self, **values) -> None:
        light = self.c.profile["light"]
        if any(light[k] != v for k, v in values.items()):
            self.c.update("light", "light", **values)

    def refresh(self) -> None:
        light = self.c.profile["light"]
        _, brightness, speed, direction, color = p.LIGHT_MODES[light["mode"]]
        self.modes[light["mode"]].setChecked(True)
        self.color.set_value(light["color"])
        self.brightness.set_value(light["brightness"])
        self.speed.set_value(light["speed"])
        self.direction.set_value(light["direction"])
        for panel, visible in ((self.bright_panel, brightness), (self.speed_panel, speed),
                               (self.direction_panel, direction), (self.color_panel, color)):
            panel.setVisible(visible)


class SettingsPage(Page):
    title = "Ajustes"

    def __init__(self, controller):
        super().__init__(controller)
        panel = Panel("Aplicación")
        self.autostart = Switch("Abrir al encender el PC, directamente en la bandeja")
        self.autostart.setEnabled(system.autostart_supported())
        self.autostart.clicked.connect(self._on_autostart)
        panel.box.addWidget(self.autostart)
        self.replaces = label("Al activarlo, sustituye a MadMouse en el arranque.", "muted", wrap=True)
        self.replaces.setContentsMargins(50, 0, 0, 4)
        panel.box.addWidget(self.replaces)
        self.to_tray = Switch("Al cerrar la ventana, seguir en la bandeja")
        self.to_tray.clicked.connect(self._on_to_tray)
        panel.box.addWidget(self.to_tray)
        self.old = QWidget()
        row = QHBoxLayout(self.old)
        row.setContentsMargins(0, 4, 0, 0)
        row.addWidget(label("La mini app anterior también se abre al encender el PC.", wrap=True), 1)
        row.addWidget(button("Quitarla del arranque", self._remove_old))
        panel.box.addWidget(self.old)
        self.box.addWidget(panel)

        panel = Panel("Ratón", "El ratón guarda sus ajustes, pero no permite leerlos. Si los has "
                               "cambiado desde la web, vuelve a enviar los de esta app o importa los de la web.")
        row = QHBoxLayout()
        row.addWidget(button("Enviar todo al ratón", lambda: self.c.apply(*ALL_PARTS)))
        row.addWidget(button("Restablecer valores de fábrica…", self._reset, "danger"))
        row.addStretch(1)
        panel.box.addLayout(row)
        self.box.addWidget(panel)

        panel = Panel("Acerca de")
        panel.box.addWidget(label(
            f"MadHub {__version__}. Aplicación no oficial para el MadMouse Neo y el KatBoard Neo.",
            "muted", wrap=True))
        row = QHBoxLayout()
        row.addWidget(button("Abrir carpeta de datos", lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(str(data_dir())))))
        row.addStretch(1)
        panel.box.addLayout(row)
        self.box.addWidget(panel)
        self.box.addStretch(1)

    def refresh(self) -> None:
        self.autostart.setChecked(system.autostart_enabled())
        self.to_tray.setChecked(self.c.store.settings["close_to_tray"])
        self.replaces.setVisible(system.madmouse_autostart())
        self.old.setVisible(system.old_shortcut() is not None)

    def _on_autostart(self, on: bool) -> None:
        try:
            system.set_autostart(on)
        except OSError as error:
            QMessageBox.warning(self.window(), "Arranque automático",
                                f"Windows no ha permitido el cambio: {error}")
        self.refresh()

    def _on_to_tray(self, on: bool) -> None:
        self.c.store.settings["close_to_tray"] = on
        self.c.store.save()

    def _remove_old(self) -> None:
        path = system.old_shortcut()
        if path:
            try:
                path.unlink()
            except OSError as error:
                QMessageBox.warning(self.window(), "Mini app anterior", f"No se ha podido quitar: {error}")
        self.refresh()

    def _reset(self) -> None:
        if confirm(self.window(), "Restablecer valores de fábrica",
                   "Se borrarán del ratón los botones, las macros, los DPI, la luz y el resto de "
                   "ajustes, y también los del perfil actual. No se puede deshacer.",
                   "Restablecer"):
            self.c.factory_reset()
