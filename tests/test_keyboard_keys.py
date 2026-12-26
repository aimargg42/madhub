"""Color por tecla, teclas cambiadas, macros y sus páginas."""

import json
import threading
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fake_keyboard import FakeKeyboard
from fake_mouse import FakeMouse
from madhub import kb_layout as layout, kb_protocol as k
from madhub.controller import Controller
from madhub.kb_store import KeyboardStore
from madhub.keyboard import Keyboard
from madhub.macro_player import SCANCODES, KeyFilter, MacroEngine
from madhub.store import Store
from madhub.ui import fit
from madhub.ui.tray import Tray
from madhub.ui.window import MainWindow
from test_keyboard import wait

CAPS, UP, RIGHT = 57, 82, 79


class Output:
    def __init__(self):
        self.log = []

    def press(self, code, pressed):
        self.log.append((code, pressed))

    def wheel(self, value):
        self.log.append(("wheel", value))

    def move(self, dx, dy):
        self.log.append(("move", dx, dy))


class Hook:
    def __init__(self):
        self.codes, self.held = set(), False

    def start(self): pass
    def stop(self): pass
    def watch(self, codes): self.codes = set(codes)
    def is_held(self, _code): return self.held


def macro(mode=2, repeat=1, delay=0, macro_id="m"):
    return {"id": macro_id, "name": f"Macro {macro_id}", "mode": mode, "repeat": repeat, "events": [
        {"type": "down", "code": 4, "delay": 0}, {"type": "up", "code": 4, "delay": delay}]}


@pytest.fixture
def fake():
    return FakeKeyboard()


@pytest.fixture
def engine():
    engine = MacroEngine(Output(), Hook())
    yield engine
    engine.stop()


@pytest.fixture
def kb(fake, engine, monkeypatch, tmp_path):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr("madhub.keyboard.POLL", 0.05)
    keyboard = Keyboard(fake, KeyboardStore(tmp_path / "keyboard.json"), engine)
    keyboard.messages = []
    keyboard.message.connect(lambda *m: keyboard.messages.append(m))
    keyboard.start()
    yield keyboard
    keyboard.stop()


@pytest.fixture
def window(kb, tmp_path):
    w = MainWindow(Controller(Store(tmp_path / "c.json"), FakeMouse(pids=())), kb)
    w.show()
    yield w
    w.macros_page.dirty = w.kb_macros_page.dirty = False
    w.close()


def click(widget):
    QTest.mouseClick(widget, Qt.LeftButton)


def click_key(view, code):
    QTest.mouseClick(view, Qt.LeftButton, pos=view.center(code).toPoint())


# ---- distribución y guardado ----

def test_layout():
    assert len(layout.KEYS) == len(layout.BY_CODE) == 69
    leds = [key.led for key in layout.KEYS ]
    assert len(set(leds)) == len(leds)
    for row in range(5):
        keys = sorted((x for x in layout.KEYS if x.row == row), key=lambda x: x.x)
        assert keys[-1].x + keys[-1].width == layout.WIDTH
        assert all(a.x + a.width <= b.x for a, b in zip(keys, keys[1:]))
    # Lo que se vio en el teclado real.
    assert [layout.BY_CODE[c].led for c in (26, 4, 22, 7, 50, 41, 74, 100)] == [
        55, 59, 60, 61, 70, 15, 31, 104]


def test_store_survives_a_restart_and_bad_data(tmp_path):
    path = tmp_path / "k.json"
    store = KeyboardStore(path)
    store.macros = [macro()]
    store.colors, store.leds = {4: "#ff0000"}, {100: 77}
    store.keys, store.pending = {57: {"macro": "m"}, 41: {"code": 53}}, {57}
    store.save()
    again = KeyboardStore(path)
    for name in ("macros", "colors", "leds", "keys", "pending"):
        assert getattr(again, name) == getattr(store, name)
    raw = json.loads(path.read_text("utf-8"))
    raw.update(macros=[], colors={"4": "rojo", "x": 1, "999": "#ffffff"}, leds={"4": 500}, pending="no")
    path.write_text(json.dumps(raw), "utf-8")
    again = KeyboardStore(path)
    assert (again.colors, again.leds, again.pending, again.keys) == ({}, {}, set(), {41: {"code": 53}})
    path.write_text("{roto", "utf-8")
    assert KeyboardStore(path).keys == {} and (tmp_path / "keyboard-dañado.json").exists()


def test_a_macro_can_play_every_key_of_the_keyboard():
    assert {code for code in layout.BY_CODE if code != layout.FN} <= SCANCODES.keys()


# ---- colores ----

def test_packets_match_the_ones_tested_on_the_real_keyboard():
    assert k.custom_packet()[1:12].hex() == "aa55cc3307160402000000"
    packets = k.color_packets({0: "#010203", 18: "#0a0b0c", 107: "#ff0000"})
    assert [x[5] for x in packets] == [0x0B, 0xF6, 0xF7, 0xF8, 0xF9, 0xFA, 0xFB]
    assert packets[1][6:9].hex() == "010203" and packets[2][6:9].hex() == "0a0b0c"
    assert packets[6][57:60].hex() == "ff0000"
    assert k.remap_packet(57, 4)[5:9] == bytes([4, 1, 57, 4])


def test_painting_shows_then_saves(kb, fake):
    wait(lambda: kb.light)
    kb.paint([4], "#ff0000")
    kb.paint([22], "#00ff00")
    wait(lambda: kb.is_custom and not kb._waiting)
    assert fake.lit() == {59: "#ff0000", 60: "#00ff00"}
    wait(lambda: fake.saved is not None and not kb._waiting)
    assert kb.messages[-1][0] == "ok"
    kb.paint([4], None)
    wait(lambda: fake.lit() == {60: "#00ff00"})
    kb.toggle()
    wait(lambda: fake.light[2] == 0 and not kb._waiting)
    kb.toggle()
    wait(lambda: kb.is_custom and kb.is_on and not kb._waiting)
    kb.set(effect=k.STATIC)
    wait(lambda: fake.light[0] == k.STATIC and not kb._waiting)
    time.sleep(0.2)
    assert not kb.is_custom


def test_choosing_an_effect_cancels_a_pending_paint(kb, fake):
    wait(lambda: kb.light)
    kb.paint([4], "#ff0000")
    kb.set(effect=k.STATIC)
    QTest.qWait(1800)
    assert fake.light[0] == k.STATIC and fake.saved is None


# ---- teclas ----

def test_remap_and_restore(kb, fake):
    wait(lambda: kb.light)
    kb.assign(CAPS, 4)
    wait(lambda: not kb.store.pending)
    assert fake.keys == {CAPS: 4}
    kb.assign(41, 53)
    wait(lambda: not kb.store.pending)
    kb.reset_keys()
    wait(lambda: not kb.store.pending)
    assert fake.keys == {} and kb.store.keys == {}
    kb.assign(CAPS, CAPS)
    assert kb.store.keys == {}


def test_changes_made_unplugged_are_sent_later(kb, fake):
    wait(lambda: kb.light)
    fake.present = False
    wait(lambda: not kb.connected)
    kb.assign(CAPS, 4)
    kb.assign(41, 42)
    kb.assign(41, None)
    assert KeyboardStore(kb.store.path).pending == {CAPS, 41}
    fake.present = True
    wait(lambda: kb.connected and not kb.store.pending)
    assert fake.keys == {CAPS: 4}


# ---- macros ----

def played(engine):
    return engine._output.log


def test_macro_on_a_key(kb, fake, engine):
    wait(lambda: kb.light)
    kb.save_macro(macro(repeat=2))
    kb.assign_macro(CAPS, "m")
    wait(lambda: not kb.store.pending)
    assert fake.keys == {} and engine._hook.codes == {CAPS}
    engine.trigger(CAPS)
    wait(lambda: len(played(engine)) == 4)
    kb.save_macro(macro(repeat=1))          # al editarla, vale enseguida
    played(engine).clear()
    engine.trigger(CAPS)
    time.sleep(0.1)
    assert played(engine) == [(4, True), (4, False)]
    kb.delete_macro("m")
    wait(lambda: fake.keys == {})
    assert engine._hook.codes == set()


def test_media_keys_are_played_by_the_app(kb, fake, engine):
    wait(lambda: kb.light)
    kb.assign(UP, 4)
    wait(lambda: fake.keys == {UP: 4})
    kb.assign_media(UP, 0xB3)
    kb.assign_media(RIGHT, 0xAF)
    wait(lambda: fake.keys == {})           # el teclado vuelve a enviar la flecha
    assert engine._hook.codes == {UP, RIGHT}
    engine.trigger(UP)
    time.sleep(0.1)
    assert played(engine) == [(0x10B3, True), (0x10B3, False)]
    played(engine).clear()
    engine.trigger(RIGHT)                    # un toque: un paso de volumen
    time.sleep(0.25)
    assert played(engine) == [(0x10AF, True), (0x10AF, False)]
    engine._hook.held = True
    engine.trigger(RIGHT)
    time.sleep(0.6)
    engine._hook.held = False
    assert len(played(engine)) > 6
    assert KeyboardStore(kb.store.path).keys == kb.store.keys


def test_keys_of_older_versions_are_converted(tmp_path):
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"macros": [macro()], "keys": {
        "82": {"code": 127}, "80": {"media": 0xAE, "code": 106}, "57": {"code": 4},
        "76": {"macro": "m", "code": 104}, "41": {"macro": "borrada", "code": 105}}}))
    store = KeyboardStore(path)
    assert store.keys == {82: {"media": 0xAD}, 80: {"media": 0xAE}, 57: {"code": 4}, 76: {"macro": "m"}}
    assert store.pending == {82, 80, 76, 41}
    assert [store.target(x) for x in (82, 80, 76, 41, 57)] == [82, 80, 76, 41, 4]


def test_only_the_chosen_keys_are_taken():
    pressed = []
    keys = KeyFilter(pressed.append)
    keys.wanted = frozenset({UP, 230, 50})
    up, down, extended, injected = 0x80, 0, 1, 0x10
    assert not keys.swallow(0x41, 0x1E, down)                       # la A pasa
    assert not keys.swallow(0x68, 0x48, down)                       # el 8 numérico no es la flecha
    assert keys.swallow(0x26, 0x48, extended) and keys.swallow(0x26, 0x48, extended)
    assert pressed == [UP] and keys.held == {UP}
    assert not keys.swallow(0x26, 0x48, extended | injected)        # la que escribe una macro
    assert keys.swallow(0x26, 0x48, extended | up) and keys.held == set()
    assert keys.swallow(0xA2, 0x21D, down) and keys.swallow(0xA5, 0x38, extended)
    assert keys.swallow(0xDC, 0x2B, down) and pressed == [UP, 230, 50]
    keys.wanted = frozenset()
    assert keys.swallow(0xDC, 0x2B, up)                             # soltarla tampoco se ve
    assert not keys.swallow(0xDC, 0x2B, up) and not keys.swallow(0xA2, 0x1D, down)


def test_macro_modes(engine):
    engine.bind({CAPS: macro(mode=1), UP: macro(mode=4)})
    engine._hook.held = True
    engine.trigger(CAPS)
    time.sleep(0.1)
    engine._hook.held = False
    time.sleep(0.05)
    count = len(played(engine))
    assert count > 4 and count % 2 == 0
    time.sleep(0.05)
    assert len(played(engine)) == count
    engine.trigger(UP)
    time.sleep(0.05)
    engine.trigger(UP)
    time.sleep(0.05)
    count = len(played(engine))
    time.sleep(0.05)
    assert len(played(engine)) == count


def test_stopping_a_macro_releases_its_keys(engine):
    engine.bind({CAPS: macro(delay=5000)})
    engine.trigger(CAPS)
    time.sleep(0.05)
    assert played(engine) == [(4, True)]
    engine.stop()
    assert played(engine) == [(4, True), (4, False)]
    assert not [t for t in threading.enumerate() if t.name == "macro"]


# ---- ventana ----

def test_sections_fold_and_remember(window):
    section = window.keyboard_section
    assert section.body.isVisible()
    click(section.header)
    assert not section.body.isVisible() and window.mouse_section.body.isVisible()
    assert not Store(window.c.store.path).settings["open_keyboard"]
    window.open_page(window.keys_page)
    assert section.body.isVisible() and window.crumb.text() == "TECLADO"
    assert Store(window.c.store.path).settings["open_keyboard"]


def test_color_page(window, kb, fake):
    page = window.colors_page
    window.open_page(page)
    wait(lambda: page.refit.isVisible())
    assert not page.banner.isVisible()
    page._pick_color("#00ffff")
    click_key(page.view, 26)
    wait(lambda: fake.lit() == {55: "#00ffff"} and kb.is_custom)
    assert not page.state.isVisible()
    a, d = page.view.center(4).toPoint(), page.view.center(7).toPoint()
    QTest.mousePress(page.view, Qt.LeftButton, pos=a)
    for step in range(1, 11):
        QTest.mouseMove(page.view, a + (d - a) * step / 10)
    QTest.mouseRelease(page.view, Qt.LeftButton, pos=d)
    assert set(kb.store.colors) == {26, 4, 22, 7}
    click(page.undo)
    assert set(kb.store.colors) == {26}
    click(page.eraser)
    click_key(page.view, 26)
    assert kb.store.colors == {}
    page._all("#ff0000")
    assert len(kb.store.colors) == 69
    tray = Tray(window.c, kb)
    wait(lambda: kb.is_custom and not kb._waiting)
    tray.build_menu()
    assert "Brillo" not in tray.submenus and "Efecto" in tray.submenus
    light = window.keyboard_pages[0]
    window.open_page(light)
    assert light.custom.isChecked() and not light.bright_panel.isVisible()


def test_keys_page(window, kb, fake):
    page = window.keys_page
    window.open_page(page)
    wait(lambda: kb.light)
    click_key(page.view, CAPS)
    page._pick_group(1)
    click(page.options[4])
    wait(lambda: fake.keys == {CAPS: 4} and not kb.store.pending)
    assert page.view.marks == {CAPS: "A"} and page.options[4].isChecked()
    click(page.normal)
    wait(lambda: fake.keys == {})
    assert not page.normal.isVisible()
    click_key(page.view, layout.FN)
    assert not page.choices.isVisible()
    page.select(82)
    for group in range(7):
        page._pick_group(group)
    click(page.options[0xAD])
    wait(lambda: not kb.store.pending)
    assert page.options[0xAD].isChecked() and page.view.marks == {82: "Silenciar"}


def test_macro_page_to_key(window, kb, fake):
    wait(lambda: kb.light)
    page = window.kb_macros_page
    window.open_page(page)
    page.new()
    page._insert(page._press(5))
    page.save_macro()
    assert window.c.store.macros == [] and len(kb.store.macros) == 1
    window.open_page(window.keys_page)
    window.keys_page.select(76)
    window.keys_page._pick_group(0)
    click(window.keys_page.options[kb.store.macros[0]["id"]])
    wait(lambda: not kb.store.pending)
    assert window.keys_page.view.marks == {76: "Macro 1"}


def answer_like_a_person(dialog, fake, real):
    """Contesta con el color que tendría la tecla si su luz estuviera en ``real``."""
    wait(lambda: dialog.none.isEnabled())
    if dialog.step < fit.STEPS:
        assert len(fake.lit()) == layout.LED_COUNT          # ningún paso a oscuras
        color = fake.lit()[real[dialog.key]]
        click(dialog.colors[[c for _, c in fit.COLORS].index(color)])
    else:
        assert fake.lit() == {real[dialog.key]: "#ffffff"}
        click(dialog.yes)


def test_fit_asks_only_for_the_unknown_keys(window, kb, fake):
    wait(lambda: kb.light)
    before = list(fake.light)
    real = {41: 16, 74: 30, 100: 107}
    kb.store.leds = {4: 15, 22: 31, 7: 104}         # alguien les ha quitado su luz
    window.open_page(window.colors_page)
    assert window.colors_page.banner.isVisible()
    dialog = fit.FitDialog(window, kb)
    dialog.show()
    for _ in range(3 * (fit.STEPS + 1)):
        answer_like_a_person(dialog, fake, real)
    assert dialog.key is None and real.items() <= kb.store.leds.items() and kb.store.missing() == []
    wait(lambda: len(fake.lit()) == 69)
    dialog.accept()
    wait(lambda: fake.light == before and not kb._waiting)
    assert not window.colors_page.banner.isVisible()


def test_fit_one_key_from_the_drawing(window, kb, fake):
    """La luz de la A resulta ser la que se creía de la S: la S queda pendiente."""
    wait(lambda: kb.light)
    dialog = fit.FitDialog(window, kb)
    dialog.show()
    click_key(dialog.view, 4)
    for _ in range(fit.STEPS + 1):
        answer_like_a_person(dialog, fake, {4: 60})
    assert kb.store.led(4) == 60 and kb.store.led(22) is None and 22 in kb.store.missing()


def test_every_position_can_be_told_apart():
    steps = [fit.step_colors(i) for i in range(fit.STEPS)]
    assert len({tuple(s[led] for s in steps) for led in range(layout.LED_COUNT)}) == layout.LED_COUNT


def test_fit_wrong_answers_and_skipping(window, kb, fake):
    wait(lambda: kb.light)
    kb.store.leds = before = {4: 15, 22: 31, 7: 104}
    dialog = fit.FitDialog(window, kb)
    dialog.show()
    for _ in range(fit.STEPS):
        wait(lambda: dialog.none.isEnabled())
        click(dialog.colors[3])                             # 255 no existe
    assert dialog.key == 41 and dialog.step == 0 and "repetir" in dialog.text.text()
    for left in (74, 100, None):
        wait(lambda: dialog.none.isEnabled())
        click(dialog.none)
        assert dialog.key == left
    assert kb.store.leds == before


def test_fit_closes_if_unplugged(window, kb, fake):
    wait(lambda: kb.light)
    dialog = fit.FitDialog(window, kb)
    dialog.show()
    fake.present = False
    wait(lambda: not dialog.isVisible())
