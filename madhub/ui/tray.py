"""Icono de la bandeja con los ajustes rápidos."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QActionGroup, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .. import kb_protocol as k, protocol as p
from ..controller import Controller
from ..keyboard import Keyboard
from .widgets import PRESET_COLORS, tray_icon

DPI_PRESETS = [400, 800, 1600, 2400, 3200, 6400, 12000, 26000]


class Tray(QSystemTrayIcon):
    open_requested = Signal()
    quit_requested = Signal()

    def __init__(self, controller: Controller, keyboard: Keyboard, parent=None):
        super().__init__(parent)
        self.c = controller
        self.kb = keyboard
        self._drawn = None
        self.submenus: dict[str, QMenu] = {}   # PySide los borraría sin una referencia
        self.menu = QMenu()
        self.menu.aboutToShow.connect(self.build_menu)
        self.build_menu()
        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)
        controller.status_changed.connect(self.refresh)
        self.refresh()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_requested.emit()

    def refresh(self) -> None:
        c = self.c
        state = (c.battery, c.stale or not c.connected, c.charging)
        if state != self._drawn:
            self._drawn = state
            self.setIcon(tray_icon(*state))
        if not c.connected:
            text = "Ratón no detectado"
        elif c.battery is None:
            text = "Mueve el ratón para ver su batería"
        else:
            extra = ", cargando" if c.charging else " (última lectura)" if c.stale else ""
            dpi = c.profile["dpi"]
            text = f"Ratón: {c.battery} %{extra}\n{dpi['levels'][dpi['active']]} DPI, {c.profile['name']}"
        self.setToolTip(text)

    def _choices(self, title: str, options, current, action, menu=None) -> QMenu:
        """Submenú de opciones excluyentes."""
        sub = (menu or self.menu).addMenu(title)
        self.submenus[title] = sub
        group = QActionGroup(sub)
        for value, text in options:
            item = sub.addAction(text)
            item.setCheckable(True)
            item.setChecked(value == current)
            item.triggered.connect(lambda _=False, v=value: action(v))
            group.addAction(item)
        return sub

    def _heading(self, text: str) -> None:
        self.menu.addSeparator()
        self.menu.addAction(text).setEnabled(False)

    def _keyboard_menu(self) -> None:
        kb, light = self.kb, self.kb.light
        if not kb.connected or not light:
            self.menu.addAction("No detectado").setEnabled(False)
            return
        self._choices("Efecto", [(e, info[0]) for e, info in k.EFFECTS.items()], light["effect"],
                      lambda e: kb.set(effect=e))
        if not kb.is_custom and k.EFFECTS.get(light["effect"], ("", True, True))[2]:
            names = k.GRADIENTS if light["effect"] == k.FLOAT else [name for name, _ in k.COLORS]
            self._choices("Color", list(enumerate(names)), light["color"],
                          lambda color: kb.set(color=color))
        if not kb.is_custom:
            self._choices("Brillo", [(v, str(v)) for v in range(1, k.BRIGHTNESS_MAX + 1)],
                          light["brightness"], lambda v: kb.set(brightness=v))
        self.menu.addAction("Apagar luces" if kb.is_on else "Encender luces", kb.toggle)

    def build_menu(self) -> None:
        c, profile = self.c, self.c.profile
        dpi, light = profile["dpi"], profile["light"]
        self.menu.clear()
        self.submenus.clear()
        self.menu.setDefaultAction(self.menu.addAction("Abrir MadHub", self.open_requested.emit))
        self._heading("Ratón")
        self._choices("Nivel de DPI", [(i, f"Nivel {i + 1}: {v}") for i, v in enumerate(dpi["levels"])],
                      dpi["active"], c.set_level)
        self._choices(f"DPI del nivel {dpi['active'] + 1}",
                      [(v, f"{v} DPI") for v in DPI_PRESETS if v <= p.max_dpi(c.sensor)],
                      dpi["levels"][dpi["active"]], lambda v: c.set_dpi(dpi["active"], v))
        lights = self.submenus["Iluminación"] = self.menu.addMenu("Iluminación")
        self._choices("Fijo", [(color, name) for name, color in PRESET_COLORS],
                      light["color"] if light["mode"] == 1 else None,
                      lambda color: c.update("light", "light", mode=1, color=color), lights)
        for mode, info in p.LIGHT_MODES.items():
            if mode == 1:
                continue
            if mode == 0:
                lights.addSeparator()
            item = lights.addAction(info[0])
            item.setCheckable(True)
            item.setChecked(light["mode"] == mode)
            item.triggered.connect(lambda _=False, m=mode: c.update("light", "light", mode=m))
        if len(c.store.profiles) > 1:
            self._choices("Perfil", [(x["id"], x["name"]) for x in c.store.profiles],
                          c.store.active_id, c.activate_profile)
        self.menu.addAction("Actualizar batería", c.device.request_status)
        self._heading("Teclado")
        self._keyboard_menu()
        self.menu.addSeparator()
        self.menu.addAction("Salir", self.quit_requested.emit)

    def notify_hidden(self) -> None:
        self.showMessage("MadHub sigue aquí", "Haz clic en la pila para volver a abrirlo.",
                         QIcon(self.icon()), 4000)
