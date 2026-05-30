"""TCP client transport with optional auto-reconnect and backoff."""

from __future__ import annotations

import socket
import threading
import time

from .base import Connection, ReaderWorker


class _TcpClientReader(ReaderWorker):
    """Connects out to a remote endpoint and reads until stopped.

    When ``auto_reconnect`` is enabled, a dropped or refused connection is
    retried with exponential backoff (capped) instead of terminating the loop.
    """

    def __init__(
        self,
        host: str,
        port: int,
        auto_reconnect: bool = False,
        backoff_initial: float = 1.0,
        backoff_max: float = 30.0,
    ) -> None:
        super().__init__()
        self._host = host
        self._port = port
        self._auto_reconnect = auto_reconnect
        self._backoff_initial = backoff_initial
        self._backoff_max = backoff_max
        self._sock: socket.socket | None = None
        self._sock_lock = threading.Lock()

    def _connect(self) -> bool:
        try:
            sock = socket.create_connection((self._host, self._port), timeout=5.0)
        except OSError as exc:
            if not self.stopping():
                self.error_occurred.emit(f"connect failed: {exc}")
            return False
        sock.settimeout(0.2)
        with self._sock_lock:
            self._sock = sock
        self.status_changed.emit(f"connected to {self._host}:{self._port}")
        return True

    def _close_sock(self) -> None:
        with self._sock_lock:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass
                self._sock = None

    def send(self, data: bytes) -> None:
        with self._sock_lock:
            sock = self._sock
        if sock is None:
            raise RuntimeError("not connected")
        sock.sendall(data)

    def run(self) -> None:
        backoff = self._backoff_initial
        while not self.stopping():
            if not self._connect():
                if not self._auto_reconnect or self.stopping():
                    break
                self._sleep_backoff(backoff)
                backoff = min(backoff * 2, self._backoff_max)
                continue

            backoff = self._backoff_initial  # reset after a good connect
            self._read_loop()
            self._close_sock()

            if not self._auto_reconnect or self.stopping():
                break
            self.status_changed.emit("reconnecting...")
            self._sleep_backoff(backoff)
            backoff = min(backoff * 2, self._backoff_max)

        self.status_changed.emit("disconnected")

    def _read_loop(self) -> None:
        sock = self._sock
        assert sock is not None
        while not self.stopping():
            try:
                data = sock.recv(4096)
            except socket.timeout:
                continue
            except OSError as exc:
                if not self.stopping():
                    self.error_occurred.emit(f"read error: {exc}")
                return
            if not data:
                # Peer closed the connection.
                if not self.stopping():
                    self.status_changed.emit("peer closed connection")
                return
            self.data_received.emit(data, time.perf_counter())

    def _sleep_backoff(self, seconds: float) -> None:
        # Sleep in short slices so a stop request is honored quickly.
        end = seconds
        step = 0.1
        elapsed = 0.0
        while elapsed < end and not self.stopping():
            time.sleep(step)
            elapsed += step


class TcpClientConnection(Connection):
    """Connects out to a remote TCP device/server."""

    def __init__(
        self,
        host: str,
        port: int,
        auto_reconnect: bool = False,
        backoff_initial: float = 1.0,
        backoff_max: float = 30.0,
    ) -> None:
        super().__init__()
        self.host = host
        self.port = int(port)
        self.auto_reconnect = auto_reconnect
        self.backoff_initial = backoff_initial
        self.backoff_max = backoff_max
        self._reader: _TcpClientReader | None = None

    def open(self) -> None:
        if self._open:
            return
        self._open = True
        reader = _TcpClientReader(
            self.host,
            self.port,
            auto_reconnect=self.auto_reconnect,
            backoff_initial=self.backoff_initial,
            backoff_max=self.backoff_max,
        )
        self._reader = reader
        self._wire_worker(reader)
        reader.start()

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        if self._reader is not None:
            self._reader.request_stop()
            self._reader._close_sock()
        self._stop_worker()
        self._reader = None

    def send(self, data: bytes) -> None:
        if self._reader is None or not self._open:
            raise RuntimeError("not connected")
        self._reader.send(data)

    def config_summary(self) -> str:
        return f"TCP → {self.host}:{self.port}"
