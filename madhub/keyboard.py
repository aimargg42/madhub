"""Comunicación con el KatBoard.

A diferencia del ratón, el teclado sí dice qué efecto tiene puesto, también cuando se cambia
con las teclas Fn. Los colores por tecla y las teclas cambiadas no se pueden leer: de eso la
app guarda una copia.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict

from PySide6.QtCore import QObject, QTimer, Signal

from . import kb_protocol as k
from .kb_store import KeyboardStore
from .macro_player import MacroEngine, media_macro

log = logging.getLogger(__name__)

POLL = 3.0              # segundos entre consultas, para ver los cambios hechos con Fn
SEARCH = 1.0            # segundos entre búsquedas mientras no está conectado
QUERY_TRIES = 3         # recién enchufado, puede no contestar a la primera
REPLY = 0.4             # espera máxima de una respuesta
CONFIRM_TRIES = 12
PAINT_DELAY, SAVE_DELAY = 120, 1500     # milisegundos desde el último cambio de color


class HidKeyboard:
    """Acceso real por hidapi."""

    blocked = False         # hay un teclado con el mismo VID y PID que no es un KatBoard

    def open(self):
        """Dispositivo abierto, o None si no está conectado."""
        import hid

        devices = hid.enumerate(k.VID, k.PID)
        ours = [d for d in devices if (d["manufacturer_string"] or "").strip() == k.MANUFACTURER
                and (d["product_string"] or "").strip() == k.PRODUCT]
        self.blocked = bool(devices) and not ours
        for d in ours:
            if d["usage_page"] == k.USAGE_PAGE and d["usage"] == k.USAGE:
                device = hid.device()
                device.open_path(d["path"])
                return device
        return None


class KeyboardThread(threading.Thread):
    def __init__(self, on_event, transport=None):
        super().__init__(daemon=True, name="katboard-device")
        self._emit = on_event
        self._transport = transport or HidKeyboard()
        self._wake = threading.Condition()
        self._jobs: OrderedDict[str, tuple] = OrderedDict()     # tipo -> (token, datos)
        self._stopping = False
        self._device = None
        self._linked = False
        self._blocked = False
        self._last_failure = None           # para no repetir la misma línea en el registro

    def submit(self, name: str, token: int, data) -> None:
        """Encola un envío; uno nuevo del mismo tipo sustituye al que espere."""
        with self._wake:
            self._jobs.pop(name, None)
            self._jobs[name] = (token, data)
            self._wake.notify()

    def stop(self) -> None:
        with self._wake:
            self._stopping = True
            self._wake.notify()

    def run(self) -> None:
        while True:
            with self._wake:
                if self._stopping:
                    break
                name, job = self._jobs.popitem(last=False) if self._jobs else (None, None)
            try:
                self._step(name, job)
            except Exception as error:      # desconectado o sin acceso
                if self._linked:
                    log.warning("Se perdió el teclado: %s", error)
                elif str(error) != self._last_failure:
                    self._last_failure = str(error)
                    log.info("El teclado está enchufado, pero aún no contesta: %s", error)
                self._drop()
                if job:
                    self._emit("sent", (name, job[0], False, None))
            with self._wake:
                if not self._jobs and not self._stopping:
                    self._wake.wait(POLL if self._linked else SEARCH)
        self._drop()

    def _drop(self) -> None:
        if self._device:
            try:
                self._device.close()
            except Exception:
                pass
        self._device = None
        if self._linked:
            self._linked = False
            self._emit("link", False)

    def _step(self, name, job) -> None:
        if not self._device:
            self._device = self._transport.open()
            if self._transport.blocked != self._blocked:
                self._blocked = self._transport.blocked
                log.warning("Teclado bloqueado, no es un KatBoard: %s", self._blocked)
                self._emit("blocked", self._blocked)
        if not self._device:
            self._drop()
            if job:
                self._emit("sent", (name, job[0], False, None))
            return
        if job:
            token, data = job
            light, ok = None, False
            if self._linked:
                light, ok = {"light": self._apply, "colors": self._apply_colors,
                             "keys": self._apply_keys}[name](data)
            log.info("Teclado, envío «%s»: %s", name, "correcto" if ok else f"informa {light}")
            self._emit("sent", (name, token, ok, light))
            return
        light = None
        for _ in range(QUERY_TRIES):
            light = self._query()
            if light:
                break
        if not light:
            raise OSError("sin respuesta")
        if not self._linked:
            self._linked = True
            self._last_failure = None
            log.info("KatBoard conectado: %s", light)
            self._emit("link", True)
        self._emit("light", light)

    def _write(self, packet: bytes) -> None:
        if self._device.write(packet) <= 0:
            raise OSError("envío rechazado")

    def _query(self) -> dict | None:
        while self._device.read(k.SIZE, 1):     # respuestas atrasadas
            pass
        self._write(k.status_packet())
        light, end = None, time.monotonic() + REPLY
        while time.monotonic() < end:
            data = self._device.read(k.SIZE, 60)
            if data:
                light = k.parse_status(bytes(data)) or light
            elif light:
                break                           # vale la última recibida
        return light

    def _apply(self, wanted: dict) -> tuple[dict | None, bool]:
        """Envía la luz y espera a que el teclado informe de ella."""
        self._write(k.light_packet(wanted))
        return self._confirm(lambda light: all(
            light[x] == wanted[x] for x in ("effect", "brightness")))

    def _apply_colors(self, data: tuple[dict, bool]) -> tuple[dict | None, bool]:
        colors, save = data
        light = self._query()
        if not light or light["effect"] != k.CUSTOM_REPORTED:
            self._write(k.custom_packet())
            time.sleep(0.1)
        for last in (False, True):              # el programa original también lo envía dos veces
            for packet in k.color_packets(colors):
                self._write(packet)
                time.sleep(0.005)
            if not last:
                time.sleep(0.05)
        if save:
            self._write(k.save_colors_packet())
            time.sleep(0.05)
        return self._confirm(lambda light: light["effect"] == k.CUSTOM_REPORTED)

    def _apply_keys(self, changes: dict[int, int]) -> tuple[dict | None, bool]:
        for source, target in changes.items():
            self._write(k.remap_packet(source, target))
            time.sleep(0.03)
        light = self._query()                   # no informa de las teclas; al menos, que conteste
        return light, light is not None

    def _confirm(self, matches) -> tuple[dict | None, bool]:
        light = None
        for _ in range(CONFIRM_TRIES):
            time.sleep(0.05)
            light = self._query() or light
            if light and matches(light):
                return light, True
        return light, False


class Keyboard(QObject):
    """Estado del teclado para la ventana y la bandeja."""

    changed = Signal()
    message = Signal(str, str)          # tipo (ok | busy | error), texto
    probed = Signal(bool)               # los colores de prueba ya se ven
    _event = Signal(str, object)

    def __init__(self, transport=None, store: KeyboardStore | None = None, engine=None, parent=None):
        super().__init__(parent)
        self.store = store or KeyboardStore()
        self.engine = engine or MacroEngine()
        self.connected = False
        self.blocked = False
        self.light: dict | None = None
        self._bright = k.BRIGHTNESS_MAX     # para volver a encender
        self._custom_off = False            # se apagó teniendo color por tecla
        self._token = 0
        self._waiting: dict[str, int] = {}  # tipo -> último envío sin confirmar
        self._sent_keys: dict[int, int] = {}
        self._probing = False
        self._event.connect(self._on_event)
        self.device = KeyboardThread(self._event.emit, transport)
        self._paint = QTimer(self, interval=PAINT_DELAY, singleShot=True)
        self._paint.timeout.connect(lambda: self._send_colors(False))
        self._keep = QTimer(self, interval=SAVE_DELAY, singleShot=True)
        self._keep.timeout.connect(lambda: self._send_colors(True))
        self._bind_macros()

    def start(self) -> None:
        self.engine.start()
        self.device.start()

    def stop(self) -> None:
        self.engine.stop()
        self.device.stop()
        self.device.join(3)

    def _save(self) -> None:
        try:
            self.store.save()
        except OSError as error:
            log.error("No se pudo guardar la configuración del teclado: %s", error)
            self.message.emit("error", "No se ha podido guardar la configuración en el PC.")

    def _submit(self, name: str, data) -> None:
        self._token += 1
        self._waiting[name] = self._token
        self.message.emit("busy", "Enviando al teclado…")
        self.device.submit(name, self._token, data)

    # ---- luz ----

    @property
    def is_on(self) -> bool:
        return bool(self.light and self.light["brightness"])

    @property
    def is_custom(self) -> bool:
        return bool(self.light and self.light["effect"] == k.CUSTOM_REPORTED)

    def set(self, **values) -> None:
        if not self.connected or not self.light:
            return
        self._paint.stop()
        self._keep.stop()
        self._custom_off = False
        wanted = {**self.light, **values}
        if wanted["effect"] not in k.EFFECTS:
            wanted["effect"] = k.STATIC     # el color por tecla no admite estos ajustes
        if "brightness" not in values and not wanted["brightness"]:
            wanted["brightness"] = self._bright
        if wanted == self.light:
            return
        self._show(wanted)
        self._submit("light", wanted)
        self.changed.emit()

    def toggle(self) -> None:
        if self.is_on:
            custom = self.is_custom
            self.set(brightness=0)
            self._custom_off = custom
        elif self._custom_off:
            self.use_colors()
        else:
            self.set(brightness=self._bright)

    def _show(self, light: dict) -> None:
        self.light = light
        if light["brightness"]:
            self._bright = light["brightness"]

    # ---- color por tecla ----

    def paint(self, codes, color: str | None) -> None:
        """Pinta teclas, o las apaga si no hay color. Se envía al dejar de pintar."""
        for code in codes:
            if color:
                self.store.colors[code] = color
            else:
                self.store.colors.pop(code, None)
        self._colors_changed()

    def replace_colors(self, colors: dict[int, str]) -> None:
        self.store.colors = dict(colors)
        self._colors_changed()

    def _colors_changed(self) -> None:
        self._save()
        if self.connected:
            self._paint.start()
            self._keep.start()
        else:
            self.message.emit("error", "Guardado. Conecta el teclado para verlo.")
        self.changed.emit()

    def use_colors(self) -> None:
        self._send_colors(True)

    def _send_colors(self, save: bool) -> None:
        if save:
            self._paint.stop()
            self._keep.stop()
        if self.connected and not self._probing:
            self._custom_off = False
            self._submit("colors", (self.store.led_colors(), save))

    def probe(self, colors: dict[int, str]) -> None:
        """Colores de prueba por posición, sin guardarlos."""
        self._paint.stop()
        self._keep.stop()
        self._probing = True
        self._submit("colors", (colors, False))

    def end_probe(self, light_before: dict | None) -> None:
        self._probing = False
        if not self.connected:
            return
        if light_before and light_before["effect"] in k.EFFECTS:
            self._show(dict(light_before))
            self._submit("light", dict(light_before))
        else:
            self.use_colors()
        self.changed.emit()

    def save_fit(self, code: int, led: int) -> None:
        self.store.leds = {c: x for c, x in self.store.leds.items() if x != led}
        self.store.leds[code] = led
        self._save()
        self.changed.emit()

    # ---- teclas y macros ----

    def _bind_macros(self) -> None:
        bindings = {}
        for source, entry in self.store.keys.items():
            if "macro" in entry:
                bindings[source] = self.store.macro(entry["macro"])
            elif "media" in entry:
                bindings[source] = media_macro(entry["media"])
        self.engine.bind(bindings)

    def assign(self, source: int, target: int | None) -> None:
        """Cambia lo que escribe una tecla; None le devuelve su función."""
        if target is None or target == source:
            self.store.keys.pop(source, None)
        else:
            self.store.keys[source] = {"code": target}
        self._send_keys({source})

    def assign_macro(self, source: int, macro_id: str) -> None:
        self.store.keys[source] = {"macro": macro_id}
        self._send_keys({source})

    def assign_media(self, source: int, media: int) -> None:
        self.store.keys[source] = {"media": media}
        self._send_keys({source})

    def reset_keys(self) -> None:
        sources = set(self.store.keys)
        self.store.keys.clear()
        self._send_keys(sources)

    def resend_keys(self) -> None:
        self._send_keys(set(self.store.keys))

    def save_macro(self, macro: dict) -> None:
        macros = self.store.macros
        position = next((i for i, m in enumerate(macros) if m["id"] == macro["id"]), None)
        if position is None:
            macros.append(macro)
        else:
            macros[position] = macro
        self._save()
        self._bind_macros()
        self.message.emit("ok", "Macro guardada")
        self.changed.emit()

    def delete_macro(self, macro_id: str) -> None:
        users = set(self.store.macro_users(macro_id))
        self.store.macros = [m for m in self.store.macros if m["id"] != macro_id]
        for source in users:
            del self.store.keys[source]
        self._send_keys(users)

    def _send_keys(self, sources: set[int]) -> None:
        self.store.pending |= sources
        self._save()
        self._bind_macros()
        self._send_pending()
        if sources and not self.connected:
            self.message.emit("error", "Guardado. Se enviará cuando conectes el teclado.")
        self.changed.emit()

    def _send_pending(self) -> None:
        if self.connected and self.store.pending:
            self._sent_keys = {x: self.store.target(x) for x in sorted(self.store.pending)}
            self._submit("keys", dict(self._sent_keys))

    # ---- avisos del hilo del teclado ----

    def _on_event(self, name: str, data) -> None:
        if name == "link":
            self.connected = data
            if data:
                self._send_pending()
            else:
                self.light = None
                self._waiting.clear()
        elif name == "blocked":
            self.blocked = data
        elif name == "light":
            if "light" in self._waiting or "colors" in self._waiting or data == self.light:
                return      # hay un cambio en camino: esta lectura ya es antigua
            self._show(data)
        elif name == "sent":
            self._on_sent(*data)
        self.changed.emit()

    def _on_sent(self, name: str, token: int, ok: bool, light: dict | None) -> None:
        if token != self._waiting.get(name):
            return
        del self._waiting[name]
        if light and not self._waiting:
            self._show(light)
        if name == "colors" and self._probing:
            self.probed.emit(ok)
            return
        if name == "keys" and ok:
            self.store.pending -= {x for x, target in self._sent_keys.items()
                                   if self.store.target(x) == target}
            self._save()
        if not ok:
            self.message.emit("error", "El teclado no ha aplicado el cambio. Comprueba el cable.")
        elif not self._waiting:
            self.message.emit("ok", "Guardado en el teclado" if name == "keys"
                              else "Luz del teclado cambiada")
