"""Pantalla de «Puntería»: ventana OpenGL a pantalla completa."""

from __future__ import annotations

import gc
import math
import sys
import time

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QSurfaceFormat
from PySide6.QtOpenGL import QOpenGLWindow

from ..aim import geometry as g
from . import theme


class AimWindow(QOpenGLWindow):
    closed = Signal(str)             # motivo, vacío si se ha terminado o se ha pulsado Esc

    def __init__(self, play, mouse, tan_v: float, confine=lambda hwnd: None):
        super().__init__()
        fmt = QSurfaceFormat()
        fmt.setSwapInterval(1)
        fmt.setSamples(4)
        self.setFormat(fmt)
        self.setTitle("MadHub · Puntería")
        self.setCursor(Qt.BlankCursor)
        self.play, self.mouse, self.tan_v, self.confine = play, mouse, tan_v, confine
        play.attach(mouse)
        self.lines = g.room_lines()
        self.big, self.small = QFont("Segoe UI", 22), QFont("Segoe UI", 16)
        self.grid_pen = QPen(QColor("#3a3a44"), 1.5)
        self._was_active = self._closed = False
        self._stage = ""
        self._switch = sys.getswitchinterval()
        sys.setswitchinterval(0.0005)        # el hilo del ratón no espera al dibujo
        gc.disable()                         # una limpieza de memoria a mitad sería un tirón
        self.frameSwapped.connect(self._next)

    def finish(self, reason: str = "") -> None:
        if self._closed:
            return
        self._closed = True
        self.confine(None)
        gc.enable()
        sys.setswitchinterval(self._switch)
        if self.play.stage != "done":
            self.play.suspend()
        self.closed.emit(reason)

    def _next(self) -> None:
        if self._closed:
            return
        if self.play.stage == "done":
            self.finish()
            return
        if self.play.stage != self._stage:
            self._stage = self.play.stage
            if self._stage == "wait":
                gc.collect()
        self.update()

    def paintGL(self) -> None:
        if self._closed:
            return
        now = time.perf_counter()
        play, mouse = self.play, self.mouse
        play.tick(now)
        yaw, pitch = mouse.yaw, mouse.pitch
        width, height = self.width(), self.height()
        camera = g.Camera(yaw, pitch, width, height, self.tan_v)
        painter = QPainter(self)
        painter.fillRect(QRectF(0, 0, width, height), QColor(theme.BG))
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(self.grid_pen)
        projected = (camera.line(a, b) for a, b in self.lines)
        painter.drawLines([QLineF(*line) for line in projected if line])
        target = play.target
        if target:
            self._target(painter, camera, target, yaw, pitch, width, height)
        x, y = width / 2, height / 2
        painter.setPen(QPen(QColor("#ffffff"), 2))
        painter.drawLines([QLineF(x - 9, y, x - 3, y), QLineF(x + 3, y, x + 9, y),
                           QLineF(x, y - 9, x, y - 3), QLineF(x, y + 3, x, y + 9)])
        painter.setPen(QColor(theme.TEXT))
        painter.setFont(self.big)
        painter.drawText(QRectF(0, 36, width, 44), Qt.AlignCenter, play.heading(now))
        hint = play.hint()
        if hint:
            painter.setFont(self.small)
            painter.drawText(QRectF(40, height * 0.68, width - 80, 90),
                             Qt.AlignCenter | Qt.TextWordWrap, hint)
        painter.end()

    def _target(self, painter, camera, target, yaw, pitch, width, height) -> None:
        *place, radius = target
        v = camera.view(g.direction(*place))
        inside = self.play.tracking and g.angle_between(yaw, pitch, *place) <= radius
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.OK if inside else theme.ACCENT))
        if v[2] > 0.05:
            x, y = camera.screen(v)
            if 0 <= x <= width and 0 <= y <= height:
                r = camera.f * math.tan(math.radians(radius))
                painter.drawEllipse(QPointF(x, y), r, r)
                return
        # Fuera de la vista: una marca en el borde dice hacia dónde girar.
        angle = math.atan2(-v[1], v[0])
        reach = min(width, height) * 0.42
        painter.translate(width / 2 + reach * math.cos(angle), height / 2 + reach * math.sin(angle))
        painter.rotate(math.degrees(angle))
        painter.drawPolygon([QPointF(16, 0), QPointF(-10, -11), QPointF(-10, 11)])
        painter.resetTransform()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape:
            self.finish()

    def focusInEvent(self, event) -> None:
        self._was_active = True
        self.confine(int(self.winId()))

    def focusOutEvent(self, event) -> None:
        if self._was_active:
            self.finish("Se ha dejado a medias porque otra ventana ha pasado delante.")

    def closeEvent(self, event) -> None:
        self.finish()
