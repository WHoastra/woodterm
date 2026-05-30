"""Abstract transport interface and reader-thread base for Wood Term.

Concurrency model (do not deviate)
-----------------------------------
* Every connection runs its blocking read loop inside a :class:`ReaderWorker`
  (a ``QThread``). The worker does *only* blocking I/O and emits
  ``data_received`` via a Qt signal.
* The GUI thread does *only* rendering. It connects to ``data_received`` and
  updates the display. No blocking I/O ever happens on the GUI thread, and no
  GUI calls ever happen on the worker thread.
* Each received chunk is timestamped with ``time.perf_counter()`` the instant it
  arrives in the reader thread, before any processing. That timestamp is the
  ground truth for rate / latency math. Wall-clock time for logs is captured by
  the GUI handler on receipt.
"""

from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QThread, Signal


class ReaderWorker(QThread):
    """Base class for per-transport blocking read loops.

    Subclasses implement :meth:`run`, looping on a blocking read, timestamping
    each chunk with ``time.perf_counter()``, and emitting ``data_received``.
    They must check :meth:`stopping` regularly so :meth:`request_stop` can break
    the loop promptly.
    """

    data_received = Signal(bytes, float)  # payload, perf_counter timestamp
    status_changed = Signal(str)          # "connected", "disconnected", "error: ..."
    error_occurred = Signal(str)          # error description

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._stop_event = threading.Event()

    def request_stop(self) -> None:
        """Signal the read loop to exit at the next opportunity."""
        self._stop_event.set()

    def stopping(self) -> bool:
        """True once :meth:`request_stop` has been called."""
        return self._stop_event.is_set()

    def run(self) -> None:  # pragma: no cover - overridden by subclasses
        raise NotImplementedError


class Connection(QObject):
    """Abstract transport. The UI only ever talks to this interface.

    Concrete transports (serial, TCP client/server, UDP) subclass this and
    manage a :class:`ReaderWorker`. The worker's signals are re-emitted through
    this object's signals via :meth:`_wire_worker`, so the UI connects to the
    ``Connection`` and never touches the thread directly.
    """

    data_received = Signal(bytes, float)  # payload, perf_counter timestamp
    status_changed = Signal(str)          # "connected", "disconnected", "error: ..."
    error_occurred = Signal(str)          # error description

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._worker: ReaderWorker | None = None
        self._open = False

    # --- interface --------------------------------------------------------
    def open(self) -> None:
        """Open the underlying resource and start the reader thread."""
        raise NotImplementedError

    def close(self) -> None:
        """Stop the reader thread and close the underlying resource."""
        raise NotImplementedError

    def send(self, data: bytes) -> None:
        """Write ``data`` to the underlying resource."""
        raise NotImplementedError

    def is_open(self) -> bool:
        return self._open

    def config_summary(self) -> str:
        """Short human-readable description, e.g. ``COM4 @ 9600 8N1``."""
        raise NotImplementedError

    # --- helpers for subclasses ------------------------------------------
    def _wire_worker(self, worker: ReaderWorker) -> None:
        """Re-emit a worker's signals through this connection's signals."""
        worker.data_received.connect(self.data_received)
        worker.status_changed.connect(self.status_changed)
        worker.error_occurred.connect(self.error_occurred)
        self._worker = worker

    def _stop_worker(self, timeout_ms: int = 2000) -> None:
        """Request the worker to stop and join it (called from GUI thread)."""
        worker = self._worker
        if worker is None:
            return
        worker.request_stop()
        if worker.isRunning():
            worker.wait(timeout_ms)
        self._worker = None
