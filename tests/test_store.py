import json

import pytest

from madhub import keys
from madhub.store import ConfigError, Store, clean_profile, from_web, new_profile, to_web

MACRO = {"id": "abc", "name": "Combo", "mode": 2, "repeat": 3,
         "events": [{"type": "down", "code": 4, "delay": 0}, {"type": "up", "code": 4, "delay": 20}]}


def test_round_trip_through_web_format():
    profile = new_profile("Juego")
    profile["buttons"][3] = {"code": [keys.MACRO, 0x24, 3], "macro": "abc"}
    profile["dpi"].update(levels=[400, 850, 1200, 2000, 3000, 4000, 5000], active=3)
    profile["performance"].update(rate=20, lod=1, sleep=9, angle_snap=True, motion_sync=False)
    profile["light"].update(mode=2, brightness=2, speed=1, direction=1, color="#12ab34")
    data = json.loads(json.dumps(to_web(profile, [MACRO])))
    result, added, lost = from_web(data, [])
    result["id"] = profile["id"]
    assert (result, added, lost) == (profile, [MACRO], False)


def test_web_export_with_unknown_macro():
    data = {"id": "x", "name": "Web", "keys": {"button5": {"currentKey": {
        "code": ["0x90", "0x25", "0x01"], "macroId": "999"}}}}
    profile, _, lost = from_web(data, [])
    assert lost and profile["buttons"][4]["code"] == keys.DEFAULT_BUTTONS[4]


@pytest.mark.parametrize("bad", [[], {}, {"name": "x"}, None, {"keys": 3}])
def test_rejects_other_files(bad):
    with pytest.raises(ConfigError):
        from_web(bad, [])


def test_bad_values_fall_back():
    profile = clean_profile({
        "buttons": [{"code": [96, 0, 0]}] * 6,
        "dpi": {"levels": ["x", 10, 10 ** 9], "active": 99, "colors": ["rojo"]},
        "performance": {"rate": 3}, "light": {"mode": 42, "color": 5}}, [])
    assert profile["buttons"][0]["code"] == keys.LEFT_CLICK
    assert profile["dpi"]["levels"][:2] == [600, 200] and profile["dpi"]["active"] == 6
    assert profile["performance"]["rate"] == 1 and profile["light"]["mode"] == 1


def test_persistence_and_damaged_file(tmp_path):
    path = tmp_path / "config.json"
    store = Store(path)
    assert store.first_run
    store.profile["dpi"]["levels"][0] = 1250
    store.macros.append(MACRO)
    store.save()
    again = Store(path)
    assert not again.first_run
    assert again.profile["dpi"]["levels"][0] == 1250 and again.macros == [MACRO]

    path.write_text("{roto", "utf-8")
    assert Store(path).profile["dpi"]["levels"][0] == 600
    assert len(list(tmp_path.glob("config-dañado-*.json"))) == 1
