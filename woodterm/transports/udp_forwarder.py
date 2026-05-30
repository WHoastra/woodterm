"""Send-only UDP forwarder for repeating received data out over the network.

This is deliberately *not* a full :class:`Connection` — it has no reader thread
because forwarding only ever sends. A session feeds it the bytes it receives so
the data can be re-broadcast (e.g. serial NMEA in → UDP out to the rig network).

Supports unicast, broadcast (``SO_BROADCAST``), and multicast (with a
configurable TTL and optional outgoing interface for multi-NIC rigs).
"""

from __future__ import annotations

import socket
import threading


def is_multicast(host: str) -> bool:
    """True if ``host`` is an IPv4 multicast address (224.0.0.0–239.255.255.255)."""
    try:
        first = int(host.split(".", 1)[0])
    except (ValueError, IndexError):
        return False
    return 224 <= first <= 239


class UdpForwarder:
    """A lightweight UDP sender used to repeat received data to a destination."""

    def __init__(
        self,
        host: str,
        port: int,
        broadcast: bool = False,
        ttl: int = 1,
        interface: str = "",
    ) -> None:
        self.host = host.strip()
        self.port = int(port)
        self.broadcast = broadcast
        self.ttl = int(ttl)
        self.interface = interface.strip()
        self._sock: socket.socket | None = None
        self._lock = threading.Lock()

    def open(self) -> None:
        if not self.host or not self.port:
            raise ValueError("forward destination host/port required")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        if self.broadcast:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        if is_multicast(self.host):
            sock.setsockopt(
                socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, max(1, self.ttl)
            )
            if self.interface:
                sock.setsockopt(
                    socket.IPPROTO_IP,
                    socket.IP_MULTICAST_IF,
                    socket.inet_aton(self.interface),
                )
        self._sock = sock

    def send(self, data: bytes) -> int:
        """Forward ``data`` to the destination. Returns bytes sent."""
        if self._sock is None:
            raise RuntimeError("forwarder not open")
        with self._lock:
            self._sock.sendto(data, (self.host, self.port))
        return len(data)

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None

    def summary(self) -> str:
        kind = "mcast" if is_multicast(self.host) else ("bcast" if self.broadcast else "")
        tag = f" {kind}" if kind else ""
        return f"{self.host}:{self.port}{tag}"
