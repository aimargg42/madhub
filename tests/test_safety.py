"""MadHub no debe escribir en nada que no sea un MadMouse o un KatBoard."""

import sys
import time
from types import SimpleNamespace

import pytest

from fake_keyboard import FakeKeyboard
from fake_mouse import FakeMouse
from madhub import kb_protocol as k, protocol as p
from madhub.controller import Controller
from madhub.device import HidTransport
from madhub.keyboard import HidKeyboard, Keyboard
from madhub.store import Store
from madhub.ui.window import BLOCKED, MainWindow
from test_controller import app, make, wait  # noqa: F401


class FakeHid:
    """Sustituye a hidapi y anota qué se abre."""

    def __init__(self, devices):
        self.devices, self.opened = devices, []

    def enumerate(self, vid, pid):
        return [d for d in self.devices if (d["vendor_id"], d["product_id"]) == (vid, pid)]

    def device(self):
        return SimpleNamespace(open_path=self.opened.append)


def mouse(vid=p.VID, pid=p.PID_DONGLE, name="MadMouse"):
    return [{"vendor_id": vid, "product_id": pid, "product_string": name, "usage_page": page,
             "usage": 0, "path": path}
            for page, path in ((1, b"col01"), (0x0A, b"col04"), (0x0A, b"col05"))]


def keyboard(vid=k.VID, pid=k.PID, maker=k.MANUFACTURER, name=k.PRODUCT, page=k.USAGE_PAGE):
    return [{"vendor_id": vid, "product_id": pid, "manufacturer_string": maker,
             "product_string": name, "usage_page": page, "usage": k.USAGE, "path": b"kb"}]


@pytest.fixture
def plug(monkeypatch):
    def install(devices):
        fake = FakeHid(devices)
        monkeypatch.setitem(sys.modules, "hid", fake)
        return fake
    return install


@pytest.mark.parametrize("pid", [p.PID_USB, p.PID_DONGLE])
def test_madmouse_is_accepted(plug, pid):
    plug(mouse(pid=pid))
    transport = HidTransport()
    assert transport.connections() == [{"pid": pid, "input": b"col04", "config": b"col05"}]
    assert not transport.blocked


@pytest.mark.parametrize("name", ["Gaming Mouse", "", None])
def test_other_mouse_with_the_same_ids_is_blocked(plug, name):
    plug(mouse(name=name))
    transport = HidTransport()
    assert transport.connections() == [] and transport.blocked


def test_other_ids_are_not_even_looked_at(plug):
    plug(mouse(vid=0x046D) + mouse(pid=0x1234) + keyboard(vid=0x046D) + keyboard(pid=0x1234))
    transport, kb = HidTransport(), HidKeyboard()
    assert transport.connections() == [] and not transport.blocked
    assert kb.open() is None and not kb.blocked


def test_katboard_is_accepted(plug):
    hid = plug(keyboard())
    assert HidKeyboard().open() and hid.opened == [b"kb"]


@pytest.mark.parametrize("other", [{"maker": "Otra"}, {"name": "Otro"}, {"maker": None}])
def test_other_keyboard_with_the_same_ids_is_never_opened(plug, other):
    hid = plug(keyboard(**other))
    transport = HidKeyboard()
    assert transport.open() is None and transport.blocked and not hid.opened


@pytest.mark.parametrize("position, value", [(2, 99), (5, 77), (8, 200)])  # sondeo, luz, sensor
def test_nothing_is_written_if_the_telemetry_is_not_ours(make, position, value):
    fake = FakeMouse()
    fake.status[position] = value
    c = make(fake)
    wait(lambda: c.connected)
    c.set_dpi(0, 900)
    c.factory_reset()
    wait(lambda: not c._in_flight)
    time.sleep(0.3)
    assert fake.packets == [] and "dpi" in c.store.pending


def test_nothing_is_written_without_telemetry(make):
    fake = FakeMouse(telemetry=False)
    c = make(fake)
    wait(lambda: c.connected)
    c.set_dpi(0, 900)
    wait(lambda: not c._in_flight)
    assert fake.packets == []
    fake.telemetry = True
    wait(lambda: not c.store.pending)
    assert fake.functions() == [2, 2]


def test_replugging_checks_again(make):
    fake = FakeMouse()
    c = make(fake)
    wait(lambda: c.battery == 80)
    fake.pids = []
    wait(lambda: not c.connected)
    fake.status[8] = 200                    # vuelve otro dispositivo con los mismos números
    fake.pids = [p.PID_DONGLE]
    wait(lambda: c.connected)
    c.set_dpi(0, 900)
    wait(lambda: not c._in_flight)
    assert fake.packets == []


def test_keyboard_that_answers_as_another_model_gets_no_changes(app, monkeypatch):
    monkeypatch.setattr("madhub.keyboard.POLL", 0.02)
    monkeypatch.setattr("madhub.keyboard.REPLY", 0.02)
    fake = FakeKeyboard()
    real = fake.write

    def write(packet):
        real(packet)
        fake.replies[-1] = fake.replies[-1].replace(b"\xb8\x20", b"\xa1\x57")
        return 65

    fake.write = write
    kb = Keyboard(fake)
    kb.start()
    kb.assign(4, 5)
    wait(lambda: len(fake.sent) > 3)
    kb.stop()
    assert not kb.connected and {x[5] for x in fake.sent} == {k.OP_STATUS}


def test_window_says_it_is_blocked(app, tmp_path):
    c, kb = Controller(Store(tmp_path / "c.json"), FakeMouse(pids=())), Keyboard(FakeKeyboard())
    window = MainWindow(c, kb)
    c._on_event("blocked", True)
    kb._on_event("blocked", True)
    for section in (window.mouse_section, window.keyboard_section):
        assert BLOCKED in section.status.text() and "no le envía nada" in section.header.toolTip()
