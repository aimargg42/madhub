"""Punto de entrada. Con --tray arranca sin mostrar la ventana."""

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from madhub import APP_NAME, system
from madhub.controller import Controller
from madhub.keyboard import Keyboard
from madhub.store import Store, data_dir, import_from_madmouse
from madhub.ui import theme
from madhub.ui.tray import Tray
from madhub.ui.window import MainWindow


def setup_logging() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(data_dir() / "madhub.log", maxBytes=300_000, backupCount=1,
                                  encoding="utf-8", delay=True)
    logging.basicConfig(level=logging.INFO, handlers=[handler],
                        format="%(asctime)s %(levelname)s %(message)s")
    sys.excepthook = lambda *error: logging.critical("Error no controlado", exc_info=error)


def madmouse_closed() -> bool:
    """Las dos apps a la vez se pisarían los ajustes del ratón."""
    while system.madmouse_running():
        box = QMessageBox(QMessageBox.Information, APP_NAME,
                          "MadMouse está abierta. Ciérrala desde su icono de la bandeja, con Salir, "
                          "y pulsa Reintentar.")
        retry = box.addButton("Reintentar", QMessageBox.AcceptRole)
        box.addButton("Salir", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not retry:
            return False
    return True


def main() -> int:
    setup_logging()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setStyleSheet(theme.STYLE)
    icon = Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "icon.ico"
    app.setWindowIcon(QIcon(str(icon)))
    translator = QTranslator(app)
    if translator.load(QLocale("es"), "qtbase", "_",
                       QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)

    instance = system.SingleInstance(app)
    if not instance.acquire():
        return 0

    if not madmouse_closed():
        return 0
    try:
        import_from_madmouse()
    except OSError:
        logging.exception("No se pudieron copiar los perfiles de MadMouse")
    store = Store()
    if system.autostart_supported() and getattr(sys, "frozen", False):
        try:
            system.refresh_autostart()
        except OSError:
            logging.exception("No se pudo configurar el arranque automático")
    store.save()

    controller = Controller(store)
    keyboard = Keyboard()
    window = MainWindow(controller, keyboard)
    tray = Tray(controller, keyboard, app)
    tray.show()

    def on_hidden() -> None:
        if store.settings["tray_hint"]:
            tray.notify_hidden()
            store.settings["tray_hint"] = False
            store.save()

    window.hidden_to_tray.connect(on_hidden)
    window.quit_requested.connect(app.quit)
    tray.open_requested.connect(window.bring_up)
    tray.quit_requested.connect(app.quit)
    instance.activated.connect(window.bring_up)
    controller.start()
    keyboard.start()
    if "--tray" not in sys.argv:
        window.bring_up()
    code = app.exec()
    tray.hide()
    controller.stop()
    keyboard.stop()
    return code


if __name__ == "__main__":
    sys.exit(main())
