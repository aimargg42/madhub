"""Protocolo HID del MadMouse Neo.

Construye los paquetes; no abre ningún dispositivo. Todo sale del código de la
web oficial (hid-driver.top) y se comprueba en tests/ contra paquetes que la
propia web generó.

Un paquete son 32 bytes: el Report ID (6) y 31 bytes de datos. En la posición 3
de los datos va la suma de comprobación.
"""

from __future__ import annotations

VID = 0x04F3
PID_USB = 0x026E
PID_DONGLE = 0x026F
# El VID es de Elan, que fabrica chips para muchas marcas: hace falta también el nombre.
PRODUCT = "MadMouse"

REPORT_CMD = 6
REPORT_STATUS = 4
REPORT_DEVICE = 5
PACKET_SIZE = 32

BUTTON_COUNT = 6
DPI_LEVELS = 7
DPI_MIN = 200
DPI_STEP = 50
SLEEP_MAX = 15
MACRO_CHUNK = 25
MACRO_MAX_EVENTS = 15 * MACRO_CHUNK // 3  # el número de paquetes cabe en 4 bits
MAX_DELAY = 4095

# Sensores que codifican el DPI en pasos de 50; los demás usan pasos de 100.
SENSORS_STEP_50 = {149, 80, 112, 128, 147, 19}
SENSOR_MAX_DPI = {
    17: 12000, 21: 16000, 149: 26000, 80: 30000, 32: 8000, 48: 12000, 18: 4800,
    9: 6000, 3: 6400, 6: 12800, 112: 30000, 128: 26000, 147: 65000, 19: 20000,
}
DEFAULT_SENSOR = 149

# Código de tasa de sondeo -> Hz
RATES = {8: 125, 4: 250, 2: 500, 1: 1000, 17: 2000, 18: 4000, 20: 8000}
_RATES_BY_MAX = {
    8: (8, 4, 2, 1, 17, 18, 20),
    4: (8, 4, 2, 1, 17, 18),
    2: (8, 4, 2, 1, 17),
    1: (8, 4, 2, 1),
    49: (8, 4),
}

# id -> (nombre, brillo, velocidad, dirección, color)
LIGHT_MODES = {
    1: ("Fijo", True, False, False, True),
    2: ("Flujo arcoíris", True, True, True, False),
    3: ("Respiración", True, True, False, True),
    4: ("Neón", True, True, False, False),
    5: ("Carrusel", True, True, False, False),
    6: ("Arcoíris fijo", True, False, False, False),
    7: ("Onda arcoíris", True, True, False, False),
    0: ("Apagado", False, False, False, False),
}


def rates_for(max_rate: int) -> tuple[int, ...]:
    """Tasas que admite el ratón según el máximo que él mismo anuncia."""
    return _RATES_BY_MAX.get(max_rate, _RATES_BY_MAX[1])


def max_dpi(sensor: int) -> int:
    return SENSOR_MAX_DPI.get(sensor, SENSOR_MAX_DPI[DEFAULT_SENSOR])


def _packet(body: list[int], pad: int) -> bytes:
    body = body + [pad] * (30 - len(body))
    if len(body) != 30:
        raise ValueError(f"paquete demasiado largo: {len(body)} bytes")
    body.insert(3, (6 + sum(body)) & 0xFF)
    return bytes([REPORT_CMD] + body)


def _rgb(color: str) -> list[int]:
    return list(bytes.fromhex(color.lstrip("#")))


def buttons_packet(codes: list[list[int]], seq: int) -> bytes:
    if len(codes) != BUTTON_COUNT:
        raise ValueError("se esperaban 6 botones")
    # El firmware guarda «retroceder» antes que «avanzar».
    order = (0, 1, 2, 4, 3, 5)
    body = [1, seq, 1]
    for i in order:
        body += codes[i]
    return _packet(body, 0xFF)


def dpi_packet(levels: list[int], active: int, axis: str, seq: int,
               sensor: int = DEFAULT_SENSOR) -> bytes:
    divisor = 50 if sensor in SENSORS_STEP_50 else 100
    body = [2, seq, 2 if axis == "x" else 18, active, (1 << len(levels)) - 1]
    for i in range(8):
        value = levels[i] // divisor - 1 if i < len(levels) else 0xFFFF
        body += [value & 0xFF, value >> 8 & 0xFF]
    return _packet(body, 0xFF)


def colors_packet(colors: list[str], seq: int) -> bytes:
    body = [3, seq, 1]
    for color in (list(colors) + ["#4ecdc4"] * 8)[:8]:
        body += _rgb(color)
    return _packet(body, 0xFF)


def rate_packet(rate: int, seq: int) -> bytes:
    return _packet([4, seq, 1, rate], 0)


def lod_packet(lod: int, seq: int) -> bytes:
    return _packet([5, seq, 1, lod], 0xFF)


def light_packet(mode: int, color: str, brightness: int, speed: int,
                 direction: int, seq: int) -> bytes:
    _, has_brightness, has_speed, _, _ = LIGHT_MODES[mode]
    level = (brightness << 4 if has_brightness else 0) | (speed if has_speed else 0)
    return _packet([6, seq, 1, 0xFF, mode, level, direction] + _rgb(color), 0xFF)


def sleep_packet(minutes: int, seq: int) -> bytes:
    # Los dos últimos valores (despertar al mover, apagar luz al mover) son
    # fijos: la web los oculta para este modelo y siempre envía 1 y 0.
    return _packet([7, seq, 1, minutes, 1, 0], 0xFF)


def sensor_packet(angle_snap: bool, motion_sync: bool, ripple: bool, seq: int) -> bytes:
    return _packet([8, seq, 1, int(angle_snap), int(motion_sync), int(ripple)], 0xFF)


def reset_packet(seq: int) -> bytes:
    return _packet([15, seq, 1], 0xFF)


def macro_erase_packet(seq: int) -> bytes:
    return _packet([17, seq, 1, 0xFF], 0)


def _encode_key(hid_code: int) -> tuple[int, int]:
    """Devuelve (clase, valor) de una tecla o botón del ratón."""
    if 0 < hid_code < 145:
        return 0x30, hid_code
    if 224 <= hid_code <= 231:  # Ctrl, Shift, Alt, Win
        return 0x20, 1 << (hid_code & 7)
    if 240 <= hid_code <= 244:  # botones del ratón
        return 0x10, 1 << (hid_code & 7)
    raise ValueError(f"tecla no admitida en macros: {hid_code}")


def encode_macro(events: list[dict]) -> bytes:
    """Tres bytes por evento.

    En los eventos, ``delay`` es la espera ANTES del evento. El ratón guarda la
    espera de DESPUÉS, así que cada uno lleva la del siguiente.
    """
    out = bytearray()
    for i, event in enumerate(events):
        wait = events[i + 1].get("delay", 0) if i + 1 < len(events) else 0
        wait = max(0, min(MAX_DELAY, wait))
        kind = event["type"]
        if kind in ("down", "up"):
            group, value = _encode_key(event["code"])
            release = 0x80 if kind == "up" else 0
            out += bytes([release | group | wait >> 8, wait & 0xFF, value])
        elif kind == "wheel":
            value = 1 if event["value"] > 0 else 0xFF
            out += bytes([0x60 | wait >> 8, wait & 0xFF, value])
        elif kind == "move":
            group = 0x40 if event["axis"] == "x" else 0x50
            out += bytes([group, 0, event["value"] & 0xFF])
            if wait:  # el movimiento no admite espera propia
                out += bytes([wait >> 8, wait & 0xFF, 0])
        else:
            raise ValueError(f"evento desconocido: {kind}")
    return bytes(out)


def macro_fits(events: list[dict]) -> bool:
    return len(encode_macro(events)) <= MACRO_MAX_EVENTS * 3


def macro_packets(button: int, events: list[dict], next_seq) -> list[bytes]:
    """Paquetes para grabar una macro en un botón (1-6)."""
    data = encode_macro(events)
    if not data:
        return []
    if len(data) > MACRO_MAX_EVENTS * 3:
        raise ValueError("la macro es demasiado larga")
    chunks = [data[i:i + MACRO_CHUNK] for i in range(0, len(data), MACRO_CHUNK)]
    return [
        _packet([16, next_seq(), i << 4 | len(chunks), 1 + len(chunk), button] + list(chunk), 0)
        for i, chunk in enumerate(chunks)
    ]


def parse_status(report: bytes) -> dict | None:
    """Interpreta el informe 4 (telemetría), con el Report ID incluido."""
    if len(report) < 10 or report[0] != REPORT_STATUS:
        return None
    return {
        "online": report[1] != 0,
        "level": report[2],
        "rate": report[3],
        "battery": report[4],
        "charging": report[5] == 1,
        "full": report[5] == 2,
        "light_mode": report[6],
        "max_rate": report[8],
        "sensor": report[9],
    }


def is_known_status(status: dict) -> bool:
    """La telemetría tiene los valores que da este ratón; con otro modelo no cuadrarían."""
    return (status["online"] and status["level"] < 8 and status["rate"] in RATES
            and status["light_mode"] in LIGHT_MODES and status["sensor"] in SENSOR_MAX_DPI)
