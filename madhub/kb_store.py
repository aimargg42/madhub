"""Lo que el teclado no deja leer: colores por tecla, teclas cambiadas y macros."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from . import kb_layout as layout, keys
from .store import clean_macro, data_dir

log = logging.getLogger(__name__)

_COLOR = re.compile(r"#[0-9a-f]{6}")
# Tecla virtual de Windows -> nombre. El teclado no admite estas funciones: las ejecuta la app.
MEDIA = {0xAD: "Silenciar", 0xAE: "Bajar volumen", 0xAF: "Subir volumen",
         0xB3: "Reproducir / pausar", 0xB1: "Anterior", 0xB0: "Siguiente"}
# Las versiones 0.2.0 a 0.2.2 pedían al teclado estos códigos, o F13...F24, que no llega a enviar.
_OLD_MEDIA = {127: 0xAD, 129: 0xAE, 128: 0xAF, 205: 0xB3, 182: 0xB1, 181: 0xB0}
_OLD_SLOTS = range(104, 116)


def _items(value) -> list[tuple[int, object]]:
    if not isinstance(value, dict):
        return []
    return [(int(k), v) for k, v in value.items() if k.isdecimal() and int(k) in layout.BY_CODE]


class KeyboardStore:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "keyboard.json"
        raw = self._read()
        macros = raw.get("macros")
        self.macros = [m for m in map(clean_macro, macros if isinstance(macros, list) else []) if m]
        known = {m["id"] for m in self.macros}
        self.colors = {k: v for k, v in _items(raw.get("colors"))
                       if isinstance(v, str) and _COLOR.fullmatch(v)}
        self.leds = {k: v for k, v in _items(raw.get("leds"))
                     if type(v) is int and 0 <= v < layout.LED_COUNT}
        # Tecla -> {"code": HID}, que hace el teclado, o {"macro": id} o {"media": VK}, que hace la app.
        self.keys: dict[int, dict] = {}
        # Teclas cuyo cambio aún no ha llegado al teclado.
        pending = raw.get("pending")
        self.pending = {x for x in (pending if isinstance(pending, list) else [])
                        if type(x) is int and x in layout.BY_CODE}
        for source, entry in _items(raw.get("keys")):
            if not isinstance(entry, dict):
                continue
            code = entry.get("code") if type(entry.get("code")) is int else None
            if code in _OLD_SLOTS or code in _OLD_MEDIA:
                self.pending.add(source)        # el teclado debe volver a enviar la tecla normal
                entry = {"media": _OLD_MEDIA[code]} if code in _OLD_MEDIA else {**entry, "code": None}
            if entry.get("macro") in known:
                self.keys[source] = {"macro": entry["macro"]}
            elif entry.get("media") in MEDIA:
                self.keys[source] = {"media": entry["media"]}
            elif code and 0 < code < 256 and code == entry.get("code"):
                self.keys[source] = {"code": code}

    def _read(self) -> dict:
        try:
            raw = json.loads(self.path.read_text("utf-8"))
            return raw if isinstance(raw, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            log.exception("No se pudo leer la configuración del teclado")
            try:
                self.path.replace(self.path.with_name("keyboard-dañado.json"))
            except OSError:
                pass
            return {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "macros": self.macros, "colors": self.colors, "leds": self.leds,
                "keys": self.keys, "pending": sorted(self.pending)}
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        temp.replace(self.path)

    def macro(self, macro_id: str | None) -> dict | None:
        return next((m for m in self.macros if m["id"] == macro_id), None)

    def macro_users(self, macro_id: str) -> list[int]:
        return [source for source, entry in self.keys.items() if entry.get("macro") == macro_id]

    def target(self, source: int) -> int:
        return self.keys.get(source, {}).get("code", source)

    def led(self, code: int) -> int | None:
        if code in self.leds:
            return self.leds[code]
        led = layout.BY_CODE[code].led
        return None if led in self.leds.values() else led

    def missing(self) -> list[int]:
        """Teclas que se han quedado sin luz al dar la suya a otra."""
        return [code for code in layout.BY_CODE if self.led(code) is None]

    def probe_all(self) -> dict[int, str]:
        return {self.led(code): "#00ff00" for code in layout.BY_CODE if code not in self.missing()}

    def led_colors(self) -> dict[int, str]:
        found = {self.led(code): color for code, color in self.colors.items()}
        found.pop(None, None)
        return found


def key_name(code: int) -> str:
    """Nombre en un teclado español: HID 51 es la Ñ."""
    if code in layout.BY_CODE:
        return layout.BY_CODE[code].label
    if code == 53:
        return "º \\"         # no está en este teclado, pero se le puede asignar a otra tecla
    return keys.HID_NAMES.get(code) or f"Tecla {code}"
