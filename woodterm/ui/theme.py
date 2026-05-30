"""Dark theme palette and stylesheet for Wood Term.

The palette follows the offshore/survey-tool convention of a deep-navy dark UI.
Colors are exported as constants so the data view can reuse them for inline
syntax coloring (timestamps, hex bytes, NMEA checksum flags).
"""

from __future__ import annotations

# --- palette -------------------------------------------------------------
BG = "#1a1a2e"            # deep navy background
PANEL = "#16213e"         # panel / card background
ACCENT = "#0f3460"        # borders, selected tab
HIGHLIGHT = "#e94560"     # connect button, active indicators
TEXT = "#e0e0e0"          # primary text
TEXT_DIM = "#a0a0a0"      # secondary text
TIMESTAMP = "#4fc3f7"     # light cyan
NMEA_OK = "#66bb6a"       # checksum pass (green)
NMEA_FAIL = "#ef5350"     # checksum fail (red)
HEX = "#ce93d8"           # hex values (light purple)

STATUS_CONNECTED = "#66bb6a"
STATUS_DISCONNECTED = "#777777"
STATUS_ERROR = "#ef5350"

# Monospace font preference order.
MONO_FONTS = ["JetBrains Mono", "Consolas", "DejaVu Sans Mono", "Courier New", "monospace"]


def mono_font_family() -> str:
    """Return a CSS-style font-family list string for monospace text."""
    return ", ".join(f'"{f}"' if " " in f else f for f in MONO_FONTS)


def build_stylesheet() -> str:
    """Return the global Qt stylesheet for the dark theme."""
    mono = mono_font_family()
    return f"""
    QWidget {{
        background-color: {BG};
        color: {TEXT};
        font-size: 10pt;
    }}
    QMainWindow, QDialog {{
        background-color: {BG};
    }}
    QMenuBar {{
        background-color: {PANEL};
        color: {TEXT};
    }}
    QMenuBar::item:selected {{
        background-color: {ACCENT};
    }}
    QMenu {{
        background-color: {PANEL};
        color: {TEXT};
        border: 1px solid {ACCENT};
    }}
    QMenu::item:selected {{
        background-color: {ACCENT};
    }}
    QTabWidget::pane {{
        border: 1px solid {ACCENT};
        background-color: {BG};
    }}
    QTabBar::tab {{
        background-color: {PANEL};
        color: {TEXT_DIM};
        padding: 6px 14px;
        border: 1px solid {ACCENT};
        border-bottom: none;
        margin-right: 2px;
    }}
    QTabBar::tab:selected {{
        background-color: {ACCENT};
        color: {TEXT};
    }}
    QTabBar::tab:hover {{
        color: {TEXT};
    }}
    QGroupBox {{
        border: 1px solid {ACCENT};
        border-radius: 4px;
        margin-top: 8px;
        padding-top: 8px;
        background-color: {PANEL};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 10px;
        padding: 0 4px;
        color: {TEXT_DIM};
    }}
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {{
        background-color: {BG};
        color: {TEXT};
        border: 1px solid {ACCENT};
        border-radius: 3px;
        padding: 3px;
        selection-background-color: {ACCENT};
    }}
    QPlainTextEdit, QTextEdit {{
        font-family: {mono};
    }}
    QComboBox QAbstractItemView {{
        background-color: {PANEL};
        color: {TEXT};
        selection-background-color: {ACCENT};
    }}
    QPushButton {{
        background-color: {ACCENT};
        color: {TEXT};
        border: 1px solid {ACCENT};
        border-radius: 4px;
        padding: 5px 12px;
    }}
    QPushButton:hover {{
        background-color: #155080;
    }}
    QPushButton:disabled {{
        background-color: {PANEL};
        color: {TEXT_DIM};
    }}
    QPushButton[accent="true"] {{
        background-color: {HIGHLIGHT};
        border-color: {HIGHLIGHT};
        font-weight: bold;
    }}
    QPushButton[accent="true"]:hover {{
        background-color: #ff5c75;
    }}
    QPushButton:checked {{
        background-color: {HIGHLIGHT};
        border-color: {HIGHLIGHT};
    }}
    QLabel {{
        background: transparent;
    }}
    QCheckBox {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: {PANEL};
        width: 12px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {ACCENT};
        min-height: 24px;
        border-radius: 6px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QStatusBar {{
        background-color: {PANEL};
        color: {TEXT_DIM};
    }}
    """
