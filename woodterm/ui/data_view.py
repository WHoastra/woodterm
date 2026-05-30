"""Scrollable data display with ASCII / HEX / Mixed modes and NMEA flagging.

Rendering uses a ``QPlainTextEdit`` with ``appendHtml`` for inexpensive colored
output and ``setMaximumBlockCount`` for an automatic rolling buffer. Incoming
bytes are timestamped by the transport thread; this widget only renders, on the
GUI thread.
"""

from __future__ import annotations

import html
from datetime import datetime
from enum import Enum
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QFont
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..parsers import nmea
from ..parsers.hex_format import bytes_to_hex_display
from . import theme

MAX_BLOCKS = 50000  # rolling buffer line cap

# Qt represents line breaks within a selection as U+2029 (paragraph separator).
_PARA_SEP = " "

_CTRL_NAMES = {
    0: "NUL", 1: "SOH", 2: "STX", 3: "ETX", 4: "EOT", 5: "ENQ", 6: "ACK",
    7: "BEL", 8: "BS", 9: "TAB", 10: "LF", 11: "VT", 12: "FF", 13: "CR",
    14: "SO", 15: "SI", 16: "DLE", 17: "DC1", 18: "DC2", 19: "DC3", 20: "DC4",
    21: "NAK", 22: "SYN", 23: "ETB", 24: "CAN", 25: "EM", 26: "SUB", 27: "ESC",
    28: "FS", 29: "GS", 30: "RS", 31: "US", 127: "DEL",
}

_DELIMS = {
    "CR": b"\r",
    "LF": b"\n",
    "CRLF": b"\r\n",
}


class DisplayMode(str, Enum):
    ASCII = "ASCII"
    HEX = "HEX"
    MIXED = "Mixed"


class DataView(QWidget):
    """Main received-data display for a session."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._display_mode = DisplayMode.ASCII
        self._line_mode = True          # True = break on delimiter, False = raw stream
        self._delimiter = "CRLF"
        self._autoscroll = True
        self._paused = False

        self._partial = b""             # incomplete line buffer (line mode)
        self._pending: List[Tuple[bytes, datetime]] = []  # buffered while paused

        self._build_ui()

    # --- UI construction --------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)

        # Display-mode toggle buttons (exclusive).
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        for mode in (DisplayMode.ASCII, DisplayMode.HEX, DisplayMode.MIXED):
            btn = QPushButton(mode.value)
            btn.setCheckable(True)
            btn.setChecked(mode is DisplayMode.ASCII)
            btn.clicked.connect(lambda _=False, m=mode: self._set_display_mode(m))
            self._mode_group.addButton(btn)
            toolbar.addWidget(btn)

        toolbar.addSpacing(12)

        self._line_btn = QPushButton("Line")
        self._line_btn.setCheckable(True)
        self._line_btn.setChecked(True)
        self._line_btn.clicked.connect(self._toggle_line_mode)
        toolbar.addWidget(self._line_btn)

        toolbar.addWidget(QLabel("Delim:"))
        self._delim_combo = QComboBox()
        self._delim_combo.addItems(["CR", "LF", "CRLF"])
        self._delim_combo.setCurrentText("CRLF")
        self._delim_combo.currentTextChanged.connect(self._set_delimiter)
        toolbar.addWidget(self._delim_combo)

        toolbar.addStretch(1)

        self._autoscroll_chk = QCheckBox("Auto-scroll")
        self._autoscroll_chk.setChecked(True)
        self._autoscroll_chk.toggled.connect(self._set_autoscroll)
        toolbar.addWidget(self._autoscroll_chk)

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.toggled.connect(self._toggle_pause)
        toolbar.addWidget(self._pause_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(clear_btn)

        layout.addLayout(toolbar)

        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(MAX_BLOCKS)
        self.text.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.text.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.text.customContextMenuRequested.connect(self._show_context_menu)
        font = QFont("Consolas")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(10)
        self.text.setFont(font)
        layout.addWidget(self.text, 1)

    # --- public API -------------------------------------------------------
    def append_data(self, data: bytes, perf_ts: float, wall_dt: datetime) -> None:
        """Render an incoming chunk (called on the GUI thread).

        ``perf_ts`` is accepted for symmetry/future latency display; rendering
        uses the wall-clock timestamp captured at receipt.
        """
        if self._paused:
            self._pending.append((data, wall_dt))
            return
        self._render(data, wall_dt)

    def clear(self) -> None:
        self.text.clear()
        self._partial = b""

    def set_font_point_size(self, size: int) -> None:
        font = self.text.font()
        font.setPointSize(size)
        self.text.setFont(font)

    def get_config(self) -> dict:
        return {
            "display": self._display_mode.value,
            "line_mode": self._line_mode,
            "delim": self._delimiter,
            "autoscroll": self._autoscroll,
        }

    def apply_config(self, cfg: dict) -> None:
        disp = cfg.get("display", "ASCII")
        for btn in self._mode_group.buttons():
            if btn.text() == disp:
                btn.setChecked(True)
                try:
                    self._set_display_mode(DisplayMode(disp))
                except ValueError:
                    pass
                break
        line_mode = bool(cfg.get("line_mode", True))
        self._line_btn.setChecked(line_mode)
        self._toggle_line_mode(line_mode)  # setChecked alone doesn't emit clicked
        self._delim_combo.setCurrentText(cfg.get("delim", "CRLF"))
        self._autoscroll_chk.setChecked(bool(cfg.get("autoscroll", True)))

    # --- toolbar slots ----------------------------------------------------
    def _set_display_mode(self, mode: DisplayMode) -> None:
        self._display_mode = mode

    def _toggle_line_mode(self, checked: bool) -> None:
        self._line_mode = checked
        self._line_btn.setText("Line" if checked else "Raw")
        self._delim_combo.setEnabled(checked)
        # Flush any partial line so we don't lose buffered bytes on switch.
        if self._partial:
            self._emit_line(self._partial, datetime.now())
            self._partial = b""

    def _set_delimiter(self, name: str) -> None:
        self._delimiter = name

    def _set_autoscroll(self, on: bool) -> None:
        self._autoscroll = on
        if on:
            sb = self.text.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _toggle_pause(self, paused: bool) -> None:
        self._paused = paused
        self._pause_btn.setText("Resume" if paused else "Pause")
        if not paused and self._pending:
            pending, self._pending = self._pending, []
            for data, wall_dt in pending:
                self._render(data, wall_dt)

    # --- rendering --------------------------------------------------------
    def _render(self, data: bytes, wall_dt: datetime) -> None:
        if not self._line_mode:
            self._emit_line(data, wall_dt, raw=True)
            return

        delim = _DELIMS.get(self._delimiter, b"\r\n")
        self._partial += data
        parts = self._partial.split(delim)
        self._partial = parts.pop()  # trailing remainder (possibly empty)
        for line in parts:
            self._emit_line(line, wall_dt)

    def _emit_line(self, line: bytes, wall_dt: datetime, raw: bool = False) -> None:
        # Strip stray CR/LF left over from delimiter splitting.
        clean = line.rstrip(b"\r\n") if not raw else line
        ts = self._timestamp_html(wall_dt)

        nmea_html = ""
        if self._line_mode:
            # Tolerate a leading "[src:port] " tag (UDP source prefix) before
            # the sentence so NMEA flagging still works on tagged datagrams.
            candidate = clean
            if candidate[:1] == b"[" and b"] " in candidate:
                candidate = candidate.split(b"] ", 1)[1]
            if candidate[:1] in (b"$", b"!"):
                nmea_html = self._nmea_html(candidate)

        if self._display_mode is DisplayMode.MIXED:
            mixed_lines = self._mixed_html_lines(clean)
            if not mixed_lines:
                self._append_html_lines([ts + nmea_html])
                return
            first = ts + mixed_lines[0] + nmea_html
            rest = ["&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;" + ml for ml in mixed_lines[1:]]
            self._append_html_lines([first] + rest)
        elif self._display_mode is DisplayMode.HEX:
            payload = self._hex_html(clean)
            self._append_html_lines([ts + payload + nmea_html])
        else:  # ASCII
            payload = self._ascii_html(clean)
            self._append_html_lines([ts + payload + nmea_html])

    def _append_html_lines(self, html_lines: List[str]) -> None:
        sb = self.text.verticalScrollBar()
        prev = sb.value()
        for h in html_lines:
            self.text.appendHtml(h)
        if self._autoscroll:
            sb.setValue(sb.maximum())
        else:
            sb.setValue(prev)

    # --- html builders ----------------------------------------------------
    @staticmethod
    def _timestamp_html(wall_dt: datetime) -> str:
        stamp = wall_dt.strftime("%H:%M:%S.") + f"{wall_dt.microsecond // 1000:03d}"
        return f'<span style="color:{theme.TIMESTAMP}">[{stamp}]</span> '

    @staticmethod
    def _ascii_html(data: bytes) -> str:
        out: List[str] = []
        for b in data:
            if 0x20 <= b < 0x7F:
                out.append(html.escape(chr(b)))
            else:
                name = _CTRL_NAMES.get(b, f"{b:02X}")
                out.append(f'<span style="color:{theme.TEXT_DIM}">&lt;{name}&gt;</span>')
        return f'<span style="color:{theme.TEXT}">{"".join(out)}</span>'

    @staticmethod
    def _hex_html(data: bytes) -> str:
        return f'<span style="color:{theme.HEX}">{bytes_to_hex_display(data)}</span>'

    @staticmethod
    def _mixed_html_lines(data: bytes, width: int = 16) -> List[str]:
        lines: List[str] = []
        for i in range(0, len(data), width):
            chunk = data[i : i + width]
            hex_part = " ".join(f"{b:02X}" for b in chunk).ljust(width * 3 - 1)
            ascii_part = "".join(
                chr(b) if 0x20 <= b < 0x7F else "." for b in chunk
            )
            off = f"{i:08X}"
            line = (
                f'<span style="color:{theme.TEXT_DIM}">{off}</span>&nbsp;&nbsp;'
                f'<span style="color:{theme.HEX}">{html.escape(hex_part)}</span>'
                f'&nbsp;&nbsp;'
                f'<span style="color:{theme.TEXT}">{html.escape(ascii_part)}</span>'
            )
            lines.append(line)
        return lines

    @staticmethod
    def _nmea_html(line: bytes) -> str:
        try:
            text = line.decode("ascii", errors="replace")
        except Exception:  # noqa: BLE001
            return ""
        result = nmea.parse(text)
        if not result.is_nmea or not result.has_checksum:
            return ""
        if result.checksum_valid:
            return f' <span style="color:{theme.NMEA_OK}">&#10003;</span>'
        return f' <span style="color:{theme.NMEA_FAIL}">&#10007;</span>'

    # --- context menu -----------------------------------------------------
    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)

        copy = QAction("Copy", self)
        copy.triggered.connect(self.text.copy)
        copy.setEnabled(self.text.textCursor().hasSelection())
        menu.addAction(copy)

        copy_hex = QAction("Copy as Hex", self)
        copy_hex.triggered.connect(self._copy_as_hex)
        copy_hex.setEnabled(self.text.textCursor().hasSelection())
        menu.addAction(copy_hex)

        menu.addSeparator()

        select_all = QAction("Select All", self)
        select_all.triggered.connect(self.text.selectAll)
        menu.addAction(select_all)

        clear = QAction("Clear", self)
        clear.triggered.connect(self.clear)
        menu.addAction(clear)

        menu.exec(self.text.mapToGlobal(pos))

    def _copy_as_hex(self) -> None:
        from PySide6.QtWidgets import QApplication

        selected = self.text.textCursor().selectedText()
        if not selected:
            return
        selected = selected.replace(_PARA_SEP, "\n")
        hex_text = bytes_to_hex_display(selected.encode("utf-8", errors="replace"))
        QApplication.clipboard().setText(hex_text)
