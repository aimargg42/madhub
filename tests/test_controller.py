import time

import pytest
from PySide6.QtWidgets import QApplication

from fake_mouse import FakeMouse
from madhub import controller as module, keys, protocol as p
from madhub.controller import ALL_PARTS, Controller
from madhub.store import Store

EVENTS = [{"type": "down", "code": 4, "delay": 0}, {"type": "up", "code": 4, "delay": 20}]


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


def wait(condition, seconds=4):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        QApplication.processEvents()
        if condition():
            return
        time.sleep(0.005)
    raise AssertionError("no se cumplió la condición a tiempo")


@pytest.fixture
def make(app, tmp_path, monkeypatch):
    monkeypatch.setattr(module, "SETTLE", 0.05)
    monkeypatch.setattr(module, "RETRY_EVERY", 0.1)
    monkeypatch.setattr("madhub.device.SCAN_INTERVAL", 0.05)
    created = []

    def build(mouse):
        c = Controller(Store(tmp_path / "config.json"), mouse, pause=lambda s: time.sleep(s / 100))
        created.append(c)
        c.start()
        return c

    yield build
    for c in created:
        c.stop()


def test_connecting_reads_but_never_writes(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.battery == 80 and c.profile["performance"]["rate"] == 20)
    time.sleep(0.1)
    assert mouse.packets == []


def test_changing_one_dpi_keeps_the_others(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    c.set_dpi(4, 3333)
    wait(lambda: mouse.functions() == [2, 2] and not c.store.pending)
    expected = [600, 800, 1600, 2400, 3300, 6400, 26000]
    assert mouse.packets[0] == p.dpi_packet(expected, 0, "x", mouse.packets[0][2])
    c.set_dpi(0, 900)
    wait(lambda: len(mouse.packets) == 4 and not c.store.pending)
    expected[0] = 900
    assert mouse.packets[3] == p.dpi_packet(expected, 0, "y", mouse.packets[3][2])
    assert Store(c.store.path).profile["dpi"]["levels"] == expected


def test_change_made_on_the_mouse_is_shown(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    mouse.status[1] = 5
    wait(lambda: c.profile["dpi"]["active"] == 5)


def test_false_zero_battery_is_ignored(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.battery == 80)
    mouse.status[3] = 0
    c._last_status = 0
    wait(lambda: c._last_status > 0)
    assert c.battery == 80
    mouse.status[3] = 3
    wait(lambda: c.battery == 3)
    mouse.status[3] = 0
    wait(lambda: c.battery == 0)


def test_failed_changes_are_sent_later(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    mouse.answer = False
    c.update("performance", "lod", lod=1)
    wait(lambda: not c._in_flight.get("lod"))
    assert c.store.pending == ["lod"]
    mouse.answer = True
    wait(lambda: not c.store.pending)
    assert mouse.packets[-1][1] == 5 and mouse.packets[-1][5] == 1


def test_offline_changes_wait_for_the_mouse(make):
    mouse = FakeMouse(pids=())
    c = make(mouse)
    c.update("light", "light", mode=4)
    assert c.store.pending == ["light"]
    mouse.pids = [p.PID_USB]
    wait(lambda: mouse.functions() == [6] and not c.store.pending)
    assert c.profile["light"]["mode"] == 4


def test_macro_is_uploaded_with_its_button(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    macro = {"id": "m", "name": "M", "events": EVENTS, "mode": 2, "repeat": 3}
    c.save_macro(macro)
    assert c.set_button(4, c.macro_button(4, macro))
    wait(lambda: not c.store.pending)
    assert mouse.functions() == [1, 17, 16]
    assert mouse.packets[0][5 + 9:5 + 12] == bytes([144, 0x25, 3])  # «retroceder» va cuarto
    c.delete_macro("m")
    wait(lambda: not c.store.pending)
    assert c.profile["buttons"][4]["code"] == keys.DEFAULT_BUTTONS[4]
    assert mouse.functions() == [1, 17, 16, 1]


def test_last_left_click_cannot_be_removed(make):
    c = make(FakeMouse())
    assert not c.set_button(0, {"code": [96, 0, 0]})
    assert c.set_button(1, {"code": list(keys.LEFT_CLICK)})
    assert c.set_button(0, {"code": [96, 0, 0]})


def test_switching_profile_sends_everything(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    other = c.store.duplicate("Otro")
    c.activate_profile(other["id"])
    wait(lambda: not c.store.pending)
    assert sorted(set(mouse.functions())) == [1, 2, 3, 4, 5, 6, 7, 8]
    assert len(ALL_PARTS) == 8


def test_factory_reset_goes_first(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    c.factory_reset()
    wait(lambda: not c.store.pending)
    assert mouse.functions()[0] == 15
    assert c.profile["dpi"]["levels"][0] == 400


def test_answers_through_the_link_that_is_online(make):
    mouse = FakeMouse(pids=(p.PID_USB, p.PID_DONGLE))
    mouse.offline = (p.PID_USB,)
    c = make(mouse)
    wait(lambda: c.pid == p.PID_DONGLE)


def test_quick_changes_end_with_the_last_value(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    for minutes in range(1, 16):
        c.update("performance", "sleep", sleep=minutes)
        QApplication.processEvents()
        time.sleep(0.002)
    wait(lambda: not c.store.pending)
    assert mouse.packets[-1][5] == 15


def test_unplugging(make):
    mouse = FakeMouse()
    c = make(mouse)
    wait(lambda: c.connected)
    mouse.pids = []
    wait(lambda: not c.connected)
