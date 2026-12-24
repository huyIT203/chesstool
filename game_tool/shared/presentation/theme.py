from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

from game_tool.config import PROJECT_ROOT
from game_tool.shared.palette import (
    BUTTER_CREAM,
    CREAM_BORDER,
    CREAM_LIGHT,
    FOREST_GREEN,
    FOREST_HOVER,
    FOREST_INK,
    HOT_PINK,
    MUTED_GREEN,
    PINK_HOVER,
    PINK_LIGHT,
)

DROPDOWN_ICON = (PROJECT_ROOT / "assets" / "dropdown-chevron.svg").as_posix()

STYLE = f"""
QWidget {{
    background: {BUTTER_CREAM};
    color: {FOREST_GREEN};
    font-family: "Segoe UI";
    font-size: 13px;
}}
QLabel#title {{ color: {FOREST_GREEN}; font-size: 28px; font-weight: 700; }}
QLabel#section {{ color: {FOREST_GREEN}; font-size: 17px; font-weight: 600; padding-top: 9px; }}
QLabel#status {{ color: {FOREST_GREEN}; }}
QLabel#recordStatus {{ color: {MUTED_GREEN}; font-size: 12px; }}
QPushButton {{
    border: 1px solid {FOREST_GREEN};
    background: {FOREST_GREEN};
    color: {CREAM_LIGHT};
    border-radius: 12px;
    font-weight: 600;
    padding: 10px 14px;
}}
QPushButton:hover {{ background: {FOREST_HOVER}; border-color: {FOREST_HOVER}; }}
QPushButton:focus {{ border-color: {HOT_PINK}; }}
QPushButton:pressed {{ background: {FOREST_INK}; }}
QPushButton:disabled {{ color: {MUTED_GREEN}; background: {BUTTER_CREAM}; border-color: {CREAM_BORDER}; }}
QPushButton#menuPin:checked {{ border-bottom: 3px solid {HOT_PINK}; }}
QPushButton#primary {{ background: {HOT_PINK}; color: {FOREST_INK}; font-weight: 700; border: 1px solid {HOT_PINK}; }}
QPushButton#primary:hover {{ background: {PINK_HOVER}; border-color: {PINK_HOVER}; }}
QPushButton#primary:focus {{ border-color: {FOREST_INK}; }}
QPushButton#primary:pressed {{ background: {PINK_LIGHT}; }}
QPushButton#primary:disabled {{ background: {PINK_LIGHT}; color: {MUTED_GREEN}; border-color: {CREAM_BORDER}; }}
QToolButton#gameTile {{
    background: {FOREST_GREEN};
    color: {CREAM_LIGHT};
    border: 3px solid {CREAM_LIGHT};
    border-radius: 18px;
    font-size: 16px;
    font-weight: 600;
    padding: 12px;
}}
QToolButton#gameTile:hover, QToolButton#gameTile:focus {{ background: {FOREST_HOVER}; }}
QToolButton#gameTile:pressed {{ background: {FOREST_INK}; }}
QLabel#gameName {{ color: {FOREST_GREEN}; font-size: 16px; font-weight: 600; }}
QPushButton#recordActive {{ color: {FOREST_INK}; background: {HOT_PINK}; border-color: {HOT_PINK}; }}
QLineEdit, QTextEdit, QComboBox, QListWidget {{
    background: {CREAM_LIGHT};
    color: {FOREST_GREEN};
    border: 1px solid {CREAM_BORDER};
    border-radius: 6px;
    padding: 7px;
    selection-background-color: {HOT_PINK};
    selection-color: {FOREST_INK};
}}
QLineEdit:focus, QComboBox:focus, QTextEdit:focus {{ border-color: {HOT_PINK}; }}
QComboBox {{
    padding: 9px 42px 9px 14px;
    border-radius: 12px;
    font-weight: 600;
    combobox-popup: 0;
}}
QComboBox:hover {{ border-color: {FOREST_HOVER}; }}
QComboBox:focus, QComboBox:on {{ border-color: {HOT_PINK}; }}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: center right;
    width: 32px;
    margin: 4px;
    border: 0;
    border-radius: 8px;
    background: {BUTTER_CREAM};
}}
QComboBox::down-arrow {{ image: url("{DROPDOWN_ICON}"); width: 16px; height: 16px; }}
QComboBox::drop-down:on {{ background: {PINK_LIGHT}; }}
QComboBox QAbstractItemView {{
    border: 1px solid {CREAM_BORDER}; border-radius: 10px; padding: 4px; outline: 0;
    background: {CREAM_LIGHT}; color: {FOREST_GREEN};
    selection-background-color: {FOREST_GREEN}; selection-color: {CREAM_LIGHT};
}}
QComboBox QAbstractItemView::item {{ min-height: 28px; padding: 2px 8px; }}
QCheckBox {{ spacing: 7px; }}
QCheckBox:disabled {{ color: {MUTED_GREEN}; }}
QListWidget::item {{ padding: 8px; border-radius: 4px; }}
QListWidget::item:selected {{ background: {FOREST_GREEN}; color: {CREAM_LIGHT}; }}
QScrollArea {{ border: 0; }}
QScrollBar:vertical {{ background: {BUTTER_CREAM}; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {FOREST_HOVER}; border-radius: 5px; min-height: 22px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QToolTip {{ color: {CREAM_LIGHT}; background: {FOREST_GREEN}; border: 1px solid {FOREST_GREEN}; }}
"""


def apply_theme(application):
    application.setEffectEnabled(Qt.UIEffect.UI_AnimateCombo, False)
    application.setStyle("Fusion")
    palette = QPalette()
    for role, color in (
        (QPalette.ColorRole.Window, BUTTER_CREAM),
        (QPalette.ColorRole.WindowText, FOREST_GREEN),
        (QPalette.ColorRole.Base, CREAM_LIGHT),
        (QPalette.ColorRole.AlternateBase, BUTTER_CREAM),
        (QPalette.ColorRole.Text, FOREST_GREEN),
        (QPalette.ColorRole.Button, FOREST_GREEN),
        (QPalette.ColorRole.ButtonText, CREAM_LIGHT),
        (QPalette.ColorRole.Highlight, HOT_PINK),
        (QPalette.ColorRole.HighlightedText, FOREST_INK),
        (QPalette.ColorRole.PlaceholderText, MUTED_GREEN),
        (QPalette.ColorRole.ToolTipBase, FOREST_GREEN),
        (QPalette.ColorRole.ToolTipText, CREAM_LIGHT),
    ):
        palette.setColor(role, QColor(color))
    application.setPalette(palette)
    application.setStyleSheet(STYLE)
