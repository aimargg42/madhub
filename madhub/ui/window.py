"""Ventana principal."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLineEdit,
    QMainWindow, QMenu, QMessageBox, QPushButton, QScrollArea, QStackedWidget, QToolButton,
    QVBoxLayout, QWidget,
)

from ..controller import Controller
from ..keyboard import Keyboard
from ..store import ConfigError, from_web, new_profile, to_web
from . import theme
from .aim_page import AimPage
from .devices import DeviceSection
from .keyboard import KeyboardLightPage
from .keyboard_pages import KeyboardMacrosPage, KeyColorsPage, KeysPage
from .macros import MacrosPage
from .pages import ButtonsPage, DpiPage, LightPage, PerformancePage, SettingsPage, confirm
from .widgets import Battery, ComboBox, button, label

BLOCKED = "No reconocido"
BLOCKED_TIP = "Se parece a un dispositivo MadKat, pero no lo es. MadHub no le envía nada."


class MainWindow(QMainWindow):
    hidden_to_tray = Signal()
    quit_requested = Signal()

    def __init__(self, controller: Controller, keyboard: Keyboard):
        super().__init__()
        self.c = controller
        self.kb = keyboard
        self.setWindowTitle("MadHub")
        self.setMinimumSize(1040, 640)
        self.resize(1120, 740)

        root = QWidget()
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(240)
        nav = QVBoxLayout(side)
        nav.setContentsMargins(12, 18, 12, 14)
        nav.setSpacing(10)
        nav.addWidget(label(f'Mad<span style="color:{theme.ACCENT}">Hub</span>', "brand"))
        row.addWidget(side)

        main = QVBoxLayout()
        main.setContentsMargins(26, 18, 26, 12)
        main.setSpacing(14)
        row.addLayout(main, 1)

        header = QHBoxLayout()
        names = QVBoxLayout()
        names.setSpacing(0)
        self.crumb = label("", "crumb")
        names.addWidget(self.crumb)
        self.title = label("", "title")
        names.addWidget(self.title)
        header.addLayout(names, 1)
        self.profile_bar = QWidget()
        self.profile_bar.setObjectName("clear")
        bar = QHBoxLayout(self.profile_bar)
        bar.setContentsMargins(0, 0, 0, 0)
        header.addWidget(self.profile_bar)
        bar.addWidget(label("Perfil", "muted"))
        self.profiles = ComboBox()
        self.profiles.setMinimumWidth(170)
        self.profiles.activated.connect(self._on_profile)
        bar.addWidget(self.profiles)
        more = QToolButton()
        more.setText("Gestionar ▾")
        more.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(more)
        menu.addAction("Nuevo perfil…", self.new_profile)
        menu.addAction("Duplicar…", self.duplicate_profile)
        menu.addAction("Cambiar nombre…", self.rename_profile)
        menu.addSeparator()
        menu.addAction("Importar…", self.import_profile)
        menu.addAction("Exportar…", self.export_profile)
        menu.addSeparator()
        self.delete_action = menu.addAction("Eliminar perfil…", self.delete_profile)
        more.setMenu(menu)
        bar.addWidget(more)
        main.addLayout(header)

        self.banner = QFrame()
        self.banner.setObjectName("banner")
        line = QHBoxLayout(self.banner)
        line.setContentsMargins(16, 12, 12, 12)
        line.addWidget(label(
            "Los valores que ves son de partida: el ratón no permite leer los suyos. Solo se "
            "cambia lo que toques, aunque los botones y los DPI se envían en bloque. Si los "
            "personalizaste en la web, expórtalos allí e impórtalos aquí antes de empezar.",
            wrap=True), 1)
        line.addWidget(button("Importar…", self.import_profile))
        line.addWidget(button("Entendido", self.dismiss_banner))
        main.addWidget(self.banner)

        self.stack = QStackedWidget()
        main.addWidget(self.stack, 1)
        self.macros_page = MacrosPage(controller)
        self.kb_macros_page = KeyboardMacrosPage(keyboard, lambda: self.open_page(self.keys_page))
        self.keys_page = KeysPage(keyboard, lambda: self.open_page(self.kb_macros_page))
        self.colors_page = KeyColorsPage(keyboard)
        self.mouse_pages = [
            ButtonsPage(controller, lambda: self.open_page(self.macros_page)), self.macros_page,
            DpiPage(controller), PerformancePage(controller), LightPage(controller),
        ]
        self.keyboard_pages = [
            KeyboardLightPage(keyboard, lambda: self.open_page(self.colors_page)), self.colors_page,
            self.keys_page, self.kb_macros_page,
        ]
        self.pages = [*self.mouse_pages, *self.keyboard_pages, AimPage(controller),
                      SettingsPage(controller)]
        self._nav = QButtonGroup(self)
        self._nav_buttons = [self._add_page(page) for page in self.pages]

        self.battery = Battery()
        self.mouse_section = DeviceSection("Ratón", "mouse", extra=self.battery)
        self.keyboard_section = DeviceSection("Teclado", "keyboard")
        self.sections = {"open_mouse": (self.mouse_section, self.mouse_pages),
                         "open_keyboard": (self.keyboard_section, self.keyboard_pages)}
        devices = QWidget()
        devices.setObjectName("clear")
        column = QVBoxLayout(devices)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        for setting, (section, pages) in self.sections.items():
            for page in pages:
                section.add(self._nav_buttons[self.pages.index(page)])
            section.set_open(controller.store.settings[setting])
            section.toggled.connect(lambda on, x=setting: self._on_section(x, on))
            column.addWidget(section)
        column.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(devices)
        scroll.viewport().setAutoFillBackground(False)
        nav.addWidget(scroll, 1)
        general = QVBoxLayout()
        general.setSpacing(2)
        for widget in self._nav_buttons[-2:]:
            general.addWidget(widget)
        nav.addLayout(general)

        self.status = label("", "muted")
        self.status.setMinimumHeight(20)
        main.addWidget(self.status)
        self._clear_status = QTimer(self)
        self._clear_status.setSingleShot(True)
        self._clear_status.timeout.connect(lambda: self.status.setText(""))

        controller.changed.connect(self.refresh)
        controller.status_changed.connect(self.refresh_status)
        controller.message.connect(self.show_message)
        keyboard.changed.connect(self.refresh_keyboard)
        keyboard.message.connect(self.show_message)
        self.open_page(self.pages[0])
        self.refresh()
        self.refresh_keyboard()
        self._nav_buttons[0].setFocus()

    # ---- navegación y estado ----

    def _add_page(self, page) -> QPushButton:
        widget = QPushButton(page.nav or page.title)
        widget.setObjectName("nav")
        widget.setCheckable(True)
        widget.clicked.connect(lambda: self.open_page(page))
        self._nav.addButton(widget)
        if page in (self.mouse_pages[0], self.macros_page, self.kb_macros_page):
            self.stack.addWidget(page)
        else:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            scroll.viewport().setAutoFillBackground(False)
            self.stack.addWidget(scroll)
        return widget

    def _on_section(self, setting: str, is_open: bool) -> None:
        self.c.store.settings[setting] = is_open
        self.c.store.save()

    def open_page(self, page) -> None:
        index = self.pages.index(page)
        current = self.pages[self.stack.currentIndex()]
        if current is not page and isinstance(current, MacrosPage) and not current.leave():
            self._nav_buttons[self.stack.currentIndex()].setChecked(True)
            return
        self.stack.setCurrentIndex(index)
        self._nav_buttons[index].setChecked(True)
        self.title.setText(page.title)
        self.crumb.setText("RATÓN" if page in self.mouse_pages
                           else "TECLADO" if page in self.keyboard_pages else "MADHUB")
        for section, pages in self.sections.values():
            section.set_current(page in pages)
            if page in pages and not section.is_open:
                section.header.click()
        mouse = page in self.mouse_pages
        self.profile_bar.setVisible(mouse)
        self.banner.setVisible(mouse and self.c.store.settings["import_hint"])
        page.refresh()

    def refresh(self) -> None:
        store = self.c.store
        wanted = [(x["name"], x["id"]) for x in store.profiles]
        if wanted != [(self.profiles.itemText(i), self.profiles.itemData(i))
                      for i in range(self.profiles.count())]:
            self.profiles.clear()
            for name, profile_id in wanted:
                self.profiles.addItem(name, profile_id)
        self.profiles.setCurrentIndex(self.profiles.findData(store.active_id))
        self.delete_action.setEnabled(len(store.profiles) > 1)
        for page in self.pages:
            page.refresh()
        self.refresh_status()

    def refresh_keyboard(self) -> None:
        blocked = self.kb.blocked and not self.kb.connected
        self.keyboard_section.set_status(
            "Conectado" if self.kb.connected else BLOCKED if blocked else "No detectado",
            self.kb.connected)
        self.keyboard_section.header.setToolTip(BLOCKED_TIP if blocked else "")
        for page in self.keyboard_pages:
            page.refresh()

    def refresh_status(self) -> None:
        c = self.c
        known = c.battery is not None
        self.battery.setVisible(known)
        self.battery.set_state(c.battery, c.stale)
        text = (BLOCKED if c.blocked else "No detectado") if not c.connected else "Por cable" if c.wired else "2,4 GHz"
        if known:
            text += f" · {c.battery} %"
        self.mouse_section.set_status(text, c.connected)
        if c.blocked and not c.connected:
            tip = BLOCKED_TIP
        elif c.connected and not known:
            tip = "Mueve el ratón para ver la batería"
        elif c.full:
            tip = "Carga completa"
        elif c.charging:
            tip = "Cargando"
        else:
            tip = "Última lectura; mueve el ratón para actualizarla" if known and c.stale else ""
        self.mouse_section.header.setToolTip(tip)
        # El sensor y la tasa máxima los anuncia el propio ratón.
        self.pages[self.stack.currentIndex()].refresh()

    def show_message(self, kind: str, text: str) -> None:
        color = {"ok": theme.OK, "error": theme.WARN}.get(kind, theme.MUTED)
        self.status.setStyleSheet(f"color: {color}")
        self.status.setText(text)
        self._clear_status.stop()
        if kind == "ok":
            self._clear_status.start(3000)

    def dismiss_banner(self) -> None:
        self.banner.hide()
        self.c.store.settings["import_hint"] = False
        self.c.store.save()

    # ---- perfiles ----

    def _ask_name(self, title: str, value: str) -> str | None:
        dialog = QInputDialog(self)
        dialog.setWindowTitle(title)
        dialog.setLabelText("Nombre del perfil")
        dialog.setTextValue(value)
        dialog.setOkButtonText("Aceptar")
        dialog.setCancelButtonText("Cancelar")
        dialog.findChild(QLineEdit).setMaxLength(40)
        return dialog.textValue().strip() or None if dialog.exec() else None

    def _on_profile(self, index: int) -> None:
        self.c.activate_profile(self.profiles.itemData(index))

    def new_profile(self) -> None:
        name = self._ask_name("Nuevo perfil", "Perfil nuevo")
        if name:
            profile = new_profile(name)
            self.c.store.add_profile(profile)
            self.c.activate_profile(profile["id"])

    def duplicate_profile(self) -> None:
        name = self._ask_name("Duplicar perfil", f"{self.c.profile['name']} (copia)")
        if name:
            self.c.activate_profile(self.c.store.duplicate(name)["id"])

    def rename_profile(self) -> None:
        name = self._ask_name("Cambiar nombre", self.c.profile["name"])
        if name:
            self.c.profile["name"] = name
            self.c.store.save()
            self.refresh()

    def delete_profile(self) -> None:
        if confirm(self, "Eliminar perfil", f"Se eliminará «{self.c.profile['name']}» y se "
                   "enviará al ratón el primer perfil que quede.", "Eliminar"):
            self.c.delete_profile()

    def import_profile(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importar perfil", "", "Configuración (*.json)")
        if path:
            self.import_file(Path(path))

    def import_file(self, path: Path) -> None:
        store = self.c.store
        try:
            data = json.loads(path.read_text("utf-8-sig"))
            profile, macros, lost = from_web(data, store.macros)
        except (OSError, ValueError) as error:
            text = str(error) if isinstance(error, ConfigError) else "No se ha podido leer el archivo."
            QMessageBox.warning(self, "Importar perfil", text)
            return
        store.macros += macros
        store.add_profile(profile)
        self.dismiss_banner()
        self.c.activate_profile(profile["id"])
        if lost:
            QMessageBox.information(
                self, "Importar perfil",
                "El perfil está importado, menos sus macros: la web no las incluye en el archivo. "
                "Esos botones tienen ahora su función normal.")

    def export_profile(self) -> None:
        name = "".join(ch for ch in self.c.profile["name"] if ch not in '\\/:*?"<>|')
        path, _ = QFileDialog.getSaveFileName(self, "Exportar perfil", f"{name or 'perfil'}.json",
                                              "Configuración (*.json)")
        if not path:
            return
        data = to_web(self.c.profile, self.c.store.macros)
        try:
            Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        except OSError as error:
            QMessageBox.warning(self, "Exportar perfil", f"No se ha podido guardar: {error}")
        else:
            self.show_message("ok", "Perfil exportado")

    # ---- ventana ----

    def bring_up(self) -> None:
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event) -> None:
        for page in (self.macros_page, self.kb_macros_page):
            if not page.leave():
                event.ignore()
                return
        event.accept()
        if self.c.store.settings["close_to_tray"]:
            self.hidden_to_tray.emit()
        else:
            self.quit_requested.emit()
