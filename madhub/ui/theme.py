"""Colores y hoja de estilos."""

BG = "#141416"
SIDE = "#0f0f11"
PANEL = "#1d1d21"
RAISED = "#29292f"
LINE = "#34343b"
TEXT = "#f2f2f4"
MUTED = "#a0a0aa"
ACCENT = "#feed00"
ON_ACCENT = "#17170a"
OK = "#4cc38a"
WARN = "#f0a63a"
BAD = "#ef5f5f"

STYLE = f"""
* {{ font-family: "Segoe UI", "DejaVu Sans"; font-size: 13px; color: {TEXT}; }}
QMainWindow, QDialog, QMessageBox, QInputDialog, QColorDialog {{ background: {BG}; }}
QLabel {{ background: transparent; }}
QToolTip {{ background: {RAISED}; border: 1px solid {LINE}; padding: 4px; }}
#side {{ background: {SIDE}; }}
#brand {{ font-size: 20px; font-weight: 700; padding: 4px 8px 14px 8px; }}
#title {{ font-size: 22px; font-weight: 600; }}
#device {{ background: {PANEL}; border: 1px solid {LINE}; border-radius: 12px; }}
#device[current="true"] {{ border-color: #7d7410; }}
QPushButton#deviceHeader {{ background: transparent; border: 1px solid transparent; border-radius: 12px; text-align: left; }}
QPushButton#deviceHeader:hover {{ background: {RAISED}; }}
QPushButton#deviceHeader:focus {{ border-color: {ACCENT}; }}
#deviceName {{ font-size: 20px; font-weight: 700; }}
#deviceStatus {{ font-size: 12px; color: {MUTED}; }}
#crumb {{ color: {ACCENT}; font-size: 13px; font-weight: 700; }}
#section {{ font-size: 14px; font-weight: 600; }}
#muted {{ color: {MUTED}; }}
#panel {{ background: {PANEL}; border-radius: 10px; }}
#banner {{ background: #2b2912; border: 1px solid #5d5710; border-radius: 10px; }}
#pad {{ background: {SIDE}; border: 2px dashed {BAD}; border-radius: 10px; }}
QScrollArea, #page, #clear {{ background: transparent; border: none; }}

QPushButton {{ background: {RAISED}; border: 1px solid {LINE}; border-radius: 7px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: #5a5a66; }}
QPushButton:pressed {{ background: #232328; }}
QPushButton:disabled {{ color: #6a6a73; background: {PANEL}; }}
QPushButton:focus, QToolButton:focus, QComboBox:focus, QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QListWidget:focus, QTableWidget:focus {{ border: 1px solid {ACCENT}; }}
QPushButton:checked, QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: {ON_ACCENT}; }}
QPushButton#primary:disabled {{ background: {PANEL}; border-color: {LINE}; color: #6a6a73; }}
QPushButton#danger {{ color: #ff9a9a; }}
QPushButton#danger:disabled {{ color: #6a6a73; }}
QPushButton#recording {{ background: {BAD}; border-color: {BAD}; color: #1d0808; }}
QPushButton#nav {{ background: transparent; border: 1px solid transparent; text-align: left; padding: 8px 12px; font-size: 14px; color: {MUTED}; }}
QPushButton#nav:hover {{ background: {RAISED}; color: {TEXT}; }}
QPushButton#nav:checked {{ background: {RAISED}; color: {ACCENT}; }}
QPushButton#nav:focus {{ border-color: {LINE}; }}
QPushButton#key {{ text-align: left; padding: 9px 12px; }}
QPushButton#key:checked {{ background: #34320f; border-color: {ACCENT}; color: {TEXT}; }}
QToolButton {{ background: {RAISED}; border: 1px solid {LINE}; border-radius: 7px; padding: 6px 10px; }}
QToolButton:hover {{ border-color: #5a5a66; }}
QToolButton::menu-indicator {{ image: none; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {SIDE}; border: 1px solid {LINE}; border-radius: 7px; padding: 6px 9px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT}; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width: 0; border: none; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView, QMenu {{ background: {PANEL}; border: 1px solid {LINE}; selection-background-color: {RAISED}; selection-color: {TEXT}; outline: 0; }}
QMenu {{ padding: 5px; }}
QMenu::item {{ padding: 7px 24px 7px 14px; border-radius: 5px; }}
QMenu::item:selected {{ background: {RAISED}; }}
QMenu::item:disabled {{ color: {MUTED}; }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 5px 8px; }}

QListWidget, QTableWidget {{ background: {SIDE}; border: 1px solid {LINE}; border-radius: 7px; outline: 0; gridline-color: transparent; }}
QListWidget::item {{ padding: 9px 10px; border-radius: 5px; }}
QListWidget::item:selected, QTableWidget::item:selected {{ background: {RAISED}; color: {TEXT}; }}
QTableWidget::item {{ padding: 4px 8px; }}
QHeaderView::section {{ background: {SIDE}; color: {MUTED}; border: none; border-bottom: 1px solid {LINE}; padding: 7px 8px; }}

QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {LINE}; }}
QSlider::sub-page:horizontal {{ height: 6px; border-radius: 3px; background: {ACCENT}; }}
QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -6px 0; border-radius: 9px; background: {TEXT}; }}
QSlider::handle:horizontal:focus {{ background: {ACCENT}; }}

QProgressBar {{ background: {LINE}; border: none; border-radius: 3px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {LINE}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
