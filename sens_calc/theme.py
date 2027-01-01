"""Black & Gold (Dark) and Ivory & Burnished Gold (Light) Qt6 theme for RSC."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6 import QtCore, QtGui, QtWidgets


@dataclass(frozen=True)
class ThemePalette:
    is_dark: bool
    bg: str
    sidebar_bg: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    border_strong: str
    fg: str
    fg_muted: str
    accent: str
    accent_hover: str
    accent_fg: str
    accent_soft: str
    accent_border: str
    secondary: str
    warning_bg: str
    warning_border: str
    warning_fg: str
    danger_fg: str
    danger_soft: str


DARK_THEME = ThemePalette(
    is_dark=True,
    bg="#08090c",
    sidebar_bg="#0c0d11",
    surface="#12141a",
    surface_alt="#191c24",
    surface_hover="#232631",
    border="#252832",
    border_strong="#443a24",
    fg="#f7f4ec",
    fg_muted="#9b9588",
    accent="#f5c451",
    accent_hover="#dfa926",
    accent_fg="#0b0a07",
    accent_soft="rgba(245, 196, 81, 0.13)",
    accent_border="rgba(245, 196, 81, 0.48)",
    secondary="#d4a024",
    warning_bg="rgba(245, 158, 11, 0.14)",
    warning_border="rgba(245, 158, 11, 0.45)",
    warning_fg="#fcd34d",
    danger_fg="#f87171",
    danger_soft="rgba(248, 113, 113, 0.14)",
)

LIGHT_THEME = ThemePalette(
    is_dark=False,
    bg="#f6f4ef",
    sidebar_bg="#ffffff",
    surface="#ffffff",
    surface_alt="#f3efe6",
    surface_hover="#ebe5d8",
    border="#dfd8c8",
    border_strong="#c6b793",
    fg="#12110e",
    fg_muted="#645e52",
    accent="#b8860b",
    accent_hover="#996d05",
    accent_fg="#ffffff",
    accent_soft="rgba(184, 134, 11, 0.11)",
    accent_border="rgba(184, 134, 11, 0.42)",
    secondary="#9a6f06",
    warning_bg="rgba(217, 119, 6, 0.12)",
    warning_border="rgba(217, 119, 6, 0.40)",
    warning_fg="#92400e",
    danger_fg="#dc2626",
    danger_soft="rgba(220, 38, 38, 0.10)",
)


def resolve_palette(mode: str, _app: QtWidgets.QApplication | None = None) -> ThemePalette:
    """Resolve active color palette (Dark Gold is the default)."""
    if mode == "light":
        return LIGHT_THEME
    return DARK_THEME


def build_stylesheet(t: ThemePalette) -> str:
    return f"""
    QMainWindow, QDialog {{
        background-color: {t.bg};
        color: {t.fg};
    }}
    QWidget {{
        color: {t.fg};
        font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif;
        font-size: 13px;
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    /* Left Sidebar Rail */
    QFrame#sidebarRail {{
        background-color: {t.sidebar_bg};
        border-right: 1px solid {t.border};
    }}
    QFrame#miniTelemetry {{
        background-color: {t.surface};
        border: 1px solid {t.border_strong};
        border-radius: 12px;
    }}
    QPushButton[role="sideTab"] {{
        background: transparent;
        border: 1px solid transparent;
        border-left: 3px solid transparent;
        border-radius: 9px;
        padding: 9px 12px;
        text-align: left;
        font-weight: 600;
        font-size: 13px;
        color: {t.fg_muted};
    }}
    QPushButton[role="sideTab"]:hover {{
        background-color: {t.surface_hover};
        color: {t.fg};
    }}
    QPushButton[role="sideTab"]:checked {{
        background-color: {t.accent_soft};
        border-left: 3px solid {t.accent};
        color: {t.accent};
        font-weight: 700;
    }}

    /* Update Available Highlight Button */
    QPushButton[updateReady="true"] {{
        background-color: {t.accent};
        border: 1px solid {t.accent};
        color: {t.accent_fg};
        border-radius: 10px;
        padding: 8px 12px;
        font-weight: 800;
        font-size: 12.5px;
    }}
    QPushButton[updateReady="true"]:hover {{
        background-color: {t.accent_hover};
        border-color: {t.accent_hover};
    }}

    /* Cards */
    QFrame[card="true"] {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 14px;
    }}
    QFrame[heroCard="true"] {{
        background-color: {t.surface};
        border: 1px solid {t.accent_border};
        border-top: 3px solid {t.accent};
        border-radius: 14px;
    }}
    QFrame[statTile="true"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 10px;
    }}
    QFrame[adsHighlight="true"] {{
        background-color: {t.accent_soft};
        border: 1px solid {t.accent_border};
        border-radius: 12px;
    }}
    QFrame[warningBanner="true"] {{
        background-color: {t.warning_bg};
        border: 1px solid {t.warning_border};
        border-radius: 10px;
    }}
    QFrame[noteBanner="true"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 10px;
    }}
    QFrame[rowItem="true"] {{
        background-color: {t.surface};
        border: 1px solid {t.border};
        border-radius: 10px;
    }}
    QFrame[rowItem="true"]:hover {{
        border-color: {t.border_strong};
    }}

    /* Typography helpers */
    QLabel[kicker="true"] {{
        font-size: 10.5px;
        font-weight: 800;
        letter-spacing: 0.9px;
        color: {t.fg_muted};
    }}
    QLabel[muted="true"] {{
        color: {t.fg_muted};
        font-size: 12px;
    }}
    QLabel[heroValue="true"] {{
        font-family: "Cascadia Mono", "JetBrains Mono", "Consolas", monospace;
        font-size: 38px;
        font-weight: 800;
        color: {t.accent};
    }}
    QLabel[monoBig="true"] {{
        font-family: "Cascadia Mono", "JetBrains Mono", "Consolas", monospace;
        font-size: 17px;
        font-weight: 700;
        color: {t.fg};
    }}
    QLabel[mono="true"] {{
        font-family: "Cascadia Mono", "JetBrains Mono", "Consolas", monospace;
        font-weight: 700;
    }}
    QLabel[badge="accent"] {{
        background-color: {t.accent_soft};
        color: {t.accent};
        border: 1px solid {t.accent_border};
        border-radius: 9px;
        padding: 2px 9px;
        font-size: 11px;
        font-weight: 700;
    }}
    QLabel[badge="route"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border_strong};
        color: {t.accent};
        border-radius: 10px;
        padding: 4px 10px;
        font-size: 11.5px;
        font-weight: 700;
    }}
    QLabel[badge="locked"] {{
        background-color: {t.warning_bg};
        color: {t.warning_fg};
        border-radius: 9px;
        padding: 2px 9px;
        font-size: 11px;
        font-weight: 700;
    }}
    QLabel[warningText="true"] {{
        color: {t.warning_fg};
        font-size: 12.5px;
    }}

    /* Buttons */
    QPushButton {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 8px;
        padding: 6px 12px;
        font-weight: 600;
        color: {t.fg};
    }}
    QPushButton:hover {{
        background-color: {t.surface_hover};
        border-color: {t.border_strong};
    }}
    QPushButton:pressed {{
        background-color: {t.border};
    }}
    QPushButton:disabled {{
        color: {t.fg_muted};
        opacity: 0.5;
    }}

    QPushButton[primary="true"] {{
        background-color: {t.accent};
        border: 1px solid {t.accent};
        color: {t.accent_fg};
        border-radius: 9px;
        padding: 7px 15px;
        font-weight: 800;
    }}
    QPushButton[primary="true"]:hover {{
        background-color: {t.accent_hover};
        border-color: {t.accent_hover};
    }}

    QPushButton[pill="true"] {{
        border-radius: 15px;
        padding: 5px 13px;
    }}

    QPushButton[chip="true"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 12px;
        padding: 3px 10px;
        font-size: 11.5px;
        font-weight: 600;
        color: {t.fg_muted};
    }}
    QPushButton[chip="true"]:hover {{
        background-color: {t.surface_hover};
        border-color: {t.border_strong};
        color: {t.fg};
    }}
    QPushButton[chip="true"]:checked, QPushButton[chipActive="true"] {{
        background-color: {t.accent};
        border-color: {t.accent};
        color: {t.accent_fg};
        font-weight: 700;
    }}

    QPushButton[flatIcon="true"] {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 6px;
    }}
    QPushButton[flatIcon="true"]:hover {{
        background-color: {t.surface_hover};
        border-color: {t.border};
    }}
    QPushButton[danger="true"] {{
        background: transparent;
        border: 1px solid transparent;
        border-radius: 8px;
        padding: 5px;
        color: {t.danger_fg};
    }}
    QPushButton[danger="true"]:hover {{
        background-color: {t.danger_soft};
    }}

    QPushButton[gamePicker="true"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 10px 13px;
        text-align: left;
    }}
    QPushButton[gamePicker="true"]:hover {{
        background-color: {t.surface_hover};
        border-color: {t.accent_border};
    }}

    QPushButton[swapBtn="true"] {{
        background-color: {t.surface};
        border: 1px solid {t.border_strong};
        border-radius: 21px;
        min-width: 42px;
        max-width: 42px;
        min-height: 42px;
        max-height: 42px;
        padding: 0px;
    }}
    QPushButton[swapBtn="true"]:hover {{
        background-color: {t.accent_soft};
        border-color: {t.accent};
    }}

    /* Segmented toggle group */
    QFrame[segmented="true"] {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 10px;
        padding: 2px;
    }}
    QPushButton[segBtn="true"] {{
        background: transparent;
        border: none;
        border-radius: 8px;
        padding: 5px 12px;
        font-size: 12.5px;
        font-weight: 600;
        color: {t.fg_muted};
    }}
    QPushButton[segBtn="true"]:hover {{
        color: {t.fg};
    }}
    QPushButton[segBtn="true"]:checked {{
        background-color: {t.accent};
        color: {t.accent_fg};
        font-weight: 800;
    }}

    /* Inputs & Progress */
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 8px;
        padding: 5px 9px;
        color: {t.fg};
        min-height: 22px;
    }}
    QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
        border-color: {t.accent};
    }}
    QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{
        color: {t.fg_muted};
        background-color: {t.surface_alt};
        border-color: {t.border};
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        background: transparent;
        border: none;
        width: 18px;
    }}
    QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
    QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {{
        background-color: {t.surface_hover};
        border-radius: 4px;
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
    }}
    QComboBox QAbstractItemView {{
        background-color: {t.surface};
        border: 1px solid {t.border_strong};
        selection-background-color: {t.accent};
        selection-color: {t.accent_fg};
        outline: none;
    }}

    QProgressBar {{
        background-color: {t.surface_alt};
        border: 1px solid {t.border};
        border-radius: 6px;
        height: 12px;
        text-align: center;
        color: {t.fg};
        font-size: 11px;
    }}
    QProgressBar::chunk {{
        background-color: {t.accent};
        border-radius: 5px;
    }}

    /* Toast Overlay */
    QFrame#toastBanner {{
        background-color: {t.accent};
        color: {t.accent_fg};
        border-radius: 18px;
        padding: 8px 18px;
    }}
    QLabel#toastLabel {{
        color: {t.accent_fg};
        font-weight: 800;
        font-size: 12.5px;
    }}

    /* Clean Scrollbars */
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {t.border_strong};
        border-radius: 4px;
        min-height: 28px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 8px;
    }}
    QScrollBar::handle:horizontal {{
        background: {t.border_strong};
        border-radius: 4px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0px;
    }}
    """


def apply_theme(app: QtWidgets.QApplication, mode: str) -> ThemePalette:
    """Apply Fusion style + QPalette + QSS stylesheet for dark/light/system mode."""
    app.setStyle("Fusion")
    theme = resolve_palette(mode, app)

    pal = QtGui.QPalette()
    pal.setColor(QtGui.QPalette.ColorRole.Window, QtGui.QColor(theme.bg))
    pal.setColor(QtGui.QPalette.ColorRole.WindowText, QtGui.QColor(theme.fg))
    pal.setColor(QtGui.QPalette.ColorRole.Base, QtGui.QColor(theme.surface_alt))
    pal.setColor(QtGui.QPalette.ColorRole.AlternateBase, QtGui.QColor(theme.surface))
    pal.setColor(QtGui.QPalette.ColorRole.Text, QtGui.QColor(theme.fg))
    pal.setColor(QtGui.QPalette.ColorRole.Button, QtGui.QColor(theme.surface_alt))
    pal.setColor(QtGui.QPalette.ColorRole.ButtonText, QtGui.QColor(theme.fg))
    pal.setColor(QtGui.QPalette.ColorRole.Highlight, QtGui.QColor(theme.accent))
    pal.setColor(QtGui.QPalette.ColorRole.HighlightedText, QtGui.QColor(theme.accent_fg))
    pal.setColor(QtGui.QPalette.ColorRole.PlaceholderText, QtGui.QColor(theme.fg_muted))
    app.setPalette(pal)
    app.setStyleSheet(build_stylesheet(theme))
    return theme
