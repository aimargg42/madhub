"""Protocolo HID del KatBoard Neo (1A2C:B820, fabricante Shinetek).

Formato tomado de kbm-driver (licencia MIT), hecho para el EvoFox Ronin, y comprobado
en un KatBoard Neo con efecto fijo, Flow, color, brillo, color por tecla y cambio de teclas. La posición de los datos de
luz en la respuesta de estado se ha deducido de las lecturas de ese mismo teclado.
"""

from __future__ import annotations

VID, PID = 0x1A2C, 0xB820
MANUFACTURER, PRODUCT = "Shinetek Technology", "USB Gaming Keyboard"
USAGE_PAGE, USAGE = 0xFF02, 0x0002
SIZE = 64
HEADER = bytes([0xAA, 0x55, 0xCC, 0x33])
OP_REMAP, OP_LIGHT, OP_SAVE_COLORS = 0x04, 0x07, 0x0A
OP_START_COLORS, OP_STATUS, OP_COLORS = 0x0B, 0x0E, 0xF6
COLOR_BLOCKS, BLOCK_SIZE = 6, 54

BRIGHTNESS_MAX = 4      # 0 deja las teclas apagadas
SPEED_MAX = 4

COLORS = [("Rojo", "#ff0000"), ("Verde", "#00ff00"), ("Azul", "#0000ff"), ("Amarillo", "#ffff00"),
          ("Magenta", "#ff00ff"), ("Cian", "#00ffff"), ("Blanco", "#ffffff"), ("Multicolor", None)]
GRADIENTS = ["Amarillo y rojo", "Amarillo y verde", "Morado y azul", "Cian y verde",
             "Cian y azul", "Blanco y rojo", "Blanco y verde", "Blanco y azul"]

STATIC, FLOAT = 6, 9
CUSTOM, CUSTOM_REPORTED = 22, 20     # color por tecla: se pide con 22 y el teclado informa de 20
# Número que usa el teclado -> (nombre, velocidad, color)
EFFECTS = {
    STATIC: ("Fijo", False, True), 7: ("Respiración", True, True), 0: ("Flujo", True, True),
    4: ("Espectro", True, False), 17: ("Onda", True, True), 2: ("Ondulación", True, True),
    FLOAT: ("Degradado", True, True), 1: ("Estrellas", True, False), 15: ("Lluvia", True, True),
    5: ("Caleidoscopio", True, True), 13: ("Tornado", True, True), 16: ("Molino", True, True),
    8: ("Flujo cruzado", True, True), 11: ("Pergamino", True, True), 12: ("Serpiente", True, True),
    14: ("Impacto", True, True), 18: ("Galope", True, True),
    3: ("Láser al pulsar", True, True), 10: ("Huella al pulsar", True, True),
    19: ("Cruz al pulsar", True, True),
}


def _packet(op: int, *data: int) -> bytes:
    """Report ID 0 y 64 bytes."""
    body = HEADER + bytes([op, *data])
    return b"\0" + body.ljust(SIZE, b"\0")


def status_packet() -> bytes:
    return _packet(OP_STATUS)


def light_packet(light: dict) -> bytes:
    return _packet(OP_LIGHT, light["effect"], light["brightness"], light["speed"],
                   light["direction"], light["color"])


def parse_status(data: bytes) -> dict | None:
    """Luz actual del teclado, o None si no es una respuesta de este modelo."""
    if len(data) < 19 or data[:4] != HEADER or data[4] != OP_STATUS:
        return None
    if (int.from_bytes(data[8:10], "big"), int.from_bytes(data[10:12], "big")) != (VID, PID):
        return None
    return {"effect": data[14], "color": min(data[15], 7),
            "brightness": min(data[16], BRIGHTNESS_MAX), "speed": min(data[17], SPEED_MAX),
            "direction": data[18] & 1}


def custom_packet() -> bytes:
    return _packet(OP_LIGHT, CUSTOM, BRIGHTNESS_MAX, 2, 0, 0)


def color_packets(colors: dict[int, str]) -> list[bytes]:
    """``colors``: posición -> #rrggbb. Las que faltan quedan apagadas."""
    data = bytearray(COLOR_BLOCKS * BLOCK_SIZE)
    for led, color in colors.items():
        data[3 * led:3 * led + 3] = bytes.fromhex(color[1:])
    return [_packet(OP_START_COLORS)] + [
        _packet(OP_COLORS + i, *data[i * BLOCK_SIZE:(i + 1) * BLOCK_SIZE]) for i in range(COLOR_BLOCKS)]


def save_colors_packet() -> bytes:
    return _packet(OP_SAVE_COLORS)


def remap_packet(source: int, target: int) -> bytes:
    """Capa normal. Enviar la misma tecla como destino le devuelve su función."""
    return _packet(OP_REMAP, 1, source, target)
