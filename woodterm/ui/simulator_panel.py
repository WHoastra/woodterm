"""Protocol player — replay a saved text file of device sentences on a loop.

Lets Wood Term *act as* a device for bench testing: load a ``.txt`` (or ``.log``
/ ``.nmea``) file of sentences and emit them, one line per tick, optionally
looping. Output goes through whatever transport the session is connected to, so
you can "broadcast" over UDP (unicast/broadcast/multicast) or push out TCP /
serial — the panel is transport-agnostic.

A small library folder (``~/woodterm_protocols``) holds one file per device so
you can pick the right protocol to simulate. Playback runs on a ``QTimer`` on the
GUI thread (sends are quick, same model as the Send bar's repeat) — no asyncio.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

PROTOCOL_DIR = Path.home() / "woodterm_protocols"
_ENDINGS = {"As-is": b"", "CR": b"\r", "LF": b"\n", "CRLF": b"\r\n"}
_PATTERNS = ("*.txt", "*.log", "*.nmea")


class SimulatorPanel(QWidget):
    """File-playback simulator. Emits encoded sentences via :attr:`send_requested`."""

    send_requested = Signal(bytes)
    error = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._lines: List[str] = []
        self._idx = 0
        self._path: Optional[Path] = None
        self._connected = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

        try:
            PROTOCOL_DIR.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

        self._build_ui()
        self._refresh_library()

    # --- UI ---------------------------------------------------------------
    def _build_ui(self) -> None:
        box = QGroupBox("Simulator — file playback (replay a device protocol)")
        outer = QVBoxLayout(box)

        # Library / load row.
        lib_row = QHBoxLayout()
        lib_row.addWidget(QLabel("Protocol:"))
        self._lib_combo = QComboBox()
        self._lib_combo.setMinimumWidth(240)
        self._lib_combo.currentIndexChanged.connect(self._on_library_selected)
        lib_row.addWidget(self._lib_combo, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_library)
        lib_row.addWidget(refresh)
        load = QPushButton("Load…")
        load.setToolTip("Load any file from disk")
        load.clicked.connect(self._browse_load)
        lib_row.addWidget(load)
        save = QPushButton("Save to library…")
        save.setToolTip(f"Copy the loaded protocol into {PROTOCOL_DIR}")
        save.clicked.connect(self._save_to_library)
        lib_row.addWidget(save)
        outer.addLayout(lib_row)

        # Parameters / transport row.
        param_row = QHBoxLayout()
        self._count_label = QLabel("no file loaded")
        param_row.addWidget(self._count_label, 1)

        self._strip_chk = QCheckBox("Strip [timestamp]")
        self._strip_chk.setToolTip("Strip a leading \"[..] \" tag so captured .log "
                                   "files replay cleanly")
        param_row.addWidget(self._strip_chk)

        param_row.addWidget(QLabel("End:"))
        self._end_combo = QComboBox()
        self._end_combo.addItems(list(_ENDINGS.keys()))
        self._end_combo.setCurrentText("CRLF")
        param_row.addWidget(self._end_combo)

        param_row.addWidget(QLabel("Interval:"))
        self._interval = QSpinBox()
        self._interval.setRange(1, 600000)
        self._interval.setValue(1000)
        self._interval.setSuffix(" ms/line")
        self._interval.setFixedWidth(120)
        self._interval.valueChanged.connect(self._on_interval_changed)
        param_row.addWidget(self._interval)

        self._loop_chk = QCheckBox("Loop")
        self._loop_chk.setChecked(True)
        param_row.addWidget(self._loop_chk)

        self._play_btn = QPushButton("Play")
        self._play_btn.setCheckable(True)
        self._play_btn.setProperty("accent", True)
        self._play_btn.toggled.connect(self._toggle_play)
        self._play_btn.setEnabled(False)
        param_row.addWidget(self._play_btn)

        self._progress = QLabel("")
        self._progress.setMinimumWidth(90)
        param_row.addWidget(self._progress)

        outer.addLayout(param_row)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(box)

    # --- library ----------------------------------------------------------
    def _refresh_library(self) -> None:
        self._lib_combo.blockSignals(True)
        self._lib_combo.clear()
        self._lib_combo.addItem("— select saved protocol —", "")
        files: List[Path] = []
        for pat in _PATTERNS:
            files.extend(PROTOCOL_DIR.glob(pat))
        for f in sorted(set(files), key=lambda p: p.name.lower()):
            self._lib_combo.addItem(f.name, str(f))
        self._lib_combo.blockSignals(False)

    def _on_library_selected(self, _index: int) -> None:
        data = self._lib_combo.currentData()
        if data:
            self._load_file(Path(data))

    def _browse_load(self) -> None:
        start = str(self._path.parent) if self._path else str(PROTOCOL_DIR)
        path, _ = QFileDialog.getOpenFileName(
            self, "Load protocol file", start,
            "Data files (*.txt *.log *.nmea);;All files (*)",
        )
        if path:
            self._load_file(Path(path))

    def _save_to_library(self) -> None:
        if not self._lines:
            self.error.emit("nothing loaded to save")
            return
        default = self._path.name if self._path else "protocol.txt"
        path, _ = QFileDialog.getSaveFileName(
            self, "Save protocol to library", str(PROTOCOL_DIR / default),
            "Text (*.txt);;All files (*)",
        )
        if not path:
            return
        try:
            Path(path).write_text("\n".join(self._lines) + "\n", encoding="utf-8")
        except OSError as exc:
            self.error.emit(f"save failed: {exc}")
            return
        self._refresh_library()
        idx = self._lib_combo.findData(path)
        if idx >= 0:
            self._lib_combo.setCurrentIndex(idx)

    def _load_file(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            self.error.emit(f"load failed: {exc}")
            return
        self._lines = text.splitlines()
        self._path = path
        self._idx = 0
        non_blank = sum(1 for ln in self._lines if ln.strip())
        self._count_label.setText(f"{path.name}  —  {non_blank} lines")
        self._progress.setText("")
        self._update_play_enabled()

    # --- playback ---------------------------------------------------------
    def set_connected(self, connected: bool) -> None:
        self._connected = connected
        self._update_play_enabled()
        if not connected and self._play_btn.isChecked():
            self._play_btn.setChecked(False)

    def _update_play_enabled(self) -> None:
        self._play_btn.setEnabled(self._connected and bool(self._lines))

    def _on_interval_changed(self, value: int) -> None:
        if self._timer.isActive():
            self._timer.setInterval(value)

    def _toggle_play(self, on: bool) -> None:
        if on:
            if not self._connected:
                self.error.emit("connect the session before playing")
                self._play_btn.setChecked(False)
                return
            if not self._lines:
                self.error.emit("no protocol file loaded")
                self._play_btn.setChecked(False)
                return
            self._play_btn.setText("Stop")
            self._timer.start(self._interval.value())
            self._tick()  # emit the first line immediately
        else:
            self._timer.stop()
            self._play_btn.setText("Play")

    def _payload_for(self, line: str) -> bytes:
        if self._strip_chk.isChecked() and line[:1] == "[" and "] " in line:
            line = line.split("] ", 1)[1]
        ending = _ENDINGS.get(self._end_combo.currentText(), b"\r\n")
        return line.encode("utf-8", errors="replace") + ending

    def _tick(self) -> None:
        n = len(self._lines)
        if n == 0:
            self._play_btn.setChecked(False)
            return
        # Advance to the next non-blank line, wrapping/looping as configured.
        scanned = 0
        while scanned <= n:
            if self._idx >= n:
                if self._loop_chk.isChecked():
                    self._idx = 0
                else:
                    self._play_btn.setChecked(False)
                    self._progress.setText("done")
                    return
            line = self._lines[self._idx]
            self._idx += 1
            scanned += 1
            if line.strip() == "":
                continue  # skip blank lines
            self.send_requested.emit(self._payload_for(line))
            self._progress.setText(f"line {self._idx}/{n}")
            return
        # Entire file is blank.
        self._play_btn.setChecked(False)

    def get_config(self) -> dict:
        return {
            "file": str(self._path) if self._path else "",
            "interval": self._interval.value(),
            "loop": self._loop_chk.isChecked(),
            "ending": self._end_combo.currentText(),
            "strip_ts": self._strip_chk.isChecked(),
        }

    def apply_config(self, cfg: dict) -> None:
        self._interval.setValue(int(cfg.get("interval", 1000)))
        self._loop_chk.setChecked(bool(cfg.get("loop", True)))
        self._end_combo.setCurrentText(cfg.get("ending", "CRLF"))
        self._strip_chk.setChecked(bool(cfg.get("strip_ts", False)))
        f = cfg.get("file", "")
        if f and Path(f).exists():
            self._load_file(Path(f))

    def shutdown(self) -> None:
        self._timer.stop()
