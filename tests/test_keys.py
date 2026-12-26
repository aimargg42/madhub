import pytest

from madhub import keys


@pytest.mark.parametrize("scancode,virtual_key,expected", [
    # Valores que da Qt 6.8 en Windows
    (0xE048, 0x26, "↑"), (0xE04B, 0x25, "←"), (0xE053, 0x2E, "Supr"), (0xE01D, 0x11, "Ctrl der."),
    (0xE038, 0x12, "AltGr"), (0xE01C, 0x0D, "Num Intro"), (0x48, 0x68, "Num 8"), (0x1C, 0x0D, "Intro"),
    (0xE047, 0x24, "Inicio"), (0x45, 0x13, "Pausa"), (0x1E, 0x41, "A"),
])
def test_scancodes(scancode, virtual_key, expected):
    assert keys.HID_NAMES[keys.from_scancode(scancode, virtual_key)] == expected


def test_every_function_has_a_valid_code():
    for _, items in keys.FUNCTIONS:
        for name, code in items:
            assert len(code) == 3 and all(0 <= b <= 255 for b in code), name
