"""Compara cada paquete con los que generó la web oficial (26-12-2026)."""

import pytest

from madhub import protocol as p

LEVELS = [600, 850, 1600, 2400, 3200, 6400, 26000]
COLORS = ["#ff007b", "#B6F500", "#00FEFC", "#E9FE00", "#B026FF", "#FF00FF", "#2323FF"]


def key(kind, code, delay):
    return {"type": kind, "code": code, "delay": delay}


EVENTS = [
    key("down", 11, 0), key("up", 11, 70), key("down", 225, 300), key("down", 30, 20),
    key("up", 30, 5000), key("up", 225, 15), key("down", 240, 50), key("up", 240, 50),
    {"type": "move", "axis": "x", "value": -5, "delay": 0},
    {"type": "move", "axis": "y", "value": 7, "delay": 0},
    {"type": "wheel", "value": -1, "delay": 33}, {"type": "wheel", "value": 1, "delay": 44},
    key("down", 244, 9), key("up", 244, 10),
]


def test_buttons():
    codes = [[16, 1, 0], [112, 3, 14], [128, 233, 0], [144, 36, 3], [48, 30, 5], [144, 22, 0]]
    assert p.buttons_packet(codes, 2).hex() == \
        "06010201ac10010070030e80e900301e05902403901600ffffffffffffffffff"


@pytest.mark.parametrize("axis,seq,expected", [
    ("x", 0x11, "06021102c1027f0b0010001f002f003f007f000702ffffffffffffffffffffff"),
    ("y", 0x12, "06021212d2027f0b0010001f002f003f007f000702ffffffffffffffffffffff"),
])
def test_dpi(axis, seq, expected):
    assert p.dpi_packet(LEVELS, 2, axis, seq).hex() == expected


@pytest.mark.parametrize("packet,expected", [
    (p.colors_packet(COLORS, 0x13), "0603130117ff007bb6f50000fefce9fe00b026ffff00ff2323ff4ecdc4ffffff"),
    (p.rate_packet(20, 0x14), "0604140133140000000000000000000000000000000000000000000000000000"),
    (p.lod_packet(1, 0x16), "060516010901ffffffffffffffffffffffffffffffffffffffffffffffffffff"),
    (p.sleep_packet(7, 0x17), "0607170115070100ffffffffffffffffffffffffffffffffffffffffffffffff"),
    (p.sensor_packet(True, False, True, 0x18), "0608180111010001ffffffffffffffffffffffffffffffffffffffffffffffff"),
    (p.light_packet(2, "#12AB34", 3, 2, 1, 0x19), "0606190137ff02320112ab34ffffffffffffffffffffffffffffffffffffffff"),
    (p.light_packet(1, "#FEED00", 4, 3, 0, 0x1b), "06061b013fff014000feed00ffffffffffffffffffffffffffffffffffffffff"),
    (p.reset_packet(0x1a), "060f1a0115ffffffffffffffffffffffffffffffffffffffffffffffffffffff"),
    (p.macro_erase_packet(4), "061104011bff0000000000000000000000000000000000000000000000000000"),
])
def test_other_commands(packet, expected):
    assert packet.hex() == expected


def test_macro():
    # La espera de 33 ms sigue a un movimiento y la web la pierde.
    events = [dict(e) for e in EVENTS]
    events[10]["delay"] = 0
    seqs = iter([6, 8])
    # La web añade un byte 00 de relleno que no cabe en el informe de 32 bytes.
    assert [x.hex() + "00" for x in p.macro_packets(4, events, lambda: next(seqs))] == [
        "06100602fc1a0430460bb12c0b2014023fff1eb00f1ea032021032019000014000",
        "0610081257120400fb500007602cff600901100a10900010000000000000000000",
    ]


def test_wait_after_move_is_kept():
    data = p.encode_macro(EVENTS)
    assert bytes([0x50, 0, 7, 0, 33, 0]) in data


def test_macro_size_limit():
    events = [key("down", 4, 1), key("up", 4, 1)]
    assert p.macro_fits(events * 62)
    assert not p.macro_fits(events * 63)


@pytest.mark.parametrize("packet", [
    p.macro_packets(1, [key("down", 4, 1)] * 125, lambda: 255)[-1], p.dpi_packet(LEVELS, 0, "x", 9)])
def test_packets_are_32_bytes(packet):
    assert len(packet) == 32


def test_status():
    status = p.parse_status(bytes.fromhex("040101141e0001000895" + "00" * 22))
    assert status == {"online": True, "level": 1, "rate": 20, "battery": 30, "charging": False,
                      "full": False, "light_mode": 1, "max_rate": 8, "sensor": 149}
    assert p.RATES[status["rate"]] == 8000
    assert p.parse_status(b"\x05\x01") is None
