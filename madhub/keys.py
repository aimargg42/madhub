"""Funciones asignables a los botones y códigos de teclado."""

from __future__ import annotations

LEFT_CLICK = [16, 1, 0]
DEFAULT_BUTTONS = [LEFT_CLICK, [16, 2, 0], [16, 4, 0], [16, 16, 0], [16, 8, 0], [64, 1, 0]]

FIRE = 48
COMBO = 112
MACRO = 144

# (categoría, [(nombre, código)])
FUNCTIONS = [
    ("Ratón", [
        ("Clic izquierdo", LEFT_CLICK), ("Clic derecho", [16, 2, 0]),
        ("Clic central", [16, 4, 0]), ("Avanzar", [16, 16, 0]),
        ("Retroceder", [16, 8, 0]), ("Triple clic", [48, 50, 3]),
    ]),
    ("DPI", [
        ("Cambiar DPI", [64, 1, 0]), ("DPI +", [64, 2, 0]), ("DPI −", [64, 3, 0]),
    ]),
    ("Edición", [
        ("Copiar", [112, 1, 6]), ("Pegar", [112, 1, 25]), ("Cortar", [112, 1, 27]),
        ("Deshacer", [112, 1, 29]), ("Seleccionar todo", [112, 1, 4]),
        ("Nuevo", [112, 1, 17]), ("Guardar", [112, 1, 22]), ("Imprimir", [112, 1, 19]),
        ("Explorador", [112, 8, 8]),
    ]),
    ("Multimedia", [
        ("Reproducir / pausar", [128, 205, 0]), ("Anterior", [128, 182, 0]),
        ("Siguiente", [128, 181, 0]), ("Detener", [128, 183, 0]),
        ("Silenciar", [128, 226, 0]), ("Subir volumen", [128, 233, 0]),
        ("Bajar volumen", [128, 234, 0]), ("Reproductor", [128, 131, 1]),
        ("Correo", [128, 138, 1]), ("Calculadora", [128, 146, 1]),
    ]),
    ("Bloquear DPI mientras se pulsa", [
        (f"{100 * (n + 1)} DPI", [80, n, 0]) for n in range(1, 12)
    ]),
    ("Otros", [
        ("Desactivar botón", [96, 0, 0]), ("Encender / apagar luz", [96, 4, 0]),
    ]),
]

NAMES = {tuple(code): name for _, items in FUNCTIONS for name, code in items}
NAMES.update({(80, n, 0): f"Bloquear a {100 * (n + 1)} DPI" for n in range(1, 12)})

MODIFIERS = [("Ctrl", 1), ("Shift", 2), ("Alt", 4), ("Win", 8)]

HID_NAMES = {
    **{4 + i: chr(65 + i) for i in range(26)},
    **{30 + i: str((i + 1) % 10) for i in range(10)},
    **{58 + i: f"F{i + 1}" for i in range(12)},
    40: "Intro", 41: "Esc", 42: "Retroceso", 43: "Tab", 44: "Espacio", 45: "-", 46: "=",
    47: "[", 48: "]", 49: "\\", 51: ";", 52: "'", 53: "`", 54: ",", 55: ".", 56: "/",
    57: "Bloq Mayús", 70: "Impr Pant", 71: "Bloq Despl", 72: "Pausa", 73: "Insert",
    74: "Inicio", 75: "Re Pág", 76: "Supr", 77: "Fin", 78: "Av Pág", 79: "→", 80: "←",
    81: "↓", 82: "↑", 83: "Bloq Num", 84: "Num /", 85: "Num *", 86: "Num -", 87: "Num +",
    88: "Num Intro", **{89 + i: f"Num {(i + 1) % 10}" for i in range(10)}, 99: "Num .",
    100: "<", 101: "Menú",
    224: "Ctrl", 225: "Shift", 226: "Alt", 227: "Win",
    228: "Ctrl der.", 229: "Shift der.", 230: "AltGr", 231: "Win der.",
    240: "Clic izquierdo", 241: "Clic derecho", 242: "Clic central",
    243: "Retroceder", 244: "Avanzar",
}

# Posición física de la tecla (scan code de Windows, 0x100 = extendida) -> HID.
SCANCODES = {
    0x01: 41, **{0x02 + i: 30 + i for i in range(10)}, 0x0C: 45, 0x0D: 46, 0x0E: 42, 0x0F: 43,
    0x10: 20, 0x11: 26, 0x12: 8, 0x13: 21, 0x14: 23, 0x15: 28, 0x16: 24, 0x17: 12, 0x18: 18,
    0x19: 19, 0x1A: 47, 0x1B: 48, 0x1C: 40, 0x1D: 224, 0x1E: 4, 0x1F: 22, 0x20: 7, 0x21: 9,
    0x22: 10, 0x23: 11, 0x24: 13, 0x25: 14, 0x26: 15, 0x27: 51, 0x28: 52, 0x29: 53, 0x2A: 225,
    0x2B: 49, 0x2C: 29, 0x2D: 27, 0x2E: 6, 0x2F: 25, 0x30: 5, 0x31: 17, 0x32: 16, 0x33: 54,
    0x34: 55, 0x35: 56, 0x36: 229, 0x37: 85, 0x38: 226, 0x39: 44, 0x3A: 57,
    **{0x3B + i: 58 + i for i in range(10)}, 0x45: 83, 0x46: 71, 0x47: 95, 0x48: 96, 0x49: 97,
    0x4A: 86, 0x4B: 92, 0x4C: 93, 0x4D: 94, 0x4E: 87, 0x4F: 89, 0x50: 90, 0x51: 91, 0x52: 98,
    0x53: 99, 0x56: 100, 0x57: 68, 0x58: 69,
    0x11C: 88, 0x11D: 228, 0x135: 84, 0x136: 229, 0x137: 70, 0x138: 230, 0x145: 83, 0x147: 74,
    0x148: 82, 0x149: 75, 0x14B: 80, 0x14D: 79, 0x14F: 77, 0x150: 81, 0x151: 78, 0x152: 73,
    0x153: 76, 0x15B: 227, 0x15C: 231, 0x15D: 101,
}


def from_scancode(scancode: int, virtual_key: int = 0) -> int | None:
    """Qt marca las teclas extendidas (flechas, Supr, Ctrl derecho...) como 0xE0xx."""
    if virtual_key == 0x13:  # Pausa comparte posición con Bloq Num
        return 72
    extended = 0x100 if scancode > 0xFF else 0
    return SCANCODES.get(extended | scancode & 0xFF)


def is_modifier(hid_code: int) -> bool:
    return 224 <= hid_code <= 231


def describe(button: dict, macros: list[dict]) -> str:
    """Nombre legible de lo que hace un botón."""
    code = button["code"]
    if code[0] == MACRO:
        macro = next((m for m in macros if m["id"] == button.get("macro")), None)
        return f"Macro: {macro['name']}" if macro else "Macro"
    name = NAMES.get(tuple(code))
    if name:
        return name
    if code[0] == FIRE:
        return f"Disparo ({code[2]} × {code[1]} ms)" if code[2] else f"Disparo continuo ({code[1]} ms)"
    if code[0] == COMBO:
        parts = [n for n, bit in MODIFIERS if code[1] & bit]
        parts.append(button.get("label") or HID_NAMES.get(code[2], f"tecla {code[2]}"))
        return "+".join(parts)
    return "Función " + " ".join(f"{b:02X}" for b in code)
