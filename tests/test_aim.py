import json
import math
import random

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from fake_keyboard import FakeKeyboard
from fake_mouse import FakeMouse
from madhub.aim import geometry as g
from madhub.aim.estimate import Row, estimate
from madhub.aim.play import (
    BLOCKS, COUNTDOWN, MULTIPLIERS, Play, Step, TurnCheck, sensitivity_test, training,
)
from madhub.aim.rawmouse import RawMouse
from madhub.aim.store import AimStore
from madhub.controller import Controller
from madhub.keyboard import Keyboard
from madhub.store import Store
from madhub.ui.window import MainWindow

WEIGHTS = {"flick": 0.65, "track": 0.35}


# ---- conversión ----

def test_known_turn():
    assert g.cm_per_360(650, 0.005555 * 8) == pytest.approx(31.66, abs=0.01)     # Fortnite al 8 %
    assert g.cm_per_360(800, 0.022) == pytest.approx(51.95, abs=0.01)            # CS2


def test_conversions_are_inverse():
    cm = g.cm_per_360(650, 0.07 * 0.4)
    assert g.sens_for(cm, 650, 0.07) == pytest.approx(0.4)
    assert g.dpi_for(cm, 0.07 * 0.4) == pytest.approx(650)


@pytest.mark.parametrize("yaw,pitch", [(0, 0), (25, 8), (-170, -40), (400, 60)])
def test_aiming_at_target_centers_it(yaw, pitch):
    camera = g.Camera(yaw, pitch, 1920, 1080, 0.75)
    assert camera.screen(camera.view(g.direction(yaw, pitch))) == pytest.approx((960, 540))


# ---- ejercicios ----

class Mouse(RawMouse):
    """RawMouse sin Windows."""

    def aim(self, yaw, pitch):
        self.yaw, self.pitch = yaw, pitch

    def press(self, now):
        self.clicks.append((now, self.yaw, self.pitch))


def run(play, mouse, now=0.0, stop=lambda play: False, skill=0.4):
    """Juega con buena puntería hasta terminar."""
    shot = now
    while play.stage != "done" and not stop(play):
        now += 0.02
        if play.stage == "wait":
            mouse.press(now)
        elif play.stage == "run":
            mouse.aim(*play.target[:2])
            if now - shot > skill and not play.tracking:
                mouse.press(now)
                shot = now
        play.tick(now)
    return now


def test_blind_test_is_balanced_and_repeats():
    play = sensitivity_test(0.05, seed=3)
    counted = [s for s in play.steps if s.block]
    for kind in ("flick", "track"):
        used = [s.multiplier for s in counted if s.kind == kind]
        assert sorted(used[:5]) == sorted(used[5:]) == sorted(MULTIPLIERS)
    assert {s.block for s in counted} == set(range(1, BLOCKS + 1))


def test_whole_test_with_changing_sensitivity():
    play, mouse = sensitivity_test(0.05, seed=1), Mouse(0)
    play.attach(mouse)
    scales = set()
    run(play, mouse, stop=lambda _: scales.add(round(mouse.scale / 0.05, 2)))
    assert scales == set(MULTIPLIERS)
    assert len(play.results) == 22 and all(score > 0 for _, score in play.results)


def test_leaving_repeats_only_the_current_exercise():
    play, mouse = sensitivity_test(0.05, seed=1), Mouse(0)
    play.attach(mouse)
    now = run(play, mouse, stop=lambda p: len(p.results) == 5 and p.stage == "run")
    play.suspend()
    assert play.stage == "wait" and len(play.results) == 5
    other = Mouse(0)
    play.attach(other)
    assert other.scale == pytest.approx(0.05 * play.step.multiplier)
    run(play, other, now)
    assert len(play.results) == 22


def test_idle_round_does_not_count():
    play, mouse = training("flick", 0.05, seed=1), Mouse(0)
    play.attach(mouse)
    mouse.press(0)
    for i in range(int((60 + COUNTDOWN + 1) * 20)):
        play.tick(i / 20)
    assert play.stage == "wait" and not play.results and "no cuenta" in play.hint()


def test_misses_and_slowness_lower_the_score():
    def score(skill, misses):
        play, mouse = Play([Step("flick", 20)], 0.05, "", seed=4), Mouse(0)
        play.attach(mouse)
        if misses:
            play.rng.choice = lambda options: options[0]
        end = run(play, mouse, stop=lambda p: p.stage == "run" and p.exercise.hits > 10, skill=skill)
        for _ in range(misses):
            mouse.clicks.append((end, 170, 0))
        play.tick(end)
        return play.exercise.score
    assert score(0.4, 0) > score(0.8, 0)
    assert score(0.4, 5) < score(0.4, 0)


def test_turn_check():
    check, mouse = TurnCheck(0.05), Mouse(0)
    check.attach(mouse)
    mouse.press(0)
    check.tick(0)
    mouse.press(0.1)                       # doble clic sin querer
    check.tick(0.1)
    assert check.stage == "run"
    mouse.feed(1, 6800, 40, False)
    mouse.press(1)
    check.tick(1)
    assert check.stage == "done" and check.degrees == pytest.approx(340)


# ---- estimación ----

def rows(best, curve=0.4, noise=0.06, sessions=1, seed=2):
    rng = random.Random(seed)
    out = []
    for n in range(sessions):
        order = rng.sample(MULTIPLIERS, 5) + rng.sample(MULTIPLIERS, 5)
        for i, m in enumerate(order):
            x = math.log(m)
            for kind, level in (("flick", 1), ("track", -0.6)):
                y = level - curve * (x - best) ** 2 + 0.05 * i / 9 + rng.gauss(0, noise)
                out.append(Row(x, kind, y, i / 9, (n, i), n))
    return out


@pytest.mark.parametrize("best", [-0.3, 0.3])
def test_finds_a_better_sensitivity(best):
    found = [estimate(rows(best, seed=s), WEIGHTS, 200) for s in range(8)]
    assert sum(e.change for e in found) >= 6
    assert all(e.x * best > 0 for e in found if e.change)
    assert sum(e.low <= best <= e.high for e in found) >= 6


def test_does_not_push_a_pointless_change():
    # Con 60 jugadores simulados cambia sin motivo a cerca del 2 %; si la curva es casi plana, al 10 %.
    found = [estimate(rows(0, 0.3, seed=s), WEIGHTS, 200) for s in range(20)]
    assert sum(e.change for e in found) <= 2


def test_one_bad_round_does_not_decide():
    data = rows(0.0, 0.3)
    data[4].y -= 1.5
    assert abs(estimate(data, WEIGHTS, 200).x) < 0.2


# ---- página ----

@pytest.fixture
def page(tmp_path):
    QApplication.instance() or QApplication([])
    window = MainWindow(Controller(Store(tmp_path / "config.json"), FakeMouse(pids=())),
                        Keyboard(FakeKeyboard()))
    window.show()
    found = next(x for x in window.pages if x.title == "Puntería")
    window.open_page(found)
    yield found
    window.close()


def connect(page, dpi=650):
    page.c.pid = 1
    page.c.profile["dpi"]["levels"][page.c.profile["dpi"]["active"]] = dpi
    page.c._submit = lambda parts: None
    page.refresh()


def add_session(page, best):
    """Una prueba en la que se rinde mejor con exp(best) veces la sensibilidad actual."""
    play = sensitivity_test(page.store.scale, seed=5)
    rng = random.Random(1)
    play.results = [(s, 3 * math.exp(-0.5 * (math.log(s.multiplier) - best) ** 2 + rng.gauss(0, 0.02)))
                    for s in play.steps]
    page._played_dpi = page.mouse_dpi()
    page._test_done(play)


def test_uses_the_dpi_of_the_mouse(page):
    assert page.dpi.isEnabled()
    connect(page)
    assert not page.dpi.isEnabled() and page.dpi.value() == 650
    assert page.turn.text().startswith("31,7 cm")


def test_sensitivity_accepts_comma_and_dot(page):
    for typed in ("7,4", "7.4"):
        page.sens.setValue(5)
        page.sens.lineEdit().setText(typed)
        page.sens.interpretText()
        assert page.sens.value() == 7.4
    assert AimStore().sens == 7.4


def test_result_applied_in_the_game(page):
    connect(page)
    add_session(page, -0.3)
    assert page.new_sens < 7 and "Prueba con" in page.headline.text()
    page.apply_sens()
    assert page.store.sens == page.new_sens == page.sens.value()
    assert page.headline.text() == "Ya usas la recomendada" and not page.use_sens.isVisibleTo(page)


def test_result_applied_with_the_dpi(page):
    connect(page)
    add_session(page, -0.3)
    wanted = page.new_dpi
    assert wanted < 650 and wanted % 50 == 0
    page.apply_dpi()
    assert page.mouse_dpi() == wanted and page.store.sens == 8
    assert "650" in page.apply_hint.text()


def test_no_change_when_there_is_no_gain(page):
    connect(page)
    add_session(page, 0.0)
    assert page.headline.text() == "Quédate como estás"


def test_results_survive_and_add_up(page):
    connect(page)
    for _ in range(8):
        add_session(page, 0.3)
    stored = AimStore()
    assert len(stored.sessions) == 6 and stored.result().sessions == 6
    page._on_game("cs2")
    assert not page.result_panel.isVisibleTo(page)


def test_last_test_can_be_deleted(page, monkeypatch):
    connect(page)
    add_session(page, 0.0)
    kept = page.headline.text()
    add_session(page, -0.4)
    monkeypatch.setattr("madhub.ui.aim_page.confirm", lambda *a: False)
    page.delete_last()
    assert len(page.store.sessions) == 2
    monkeypatch.setattr("madhub.ui.aim_page.confirm", lambda *a: True)
    page.delete_last()
    assert page.headline.text() == kept and len(AimStore().sessions) == 1
    page.delete_last()
    assert not page.result_panel.isVisibleTo(page) and AimStore().sessions == []


def test_damaged_file_is_set_aside(page):
    path = page.store.path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{", "utf-8")
    assert AimStore().sessions == []
    assert list(path.parent.glob("aim-dañado-*.json"))
    path.write_text(json.dumps({"game": "x", "games": [], "sessions": [{"runs": 3}, 4], "best": None}), "utf-8")
    assert AimStore().game_id == "fortnite"


def test_turn_correction(page, monkeypatch):
    connect(page)
    before = page.store.scale
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a: shown.append(a[2]))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: shown.append(a[2]))
    check = TurnCheck(before)
    check.degrees = 355
    page._turn_done(check)
    check.degrees = 90
    page._turn_done(check)
    assert "Coincide" in shown[0] and "demasiado grande" in shown[1] and page.store.factor == 1
    monkeypatch.setattr(QMessageBox, "exec", lambda self: None)
    monkeypatch.setattr(QMessageBox, "clickedButton", lambda self: self.buttons()[0]
                        if self.buttons()[0].text() == "Corregir" else self.buttons()[1])
    check.degrees = 300
    page._turn_done(check)
    assert page.store.scale == pytest.approx(before * 1.2, rel=1e-3)


def test_continue_only_with_the_same_settings(page):
    connect(page)
    opened = []
    page._open = lambda play, done: opened.append(play)
    page.start_test()
    page.refresh()
    assert page.start.text().startswith("Continuar")
    page.start_test()
    assert opened[0] is opened[1]
    page._on_sens(9.0)
    assert not page.start.text().startswith("Continuar")
    page.start_test()
    assert opened[2] is not opened[1]


def test_changing_dpi_stops_the_game(page):
    connect(page)
    reasons = []
    page._played_dpi = 650
    page.window_ = type("W", (), {"finish": lambda self, reason: reasons.append(reason)})()
    page.refresh()
    assert not reasons
    page.c.set_level(3)
    page.window_ = None
    assert reasons and "DPI" in reasons[0]
