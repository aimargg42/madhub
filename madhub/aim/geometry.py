"""Giros, juegos y proyección en pantalla. No depende de Qt ni de Windows."""

from __future__ import annotations

import math
from dataclasses import dataclass

CM_PER_INCH = 2.54


@dataclass(frozen=True)
class Game:
    name: str
    yaw: float            # grados por cuenta del ratón con sensibilidad 1
    tan_v: float          # tangente de medio campo de visión vertical (solo cambia lo que se ve)
    decimals: int         # precisión que admite el juego
    default: float
    unit: str = ""
    click_weight: float = 0.65    # peso de las dianas; el resto es seguimiento

    def text(self, sens: float) -> str:
        return f"{sens:.{self.decimals}f}".replace(".", ",") + self.unit


GAMES = {
    "fortnite": Game("Fortnite", 0.005555, math.tan(math.radians(40)) * 9 / 16, 1, 8.0, " %"),
    "valorant": Game("Valorant", 0.07, math.tan(math.radians(51.5)) * 9 / 16, 3, 0.4, "", 0.75),
    "cs2": Game("Counter-Strike 2", 0.022, 0.75, 2, 1.0, "", 0.75),
    "apex": Game("Apex Legends", 0.022, 0.75, 1, 1.0, "", 0.5),
}


def cm_per_360(dpi: float, degrees_per_count: float) -> float:
    return 360 / degrees_per_count / dpi * CM_PER_INCH


def sens_for(cm: float, dpi: float, yaw: float) -> float:
    return 360 / cm / dpi * CM_PER_INCH / yaw


def dpi_for(cm: float, degrees_per_count: float) -> float:
    return 360 / degrees_per_count / cm * CM_PER_INCH


def angle_between(yaw1: float, pitch1: float, yaw2: float, pitch2: float) -> float:
    p1, p2 = math.radians(pitch1), math.radians(pitch2)
    cos = (math.sin(p1) * math.sin(p2)
           + math.cos(p1) * math.cos(p2) * math.cos(math.radians(yaw1 - yaw2)))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def direction(yaw: float, pitch: float) -> tuple[float, float, float]:
    y, p = math.radians(yaw), math.radians(pitch)
    return math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)


class Camera:
    """Pasa puntos del mundo a la pantalla. Guiñada a la derecha, cabeceo hacia arriba."""

    def __init__(self, yaw: float, pitch: float, width: float, height: float, tan_v: float):
        y, p = math.radians(yaw), math.radians(pitch)
        self.sy, self.cy, self.sp, self.cp = math.sin(y), math.cos(y), math.sin(p), math.cos(p)
        self.x0, self.y0 = width / 2, height / 2
        self.f = self.y0 / tan_v

    def view(self, point):
        x, y, z = point
        forward = x * self.sy + z * self.cy
        return (x * self.cy - z * self.sy,
                y * self.cp - forward * self.sp,
                y * self.sp + forward * self.cp)

    def screen(self, v):
        return self.x0 + self.f * v[0] / v[2], self.y0 - self.f * v[1] / v[2]

    def line(self, a, b, near=0.1):
        a, b = self.view(a), self.view(b)
        if a[2] < near and b[2] < near:
            return None
        if a[2] < near or b[2] < near:
            t = (near - a[2]) / (b[2] - a[2])
            cut = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, near)
            a, b = (cut, b) if a[2] < near else (a, cut)
        return self.screen(a) + self.screen(b)


def room_lines(half=12, floor=-3, top=7, step=3):
    lines = []
    for i in range(-half, half + 1, step):
        lines += [((i, floor, -half), (i, floor, half)), ((-half, floor, i), (half, floor, i))]
        for wall in (-half, half):
            lines += [((i, floor, wall), (i, top, wall)), ((wall, floor, i), (wall, top, i))]
    for wall in (-half, half):
        for h in (floor, 0, top):
            lines += [((-half, h, wall), (half, h, wall)), ((wall, h, -half), (wall, h, half))]
    return lines
