"""Página «Puntería»: buscar la sensibilidad y entrenar."""

from __future__ import annotations

import logging

from PySide6.QtCore import QLocale, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QDoubleSpinBox, QGridLayout, QHBoxLayout, QMessageBox, QWidget

from .. import protocol as p
from ..aim import rawmouse
from ..aim.geometry import GAMES
from ..aim.play import Play, TurnCheck, sensitivity_test, training
from ..aim.store import AimStore, Result
from . import theme
from .capture import spin
from .pages import Page, confirm
from .widgets import Panel, Segmented, button, label

log = logging.getLogger(__name__)

CLOSE_ENOUGH = 0.05       # medir a mano una vuelta no da para más precisión


def number(value: float, decimals: int = 1) -> str:
    return f"{value:.{decimals}f}".replace(".", ",")


class SensBox(QDoubleSpinBox):
    """Admite coma o punto decimal, sea cual sea el idioma de Windows."""

    def __init__(self):
        super().__init__(minimum=0.001, maximum=200, decimals=3)
        self.setLocale(QLocale(QLocale.Spanish))
        self.setGroupSeparatorShown(False)
        self.setKeyboardTracking(False)

    def validate(self, text, position):
        return super().validate(text.replace(".", ","), position)

    def valueFromText(self, text):
        return super().valueFromText(text.replace(".", ","))

    def textFromValue(self, value):
        text = number(value, 3).rstrip("0")
        return text + "0" if text.endswith(",") else text

    def wheelEvent(self, event):
        event.ignore()


class Curve(QWidget):
    """Rendimiento estimado según el recorrido por vuelta."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(170)
        self.result: Result | None = None

    def show_result(self, result: Result) -> None:
        self.result = result
        self.setAccessibleName("Curva de rendimiento según los centímetros por vuelta")
        self.update()

    def paintEvent(self, _event) -> None:
        if not self.result:
            return
        r, e = self.result, self.result.found
        area = QRectF(12, 26, self.width() - 24, self.height() - 60)
        top, bottom = max(e.mean), min(e.mean)
        height = max(top - bottom, 0.02)

        def place(x: float) -> QPointF:
            i = (x - e.xs[0]) / (e.xs[1] - e.xs[0])
            k = max(0, min(len(e.xs) - 2, int(i)))
            y = e.mean[k] + (e.mean[k + 1] - e.mean[k]) * (i - k)
            # A la derecha, más sensibilidad, es decir, menos recorrido.
            return QPointF(area.left() + area.width() * (x - e.xs[0]) / (e.xs[-1] - e.xs[0]),
                           area.top() + area.height() * (top - y) / height)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        left, right = place(e.low).x(), place(e.high).x()
        band = QColor(theme.ACCENT)
        band.setAlpha(34)
        painter.fillRect(QRectF(left, area.top() - 6, max(2, right - left), area.height() + 12), band)
        painter.setPen(QPen(QColor(theme.TEXT), 2))
        painter.drawPolyline(QPolygonF([place(x) for x in e.xs]))
        painter.setPen(QColor(theme.MUTED))
        base = self.height() - 22
        painter.drawText(QRectF(area.left(), base, 260, 20), Qt.AlignLeft,
                         f"Más lenta · {number(r.at(e.xs[0]), 0)} cm")
        painter.drawText(QRectF(area.right() - 260, base, 260, 20), Qt.AlignRight,
                         f"{number(r.at(e.xs[-1]), 0)} cm · Más rápida")
        marks = [(0.0, "La que usabas", theme.MUTED)]
        if e.change:
            marks.append((e.x, "Recomendada", theme.ACCENT))
        for x, text, color in marks:
            point = place(x)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(color))
            painter.drawEllipse(point, 6, 6)
            painter.setPen(QColor(color))
            start = max(area.left(), min(area.right() - 120, point.x() - 60))
            painter.drawText(QRectF(start, point.y() - 26, 120, 18), Qt.AlignCenter, text)


class AimPage(Page):
    title = "Puntería"

    def __init__(self, controller):
        super().__init__(controller)
        self.store = AimStore()
        self.window_ = None                  # pantalla de juego abierta
        self.mouse = None
        self.pending: Play | None = None     # prueba a medias
        self._pending_key = None
        self._result: Result | None = None
        self._result_key = None

        panel = Panel("Tu ajuste de ahora", "Es el punto de partida. Copia la sensibilidad tal como "
                                           "aparece en el juego.")
        self.games = Segmented()
        self.games.set_options((key, game.name) for key, game in GAMES.items())
        self.games.picked.connect(self._on_game)
        panel.box.addWidget(self.games)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        self.sens_label = label("")
        grid.addWidget(self.sens_label, 0, 0)
        self.sens = SensBox()
        self.sens.setMinimumWidth(110)
        self.sens.setAccessibleName("Sensibilidad en el juego")
        self.sens.valueChanged.connect(self._on_sens)
        grid.addWidget(self.sens, 0, 1)
        grid.addWidget(label("DPI del ratón"), 1, 0)
        self.dpi = spin(50, 100000, 800)
        self.dpi.setKeyboardTracking(False)
        self.dpi.setAccessibleName("DPI del ratón")
        self.dpi.valueChanged.connect(self._on_dpi)
        grid.addWidget(self.dpi, 1, 1)
        self.dpi_hint = label("", "muted")
        grid.addWidget(self.dpi_hint, 1, 2)
        grid.addWidget(label("Vuelta completa"), 2, 0)
        self.turn = label("")
        grid.addWidget(self.turn, 2, 1, 1, 2)
        grid.setColumnStretch(3, 1)
        panel.box.addLayout(grid)
        row = QHBoxLayout()
        row.addWidget(button("Comprobar giro…", self.check_turn))
        self.reset_turn = button("Quitar la corrección", self.clear_turn)
        row.addWidget(self.reset_turn)
        row.addWidget(label("Si aquí la mira va más lenta o más rápida que en el juego.",
                            "muted", wrap=True), 1)
        panel.box.addLayout(row)
        self.box.addWidget(panel)

        panel = Panel("Encontrar mi sensibilidad",
                      "Unos 10 minutos. Pruebas cinco sensibilidades mezcladas, sin saber cuál es cada "
                      "una, con dianas sueltas y seguimiento. Puedes descansar entre bloques.")
        row = QHBoxLayout()
        self.start = button("", self.start_test, "primary")
        row.addWidget(self.start)
        self.discard = button("Descartar y empezar otra", self.restart_test)
        row.addWidget(self.discard)
        row.addStretch(1)
        panel.box.addLayout(row)
        self.box.addWidget(panel)

        self.result_panel = Panel()
        self.headline = label("", "title", wrap=True)
        self.result_panel.box.addWidget(self.headline)
        self.detail = label("", "", wrap=True)
        self.result_panel.box.addWidget(self.detail)
        self.curve = Curve()
        self.result_panel.box.addWidget(self.curve)
        row = QHBoxLayout()
        self.use_sens = button("", self.apply_sens, "primary")
        row.addWidget(self.use_sens)
        self.use_dpi = button("", self.apply_dpi)
        row.addWidget(self.use_dpi)
        row.addStretch(1)
        row.addWidget(button("Borrar la última prueba…", self.delete_last))
        self.result_panel.box.addLayout(row)
        self.apply_hint = label("", "muted", wrap=True)
        self.result_panel.box.addWidget(self.apply_hint)
        self.box.addWidget(self.result_panel)

        panel = Panel("Entrenar", "Un minuto con tu sensibilidad de ahora. No cambia la recomendación.")
        row = QHBoxLayout()
        row.addWidget(button("Dianas", lambda: self.train("flick")))
        row.addWidget(button("Seguimiento", lambda: self.train("track")))
        row.addStretch(1)
        panel.box.addLayout(row)
        self.train_text = label("", "muted", wrap=True)
        self.train_text.hide()
        panel.box.addWidget(self.train_text)
        self.box.addWidget(panel)
        self.box.addStretch(1)

    # ---- ajuste ----

    def mouse_dpi(self) -> int:
        dpi = self.c.profile["dpi"]
        return dpi["levels"][dpi["active"]] if self.c.connected else self.store.dpi

    def _key(self) -> tuple:
        return self.store.game_id, self.store.scale, self.mouse_dpi()

    def _save(self) -> None:
        try:
            self.store.save()
        except OSError as error:
            log.error("No se pudo guardar aim.json: %s", error)
            self.c.message.emit("error", "No se ha podido guardar el resultado en el PC.")
        self.refresh()

    def _on_game(self, key: str) -> None:
        self.sens.clearFocus()
        self.store.game_id = key
        self._save()

    def _on_sens(self, value: float) -> None:
        if value != self.store.sens:
            self.store.sens = round(value, 3)
            self._save()

    def _on_dpi(self, value: int) -> None:
        if not self.c.connected and value != self.store.dpi:
            self.store.dpi = value
            self._save()

    def refresh(self) -> None:
        store, dpi = self.store, self.mouse_dpi()
        if self.window_ and self.c.connected and dpi != self._played_dpi:
            self.window_.finish("Se ha dejado a medias porque ha cambiado el DPI del ratón.")
            return
        self.games.set_value(store.game_id)
        self.sens_label.setText("Sensibilidad en el juego" + (" (%)" if store.game.unit else ""))
        if not self.sens.lineEdit().isModified() and self.sens.value() != store.sens:
            self.sens.blockSignals(True)
            self.sens.setValue(store.sens)
            self.sens.blockSignals(False)
        self.dpi.setEnabled(not self.c.connected)
        if not self.dpi.lineEdit().isModified() and self.dpi.value() != dpi:
            self.dpi.blockSignals(True)
            self.dpi.setValue(dpi)
            self.dpi.blockSignals(False)
        self.dpi_hint.setText("El nivel activo en MadHub" if self.c.connected
                              else "Escribe el de tu ratón: no se ha detectado ningún MadMouse")
        fixed = f", con la corrección medida ({number(store.factor * 100, 0)} %)" if store.factor != 1 else ""
        self.turn.setText(f"{number(store.cm(dpi))} cm de ratón{fixed}")
        self.reset_turn.setVisible(store.factor != 1)

        resuming = self.pending is not None and self._pending_key == self._key()
        self.start.setText(f"Continuar ({self.pending.place.lower()})" if resuming else "Empezar la prueba"
                           if not store.mine() else "Repetir la prueba")
        self.discard.setVisible(resuming)
        self._show_result(dpi)

    # ---- resultado ----

    def _show_result(self, dpi: int) -> None:
        store = self.store
        mine = store.mine()
        self.result_panel.setVisible(bool(mine))
        if not mine:
            return
        key = store.game_id, len(mine), mine[-1]["date"], mine[-1]["cm"]
        if key != self._result_key:
            self._result, self._result_key = store.result(), key
            self.curve.show_result(self._result)
        result, found = self._result, self._result.found
        self.new_sens = store.sens_for(result.cm, dpi)
        top = p.max_dpi(self.c.sensor)
        self.new_dpi = max(p.DPI_MIN, min(top, round(store.dpi_for(result.cm) / p.DPI_STEP) * p.DPI_STEP))
        sens = store.game.text(self.new_sens)
        same_sens = sens == store.game.text(store.sens)
        done = same_sens or (self.c.connected and self.new_dpi == dpi)

        margin = f"entre {number(result.at(found.high), 0)} y {number(result.at(found.low), 0)} cm"
        if found.change:
            self.headline.setText("Ya usas la recomendada" if done else f"Prueba con {sens} en {store.game.name}")
            text = (f"Son {number(result.cm)} cm por vuelta, y tu mejor valor está probablemente {margin}. "
                    f"Mejora esperada: cerca del {found.gain * 100:.0f} % sobre la que usabas en la prueba, con un "
                    f"{min(99, found.confidence * 100):.0f} % de probabilidad de que sea real.")
            if found.at_edge:
                text += (" Ha salido en el extremo de lo que has probado: úsala unos días y repite la "
                         "prueba, porque la mejor podría estar aún más allá.")
        else:
            self.headline.setText("Quédate como estás" if done else f"Vuelve a {sens} en {store.game.name}")
            text = (f"Ninguna sensibilidad ha sido claramente mejor que la de la prueba ({number(result.cm)} cm "
                    f"por vuelta). Tu mejor valor está probablemente {margin}.")
        tests = "una prueba. Repítela otro día para afinar más" if result.sessions == 1 else f"{result.sessions} pruebas"
        self.detail.setText(f"{text} Calculado con {tests}.")
        self.use_sens.setVisible(not done)
        self.use_sens.setText(f"Ya he puesto {sens} en el juego")
        self.use_dpi.setVisible(not done and self.c.connected)
        self.use_dpi.setText(f"Cambiar el ratón a {self.new_dpi} DPI")
        self.apply_hint.setVisible(not done)
        self.apply_hint.setText(
            "Haz solo una de las dos cosas. " * self.c.connected
            + "MadHub no toca el juego: el número lo cambias tú allí"
            + (", en los dos ejes." if store.game_id == "fortnite" else ".")
            + (" Cambiar el DPI evita entrar en los ajustes del juego, pero es menos exacto y también cambia "
               "la velocidad del cursor en Windows." * self.c.connected))

    def delete_last(self) -> None:
        last = self.store.mine()[-1]
        if confirm(self.window(), "Borrar la última prueba", f"Se borrará la prueba de {self.store.game.name} del "
                   f"{last['date']} y dejará de contar para la recomendación.", "Borrar"):
            self.store.sessions.remove(last)
            self._save()

    def apply_sens(self) -> None:
        self.store.sens = self.new_sens
        self.sens.lineEdit().setModified(False)
        self._save()

    def apply_dpi(self) -> None:
        before = self.mouse_dpi()
        self.c.set_dpi(self.c.profile["dpi"]["active"], self.new_dpi)
        self.apply_hint.setText(f"Antes tenías {before} DPI. Puedes volver a ponerlo en la página DPI.")
        self.apply_hint.show()

    # ---- jugar ----

    def start_test(self) -> None:
        if self.pending is None or self._pending_key != self._key():
            self.pending, self._pending_key = sensitivity_test(self.store.scale), self._key()
        self._open(self.pending, self._test_done)

    def restart_test(self) -> None:
        self.pending = None
        self.start_test()

    def _test_done(self, play: Play) -> None:
        self.pending = None
        self.store.add_session(play, self.store.cm(self._played_dpi))
        self._save()

    def train(self, kind: str) -> None:
        self._open(training(kind, self.store.scale), self._train_done)

    def _train_done(self, play: Play) -> None:
        (step, score), = play.results
        best = self.store.best[step.kind]
        points = round(score * 100)
        record = f"Nueva mejor marca: {points} puntos" if score > best else (
            f"{points} puntos; tu mejor marca es {round(best * 100)}")
        self.store.best[step.kind] = max(best, round(score, 4))
        self.train_text.setText(f"{play.title}: {play.last_summary}. {record}.")
        self.train_text.show()
        self._save()

    def check_turn(self) -> None:
        name = self.store.game.name
        box = QMessageBox(QMessageBox.NoIcon, "Comprobar giro", "", parent=self.window())
        box.setText(
            f"1. En {name}, sin apuntar, pon la mira sobre un punto fijo y marca dónde está el ratón.\n\n"
            "2. Gira hacia un lado, sin levantar el ratón, hasta volver a ese punto. Marca dónde queda.\n\n"
            "3. Vuelve aquí, pulsa Medir y haz el mismo recorrido entre las dos marcas.")
        measure = box.addButton("Medir", QMessageBox.AcceptRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is measure:
            self._open(TurnCheck(self.store.scale), self._turn_done)

    def _turn_done(self, check: TurnCheck) -> None:
        ratio = 360 / check.degrees
        measured = f"MadHub ha girado {check.degrees:.0f}° con el recorrido que en el juego son 360°."
        factor = self.store.factor * ratio
        if abs(ratio - 1) <= CLOSE_ENOUGH:
            QMessageBox.information(self.window(), "Comprobar giro", f"{measured} Coincide: no hace falta corregir nada.")
            return
        if not 0.5 <= factor <= 2:
            QMessageBox.warning(self.window(), "Comprobar giro", f"{measured} La diferencia es demasiado grande para "
                                "ser un pequeño desajuste. Revisa el juego, la sensibilidad y el DPI, y repítelo.")
            return
        box = QMessageBox(QMessageBox.Question, "Comprobar giro",
                          f"{measured} ¿Corrijo la diferencia? Si puedes, repite antes la medida para "
                          "asegurarte de que sale parecida.", parent=self.window())
        fix = box.addButton("Corregir", QMessageBox.AcceptRole)
        box.addButton("Dejarlo como está", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is fix:
            self.store.factor = round(factor, 4)
            self._save()

    def clear_turn(self) -> None:
        self.store.factor = 1.0
        self._save()

    def _open(self, play, done) -> None:
        if self.window_:
            return
        from .aim_window import AimWindow          # carga OpenGL solo cuando hace falta

        self.mouse = rawmouse.RawMouse(play.scale)
        if not self.mouse.begin():
            log.error("Entrada del ratón: %s", self.mouse.error)
            self.c.message.emit("error", "No se ha podido leer el movimiento del ratón.")
            return
        self._played_dpi = self.mouse_dpi()
        self.window_ = AimWindow(play, self.mouse, self.store.game.tan_v, rawmouse.confine)
        self.window_.closed.connect(lambda reason: self._closed(play, done, reason), Qt.QueuedConnection)
        # En el monitor principal, aunque MadHub esté en otro. Windows mira la posición, no solo la pantalla.
        main = QGuiApplication.primaryScreen()
        self.window_.setScreen(main)
        self.window_.setGeometry(main.geometry())
        self.window_.showFullScreen()
        self.window_.requestActivate()

    def _closed(self, play, done, reason: str) -> None:
        self.mouse.stop()
        window, self.window_ = self.window_, None
        window.hide()
        window.deleteLater()
        self.window().activateWindow()
        if reason:
            self.c.message.emit("error", reason)
        if play.stage == "done":
            # Fuera del aviso de la ventana: puede abrir un cuadro de diálogo.
            QTimer.singleShot(0, lambda: done(play))
        else:
            self.refresh()
