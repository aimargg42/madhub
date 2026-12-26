import json

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from fake_keyboard import FakeKeyboard
from fake_mouse import FakeMouse
from madhub.controller import Controller
from madhub.keyboard import Keyboard
from madhub.store import Store, new_profile, to_web
from madhub.ui.capture import ComboDialog
from madhub.ui.tray import Tray
from madhub.ui.window import MainWindow


@pytest.fixture
def window(tmp_path):
    QApplication.instance() or QApplication([])
    # Sin arrancar el hilo: aquí solo se prueba la interfaz.
    w = MainWindow(Controller(Store(tmp_path / "config.json"), FakeMouse(pids=())), Keyboard(FakeKeyboard()))
    w.show()
    yield w
    w.macros_page.dirty = False
    w.close()


def page(window, title):
    found = next(x for x in window.pages if x.title == title)
    window.open_page(found)
    return found


def click(widget):
    QTest.mouseClick(widget, Qt.LeftButton)


def test_assign_combination(window):
    page(window, "Botones").select(4)
    dialog = ComboDialog(window, {"code": [16, 8, 0]})
    dialog.show()
    assert not dialog.accept_button.isEnabled()
    click(dialog.key)
    QTest.keyClick(dialog.key, Qt.Key_K)
    dialog.modifiers[0][0].setChecked(True)
    result = dialog.result_button()
    assert result == {"code": [112, 1, 14], "label": "K"}
    window.pages[0]._assign(result)
    assert window.pages[0].rows[4].text().endswith("Ctrl+K")


def test_function_search(window):
    buttons = page(window, "Botones")
    buttons.select(1)
    buttons.search.setText("volumen")
    texts = [b.text() for b in buttons.findChildren(type(buttons.rows[0]))]
    assert "Subir volumen" in texts


def test_record_and_save_macro(window):
    macros = page(window, "Macros")
    macros.new()
    macros.name.setText("Prueba")
    click(macros.record)
    QTest.keyClick(macros.pad, Qt.Key_Space)
    QTest.mouseClick(macros.pad, Qt.RightButton)
    QTest.keyPress(macros.pad, Qt.Key_A)          # se queda pulsada
    click(macros.record)
    events = [(e["type"], e["code"]) for e in macros.macro["events"]]
    assert events == [("down", 44), ("up", 44), ("down", 241), ("up", 241), ("down", 4), ("up", 4)]
    assert macros._rows() == [5]                  # se seguiría grabando al final
    click(macros.save)
    assert window.c.store.macros[0]["name"] == "Prueba" and not macros.dirty
    assert macros.list.currentItem().text() == "Prueba"


def test_macro_editing(window):
    macros = page(window, "Macros")
    macros.new()
    macros._insert(macros._press(240))
    macros._insert([{"type": "wheel", "value": -1, "delay": 0}])
    macros.table.selectRow(2)
    macros._move(-1)
    assert [e["type"] for e in macros.macro["events"]] == ["down", "wheel", "up"]
    macros.table.cellWidget(1, 0).setValue(120)
    assert macros.macro["events"][1]["delay"] == 120
    macros._remove()
    assert len(macros.macro["events"]) == 2


def test_dpi_typing_survives_a_refresh(window):
    dpi = page(window, "DPI")
    box = dpi.values[2]
    box.setFocus()
    box.selectAll()
    QTest.keyClicks(box, "123")
    window.c.changed.emit()
    assert box.text() == "123"
    QTest.keyClicks(box, "4")
    QTest.keyClick(box, Qt.Key_Return)
    assert window.c.profile["dpi"]["levels"][2] == 1200 and box.value() == 1200


def test_controls_follow_the_light_mode(window):
    light = page(window, "Iluminación")
    click(light.modes[2])
    assert light.direction_panel.isVisible() and not light.color_panel.isVisible()
    click(light.modes[0])
    assert not light.bright_panel.isVisible()


def test_import_web_file(window, tmp_path, monkeypatch):
    profile = new_profile("De la web")
    profile["dpi"]["levels"][0] = 450
    path = tmp_path / "web.json"
    path.write_text(json.dumps(to_web(profile, [])), "utf-8")
    window.import_file(path)
    assert window.c.profile["name"] == "De la web"
    assert window.profiles.currentText() == "De la web"
    assert window.c.profile["dpi"]["levels"][0] == 450
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: shown.append(a[2]))
    path.write_text("[]", "utf-8")
    window.import_file(path)
    path.write_text("nada", "utf-8")
    window.import_file(path)
    assert len(shown) == 2 and len(window.c.store.profiles) == 2


def test_tray_menu(window):
    tray = Tray(window.c, window.kb)
    titles = [a.text() for a in tray.menu.actions() if a.text()]
    assert titles == ["Abrir MadHub", "Ratón", "Nivel de DPI", "DPI del nivel 1", "Iluminación",
                      "Actualizar batería", "Teclado", "No detectado", "Salir"]
    tray.submenus["DPI del nivel 1"].actions()[2].trigger()
    assert window.c.profile["dpi"]["levels"][:3] == [1600, 800, 1600]
    tray.build_menu()
    tray.submenus["Fijo"].actions()[1].trigger()
    assert window.c.profile["light"]["color"] == "#ff0000"


def test_closing_hides_to_tray(window):
    hidden, quits = [], []
    window.hidden_to_tray.connect(lambda: hidden.append(1))
    window.quit_requested.connect(lambda: quits.append(1))
    window.close()
    assert hidden and not quits and not window.isVisible()
    window.bring_up()
    window.c.store.settings["close_to_tray"] = False
    window.close()
    assert quits
