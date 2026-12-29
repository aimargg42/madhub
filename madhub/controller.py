"""Une los perfiles guardados con el ratón. La ventana solo habla con esta clase."""

from __future__ import annotations

import copy
import logging
import time

from PySide6.QtCore import QObject, QTimer, Signal

from . import keys, protocol as p
from .device import DeviceThread
from .store import Store, factory_values

log = logging.getLogger(__name__)

ALL_PARTS = ("buttons", "dpi", "colors", "rate", "lod", "sleep", "sensor", "light")
STALE_AFTER = 30        # segundos sin telemetría para dar la batería por antigua
SETTLE = 1.5            # tras un envío, la telemetría puede traer aún el valor viejo
RETRY_EVERY = 5.0


class Controller(QObject):
    changed = Signal()               # cambió el perfil, los perfiles o las macros
    status_changed = Signal()        # batería, conexión...
    message = Signal(str, str)       # tipo (ok | busy | error), texto
    _event = Signal(str, object)     # del hilo del ratón a la interfaz

    def __init__(self, store: Store, transport=None, pause=time.sleep, parent=None):
        super().__init__(parent)
        self.store = store
        self.pid = None
        self.blocked = False            # hay un dispositivo parecido que no es el ratón
        self.battery: int | None = None
        self.charging = False
        self.full = False
        self.sensor = p.DEFAULT_SENSOR
        self.max_rate = 8
        self._last_status = 0.0
        self._sent_at: dict[str, float] = {}
        self._in_flight: dict[str, int] = {}   # parte -> token del último envío
        self._token = 0
        self._last_retry = 0.0
        self._event.connect(self._on_event)
        self.device = DeviceThread(self._event.emit, transport, pause)
        self._stale_timer = QTimer(self)
        self._stale_timer.setInterval(5000)
        self._stale_timer.timeout.connect(self.status_changed)

    def start(self) -> None:
        self.device.start()
        self._stale_timer.start()

    def stop(self) -> None:
        self.device.stop()
        self.device.join(3)

    # ---- estado ----

    @property
    def profile(self) -> dict:
        return self.store.profile

    @property
    def connected(self) -> bool:
        return self.pid is not None

    @property
    def stale(self) -> bool:
        return time.monotonic() - self._last_status > STALE_AFTER

    @property
    def wired(self) -> bool:
        return self.pid == p.PID_USB

    # ---- cambios ----

    def update(self, section: str, part: str, **values) -> None:
        """Cambia valores del perfil activo y los envía al ratón."""
        self.profile[section].update(values)
        self.apply(part)

    def set_dpi(self, index: int, value: int) -> None:
        value = max(p.DPI_MIN, min(p.max_dpi(self.sensor), value))
        self.profile["dpi"]["levels"][index] = value // p.DPI_STEP * p.DPI_STEP
        self.apply("dpi")

    def set_level(self, index: int) -> None:
        self.update("dpi", "dpi", active=index)

    def set_dpi_color(self, index: int, color: str) -> None:
        self.profile["dpi"]["colors"][index] = color
        self.apply("colors")

    def set_button(self, index: int, button: dict) -> bool:
        """False si dejaría el ratón sin ningún clic izquierdo."""
        buttons = copy.deepcopy(self.profile["buttons"])
        buttons[index] = button
        if not any(b["code"] == keys.LEFT_CLICK for b in buttons):
            return False
        self.profile["buttons"] = buttons
        self.apply("buttons")
        return True

    def macro_button(self, index: int, macro: dict) -> dict:
        repeat = macro["repeat"] if macro["mode"] == 2 else 0
        return {"code": [keys.MACRO, macro["mode"] << 4 | index + 1, repeat], "macro": macro["id"]}

    def save_macro(self, macro: dict) -> None:
        """Guarda la macro y actualiza los botones que la usan."""
        macros = self.store.macros
        position = next((i for i, m in enumerate(macros) if m["id"] == macro["id"]), None)
        if position is None:
            macros.append(macro)
        else:
            macros[position] = macro
        in_use = False
        for profile in self.store.profiles:
            for i, button in enumerate(profile["buttons"]):
                if button.get("macro") == macro["id"]:
                    profile["buttons"][i] = self.macro_button(i, macro)
                    in_use |= profile is self.profile
        if in_use:
            self.apply("buttons")
        else:
            self._save()

    def delete_macro(self, macro_id: str) -> None:
        self.store.macros = [m for m in self.store.macros if m["id"] != macro_id]
        in_use = False
        for profile in self.store.profiles:
            for i, button in enumerate(profile["buttons"]):
                if button.get("macro") == macro_id:
                    profile["buttons"][i] = {"code": list(keys.DEFAULT_BUTTONS[i])}
                    in_use |= profile is self.profile
        if in_use:
            self.apply("buttons")
        else:
            self._save()

    def activate_profile(self, profile_id: str) -> None:
        if profile_id != self.store.active_id:
            self.store.active_id = profile_id
            self.apply(*ALL_PARTS)

    def delete_profile(self) -> None:
        if len(self.store.profiles) < 2:
            return
        self.store.profiles = [x for x in self.store.profiles if x["id"] != self.store.active_id]
        self.store.active_id = self.store.profiles[0]["id"]
        self.apply(*ALL_PARTS)

    def factory_reset(self) -> None:
        profiles = self.store.profiles
        index = next(i for i, x in enumerate(profiles) if x["id"] == self.store.active_id)
        profiles[index] = factory_values(profiles[index])
        self.device.submit("reset", 0, lambda seq: [(p.reset_packet(seq()), 1.0)])
        # El reinicio no informa de sus valores: se envían todos para que lo que
        # muestra la app y lo que lleva el ratón sea lo mismo.
        self.apply(*ALL_PARTS)

    # ---- envío ----

    def _save(self) -> None:
        try:
            self.store.save()
        except OSError as error:
            log.error("No se pudo guardar la configuración: %s", error)
            self.message.emit("error", "No se ha podido guardar la configuración en el PC.")
        self.changed.emit()

    def apply(self, *parts: str) -> None:
        for part in parts:
            if part not in self.store.pending:
                self.store.pending.append(part)
        self._save()
        if self.connected:
            self._submit(parts)
        else:
            self.message.emit("error", "Guardado. Se enviará cuando conectes el ratón.")

    def retry(self) -> None:
        parts = [x for x in self.store.pending if x in ALL_PARTS]
        if parts and self.connected:
            self._submit(parts)

    def _submit(self, parts) -> None:
        self._last_retry = time.monotonic()
        self.message.emit("busy", "Enviando al ratón…")
        for part in parts:
            self._sent_at[part] = time.monotonic()
            self._token += 1
            self._in_flight[part] = self._token
            self.device.submit(part, self._token, self._builder(part))

    def _builder(self, part: str):
        # Copia: el hilo del ratón no debe ver cambios a medias.
        profile = copy.deepcopy(self.profile)
        dpi, perf, light = profile["dpi"], profile["performance"], profile["light"]
        sensor = self.sensor
        if part == "buttons":
            macros = {m["id"]: copy.deepcopy(m) for m in self.store.macros}
            return lambda seq: self._button_steps(profile["buttons"], macros, seq)
        if part == "dpi":
            levels = [min(v, p.max_dpi(sensor)) for v in dpi["levels"]]
            # Cada eje va por separado; con menos margen el ratón pierde el segundo.
            return lambda seq: [
                (p.dpi_packet(levels, dpi["active"], "x", seq(), sensor), 0.4),
                (p.dpi_packet(levels, dpi["active"], "y", seq(), sensor), 0.1)]
        packet = {
            "colors": lambda s: p.colors_packet(dpi["colors"], s),
            "rate": lambda s: p.rate_packet(perf["rate"], s),
            "lod": lambda s: p.lod_packet(perf["lod"], s),
            "sleep": lambda s: p.sleep_packet(perf["sleep"], s),
            "sensor": lambda s: p.sensor_packet(
                perf["angle_snap"], perf["motion_sync"], perf["ripple"], s),
            "light": lambda s: p.light_packet(
                light["mode"], light["color"], light["brightness"], light["speed"],
                light["direction"], s),
        }[part]
        return lambda seq: [(packet(seq()), 0)]

    @staticmethod
    def _button_steps(buttons, macros, seq):
        steps = [(p.buttons_packet([b["code"] for b in buttons], seq()), 0)]
        assigned = [(i, macros[b["macro"]]) for i, b in enumerate(buttons, 1) if b.get("macro")]
        if assigned:
            steps.append((p.macro_erase_packet(seq()), 0.1))
            for i, macro in assigned:
                steps += [(packet, 0.12) for packet in p.macro_packets(i, macro["events"], seq)]
        return steps

    # ---- avisos del hilo del ratón ----

    def _on_event(self, name: str, data) -> None:
        if name == "link":
            self._on_link(data)
        elif name == "blocked":
            self.blocked = data
            self.status_changed.emit()
        elif name == "status":
            self._on_status(data)
        elif name == "sent":
            self._on_sent(*data)

    def _on_link(self, pid) -> None:
        self.pid = pid
        if pid is None:
            self.charging = self.full = False
            self._last_status = 0.0
        else:
            self._last_retry = float("-inf")    # lo pendiente sale con la primera telemetría
        self.status_changed.emit()

    def _on_sent(self, part: str, token: int, ok: bool) -> None:
        if part == "reset":
            if not ok:
                self.message.emit("error", "El ratón no ha respondido al reinicio. Muévelo y repítelo.")
            return
        if self._in_flight.get(part) != token:
            return  # hay un envío más nuevo de lo mismo en camino
        del self._in_flight[part]
        self._sent_at[part] = time.monotonic()
        if ok and part in self.store.pending:
            self.store.pending.remove(part)
        if not ok:
            self._last_retry = time.monotonic()
            self.message.emit("error", "El ratón no responde. Muévelo y se enviará solo.")
        elif not self._in_flight and not self.store.pending:
            self.message.emit("ok", "Guardado en el ratón")
        if not self._in_flight:
            self._save()

    def _settled(self, part: str) -> bool:
        return (part not in self.store.pending and part not in self._in_flight
                and time.monotonic() - self._sent_at.get(part, -SETTLE) >= SETTLE)

    def _on_status(self, status: dict) -> None:
        if not status["online"]:
            return
        before = (self.battery, self.charging, self.full, self.sensor, self.max_rate, self.stale)
        self._last_status = time.monotonic()
        self.charging, self.full = status["charging"], status["full"]
        # Al despertar, el ratón a veces informa de un 0 % que no es real.
        level = min(status["battery"], 100)
        if level > 0 or (self.battery is not None and self.battery <= 5):
            self.battery = level
        if status["sensor"] in p.SENSOR_MAX_DPI:
            self.sensor = status["sensor"]
        if status["max_rate"]:
            self.max_rate = status["max_rate"]

        # Cambios hechos desde el propio ratón.
        profile, dirty = self.profile, False
        for part, section, field, value, valid in (
            ("dpi", "dpi", "active", status["level"], status["level"] < p.DPI_LEVELS),
            ("rate", "performance", "rate", status["rate"], status["rate"] in p.RATES),
            ("light", "light", "mode", status["light_mode"], status["light_mode"] in p.LIGHT_MODES),
        ):
            if valid and self._settled(part) and profile[section][field] != value:
                profile[section][field] = value
                dirty = True
        if dirty:
            self._save()
        if (self.store.pending and not self._in_flight
                and time.monotonic() - self._last_retry > RETRY_EVERY):
            self.retry()
        if before != (self.battery, self.charging, self.full, self.sensor, self.max_rate, self.stale):
            self.status_changed.emit()
