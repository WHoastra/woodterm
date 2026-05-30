"""A single session: connection config + data view + send bar + logging + stats.

The tab is the coordinator that owns one :class:`Connection`, one
:class:`SessionLogger`, and the widgets. It connects the transport's
``data_received`` signal to the GUI-thread handler, where the wall-clock
timestamp is captured and the data is fanned out to the view and the log.
"""

from __future__ import annotations

import time
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..logging.session_logger import DEFAULT_LOG_DIR, SessionLogger, default_filename
from ..transports.base import Connection
from ..transports.udp_forwarder import UdpForwarder
from . import theme

# Delimiters for per-line forwarding (mirrors data_view).
_FWD_DELIMS = {"CR": b"\r", "LF": b"\n", "CRLF": b"\r\n"}
from .connection_panel import ConnectionPanel
from .data_view import DataView
from .send_bar import SendBar
from .simulator_panel import SimulatorPanel


class SessionTab(QWidget):
    """One independent terminal session."""

    title_changed = Signal(str)  # new tab title (connection summary)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.connection: Optional[Connection] = None
        self.logger: Optional[SessionLogger] = None
        # Explicit log base name chosen via "Save As…" (None = auto-generate).
        self._explicit_log_base: Optional[str] = None

        self._rx_bytes = 0
        self._tx_bytes = 0
        self._msg_times: deque[float] = deque(maxlen=20000)
        self._connect_perf: Optional[float] = None

        # Serial/any → UDP forwarding (repeater) state.
        self._forwarder: Optional[UdpForwarder] = None
        self._fwd_partial = b""
        self._fwd_bytes = 0

        self._build_ui()

        self._stats_timer = QTimer(self)
        self._stats_timer.setInterval(1000)
        self._stats_timer.timeout.connect(self._update_stats)

    # --- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # Header row: collapse toggle for the config panel.
        header = QHBoxLayout()
        self._collapse_btn = QPushButton("▾ Connection config")
        self._collapse_btn.setCheckable(True)
        self._collapse_btn.setChecked(True)
        self._collapse_btn.toggled.connect(self._toggle_config)
        self._collapse_btn.setFlat(True)
        header.addWidget(self._collapse_btn)
        header.addStretch(1)
        layout.addLayout(header)

        self.connection_panel = ConnectionPanel()
        self.connection_panel.connect_requested.connect(self._on_connect_requested)
        self.connection_panel.disconnect_requested.connect(self._on_disconnect_requested)
        self.connection_panel.error.connect(self._on_error)
        layout.addWidget(self.connection_panel)

        layout.addWidget(self._build_logging_row())
        layout.addWidget(self._build_forward_row())

        self.data_view = DataView()
        layout.addWidget(self.data_view, 1)

        # Simulator (file playback) — collapsible, hidden by default.
        self._sim_collapse = QPushButton("▸ Simulator (file playback)")
        self._sim_collapse.setCheckable(True)
        self._sim_collapse.setChecked(False)
        self._sim_collapse.setFlat(True)
        self._sim_collapse.toggled.connect(self._toggle_sim)
        layout.addWidget(self._sim_collapse)

        self.simulator = SimulatorPanel()
        self.simulator.send_requested.connect(self._on_send)
        self.simulator.error.connect(self._on_error)
        self.simulator.set_connected(False)
        self.simulator.setVisible(False)
        layout.addWidget(self.simulator)

        self.send_bar = SendBar()
        self.send_bar.send_requested.connect(self._on_send)
        self.send_bar.error.connect(self._on_error)
        self.send_bar.set_connected(False)
        layout.addWidget(self.send_bar)

        layout.addWidget(self._build_status_bar())

    def _build_logging_row(self) -> QWidget:
        box = QGroupBox("Logging")
        row = QHBoxLayout(box)

        self._log_btn = QPushButton("Start Logging")
        self._log_btn.setCheckable(True)
        self._log_btn.toggled.connect(self._toggle_logging)
        row.addWidget(self._log_btn)

        self._log_raw_chk = QCheckBox("Raw (.raw)")
        self._log_raw_chk.setChecked(True)
        row.addWidget(self._log_raw_chk)
        self._log_text_chk = QCheckBox("Timestamped (.log)")
        self._log_text_chk.setChecked(True)
        row.addWidget(self._log_text_chk)

        row.addWidget(QLabel("Dir:"))
        self._log_dir_edit = QLineEdit(str(DEFAULT_LOG_DIR))
        self._log_dir_edit.textEdited.connect(lambda _t: self._clear_explicit_name())
        row.addWidget(self._log_dir_edit, 1)
        browse = QPushButton("Browse…")
        browse.setToolTip("Pick a folder; filename is auto-generated")
        browse.clicked.connect(self._browse_log_dir)
        row.addWidget(browse)
        save_as = QPushButton("Save As…")
        save_as.setToolTip("Pick the exact folder and filename")
        save_as.clicked.connect(self._save_log_as)
        row.addWidget(save_as)

        row.addWidget(QLabel("Rotate at:"))
        self._rotate_spin = QSpinBox()
        self._rotate_spin.setRange(0, 100000)
        self._rotate_spin.setValue(0)
        self._rotate_spin.setSuffix(" MB")
        self._rotate_spin.setToolTip("0 disables size-based rotation")
        row.addWidget(self._rotate_spin)

        return box

    def _build_forward_row(self) -> QWidget:
        box = QGroupBox("Forward RX → UDP  (serial/any → UDP repeater)")
        row = QHBoxLayout(box)

        self._fwd_btn = QPushButton("Start Forwarding")
        self._fwd_btn.setCheckable(True)
        self._fwd_btn.toggled.connect(self._toggle_forward)
        row.addWidget(self._fwd_btn)

        row.addWidget(QLabel("Dest host:"))
        self._fwd_host = QLineEdit("127.0.0.1")
        self._fwd_host.setToolTip("Unicast IP, broadcast (e.g. 192.168.1.255), "
                                  "or multicast group (224–239.x.x.x)")
        row.addWidget(self._fwd_host, 1)

        row.addWidget(QLabel("Port:"))
        self._fwd_port = QSpinBox()
        self._fwd_port.setRange(1, 65535)
        self._fwd_port.setValue(12000)
        row.addWidget(self._fwd_port)

        self._fwd_bcast = QCheckBox("Broadcast")
        row.addWidget(self._fwd_bcast)

        self._fwd_perline = QCheckBox("Per line")
        self._fwd_perline.setChecked(True)
        self._fwd_perline.setToolTip(
            "One UDP datagram per delimited line (recommended for NMEA). "
            "Unchecked = forward raw chunks as received."
        )
        row.addWidget(self._fwd_perline)

        self._fwd_delim = QComboBox()
        self._fwd_delim.addItems(["CR", "LF", "CRLF"])
        self._fwd_delim.setCurrentText("CRLF")
        row.addWidget(self._fwd_delim)

        return box

    def _build_status_bar(self) -> QWidget:
        bar = QWidget()
        row = QHBoxLayout(bar)
        row.setContentsMargins(4, 2, 4, 2)

        self._state_dot = QLabel("●")
        self._state_dot.setStyleSheet(f"color:{theme.STATUS_DISCONNECTED};")
        row.addWidget(self._state_dot)
        self._state_label = QLabel("disconnected")
        row.addWidget(self._state_label)

        row.addStretch(1)

        self._rx_label = QLabel("RX 0 B")
        row.addWidget(self._rx_label)
        self._tx_label = QLabel("TX 0 B")
        row.addWidget(self._tx_label)
        self._fwd_label = QLabel("FWD 0 B")
        self._fwd_label.setStyleSheet(f"color:{theme.HEX};")
        row.addWidget(self._fwd_label)
        self._rate_label = QLabel("0.0 Hz")
        self._rate_label.setStyleSheet(f"color:{theme.TIMESTAMP};")
        row.addWidget(self._rate_label)
        self._elapsed_label = QLabel("00:00:00")
        row.addWidget(self._elapsed_label)

        return bar

    # --- config collapse --------------------------------------------------
    def _toggle_config(self, shown: bool) -> None:
        self.connection_panel.setVisible(shown)
        self._collapse_btn.setText(
            "▾ Connection config" if shown else "▸ Connection config"
        )

    def _toggle_sim(self, shown: bool) -> None:
        self.simulator.setVisible(shown)
        self._sim_collapse.setText(
            "▾ Simulator (file playback)" if shown else "▸ Simulator (file playback)"
        )

    # --- connection lifecycle --------------------------------------------
    def _on_connect_requested(self, conn: Connection) -> None:
        self.connection = conn
        conn.data_received.connect(self._on_data)
        conn.status_changed.connect(self._on_status)
        conn.error_occurred.connect(self._on_error)

        self._rx_bytes = 0
        self._tx_bytes = 0
        self._msg_times.clear()

        try:
            conn.open()
        except Exception as exc:  # noqa: BLE001 - surface to UI, don't crash
            self._on_error(f"open failed: {exc}")
            self.connection = None
            return

        self._connect_perf = time.perf_counter()
        self.connection_panel.set_connected(True)
        self.send_bar.set_connected(True)
        self.simulator.set_connected(True)
        self._stats_timer.start()
        summary = conn.config_summary()
        self.title_changed.emit(summary)
        self._collapse_btn.setChecked(False)  # auto-collapse config on connect

    def _on_disconnect_requested(self) -> None:
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception as exc:  # noqa: BLE001
                self._on_error(f"close error: {exc}")
        self._stats_timer.stop()
        self.connection_panel.set_connected(False)
        self.send_bar.set_connected(False)
        self.simulator.set_connected(False)
        self._set_state("disconnected", theme.STATUS_DISCONNECTED)
        self._collapse_btn.setChecked(True)

    # --- data flow (GUI thread) ------------------------------------------
    def _on_data(self, data: bytes, perf_ts: float) -> None:
        wall = datetime.now()
        self._rx_bytes += len(data)
        self._msg_times.append(perf_ts)
        self.data_view.append_data(data, perf_ts, wall)
        if self.logger is not None and self.logger.active:
            if self._log_raw_chk.isChecked():
                self.logger.log_raw(data)
            if self._log_text_chk.isChecked():
                self.logger.log_text(data, wall)
        if self._forwarder is not None:
            self._forward(data)

    def _on_send(self, payload: bytes) -> None:
        if self.connection is None or not self.connection.is_open():
            self._on_error("not connected")
            return
        try:
            self.connection.send(payload)
            self._tx_bytes += len(payload)
            self._tx_label.setText(f"TX {self._fmt_bytes(self._tx_bytes)}")
        except Exception as exc:  # noqa: BLE001
            self._on_error(f"send failed: {exc}")

    def _on_status(self, status: str) -> None:
        lowered = status.lower()
        if lowered.startswith("error"):
            self._set_state(status, theme.STATUS_ERROR)
        elif (
            "connected" in lowered
            or "listening" in lowered
            or "client connected" in lowered
        ):
            self._set_state(status, theme.STATUS_CONNECTED)
        elif "disconnected" in lowered:
            self._set_state(status, theme.STATUS_DISCONNECTED)
        else:
            self._set_state(status, theme.TIMESTAMP)

    def _on_error(self, message: str) -> None:
        self._set_state(f"error: {message}", theme.STATUS_ERROR)

    def _set_state(self, text: str, color: str) -> None:
        self._state_label.setText(text)
        self._state_dot.setStyleSheet(f"color:{color};")

    # --- logging ----------------------------------------------------------
    def _toggle_logging(self, on: bool) -> None:
        if on:
            summary = (
                self.connection.config_summary()
                if self.connection is not None
                else "session"
            )
            base = self._explicit_log_base or default_filename(summary)
            self.logger = SessionLogger(
                log_dir=self._log_dir_edit.text().strip() or str(DEFAULT_LOG_DIR),
                base_name=base,
                write_raw=self._log_raw_chk.isChecked(),
                write_text=self._log_text_chk.isChecked(),
                max_bytes=self._rotate_spin.value() * 1024 * 1024,
            )
            try:
                self.logger.start()
            except OSError as exc:
                self._on_error(f"log start failed: {exc}")
                self._log_btn.setChecked(False)
                self.logger = None
                return
            self._log_btn.setText("Stop Logging")
            self._set_state(f"logging → {self.logger.text_path or self.logger.raw_path}",
                            theme.STATUS_CONNECTED)
        else:
            if self.logger is not None:
                self.logger.stop()
                self.logger = None
            self._log_btn.setText("Start Logging")

    # --- forwarding (serial/any → UDP repeater) ---------------------------
    def _toggle_forward(self, on: bool) -> None:
        if on:
            fwd = UdpForwarder(
                host=self._fwd_host.text().strip(),
                port=self._fwd_port.value(),
                broadcast=self._fwd_bcast.isChecked(),
                ttl=8,  # cross-switch reach on a rig LAN; local-only is ttl=1
            )
            try:
                fwd.open()
            except (ValueError, OSError) as exc:
                self._on_error(f"forward start failed: {exc}")
                self._fwd_btn.setChecked(False)
                return
            self._forwarder = fwd
            self._fwd_partial = b""
            self._fwd_bytes = 0
            self._fwd_btn.setText("Stop Forwarding")
            self._set_forward_fields_enabled(False)
            self._set_state(f"forwarding → {fwd.summary()}", theme.STATUS_CONNECTED)
        else:
            if self._forwarder is not None:
                self._forwarder.close()
                self._forwarder = None
            self._fwd_partial = b""
            self._fwd_btn.setText("Start Forwarding")
            self._set_forward_fields_enabled(True)

    def _set_forward_fields_enabled(self, enabled: bool) -> None:
        for w in (self._fwd_host, self._fwd_port, self._fwd_bcast,
                  self._fwd_perline, self._fwd_delim):
            w.setEnabled(enabled)

    def _forward(self, data: bytes) -> None:
        """Forward received bytes out over UDP (called from _on_data)."""
        fwd = self._forwarder
        if fwd is None:
            return
        try:
            if self._fwd_perline.isChecked():
                delim = _FWD_DELIMS.get(self._fwd_delim.currentText(), b"\r\n")
                self._fwd_partial += data
                parts = self._fwd_partial.split(delim)
                self._fwd_partial = parts.pop()  # incomplete remainder
                for line in parts:
                    if line:  # skip empties from back-to-back delimiters
                        self._fwd_bytes += fwd.send(line + delim)
            else:
                self._fwd_bytes += fwd.send(data)
        except OSError as exc:
            self._on_error(f"forward failed: {exc}")
            self._fwd_btn.setChecked(False)

    def _browse_log_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(
            self, "Choose log directory", self._log_dir_edit.text() or str(Path.home())
        )
        if path:
            self._log_dir_edit.setText(path)
            self._clear_explicit_name()  # folder picked → revert to auto-naming

    def _save_log_as(self) -> None:
        """Pick the exact folder + filename. The stem is used for .log/.raw."""
        summary = (
            self.connection.config_summary() if self.connection is not None else "session"
        )
        start_dir = self._log_dir_edit.text().strip() or str(DEFAULT_LOG_DIR)
        suggested = str(Path(start_dir) / f"{default_filename(summary)}.log")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Save log as",
            suggested,
            "Log files (*.log);;Raw logs (*.raw);;All files (*)",
        )
        if not path:
            return
        p = Path(path)
        self._log_dir_edit.setText(str(p.parent))
        # Strip a .log/.raw extension so both files share one base name.
        self._explicit_log_base = p.stem if p.suffix.lower() in (".log", ".raw") else p.name
        self._log_btn.setToolTip(
            f"Will write {self._explicit_log_base}.log / .raw in {p.parent}"
        )

    def _clear_explicit_name(self) -> None:
        self._explicit_log_base = None
        self._log_btn.setToolTip("")

    # --- stats ------------------------------------------------------------
    def _update_stats(self) -> None:
        self._rx_label.setText(f"RX {self._fmt_bytes(self._rx_bytes)}")
        self._tx_label.setText(f"TX {self._fmt_bytes(self._tx_bytes)}")
        self._fwd_label.setText(f"FWD {self._fmt_bytes(self._fwd_bytes)}")

        now = time.perf_counter()
        # Messages within the trailing 1-second window.
        while self._msg_times and now - self._msg_times[0] > 1.0:
            self._msg_times.popleft()
        self._rate_label.setText(f"{len(self._msg_times):.1f} Hz")

        if self._connect_perf is not None and self.connection is not None:
            elapsed = int(now - self._connect_perf)
            h, rem = divmod(elapsed, 3600)
            m, s = divmod(rem, 60)
            self._elapsed_label.setText(f"{h:02d}:{m:02d}:{s:02d}")

    @staticmethod
    def _fmt_bytes(n: int) -> str:
        for unit in ("B", "KB", "MB", "GB"):
            if n < 1024 or unit == "GB":
                if unit == "B":
                    return f"{n} B"
                return f"{n:.1f} {unit}"
            n /= 1024
        return f"{n} B"

    # --- shutdown ---------------------------------------------------------
    # --- save / restore configuration ------------------------------------
    def to_config(self) -> dict:
        """Serialize this session's full setup to a plain dict."""
        return {
            "type": "woodterm.session",
            "version": 1,
            "connection": self.connection_panel.get_config(),
            "logging": {
                "dir": self._log_dir_edit.text(),
                "raw": self._log_raw_chk.isChecked(),
                "text": self._log_text_chk.isChecked(),
                "rotate_mb": self._rotate_spin.value(),
            },
            "forward": {
                "host": self._fwd_host.text(),
                "port": self._fwd_port.value(),
                "broadcast": self._fwd_bcast.isChecked(),
                "per_line": self._fwd_perline.isChecked(),
                "delim": self._fwd_delim.currentText(),
            },
            "simulator": self.simulator.get_config(),
            "view": self.data_view.get_config(),
        }

    def apply_config(self, cfg: dict) -> None:
        """Restore a session's setup from a config dict (use on a fresh tab)."""
        self.connection_panel.apply_config(cfg.get("connection", {}))
        lg = cfg.get("logging", {})
        if lg.get("dir"):
            self._log_dir_edit.setText(str(lg["dir"]))
        self._log_raw_chk.setChecked(bool(lg.get("raw", True)))
        self._log_text_chk.setChecked(bool(lg.get("text", True)))
        self._rotate_spin.setValue(int(lg.get("rotate_mb", 0)))
        fw = cfg.get("forward", {})
        self._fwd_host.setText(str(fw.get("host", "127.0.0.1")))
        self._fwd_port.setValue(int(fw.get("port", 12000)))
        self._fwd_bcast.setChecked(bool(fw.get("broadcast", False)))
        self._fwd_perline.setChecked(bool(fw.get("per_line", True)))
        self._fwd_delim.setCurrentText(fw.get("delim", "CRLF"))
        self.simulator.apply_config(cfg.get("simulator", {}))
        self.data_view.apply_config(cfg.get("view", {}))

    def shutdown(self) -> None:
        """Cleanly stop the connection and logging (called on tab/app close)."""
        self._stats_timer.stop()
        self.simulator.shutdown()
        if self.connection is not None:
            try:
                self.connection.close()
            except Exception:  # noqa: BLE001
                pass
            self.connection = None
        if self.logger is not None:
            self.logger.stop()
            self.logger = None
        if self._forwarder is not None:
            self._forwarder.close()
            self._forwarder = None
