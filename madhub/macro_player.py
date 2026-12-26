"""Macros y funciones multimedia del teclado, que ejecuta la app.

No se conoce el formato con el que este teclado guarda macros, y no llega a enviar códigos que no
tenga un teclado corriente (ni multimedia ni F13...F24). Por eso la app atiende la pulsación normal
de la tecla en Windows, la descarta y ejecuta en su lugar lo que tenga asignado.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import threading

from . import keys

log = logging.getLogger(__name__)

HELD, TIMES, TOGGLE = 1, 2, 4       # los mismos modos que en el ratón
LOOP_PAUSE = 0.01
MEDIA = 0x1000                      # código de una tecla multimedia: MEDIA | tecla virtual
VOLUME = (0xAE, 0xAF)


def media_macro(vk: int) -> dict:
    """Una pulsación; el volumen sigue cambiando mientras se mantiene la tecla."""
    volume = vk in VOLUME
    return {"mode": HELD if volume else TIMES, "repeat": 1, "events": [
        {"type": "down", "code": MEDIA | vk, "delay": 0},
        {"type": "up", "code": MEDIA | vk, "delay": 120 if volume else 20}]}


SCANCODES: dict[int, int] = {}
for _scan, _code in keys.SCANCODES.items():
    SCANCODES.setdefault(_code, _scan)
SCANCODES[50] = SCANCODES[49]       # la Ç: dos códigos HID para la misma tecla


class Run(threading.Thread):
    """Una macro en marcha. Al acabar suelta todo lo que haya pulsado."""

    def __init__(self, macro: dict, output, is_held):
        super().__init__(daemon=True, name="macro")
        self.macro, self._output, self._is_held = macro, output, is_held
        self._stop_event = threading.Event()

    def cancel(self) -> None:
        self._stop_event.set()

    def _again(self, done: int) -> bool:
        if self._stop_event.is_set():
            return False
        if self.macro["mode"] == TIMES:
            return done < self.macro["repeat"]
        return done == 0 or self.macro["mode"] == TOGGLE or self._is_held()

    def run(self) -> None:
        down: list[int] = []
        done = 0
        try:
            while self._again(done):
                for i, event in enumerate(self.macro["events"]):
                    # La primera acción es inmediata, igual que en el ratón.
                    if self._stop_event.wait(event["delay"] / 1000 if i else 0):
                        return
                    self._play(event, down)
                done += 1
                self._stop_event.wait(LOOP_PAUSE)
        except Exception:
            log.exception("Error al reproducir la macro")
        finally:
            for code in reversed(down):
                self._output.press(code, False)

    def _play(self, event: dict, down: list[int]) -> None:
        kind = event["type"]
        if kind == "wheel":
            self._output.wheel(event["value"])
        elif kind == "move":
            self._output.move(*((event["value"], 0) if event["axis"] == "x" else (0, event["value"])))
        else:
            code, pressed = event["code"], kind == "down"
            if pressed and code not in down:
                down.append(code)
            elif not pressed and code in down:
                down.remove(code)
            self._output.press(code, pressed)


class MacroEngine:
    def __init__(self, output=None, hook=None):
        self._bindings: dict[int, dict] = {}
        self._runs: dict[int, Run] = {}
        self._lock = threading.Lock()
        windows = sys.platform == "win32"
        self._output = output or (WindowsOutput() if windows else None)
        self._hook = hook or (KeyHook(self.trigger) if windows else None)

    def start(self) -> None:
        if self._hook:
            self._hook.start()

    def stop(self) -> None:
        if self._hook:
            self._hook.stop()
        self.cancel()

    def cancel(self) -> None:
        with self._lock:
            runs, self._runs = list(self._runs.values()), {}
        for run in runs:
            run.cancel()
        for run in runs:
            run.join(1)

    def bind(self, bindings: dict[int, dict]) -> None:
        """``bindings``: tecla -> macro."""
        if bindings == self._bindings:
            return
        self.cancel()
        self._bindings = dict(bindings)
        if self._hook:
            self._hook.watch(bindings)

    def trigger(self, code: int) -> None:
        with self._lock:
            macro, run = self._bindings.get(code), self._runs.get(code)
            if run and run.is_alive():
                if run.macro["mode"] == TOGGLE:
                    run.cancel()
                return
            if macro and self._output:
                held = (lambda: self._hook.is_held(code)) if self._hook else (lambda: False)
                self._runs[code] = run = Run(macro, self._output, held)
                run.start()


# ---- Windows ----

class _Mouse(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("data", ctypes.c_ulong),
                ("flags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _Key(ctypes.Structure):
    _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _Union(ctypes.Union):
    _fields_ = [("mouse", _Mouse), ("key", _Key)]


class _Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("value", _Union)]


class WindowsOutput:
    """Escribe por posición de tecla, que es lo que leen los juegos."""

    # código -> (al pulsar, al soltar, dato)
    BUTTONS = {240: (0x02, 0x04, 0), 241: (0x08, 0x10, 0), 242: (0x20, 0x40, 0),
               243: (0x80, 0x100, 1), 244: (0x80, 0x100, 2)}
    PAUSE = 72

    def __init__(self):
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)

    def _send(self, item: _Input) -> None:
        if self._user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(_Input)) != 1:
            log.warning("Windows ha rechazado una acción de la macro: %s", ctypes.get_last_error())

    def _mouse(self, flags: int, data: int = 0, dx: int = 0, dy: int = 0) -> None:
        self._send(_Input(0, _Union(mouse=_Mouse(dx, dy, data & 0xFFFFFFFF, flags, 0, 0))))

    def press(self, code: int, pressed: bool) -> None:
        if code in self.BUTTONS:
            down, up, data = self.BUTTONS[code]
            self._mouse(down if pressed else up, data)
            return
        up = 0 if pressed else 0x02
        if code == self.PAUSE:
            self._send(_Input(1, _Union(key=_Key(0x13, 0, up, 0, 0))))
        elif code & MEDIA:
            self._send(_Input(1, _Union(key=_Key(code & 0xFF, 0, 0x01 | up, 0, 0))))
        elif code in SCANCODES:
            scan = SCANCODES[code]
            extended = 0x01 if scan & 0x100 else 0
            # Windows solo mira la posición; Wine necesita también la tecla virtual.
            vk = self._user32.MapVirtualKeyW(scan & 0xFF | (0xE000 if extended else 0), 3)
            self._send(_Input(1, _Union(key=_Key(vk, scan & 0xFF, 0x08 | extended | up, 0, 0))))

    def wheel(self, value: int) -> None:
        self._mouse(0x0800, 120 * value)

    def move(self, dx: int, dy: int) -> None:
        self._mouse(0x0001, 0, dx, dy)


class KeyFilter:
    """Decide qué pulsaciones se queda la app. No depende de Windows."""

    INJECTED, EXTENDED, UP = 0x10, 0x01, 0x80
    ALTGR_CTRL = 0x21D          # el Ctrl que Windows añade al pulsar AltGr

    def __init__(self, on_press):
        self._on_press = on_press
        self.wanted: frozenset[int] = frozenset()
        self.held: set[int] = set()

    def swallow(self, vk: int, scan: int, flags: int) -> bool:
        if flags & self.INJECTED:               # lo que escriben las propias macros
            return False
        if scan == self.ALTGR_CTRL:
            return 230 in self.wanted
        code = keys.from_scancode(scan & 0xFF | (0x100 if flags & self.EXTENDED else 0), vk)
        if code == 49:
            code = 50                           # la Ç
        if flags & self.UP:
            if code not in self.held:
                return False
            self.held.discard(code)
            return True
        if code in self.held:                   # repetición por mantenerla pulsada
            return True
        if code not in self.wanted:
            return False
        self.held.add(code)
        self._on_press(code)
        return True


class _KeyInfo(ctypes.Structure):
    _fields_ = [("vk", ctypes.c_ulong), ("scan", ctypes.c_ulong), ("flags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class KeyHook(threading.Thread):
    """Atiende las teclas asignadas antes de que lleguen a otros programas.

    Solo está puesto mientras haya alguna. No guarda ni anota lo que se escribe.
    """

    WH_KEYBOARD_LL, WM_TIMER, WM_QUIT, WM_APP = 13, 0x0113, 0x0012, 0x8000
    RENEW = 30_000              # Windows lo retira sin avisar si alguna vez tarda en contestar

    def __init__(self, on_press):
        super().__init__(daemon=True, name="macro-keys")
        self._filter = KeyFilter(on_press)
        self._user32 = user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        pointer, word = ctypes.c_void_p, ctypes.c_size_t
        proc = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, word, ctypes.c_ssize_t)
        self._proc = proc(self._on_key)         # sin esta referencia, Python lo borraría
        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, proc, pointer, ctypes.c_ulong]
        user32.SetWindowsHookExW.restype = pointer
        user32.UnhookWindowsHookEx.argtypes = [pointer]
        user32.CallNextHookEx.argtypes = [pointer, ctypes.c_int, word, ctypes.c_ssize_t]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t
        user32.SetTimer.argtypes = [pointer, word, ctypes.c_uint, pointer]
        user32.SetTimer.restype = word
        self._kernel32.GetModuleHandleW.restype = pointer
        self._hook = None
        self._ready = threading.Event()
        self._thread_id = 0

    def watch(self, codes) -> None:
        self._filter.wanted = frozenset(codes)
        if self._ready.is_set():
            self._user32.PostThreadMessageW(self._thread_id, self.WM_APP, 0, 0)

    def is_held(self, code: int) -> bool:
        return code in self._filter.held

    def stop(self) -> None:
        if self._ready.is_set():
            self._user32.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)
            self.join(2)

    def _on_key(self, action: int, message: int, info: int) -> int:
        if action == 0:
            try:
                key = _KeyInfo.from_address(info)
                if self._filter.swallow(key.vk, key.scan, key.flags):
                    return 1
            except Exception:
                log.exception("Error al atender una tecla")
        return self._user32.CallNextHookEx(None, action, message, info)

    def _install(self) -> None:
        old, self._hook = self._hook, None
        if self._filter.wanted:
            self._hook = self._user32.SetWindowsHookExW(
                self.WH_KEYBOARD_LL, self._proc, self._kernel32.GetModuleHandleW(None), 0)
            if not self._hook:
                log.warning("Windows no deja atender las teclas: %s", ctypes.get_last_error())
            elif not old:
                log.info("Atendiendo %d teclas asignadas", len(self._filter.wanted))
        if old:
            self._user32.UnhookWindowsHookEx(old)

    def run(self) -> None:
        from ctypes import wintypes

        message = wintypes.MSG()
        self._user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)     # crea la cola
        self._thread_id = self._kernel32.GetCurrentThreadId()
        self._ready.set()
        self._install()
        self._user32.SetTimer(None, 0, self.RENEW, None)
        while self._user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message in (self.WM_APP, self.WM_TIMER):
                self._install()
        self._filter.wanted = frozenset()
        self._install()
