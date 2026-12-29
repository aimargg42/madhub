import json
import time

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from fake_keyboard import FakeKeyboard
from fake_mouse import FakeMouse
from madhub import kb_protocol as k, store as store_module
from madhub.controller import Controller
from madhub.keyboard import Keyboard
from madhub.store import Store
from madhub.ui.tray import Tray
from madhub.ui.window import MainWindow

# Lectura real de un KatBoard Neo tras ponerlo en rojo fijo con brillo máximo.
REAL = bytes.fromhex("aa55cc330e6403021a2cb8200009060004020000").ljust(64, b"\0")


def wait(condition, seconds=4):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        QTest.qWait(10)
    assert condition()


@pytest.fixture
def fake():
    return FakeKeyboard()


@pytest.fixture
def kb(fake, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr("madhub.keyboard.POLL", 0.05)
    keyboard = Keyboard(fake)
    keyboard.messages = []
    keyboard.message.connect(lambda *m: keyboard.messages.append(m))
    keyboard.start()
    yield keyboard
    keyboard.stop()


def test_packets_match_the_ones_the_keyboard_obeyed():
    blue_low = {"effect": 6, "brightness": 0, "speed": 2, "direction": 0, "color": 2}
    assert k.light_packet(blue_low)[1:12].hex() == "aa55cc3307060002000200"
    assert len(k.light_packet(blue_low)) == 65
    assert k.parse_status(REAL) == {"effect": 6, "color": 0, "brightness": 4, "speed": 2, "direction": 0}


def test_other_models_are_ignored():
    assert k.parse_status(REAL.replace(b"\xb8\x20", b"\xa1\x57")) is None
    assert k.parse_status(b"") is None


def test_reads_changes_and_confirms(kb, fake):
    wait(lambda: kb.light)
    assert kb.light["effect"] == k.FLOAT
    kb.set(effect=k.STATIC, color=2)
    wait(lambda: ("ok", "Luz del teclado cambiada") in kb.messages)
    assert fake.light == [6, 2, 1, 0, 0]
    fake.light = [0, 7, 3, 1, 0]            # cambio con Fn
    wait(lambda: kb.light["effect"] == 0)
    kb.toggle()
    wait(lambda: fake.light[2] == 0 and not kb._waiting)
    kb.toggle()
    wait(lambda: fake.light[2] == 3)


def test_only_queries_until_asked(kb, fake):
    wait(lambda: len(fake.sent) > 4)
    assert {x[5] for x in fake.sent} == {k.OP_STATUS}


def test_reports_a_change_that_did_not_happen(kb, fake):
    wait(lambda: kb.light)
    fake.stuck = True
    kb.set(effect=k.STATIC)
    wait(lambda: kb.messages[-1][0] == "error")
    assert kb.light["effect"] == k.FLOAT


def test_unplug_and_replug(kb, fake):
    wait(lambda: kb.connected)
    fake.present = False
    wait(lambda: not kb.connected)
    assert kb.light is None
    fake.present = True
    wait(lambda: kb.connected and kb.light)


def test_window_and_tray(kb, fake, tmp_path):
    wait(lambda: kb.light)
    window = MainWindow(Controller(Store(tmp_path / "c.json"), FakeMouse(pids=())), kb)
    window.show()
    page = window.pages[5]
    window.open_page(page)
    assert page.body.isVisible() and page.gradient.isVisible()
    assert not window.profile_bar.isVisible() and not window.banner.isVisible()
    QTest.mouseClick(page.effects[k.STATIC], Qt.LeftButton)
    wait(lambda: fake.light[0] == k.STATIC and not kb._waiting)
    assert page.colors.isVisible() and not page.speed_panel.isVisible()
    QTest.mouseClick(page.swatches[2], Qt.LeftButton)
    wait(lambda: fake.light[1] == 2)
    QTest.mouseClick(page.swatches[2], Qt.LeftButton)
    assert page.swatches[2].isChecked()
    tray = Tray(window.c, kb)
    tray.submenus["Color"].actions()[1].trigger()
    wait(lambda: fake.light[1] == 1 and not kb._waiting)
    fake.present = False
    wait(lambda: page.offline.isVisible())
    window.open_page(window.pages[0])
    assert window.profile_bar.isVisible()
    window.close()


def test_copies_madmouse_profiles_once(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert not store_module.import_from_madmouse()
    old = Store(tmp_path / "MadMouse" / "config.json")
    old.profile["name"] = "Mío"
    old.save()
    assert store_module.import_from_madmouse() and Store().profile["name"] == "Mío"
    old.profile["name"] = "Otro"
    old.save()
    assert not store_module.import_from_madmouse() and Store().profile["name"] == "Mío"
    assert json.loads(old.path.read_text("utf-8"))["profiles"][0]["name"] == "Otro"


def test_replug_is_noticed_soon_even_with_the_normal_poll(kb, fake, monkeypatch):
    wait(lambda: kb.connected)
    fake.present = False
    wait(lambda: not kb.connected)
    monkeypatch.setattr("madhub.keyboard.POLL", 60)
    fake.present = True
    start = time.monotonic()
    wait(lambda: kb.connected)
    assert time.monotonic() - start < 1.5


def test_insists_when_the_first_queries_get_no_answer(monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr("madhub.keyboard.REPLY", 0.05)
    monkeypatch.setattr("madhub.keyboard.SEARCH", 60)       # solo vale el primer intento
    fake = FakeKeyboard()
    answer = fake.write

    def write(packet):
        answer(packet)
        if len(fake.sent) < 3:
            fake.replies.clear()
        return 65

    fake.write = write
    keyboard = Keyboard(fake)
    keyboard.start()
    try:
        wait(lambda: keyboard.connected)
    finally:
        keyboard.stop()
