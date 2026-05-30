"""Manual send input with line endings, hex mode, repeat send, and history."""

from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QWidget,
)

from ..parsers.hex_format import hex_string_to_bytes

_LINE_ENDINGS = {
    "None": b"",
    "CR": b"\r",
    "LF": b"\n",
    "CRLF": b"\r\n",
}


class SendBar(QWidget):
    """Bottom send bar for a session.

    Emits :attr:`send_requested` with the fully-encoded bytes (line ending
    already appended). Emits :attr:`error` with a message when hex parsing fails.
    """

    send_requested = Signal(bytes)
    error = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._history: List[str] = []
        self._history_index = 0

        self._repeat_timer = QTimer(self)
        self._repeat_timer.timeout.connect(self._do_send)

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self._input = _HistoryLineEdit(self)
        self._input.setPlaceholderText("Type data to send… (Enter to send)")
        self._input.returnPressed.connect(self._on_enter)
        self._input.history_prev.connect(self._recall_prev)
        self._input.history_next.connect(self._recall_next)
        layout.addWidget(self._input, 1)

        layout.addWidget(QLabel("Mode:"))
        self._mode_combo = QComboBox()
        self._mode_combo.addItems(["ASCII", "HEX"])
        layout.addWidget(self._mode_combo)

        layout.addWidget(QLabel("End:"))
        self._ending_combo = QComboBox()
        self._ending_combo.addItems(["None", "CR", "LF", "CRLF"])
        self._ending_combo.setCurrentText("CRLF")
        layout.addWidget(self._ending_combo)

        self._send_btn = QPushButton("Send")
        self._send_btn.clicked.connect(self._on_enter)
        layout.addWidget(self._send_btn)

        layout.addWidget(QLabel("Repeat:"))
        self._repeat_btn = QPushButton("Repeat")
        self._repeat_btn.setCheckable(True)
        self._repeat_btn.toggled.connect(self._toggle_repeat)
        layout.addWidget(self._repeat_btn)

        self._interval = QSpinBox()
        self._interval.setRange(10, 600000)
        self._interval.setValue(1000)
        self._interval.setSuffix(" ms")
        self._interval.setFixedWidth(110)
        layout.addWidget(self._interval)

    # --- enabling ---------------------------------------------------------
    def set_connected(self, connected: bool) -> None:
        """Enable/disable controls based on connection state."""
        self._send_btn.setEnabled(connected)
        self._repeat_btn.setEnabled(connected)
        if not connected and self._repeat_btn.isChecked():
            self._repeat_btn.setChecked(False)

    # --- send logic -------------------------------------------------------
    def _encode_payload(self) -> Optional[bytes]:
        text = self._input.text()
        if self._mode_combo.currentText() == "HEX":
            try:
                payload = hex_string_to_bytes(text)
            except ValueError as exc:
                self.error.emit(str(exc))
                return None
        else:
            payload = text.encode("utf-8", errors="replace")
        ending = _LINE_ENDINGS.get(self._ending_combo.currentText(), b"")
        return payload + ending

    def _on_enter(self) -> None:
        self._do_send(record_history=True)

    def _do_send(self, record_history: bool = False) -> None:
        payload = self._encode_payload()
        if payload is None:
            # Hex parse error already surfaced; stop any repeat.
            if self._repeat_btn.isChecked():
                self._repeat_btn.setChecked(False)
            return
        if record_history:
            text = self._input.text()
            if text and (not self._history or self._history[-1] != text):
                self._history.append(text)
            self._history_index = len(self._history)
        self.send_requested.emit(payload)

    def _toggle_repeat(self, on: bool) -> None:
        if on:
            self._repeat_btn.setText("Stop")
            self._do_send(record_history=True)
            self._repeat_timer.start(self._interval.value())
        else:
            self._repeat_btn.setText("Repeat")
            self._repeat_timer.stop()

    # --- history ----------------------------------------------------------
    def _recall_prev(self) -> None:
        if not self._history:
            return
        self._history_index = max(0, self._history_index - 1)
        self._input.setText(self._history[self._history_index])

    def _recall_next(self) -> None:
        if not self._history:
            return
        self._history_index += 1
        if self._history_index >= len(self._history):
            self._history_index = len(self._history)
            self._input.clear()
        else:
            self._input.setText(self._history[self._history_index])


class _HistoryLineEdit(QLineEdit):
    """Line edit that emits signals on Up/Down for send-history recall."""

    history_prev = Signal()
    history_next = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        if event.key() == Qt.Key.Key_Up:
            self.history_prev.emit()
            event.accept()
            return
        if event.key() == Qt.Key.Key_Down:
            self.history_next.emit()
            event.accept()
            return
        super().keyPressEvent(event)
