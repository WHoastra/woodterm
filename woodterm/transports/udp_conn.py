"""UDP transport with unicast, multicast, and broadcast support.

Multicast membership uses ``IP_ADD_MEMBERSHIP`` with ``struct.pack`` and an
optional interface bind for multi-NIC offshore rigs. Broadcast sends enable
``SO_BROADCAST``. The reader uses ``recvfrom`` and reports the source address
alongside the data so multi-source UDP can be told apart.
"""

from __future__ import annotations

import socket
import struct
import threading
import time

from .base import Connection, ReaderWorker


class _UdpReader(ReaderWorker):
    """Reads datagrams and re-emits payload bytes with a perf_counter stamp.

    The source ``host:port`` is prepended to each datagram payload as a textual
    prefix so the data view can show where each datagram came from, e.g.::

        b"[239.1.1.1:11000] $GPGGA,..."
    """

    def __init__(self, sock: socket.socket, show_source: bool = True) -> None:
        super().__init__()
        self._sock = sock
        self._show_source = show_source

    def run(self) -> None:
        self.status_changed.emit("connected")
        while not self.stopping():
            try:
                data, addr = self._sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError as exc:
                if not self.stopping():
                    self.error_occurred.emit(f"read error: {exc}")
                break
            if not data:
                continue
            ts = time.perf_counter()
            if self._show_source:
                prefix = f"[{addr[0]}:{addr[1]}] ".encode("ascii", "replace")
                self.data_received.emit(prefix + data, ts)
            else:
                self.data_received.emit(data, ts)
        self.status_changed.emit("disconnected")


class UdpConnection(Connection):
    """UDP unicast / multicast / broadcast transport.

    Parameters
    ----------
    bind_addr, bind_port:
        Local bind for receiving. ``0.0.0.0`` binds all interfaces.
    remote_host, remote_port:
        Default destination for :meth:`send`.
    multicast_group:
        If set, join this multicast group on open.
    interface:
        Local interface IP to use for multicast membership / outgoing multicast
        (useful on multi-NIC rigs). Empty = default interface.
    broadcast:
        Enable ``SO_BROADCAST`` for broadcast sends.
    show_source:
        Prefix received data with the source address.
    """

    def __init__(
        self,
        bind_addr: str = "0.0.0.0",
        bind_port: int = 0,
        remote_host: str = "",
        remote_port: int = 0,
        multicast_group: str = "",
        interface: str = "",
        broadcast: bool = False,
        show_source: bool = True,
    ) -> None:
        super().__init__()
        self.bind_addr = bind_addr
        self.bind_port = int(bind_port)
        self.remote_host = remote_host
        self.remote_port = int(remote_port) if remote_port else 0
        self.multicast_group = multicast_group.strip()
        self.interface = interface.strip()
        self.broadcast = broadcast
        self.show_source = show_source
        self._sock: socket.socket | None = None
        self._send_lock = threading.Lock()

    def open(self) -> None:
        if self._open:
            return
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # SO_REUSEPORT helps multiple listeners on the same multicast port.
        if hasattr(socket, "SO_REUSEPORT"):
            try:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except OSError:
                pass

        if self.broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

        # For multicast receive, bind to the group/port (or all interfaces).
        bind_target = self.bind_addr
        sock.bind((bind_target, self.bind_port))

        if self.multicast_group:
            self._join_multicast(sock)

        sock.settimeout(0.2)
        self._sock = sock
        self._open = True

        worker = _UdpReader(sock, show_source=self.show_source)
        self._wire_worker(worker)
        worker.start()

    def _join_multicast(self, sock: socket.socket) -> None:
        group_bin = socket.inet_aton(self.multicast_group)
        if self.interface:
            iface_bin = socket.inet_aton(self.interface)
            mreq = struct.pack("4s4s", group_bin, iface_bin)
            # Set outgoing multicast interface too.
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, iface_bin)
        else:
            mreq = struct.pack("4sl", group_bin, socket.INADDR_ANY)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        # Allow loopback so a sender on the same host can be observed.
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 8)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
        except OSError:
            pass

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        self._stop_worker()
        if self._sock is not None:
            if self.multicast_group:
                try:
                    group_bin = socket.inet_aton(self.multicast_group)
                    if self.interface:
                        iface_bin = socket.inet_aton(self.interface)
                        mreq = struct.pack("4s4s", group_bin, iface_bin)
                    else:
                        mreq = struct.pack("4sl", group_bin, socket.INADDR_ANY)
                    self._sock.setsockopt(
                        socket.IPPROTO_IP, socket.IP_DROP_MEMBERSHIP, mreq
                    )
                except OSError:
                    pass
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def send(self, data: bytes) -> None:
        if self._sock is None or not self._open:
            raise RuntimeError("socket not open")
        # Multicast send target defaults to the group if no remote host set.
        host = self.remote_host or self.multicast_group
        if not host or not self.remote_port:
            raise RuntimeError("no remote host/port configured for send")
        with self._send_lock:
            self._sock.sendto(data, (host, self.remote_port))

    def config_summary(self) -> str:
        if self.multicast_group:
            return f"UDP :{self.bind_port} mcast {self.multicast_group}"
        if self.broadcast:
            return f"UDP :{self.bind_port} bcast"
        return f"UDP :{self.bind_port}"
