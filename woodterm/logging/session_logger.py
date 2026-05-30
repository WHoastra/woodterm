"""Per-session file logging: raw bytes and timestamped text.

Two independent log streams can run at once:

* **Raw log** (``.raw``) — exact bytes received, binary-safe, no formatting.
* **Timestamped log** (``.log``) — one decoded line per chunk prefixed with a
  wall-clock timestamp: ``[2026-05-29 14:32:07.438] <data>``.

Both support optional size-based rotation: when a file exceeds ``max_bytes`` it
is closed and a new file opened with an incrementing ``.NNN`` sequence suffix.

Logging is driven from the GUI thread's ``data_received`` handler, so writes are
serialized there; the logger itself stays simple and lock-free.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

DEFAULT_LOG_DIR = Path.home() / "woodterm_logs"


def _sanitize(text: str) -> str:
    """Make a connection summary safe for use in a filename."""
    keep = []
    for ch in text:
        if ch.isalnum() or ch in ("-", "_", "."):
            keep.append(ch)
        elif ch in (" ", ":", "@", "/", "\\", ">", "→"):
            keep.append("_")
    out = "".join(keep).strip("_")
    return out or "session"


def default_filename(connection_summary: str, when: Optional[datetime] = None) -> str:
    """Build a base filename from the connection summary + timestamp."""
    when = when or datetime.now()
    stamp = when.strftime("%Y%m%d_%H%M%S")
    return f"{_sanitize(connection_summary)}_{stamp}"


class SessionLogger:
    """Manages the raw and timestamped log files for one session."""

    def __init__(
        self,
        log_dir: Optional[os.PathLike | str] = None,
        base_name: str = "session",
        write_raw: bool = True,
        write_text: bool = True,
        max_bytes: int = 0,  # 0 disables rotation
        encoding: str = "utf-8",
    ) -> None:
        self.log_dir = Path(log_dir) if log_dir else DEFAULT_LOG_DIR
        self.base_name = base_name
        self.write_raw = write_raw
        self.write_text = write_text
        self.max_bytes = max_bytes
        self.encoding = encoding

        self._raw_file = None
        self._text_file = None
        self._raw_seq = 0
        self._text_seq = 0
        self._raw_bytes = 0
        self._text_bytes = 0
        self._active = False

    # --- lifecycle --------------------------------------------------------
    @property
    def active(self) -> bool:
        return self._active

    @property
    def raw_path(self) -> Optional[Path]:
        return self._raw_path() if self.write_raw else None

    @property
    def text_path(self) -> Optional[Path]:
        return self._text_path() if self.write_text else None

    def start(self) -> None:
        if self._active:
            return
        self.log_dir.mkdir(parents=True, exist_ok=True)
        if self.write_raw:
            self._raw_file = open(self._raw_path(), "ab")
            self._raw_bytes = self._raw_file.tell()
        if self.write_text:
            self._text_file = open(self._text_path(), "a", encoding=self.encoding)
            self._text_bytes = self._text_file.tell()
        self._active = True

    def stop(self) -> None:
        self._active = False
        for f in (self._raw_file, self._text_file):
            if f is not None:
                try:
                    f.flush()
                    f.close()
                except OSError:
                    pass
        self._raw_file = None
        self._text_file = None

    # --- writing ----------------------------------------------------------
    def log_raw(self, data: bytes) -> None:
        if not self._active or self._raw_file is None:
            return
        self._raw_file.write(data)
        self._raw_bytes += len(data)
        self._raw_file.flush()  # keep the file live (tail-able) instead of buffered
        self._maybe_rotate_raw()

    def log_text(self, data: bytes, when: Optional[datetime] = None) -> None:
        """Write a timestamped, human-readable line for ``data``."""
        if not self._active or self._text_file is None:
            return
        when = when or datetime.now()
        stamp = when.strftime("%Y-%m-%d %H:%M:%S.") + f"{when.microsecond // 1000:03d}"
        decoded = data.decode(self.encoding, errors="replace").rstrip("\r\n")
        line = f"[{stamp}] {decoded}\n"
        self._text_file.write(line)
        self._text_bytes += len(line.encode(self.encoding, errors="replace"))
        self._text_file.flush()  # keep the file live (tail-able) instead of buffered
        self._maybe_rotate_text()

    def flush(self) -> None:
        for f in (self._raw_file, self._text_file):
            if f is not None:
                try:
                    f.flush()
                except OSError:
                    pass

    # --- paths & rotation -------------------------------------------------
    def _raw_path(self) -> Path:
        if self.max_bytes and self._raw_seq:
            return self.log_dir / f"{self.base_name}.{self._raw_seq:03d}.raw"
        return self.log_dir / f"{self.base_name}.raw"

    def _text_path(self) -> Path:
        if self.max_bytes and self._text_seq:
            return self.log_dir / f"{self.base_name}.{self._text_seq:03d}.log"
        return self.log_dir / f"{self.base_name}.log"

    def _maybe_rotate_raw(self) -> None:
        if not self.max_bytes or self._raw_bytes < self.max_bytes:
            return
        try:
            self._raw_file.flush()
            self._raw_file.close()
        except OSError:
            pass
        self._raw_seq += 1
        self._raw_bytes = 0
        self._raw_file = open(self._raw_path(), "ab")

    def _maybe_rotate_text(self) -> None:
        if not self.max_bytes or self._text_bytes < self.max_bytes:
            return
        try:
            self._text_file.flush()
            self._text_file.close()
        except OSError:
            pass
        self._text_seq += 1
        self._text_bytes = 0
        self._text_file = open(self._text_path(), "a", encoding=self.encoding)
