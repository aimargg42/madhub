"""Perfiles, macros y ajustes de la aplicación, guardados en disco.

El ratón no permite leer su configuración, así que esta copia es la única
referencia de lo que lleva dentro. Los perfiles se importan y exportan en el
mismo formato JSON que usa la web oficial.
"""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import time
import uuid
from pathlib import Path

from . import keys, protocol as p

_COLOR = re.compile(r"#[0-9a-fA-F]{6}")
_COLORS = ["#ff007b", "#b6f500", "#00fefc", "#e9fe00", "#b026ff", "#ff00ff", "#2323ff"]


class ConfigError(ValueError):
    """El archivo no contiene una configuración válida."""


def data_dir() -> Path:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    return Path(base) / "MadHub"


def import_from_madmouse() -> bool:
    """La primera vez, copia los perfiles y macros de la app MadMouse."""
    old = data_dir().with_name("MadMouse") / "config.json"
    new = data_dir() / "config.json"
    if new.exists() or not old.exists():
        return False
    new.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(old, new)
    return True


def new_profile(name: str) -> dict:
    return {
        "id": uuid.uuid4().hex,
        "name": name,
        "buttons": [{"code": list(c)} for c in keys.DEFAULT_BUTTONS],
        "dpi": {"levels": [600, 800, 1600, 2400, 3200, 6400, 26000], "active": 0,
                "colors": list(_COLORS)},
        "performance": {"rate": 1, "lod": 2, "sleep": 1, "angle_snap": False,
                        "motion_sync": True, "ripple": False},
        "light": {"mode": 1, "brightness": 4, "color": "#feed00", "speed": 3, "direction": 0},
    }


def factory_values(profile: dict) -> dict:
    """El mismo perfil con los valores de fábrica que aplica la web."""
    fresh = new_profile(profile["name"])
    fresh["id"] = profile["id"]
    fresh["dpi"]["levels"] = [400, 800, 1600, 2400, 3200, 6400, 26000]
    fresh["dpi"]["active"] = 2
    fresh["dpi"]["colors"][0] = "#ff0000"
    return fresh


def _int(value, low: int, high: int, default: int) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return max(low, min(high, int(value)))


def _choice(value, options, default):
    return value if not isinstance(value, bool) and value in options else default


def _color(value, default: str) -> str:
    return value.lower() if isinstance(value, str) and _COLOR.fullmatch(value) else default


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _code(value) -> list[int] | None:
    """Acepta números o textos hexadecimales, como los exporta la web."""
    try:
        code = [int(v, 16) if isinstance(v, str) else int(v) for v in value]
    except (TypeError, ValueError):
        return None
    return code if len(code) == 3 and all(0 <= v <= 255 for v in code) else None


def clean_macro(raw) -> dict | None:
    raw = _dict(raw)
    events = []
    for event in map(_dict, _list(raw.get("events"))):
        kind = event.get("type")
        clean = {"type": kind, "delay": _int(event.get("delay"), 0, p.MAX_DELAY, 0)}
        if kind in ("down", "up") and event.get("code") in keys.HID_NAMES:
            clean["code"] = event["code"]
            if isinstance(event.get("label"), str):
                clean["label"] = event["label"][:20]
        elif kind == "wheel":
            clean["value"] = 1 if _int(event.get("value"), -1, 1, 1) > 0 else -1
        elif kind == "move":
            clean["axis"] = _choice(event.get("axis"), ("x", "y"), "x")
            clean["value"] = _int(event.get("value"), -127, 127, 1) or 1
        else:
            continue
        events.append(clean)
    if not isinstance(raw.get("id"), str) or not events or not p.macro_fits(events):
        return None
    return {
        "id": raw["id"], "name": str(raw.get("name") or "Macro")[:40], "events": events,
        "mode": _choice(raw.get("mode"), (1, 2, 4), 2),
        "repeat": _int(raw.get("repeat"), 1, 255, 1),
    }


def clean_profile(raw, macros: list[dict]) -> dict:
    """Valida un perfil; lo que falte o no sea válido toma el valor por defecto."""
    raw = _dict(raw)
    out = new_profile(str(raw.get("name") or "Perfil")[:40])
    if isinstance(raw.get("id"), str):
        out["id"] = raw["id"]

    known = {m["id"] for m in macros}
    for i, button in enumerate(_list(raw.get("buttons"))[:p.BUTTON_COUNT]):
        button = _dict(button)
        code = _code(button.get("code"))
        if not code or (code[0] == keys.MACRO and button.get("macro") not in known):
            continue
        out["buttons"][i] = {"code": code}
        if code[0] == keys.MACRO:
            out["buttons"][i]["macro"] = button["macro"]
        elif isinstance(button.get("label"), str):
            out["buttons"][i]["label"] = button["label"][:20]
    if not any(b["code"] == keys.LEFT_CLICK for b in out["buttons"]):
        out["buttons"][0] = {"code": list(keys.LEFT_CLICK)}

    dpi, d = _dict(raw.get("dpi")), out["dpi"]
    highest = max(p.SENSOR_MAX_DPI.values())
    for i, value in enumerate(_list(dpi.get("levels"))[:p.DPI_LEVELS]):
        d["levels"][i] = _int(value, p.DPI_MIN, highest, d["levels"][i])
    for i, value in enumerate(_list(dpi.get("colors"))[:p.DPI_LEVELS]):
        d["colors"][i] = _color(value, d["colors"][i])
    d["active"] = _int(dpi.get("active"), 0, p.DPI_LEVELS - 1, d["active"])

    perf, o = _dict(raw.get("performance")), out["performance"]
    o["rate"] = _choice(perf.get("rate"), p.RATES, o["rate"])
    o["lod"] = _choice(perf.get("lod"), (1, 2), o["lod"])
    o["sleep"] = _int(perf.get("sleep"), 1, p.SLEEP_MAX, o["sleep"])
    for flag in ("angle_snap", "motion_sync", "ripple"):
        o[flag] = bool(perf.get(flag, o[flag]))

    light, o = _dict(raw.get("light")), out["light"]
    o["mode"] = _choice(light.get("mode"), p.LIGHT_MODES, o["mode"])
    o["brightness"] = _int(light.get("brightness"), 1, 4, o["brightness"])
    o["speed"] = _int(light.get("speed"), 1, 3, o["speed"])
    o["direction"] = _int(light.get("direction"), 0, 1, o["direction"])
    o["color"] = _color(light.get("color"), o["color"])
    return out


# ---- formato de la web oficial ----

def to_web(profile: dict, macros: list[dict]) -> dict:
    used = {b.get("macro") for b in profile["buttons"]} - {None}
    dpi, perf, light = profile["dpi"], profile["performance"], profile["light"]
    out = {
        "id": profile["id"], "name": profile["name"], "sensorType": p.DEFAULT_SENSOR,
        "keys": {},
        "dpi": {
            "levels": list(dpi["levels"]), "levelsX": list(dpi["levels"]),
            "levelsY": list(dpi["levels"]), "levelCount": p.DPI_LEVELS,
            "currentLevel": dpi["active"], "currentDPI": dpi["levels"][dpi["active"]],
            "colorsX": list(dpi["colors"]), "colorsY": list(dpi["colors"]),
            "xyIndependent": False,
        },
        "performance": {
            "pollingRate": perf["rate"], "liftOffDistance": perf["lod"],
            "powerSleepTime": perf["sleep"], "powerTimeRange": p.SLEEP_MAX,
            "powerMoveWakeup": True, "powerMoveLighting": False,
            "angleSnap": int(perf["angle_snap"]), "motionSync": int(perf["motion_sync"]),
            "rippleControl": int(perf["ripple"]),
        },
        "other": {
            "lightingMode": light["mode"], "lightingBrightness": light["brightness"],
            "lightingColor": light["color"], "lightingSpeed": light["speed"],
            "lightingDirection": light["direction"],
        },
    }
    for i, button in enumerate(profile["buttons"], 1):
        current = {"id": f"m{i}", "name": keys.describe(button, macros),
                   "code": [f"0x{v:02x}" for v in button["code"]]}
        if button.get("macro"):
            current.update(id=f"macro_{button['macro']}", type="macro", macroId=button["macro"])
        out["keys"][f"button{i}"] = {"id": i, "enabled": True, "currentKey": current}
    # La web no exporta el contenido de las macros e ignora esta clave.
    out["madmouseMacros"] = [m for m in macros if m["id"] in used]
    return out


def from_web(raw, macros: list[dict]) -> tuple[dict, list[dict], bool]:
    """Devuelve (perfil, macros nuevas, si se perdió alguna macro)."""
    raw = _dict(raw)
    if not any(isinstance(raw.get(k), dict) for k in ("keys", "dpi", "performance", "other")):
        raise ConfigError("El archivo no es una configuración del MadMouse.")
    known = {m["id"] for m in macros}
    added = [m for m in map(clean_macro, _list(raw.get("madmouseMacros"))) if m and m["id"] not in known]
    known |= {m["id"] for m in added}

    buttons, lost = [], False
    for i in range(1, p.BUTTON_COUNT + 1):
        current = _dict(_dict(_dict(raw.get("keys")).get(f"button{i}")).get("currentKey"))
        code = _code(current.get("code"))
        button = {"code": code, "macro": current.get("macroId")}
        if code and code[0] == keys.MACRO and button["macro"] not in known:
            lost = True
        buttons.append(button)

    dpi, perf, other = (_dict(raw.get(k)) for k in ("dpi", "performance", "other"))
    profile = clean_profile({
        "name": raw.get("name"),
        "buttons": buttons,
        "dpi": {"levels": dpi.get("levelsX") or dpi.get("levels"), "colors": dpi.get("colorsX"),
                "active": dpi.get("currentLevel")},
        "performance": {
            "rate": perf.get("pollingRate"), "lod": perf.get("liftOffDistance"),
            "sleep": perf.get("powerSleepTime"), "angle_snap": perf.get("angleSnap", 0),
            "motion_sync": perf.get("motionSync", 1), "ripple": perf.get("rippleControl", 0)},
        "light": {
            "mode": other.get("lightingMode"), "brightness": other.get("lightingBrightness"),
            "color": other.get("lightingColor"), "speed": other.get("lightingSpeed"),
            "direction": other.get("lightingDirection")},
    }, macros + added)
    return profile, added, lost


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "config.json"
        self.first_run = not self.path.exists()
        raw = self._read()
        self.macros = [m for m in map(clean_macro, _list(raw.get("macros"))) if m]
        self.profiles = [clean_profile(x, self.macros) for x in _list(raw.get("profiles"))]
        if not self.profiles:
            self.profiles = [new_profile("Principal")]
        ids = {x["id"] for x in self.profiles}
        self.active_id = raw.get("active") if raw.get("active") in ids else self.profiles[0]["id"]
        settings = _dict(raw.get("settings"))
        self.settings = {
            "close_to_tray": bool(settings.get("close_to_tray", True)),
            "import_hint": bool(settings.get("import_hint", True)),
            "tray_hint": bool(settings.get("tray_hint", True)),
            "open_mouse": bool(settings.get("open_mouse", True)),
            "open_keyboard": bool(settings.get("open_keyboard", True)),
        }
        # Cambios que aún no han llegado al ratón.
        self.pending = [str(x) for x in _list(raw.get("pending"))]

    def _read(self) -> dict:
        try:
            return _dict(json.loads(self.path.read_text("utf-8")))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            # Se aparta el archivo dañado en vez de sobrescribirlo.
            try:
                self.path.replace(self.path.with_name(f"config-dañado-{int(time.time())}.json"))
            except OSError:
                pass
            return {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "active": self.active_id, "profiles": self.profiles,
                "macros": self.macros, "settings": self.settings, "pending": self.pending}
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        temp.replace(self.path)

    @property
    def profile(self) -> dict:
        return next(x for x in self.profiles if x["id"] == self.active_id)

    def add_profile(self, profile: dict) -> None:
        profile["id"] = uuid.uuid4().hex
        self.profiles.append(profile)

    def duplicate(self, name: str) -> dict:
        profile = copy.deepcopy(self.profile)
        profile["name"] = name
        self.add_profile(profile)
        return profile

    def macro(self, macro_id: str | None) -> dict | None:
        return next((m for m in self.macros if m["id"] == macro_id), None)

    def macro_users(self, macro_id: str) -> list[str]:
        return [x["name"] for x in self.profiles
                if any(b.get("macro") == macro_id for b in x["buttons"])]
