"""Las 69 teclas del KatBoard Neo (ISO en español).

Cada tecla se identifica por su código HID. ``led`` es su posición en los datos de color.
Las posiciones de Esc, Inicio y «<» se han averiguado en un KatBoard Neo; las demás son las del
EvoFox Ronin y encajan con él. «Ajustar teclas» permite corregirlas.
"""

from __future__ import annotations

from dataclasses import dataclass

FN = 223
LED_COUNT = 108


@dataclass(frozen=True)
class Key:
    code: int
    label: str
    row: int
    x: float
    width: float
    led: int


def _row(row: int, x: float, *keys) -> list[Key]:
    out = []
    for code, label, width, led in keys:
        out.append(Key(code, label, row, x, width, led))
        x += width
    return out


def _run(codes, labels, leds) -> list[tuple]:
    return [(code, label, 1, led) for code, label, led in zip(codes, labels, leds, strict=True)]


KEYS = [
    *_row(0, 0, (41, "Esc", 1, 15),
          *_run([*range(30, 40), 45, 46], [*"1234567890'¡"], range(17, 29)),
          (42, "Retroceso", 2, 29), (74, "Inicio", 1, 31)),
    *_row(1, 0, (43, "Tab", 1.5, 57),
          *_run([20, 26, 8, 21, 23, 28, 24, 12, 18, 19, 47, 48], [*"QWERTYUIOP`+"], range(56, 44, -1)),
          (40, "Intro", 1.5, 44), (76, "Supr", 1, 43)),
    *_row(2, 0, (57, "Bloq Mayús", 1.75, 58),
          *_run([4, 22, 7, 9, 10, 11, 13, 14, 15, 51, 52, 50], [*"ASDFGHJKLÑ´Ç"], range(59, 71))),
    *_row(2, 15, (75, "Re Pág", 1, 32)),
    *_row(3, 0, (225, "Mayús", 1.25, 90), (100, "<", 1, 104),
          *_run([29, 27, 6, 25, 5, 17, 16, 54, 55, 56], [*"ZXCVBNM,.-"], range(89, 79, -1)),
          (229, "Mayús der.", 1.75, 79), (82, "↑", 1, 78), (78, "Av Pág", 1, 41)),
    *_row(4, 0, (224, "Ctrl", 1.25, 91), (227, "Win", 1.25, 92), (226, "Alt", 1.25, 93),
          (44, "Espacio", 6.25, 94), (230, "Alt Gr", 1, 95), (FN, "Fn", 1, 97),
          (228, "Ctrl der.", 1, 98), (80, "←", 1, 99), (81, "↓", 1, 100), (79, "→", 1, 101)),
]
BY_CODE = {key.code: key for key in KEYS}
WIDTH, HEIGHT = 16, 5
