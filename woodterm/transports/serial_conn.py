"""Serial transport backed by pyserial."""

from __future__ import annotations

import time
from typing import List, Tuple

import serial
from serial.tools import list_ports

from .base import Connection, ReaderWorker

# Standard rates offered in the UI; the field also accepts arbitrary integers.
STANDARD_BAUD_RATES = [
    300, 600, 1200, 2400, 4800, 9600, 14400, 19200, 28800, 38400,
    57600, 115200, 230400, 460800, 921600,
]

_PARITY_MAP = {
    "N": serial.PARITY_NONE,
    "E": serial.PARITY_EVEN,
    "O": serial.PARITY_ODD,
    "M": serial.PARITY_MARK,
    "S": serial.PARITY_SPACE,
}

_BYTESIZE_MAP = {
    5: serial.FIVEBITS,
    6: serial.SIXBITS,
    7: serial.SEVENBITS,
    8: serial.EIGHTBITS,
}

_STOPBITS_MAP = {
    1: serial.STOPBITS_ONE,
    1.5: serial.STOPBITS_ONE_POINT_FIVE,
    2: serial.STOPBITS_TWO,
}

# Flow-control modes -> (xonxoff, rtscts, dsrdtr)
_FLOW_MAP = {
    "none": (False, False, False),
    "xonxoff": (True, False, False),
    "rtscts": (False, True, False),
    "dsrdtr": (False, False, True),
}


def list_serial_ports() -> List[Tuple[str, str, str]]:
    """Return ``(device, description, hwid)`` for each available serial port."""
    ports = []
    for p in list_ports.comports():
        ports.append((p.device, p.description or "", p.hwid or ""))
    return ports


class _SerialReader(ReaderWorker):
    """Blocking read loop for a serial port."""

    def __init__(self, ser: serial.Serial) -> None:
        super().__init__()
        self._ser = ser

    def run(self) -> None:
        self.status_changed.emit("connected")
        while not self.stopping():
            try:
                data = self._ser.read(1024)  # blocks up to timeout=0.1s
            except serial.SerialException as exc:
                if not self.stopping():
                    self.error_occurred.emit(f"read error: {exc}")
                break
            except Exception as exc:  # noqa: BLE001 - surface anything unexpected
                if not self.stopping():
                    self.error_occurred.emit(f"read error: {exc}")
                break
            if data:
                self.data_received.emit(bytes(data), time.perf_counter())
        self.status_changed.emit("disconnected")


class SerialConnection(Connection):
    """A serial port transport implementing the :class:`Connection` interface."""

    def __init__(
        self,
        port: str,
        baudrate: int = 9600,
        bytesize: int = 8,
        parity: str = "N",
        stopbits: float = 1,
        flow: str = "none",
    ) -> None:
        super().__init__()
        self.port = port
        self.baudrate = int(baudrate)
        self.bytesize = int(bytesize)
        self.parity = parity.upper()[:1]
        self.stopbits = stopbits
        self.flow = flow.lower()
        self._ser: serial.Serial | None = None

    def open(self) -> None:
        if self._open:
            return
        xonxoff, rtscts, dsrdtr = _FLOW_MAP.get(self.flow, (False, False, False))
        self._ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=_BYTESIZE_MAP.get(self.bytesize, serial.EIGHTBITS),
            parity=_PARITY_MAP.get(self.parity, serial.PARITY_NONE),
            stopbits=_STOPBITS_MAP.get(self.stopbits, serial.STOPBITS_ONE),
            timeout=0.1,
            write_timeout=2.0,
            xonxoff=xonxoff,
            rtscts=rtscts,
            dsrdtr=dsrdtr,
        )
        self._open = True
        worker = _SerialReader(self._ser)
        self._wire_worker(worker)
        worker.start()

    def close(self) -> None:
        if not self._open:
            return
        self._open = False
        self._stop_worker()
        if self._ser is not None:
            try:
                self._ser.close()
            except Exception:  # noqa: BLE001
                pass
            self._ser = None

    def send(self, data: bytes) -> None:
        if self._ser is None or not self._open:
            raise RuntimeError("serial port is not open")
        self._ser.write(data)

    def config_summary(self) -> str:
        parity = self.parity if self.parity else "N"
        stop = "1.5" if self.stopbits == 1.5 else str(int(self.stopbits))
        framing = f"{self.bytesize}{parity}{stop}"
        return f"{self.port} @ {self.baudrate} {framing}"
