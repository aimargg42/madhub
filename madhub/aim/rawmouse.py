"""Movimiento del ratón sin pasar por la velocidad ni la aceleración de Windows (WM_INPUT).

Va en su propio hilo: la mira y los clics se registran al llegar, no al dibujar.
"""

from __future__ import annotations

import collections
import ctypes
import logging
import struct
import threading
import time
from ctypes import wintypes as w

log = logging.getLogger(__name__)

WM_INPUT, WM_QUIT = 0x00FF, 0x0012
RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x100
HWND_MESSAGE = -3
LEFT_DOWN = 0x0001
MOVE_ABSOLUTE = 0x0001


class RawInputDevice(ctypes.Structure):
    _fields_ = [("page", w.USHORT), ("usage", w.USHORT), ("flags", w.DWORD), ("hwnd", w.HWND)]


class RawMouse(threading.Thread):
    def __init__(self, degrees_per_count: float):
        super().__init__(daemon=True)
        self.scale = degrees_per_count
        self.yaw = self.pitch = 0.0
        self.clicks = collections.deque()       # (instante, guiñada, cabeceo)
        self.error = ""
        self._ready = threading.Event()
        self._thread = 0

    def begin(self) -> bool:
        self.start()
        self._ready.wait(3)
        return self._ready.is_set() and not self.error

    def stop(self) -> None:
        if self._thread:
            ctypes.windll.user32.PostThreadMessageW(self._thread, WM_QUIT, 0, 0)
            self.join(1)

    def reset(self, degrees_per_count: float) -> None:
        """Mira al frente con otra sensibilidad."""
        self.scale = degrees_per_count
        self.yaw = self.pitch = 0.0

    def feed(self, now: float, dx: int, dy: int, left: bool) -> None:
        if dx or dy:
            self.yaw += dx * self.scale
            self.pitch = max(-89.0, min(89.0, self.pitch - dy * self.scale))
        if left:
            self.clicks.append((now, self.yaw, self.pitch))

    def run(self) -> None:
        try:
            self._loop()
        except OSError as error:
            log.exception("Entrada del ratón")
            self.error = str(error)
            self._ready.set()

    def _loop(self) -> None:
        user = ctypes.WinDLL("user32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        user.CreateWindowExW.restype = w.HWND
        user.CreateWindowExW.argtypes = [
            w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
        user.DestroyWindow.argtypes = [w.HWND]
        user.GetRawInputData.argtypes = [
            w.HANDLE, w.UINT, w.LPVOID, ctypes.POINTER(w.UINT), w.UINT]
        user.GetRawInputData.restype = w.UINT
        user.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RawInputDevice), w.UINT, w.UINT]
        user.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
        user.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
        user.DispatchMessageW.restype = ctypes.c_ssize_t

        hwnd = user.CreateWindowExW(0, "Static", "raw", 0, 0, 0, 0, 0,
                                    w.HWND(HWND_MESSAGE), None, None, None)
        if not hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        device = RawInputDevice(1, 2, RIDEV_INPUTSINK, hwnd)
        if not user.RegisterRawInputDevices(ctypes.byref(device), 1, ctypes.sizeof(device)):
            raise ctypes.WinError(ctypes.get_last_error())
        self._thread = kernel.GetCurrentThreadId()
        self._ready.set()

        header = 8 + 2 * ctypes.sizeof(ctypes.c_void_p)
        buffer = ctypes.create_string_buffer(256)
        size = w.UINT()
        # usFlags, relleno, usButtonFlags, usButtonData, ulRawButtons, lLastX, lLastY
        unpack = struct.Struct("<HxxHHIii").unpack_from
        message = w.MSG()
        while user.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == WM_INPUT:
                size.value = 256
                got = user.GetRawInputData(message.lParam, RID_INPUT, buffer,
                                           ctypes.byref(size), header)
                if got != 0xFFFFFFFF and got >= header + 20:
                    flags, buttons, _, _, dx, dy = unpack(buffer, header)
                    if flags & MOVE_ABSOLUTE:
                        dx = dy = 0
                    self.feed(time.perf_counter(), dx, dy, bool(buttons & LEFT_DOWN))
            user.DispatchMessageW(ctypes.byref(message))
        user.DestroyWindow(hwnd)


def confine(hwnd: int | None) -> None:
    """Encierra el cursor en la ventana, o lo suelta con None."""
    user = ctypes.windll.user32
    if hwnd is None:
        user.ClipCursor(None)
        return
    rect = w.RECT()
    user.GetWindowRect(w.HWND(hwnd), ctypes.byref(rect))
    user.ClipCursor(ctypes.byref(rect))
