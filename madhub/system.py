"""Integración con Windows: arranque automático e instancia única."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE = "MadHub"
MADMOUSE = "MadMouse"      # la app anterior, solo para el ratón


def launch_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --tray'
    python = Path(sys.executable).with_name("pythonw.exe")
    main = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{python}" "{main}" --tray'


def autostart_supported() -> bool:
    return sys.platform == "win32"


def _read_autostart(value: str = VALUE) -> str | None:
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, value)[0]
    except OSError:
        return None


def autostart_enabled() -> bool:
    return autostart_supported() and _read_autostart() is not None


def madmouse_autostart() -> bool:
    return autostart_supported() and _read_autostart(MADMOUSE) is not None


def madmouse_running() -> bool:
    if not autostart_supported():
        return False
    import ctypes

    # Mira si existe su canal sin conectarse: conectarse le haría abrir la ventana.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    if kernel.WaitNamedPipeW(f"\\\\.\\pipe\\{MADMOUSE}-{getpass.getuser()}", 1):
        return True
    return ctypes.get_last_error() != 2     # 2: no existe


def set_autostart(enabled: bool) -> None:
    """Al activarlo sustituye a MadMouse: las dos a la vez se pisarían."""
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, VALUE, 0, winreg.REG_SZ, launch_command())
            if madmouse_autostart():
                winreg.DeleteValue(key, MADMOUSE)
        elif _read_autostart() is not None:
            winreg.DeleteValue(key, VALUE)


def refresh_autostart() -> None:
    """Corrige la ruta si se ha movido el .exe de carpeta."""
    if autostart_enabled() and _read_autostart() != launch_command():
        set_autostart(True)


def old_shortcut() -> Path | None:
    """Acceso directo de la mini app anterior en la carpeta de Inicio."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    path = Path(appdata, "Microsoft/Windows/Start Menu/Programs/Startup/MadMouseTray.lnk")
    return path if path.exists() else None


class SingleInstance(QObject):
    """Si la app ya está abierta, la segunda pide a la primera que se muestre."""

    activated = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._name = f"MadHub-{getpass.getuser()}"
        self._server = None

    def acquire(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._name)
        if socket.waitForConnected(500):
            socket.disconnectFromServer()
            return False
        QLocalServer.removeServer(self._name)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_connection)
        self._server.listen(self._name)
        return True

    def _on_connection(self) -> None:
        self._server.nextPendingConnection().close()
        self.activated.emit()
