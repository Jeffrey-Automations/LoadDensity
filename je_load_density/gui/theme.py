"""Colours, type and control styles of the desktop window.

Orange is the load the user applies, blue is how the target answers. Red, green and amber only name
an outcome and always come with a word. The blues are one ordered ramp, checked for colour-blind
readers and for contrast on both chart surfaces.
"""

import os
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication, QWidget

THEMES = ("dark", "light", "system")
_FIGURE_FONTS = ("Bahnschrift", "DIN Alternate", "Barlow", "Roboto")
_BASE_POINTS = 10


@dataclass(frozen=True)
class Theme:
    """One set of colours by role."""

    plane: str
    surface: str
    field: str
    line: str
    grid: str
    ink: str
    muted: str
    load: str
    load_hover: str
    on_load: str
    answer: str
    p50: str
    p95: str
    p99: str
    good: str
    warning: str
    bad: str
    selection: str


DARK = Theme(plane="#1f2f36", surface="#17242a", field="#142025", line="#48606a", grid="#2b3d45", ink="#edf3f4",
             muted="#a9bbc1", load="#e76624", load_hover="#f27e42", on_load="#10191d", answer="#338ced",
             p50="#257de0", p95="#6aabf1", p99="#b6d5f8", good="#5fcf72", warning="#fbb315", bad="#ff8a84",
             selection="#35505c")
LIGHT = Theme(plane="#e9eff1", surface="#ffffff", field="#ffffff", line="#8199a2", grid="#dde5e8", ink="#14242b",
              muted="#4c626b", load="#ee6c2b", load_hover="#f98650", on_load="#10191d", answer="#257de0",
              p50="#84b9f3", p95="#338ced", p99="#0f4a96", good="#006c10", warning="#8a5a00", bad="#b3211f",
              selection="#cfe0e6")


def resolve_theme(name: str) -> Theme:
    """Return the colours for a theme name; ``system`` follows the desktop, and dark when it is unknown."""
    if name == "system":
        name = "light" if QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Light else "dark"
    return LIGHT if name == "light" else DARK


def _style(theme: Theme) -> str:
    return f"""
QWidget {{ background-color: {theme.plane}; color: {theme.ink}; }}
QLabel {{ background: transparent; }}
QLabel:disabled {{ color: {theme.muted}; }}
QLabel[role="heading"] {{ font-weight: 600; font-size: {_BASE_POINTS + 2}pt; }}
QLabel[role="figure"] {{ font-family: "{_figure_family()}"; font-size: 19pt; font-weight: 600; }}
QLabel[role="muted"] {{ color: {theme.muted}; }}
QLabel[role="problem"], QLabel[tone="bad"] {{ color: {theme.bad}; }}
QLabel[role="warning"] {{ color: {theme.warning}; }}
QLabel[tone="good"] {{ color: {theme.good}; }}
QLabel[tone="busy"] {{ color: {theme.load_hover if theme is DARK else theme.ink}; }}
QLineEdit, QSpinBox, QComboBox {{
    background-color: {theme.field}; color: {theme.ink}; border: 1px solid {theme.line}; border-radius: 4px;
    padding: 5px 8px; min-height: 20px; selection-background-color: {theme.selection}; selection-color: {theme.ink};
}}
QSpinBox {{ padding: 5px 2px; }}
QLineEdit:focus, QComboBox:focus {{ border: 2px solid {theme.answer}; padding: 4px 7px; }}
QSpinBox:focus {{ border: 2px solid {theme.answer}; padding: 4px 1px; }}
QComboBox::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow {{ image: none; }}
QLineEdit[invalid="true"] {{ border: 2px solid {theme.bad}; padding: 4px 7px; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {theme.muted}; background: {theme.plane}; }}
QComboBox QAbstractItemView, QMenu {{
    background: {theme.field}; color: {theme.ink}; border: 1px solid {theme.line};
    selection-background-color: {theme.selection}; selection-color: {theme.ink};
}}
QMenu::item {{ padding: 6px 24px 6px 28px; }}
QMenu::item:selected {{ background: {theme.selection}; }}
QMenu::item:disabled {{ color: {theme.muted}; padding-left: 12px; }}
QPushButton, QToolButton {{
    background: transparent; color: {theme.ink}; border: 1px solid {theme.line}; border-radius: 4px;
    padding: 6px 12px; min-height: 18px; text-transform: none; font-weight: 400;
}}
QPushButton:hover, QToolButton:hover {{ background: {theme.selection}; }}
QPushButton:focus, QToolButton:focus {{ border: 2px solid {theme.answer}; padding: 5px 11px; }}
QPushButton:disabled {{ color: {theme.muted}; border-color: {theme.grid}; }}
QPushButton:checked {{ background: {theme.selection}; font-weight: 600; }}
QPushButton[role="start"] {{
    background: {theme.load}; color: {theme.on_load}; border: 2px solid {theme.load}; font-weight: 600;
    font-size: {_BASE_POINTS + 1}pt; padding: 8px 16px;
}}
QPushButton[role="start"]:hover {{ background: {theme.load_hover}; border-color: {theme.load_hover}; }}
QPushButton[role="start"]:focus {{ border-color: {theme.ink}; padding: 8px 16px; }}
QPushButton[role="start"]:disabled {{ background: {theme.grid}; border-color: {theme.grid}; color: {theme.muted}; }}
QPushButton[role="stop"] {{ min-width: 64px; }}
QPushButton[role="stop"]:enabled {{ border: 2px solid {theme.bad}; font-weight: 600; padding: 5px 11px; }}
QToolButton::menu-indicator {{ image: none; }}
QTabWidget::pane {{ border: 0; border-top: 1px solid {theme.line}; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: transparent; color: {theme.muted}; padding: 8px 4px; margin-right: 20px; border: 0;
    border-bottom: 3px solid transparent; text-transform: none; min-width: 0; font-weight: 400;
}}
QTabBar::tab:hover {{ color: {theme.ink}; }}
QTabBar::tab:selected {{ color: {theme.ink}; border-bottom-color: {theme.ink}; }}
QTabBar::tab:focus {{ border-bottom-color: {theme.answer}; }}
QTableView, QPlainTextEdit {{
    background: {theme.surface}; alternate-background-color: {theme.surface}; color: {theme.ink}; border: 0;
    gridline-color: {theme.grid}; selection-background-color: {theme.selection}; selection-color: {theme.ink};
}}
QTableView:focus, QPlainTextEdit:focus {{ border: 2px solid {theme.answer}; }}
QTableView::item {{ padding: 4px 8px; border: 0; border-bottom: 1px solid {theme.grid}; }}
QHeaderView {{ background: {theme.surface}; }}
QHeaderView::section {{
    background: {theme.surface}; color: {theme.muted}; border: 0; border-bottom: 1px solid {theme.line};
    padding: 6px 8px; font-weight: 400; text-transform: none;
}}
QTableCornerButton::section {{ background: {theme.surface}; border: 0; }}
QScrollArea {{ border: 0; }}
QSplitter::handle {{ background: {theme.plane}; }}
QSplitter::handle:hover {{ background: {theme.line}; }}
QScrollBar {{ background: transparent; border: 0; width: 12px; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {theme.line}; border-radius: 4px; margin: 2px; min-height: 28px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {theme.field}; color: {theme.ink}; border: 1px solid {theme.line}; padding: 4px; }}
"""


def _palette(theme: Theme) -> QPalette:
    palette = QPalette()
    for role, color in ((QPalette.Window, theme.plane), (QPalette.Base, theme.field), (QPalette.Text, theme.ink),
                        (QPalette.WindowText, theme.ink), (QPalette.Button, theme.field),
                        (QPalette.ButtonText, theme.ink), (QPalette.Highlight, theme.selection),
                        (QPalette.HighlightedText, theme.ink), (QPalette.PlaceholderText, theme.muted)):
        palette.setColor(role, QColor(color))
    return palette


@lru_cache(maxsize=1)
def _base_family() -> str:
    """Use the desktop's own font, which fits its language; register one where Qt finds none."""
    if QFontDatabase.families():
        return QApplication.font().family()
    # Offscreen Qt may not scan the font directories of the operating system.
    candidates = (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeui.ttf",
                  Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/System/Library/Fonts/SFNS.ttf"))
    for path in candidates:
        if path.is_file():
            families = QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(path)))
            if families:
                return families[0]
    return "sans-serif"


def base_font() -> QFont:
    """Return the font of labels and controls."""
    return QFont(_base_family(), _BASE_POINTS)


@lru_cache(maxsize=1)
def _figure_family() -> str:
    """Use a DIN face for measured values, as on gauges, where the system has one."""
    known = set(QFontDatabase.families())
    return next((name for name in _FIGURE_FONTS if name in known), _base_family())


def apply_theme(widget: QWidget, theme: Theme) -> None:
    """Style a window or an embedded widget, whatever style the application around it uses."""
    font = base_font()
    widget.setPalette(_palette(theme))
    widget.setFont(font)
    widget.setStyleSheet(f'QWidget {{ font-family: "{font.family()}"; font-size: {_BASE_POINTS}pt; }}' + _style(theme))


def set_role(widget: QWidget, name: str, value: str) -> None:
    """Change a property the style sheet selects on, and restyle the widget."""
    if widget.property(name) != value:
        widget.setProperty(name, value)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def name_windows_taskbar_entry(name: str) -> None:
    """Give the window its own taskbar entry instead of the Python interpreter's."""
    if sys.platform == "win32":
        from ctypes import windll

        windll.shell32.SetCurrentProcessExplicitAppUserModelID(name)
