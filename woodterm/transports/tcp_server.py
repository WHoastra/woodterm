"""TCP server transport — accepts one client at a time (v1)."""

from __future__ import annotations

import socket
import threading
import time

from .base import Connection, ReaderWorker


class _TcpServerReader(ReaderWorker):
    """Binds, listens, accepts one client, and reads until stopped.

    After a client disconnects the loop returns to ``accept()`` so a new client
    can connect without re-opening the connection.
    """

    def __init__(self, bind_addr: str, port: int) -> None:
        super().__init__()
        self._bind_addr = bind_addr
        self._port = port
        self._server: socket.socket | None = None
        self._client: socket.socket | None = None
        self._client_lock = threading.Lock()

    def _set_client(self, client: socket.socket | None) -> None:
        with self._client_lock:
            self._client = client

    def send(self, data: bytes) -> None:
        with self._client_lock:
            client = self._client
        if client is None:
            raise RuntimeError("no client connected")
        client.sendall(data)

    def run(self) -> None:
        try:
            server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((self._bind_addr, self._port))
            server.listen(1)
            server.settimeout(0.2)
        except OSError as exc:
            self.error_occurred.emit(f"bind/listen failed: {exc}")
            self.status_changed.emit("disconnected")
            return

        self._server = server
        self.status_changed.emit(f"listening on {self._bind_addr}:{self._port}")

        while not self.stopping():
            client = self._accept()
            if client is None:
                continue
            peer = client.getpeername()
            self._set_client(client)
            self.status_changed.emit(f"client connected {peer[0]}:{peer[1]}")
            self._serve_client(client)
            self._set_client(None)
            try:
                client.close()
            except OSError:
                pass
            if not self.stopping():
                self.status_changed.emit(
                    f"client disconnected; listening on "
                    f"{self._bind_addr}:{self._port}"
                )

        try:
            server.close()
        except OSError:
            pass
        self.status_changed.emit("disconnected")

    def _accept(self) -> socket.socket | None:
        assert self._server is not None
        try:
            client, _ = self._server.accept()
            client.settimeout(0.2)
            return client
        except socket.timeout:
            return None
        except OSError as exc:
            if not self.stopping():
                self.error_occurred.emit(f"accept error: {exc}")
            return None

    def _serve_client(self, client: socket.socket) -> None:
        while not self.stopping():
            try:
                data = client.recv(4096)
            except socket.timeout:
                continue
            except OSError as exc:
                if not self.stopping():
                    self.error_occurred.emit(f"read error: {exc}")
                return
            if not data:
                return  # client closed
            self.data_received.emit(data, time.perf_counter())


class TcpServerConnection(Connection):
    """Listens for an incoming TCP connection (one client at a time)."""

    def __init__(self, bind_addr: str = "0.0.0.0", port: int = 0) -> None:
        super().__init__()
        self.bind_addr = bind_addr
        self.port = int(port)
        self._reader: _TcpServerReader | None = None

    def open(self) -> None:
        if self._open:
            return
        self._open = True
        reader = _TcpServerReader(self.bind_addr, self.port)
        self._reader = reader
        self._wire_worker(reader)
        reader.start()

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        if self._reader is not None:
            self._reader.request_stop()
        self._stop_worker()
        self._reader = None

    def send(self, data: bytes) -> None:
        if self._reader is None or not self._open:
            raise RuntimeError("server not running")
        self._reader.send(data)

    def config_summary(self) -> str:
        return f"TCP server {self.bind_addr}:{self.port}"
