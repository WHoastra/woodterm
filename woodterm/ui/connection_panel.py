"""Transport selector + per-transport config widgets.

The panel builds the right :class:`~woodterm.transports.base.Connection` for the
selected transport when the user clicks *Connect*, and emits it via
:attr:`connect_requested`. The session tab owns the connection and its lifecycle;
the panel only knows how to gather config and reflect connected state.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..transports.base import Connection
from ..transports.serial_conn import (
    STANDARD_BAUD_RATES,
    SerialConnection,
    list_serial_ports,
)
from ..transports.tcp_client import TcpClientConnection
from ..transports.tcp_server import TcpServerConnection
from ..transports.udp_conn import UdpConnection

_TRANSPORTS = ["Serial", "TCP Client", "TCP Server", "UDP"]

_PARITY_OPTIONS = [
    ("None", "N"),
    ("Even", "E"),
    ("Odd", "O"),
    ("Mark", "M"),
    ("Space", "S"),
]

_FLOW_OPTIONS = [
    ("None", "none"),
    ("XON/XOFF", "xonxoff"),
    ("RTS/CTS", "rtscts"),
    ("DSR/DTR", "dsrdtr"),
]


class ConnectionPanel(QWidget):
    """Connection configuration panel with a Connect/Disconnect button."""

    connect_requested = Signal(object)   # emits a built Connection
    disconnect_requested = Signal()
    error = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._connected = False
        self._build_ui()
        self._refresh_ports()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        box = QGroupBox("Connection")
        outer = QVBoxLayout(box)

        # Transport type row.
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Transport:"))
        self._type_combo = QComboBox()
        self._type_combo.addItems(_TRANSPORTS)
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_row.addWidget(self._type_combo)
        type_row.addStretch(1)

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setProperty("accent", True)
        self._connect_btn.clicked.connect(self._on_connect_clicked)
        type_row.addWidget(self._connect_btn)
        outer.addLayout(type_row)

        # Per-transport config pages.
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_serial_page())
        self._stack.addWidget(self._build_tcp_client_page())
        self._stack.addWidget(self._build_tcp_server_page())
        self._stack.addWidget(self._build_udp_page())
        outer.addWidget(self._stack)

        root.addWidget(box)

    # --- pages ------------------------------------------------------------
    def _build_serial_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)

        port_row = QHBoxLayout()
        self._port_combo = QComboBox()
        self._port_combo.setMinimumWidth(220)
        port_row.addWidget(self._port_combo, 1)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._refresh_ports)
        port_row.addWidget(refresh)
        port_holder = QWidget()
        port_holder.setLayout(port_row)
        form.addRow("Port:", port_holder)

        self._baud_combo = QComboBox()
        self._baud_combo.setEditable(True)  # arbitrary custom baud allowed
        self._baud_combo.addItems([str(b) for b in STANDARD_BAUD_RATES])
        self._baud_combo.setCurrentText("9600")
        form.addRow("Baud:", self._baud_combo)

        self._bytesize_combo = QComboBox()
        self._bytesize_combo.addItems(["5", "6", "7", "8"])
        self._bytesize_combo.setCurrentText("8")
        form.addRow("Data bits:", self._bytesize_combo)

        self._parity_combo = QComboBox()
        for label, _ in _PARITY_OPTIONS:
            self._parity_combo.addItem(label)
        form.addRow("Parity:", self._parity_combo)

        self._stopbits_combo = QComboBox()
        self._stopbits_combo.addItems(["1", "1.5", "2"])
        form.addRow("Stop bits:", self._stopbits_combo)

        self._flow_combo = QComboBox()
        for label, _ in _FLOW_OPTIONS:
            self._flow_combo.addItem(label)
        form.addRow("Flow control:", self._flow_combo)

        return page

    def _build_tcp_client_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self._tc_host = QLineEdit("127.0.0.1")
        form.addRow("Host:", self._tc_host)
        self._tc_port = QSpinBox()
        self._tc_port.setRange(1, 65535)
        self._tc_port.setValue(4001)
        form.addRow("Port:", self._tc_port)
        self._tc_reconnect = QCheckBox("Auto-reconnect (with backoff)")
        form.addRow("", self._tc_reconnect)
        return page

    def _build_tcp_server_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self._ts_bind = QLineEdit("0.0.0.0")
        form.addRow("Bind address:", self._ts_bind)
        self._ts_port = QSpinBox()
        self._ts_port.setRange(1, 65535)
        self._ts_port.setValue(4001)
        form.addRow("Port:", self._ts_port)
        return page

    def _build_udp_page(self) -> QWidget:
        page = QWidget()
        form = QFormLayout(page)
        self._udp_bind = QLineEdit("0.0.0.0")
        form.addRow("Bind address:", self._udp_bind)
        self._udp_bind_port = QSpinBox()
        self._udp_bind_port.setRange(0, 65535)
        self._udp_bind_port.setValue(11000)
        form.addRow("Bind port:", self._udp_bind_port)

        self._udp_remote_host = QLineEdit("")
        self._udp_remote_host.setPlaceholderText("for send (optional)")
        form.addRow("Remote host:", self._udp_remote_host)
        self._udp_remote_port = QSpinBox()
        self._udp_remote_port.setRange(0, 65535)
        self._udp_remote_port.setValue(0)
        form.addRow("Remote port:", self._udp_remote_port)

        self._udp_mcast = QLineEdit("")
        self._udp_mcast.setPlaceholderText("e.g. 239.1.1.1 (optional)")
        form.addRow("Multicast group:", self._udp_mcast)
        self._udp_iface = QLineEdit("")
        self._udp_iface.setPlaceholderText("interface IP for multi-NIC (optional)")
        form.addRow("Interface:", self._udp_iface)

        self._udp_broadcast = QCheckBox("Enable broadcast (SO_BROADCAST)")
        form.addRow("", self._udp_broadcast)
        return page

    def _on_type_changed(self, index: int) -> None:
        self._stack.setCurrentIndex(index)

    # --- serial ports -----------------------------------------------------
    def _refresh_ports(self) -> None:
        current = self._port_combo.currentData()
        self._port_combo.clear()
        ports = list_serial_ports()
        if not ports:
            self._port_combo.addItem("(no ports found)", "")
        for device, desc, hwid in ports:
            label = device
            if desc:
                label += f" — {desc}"
            if hwid:
                label += f"  [{hwid}]"
            self._port_combo.addItem(label, device)
        if current:
            idx = self._port_combo.findData(current)
            if idx >= 0:
                self._port_combo.setCurrentIndex(idx)

    # --- connect / disconnect --------------------------------------------
    def _on_connect_clicked(self) -> None:
        if self._connected:
            self.disconnect_requested.emit()
            return
        try:
            conn = self.build_connection()
        except ValueError as exc:
            self.error.emit(str(exc))
            return
        self.connect_requested.emit(conn)

    def build_connection(self) -> Connection:
        """Construct a Connection from the current page. Raises ValueError."""
        idx = self._type_combo.currentIndex()
        if idx == 0:
            return self._build_serial_connection()
        if idx == 1:
            return TcpClientConnection(
                host=self._tc_host.text().strip(),
                port=self._tc_port.value(),
                auto_reconnect=self._tc_reconnect.isChecked(),
            )
        if idx == 2:
            return TcpServerConnection(
                bind_addr=self._ts_bind.text().strip() or "0.0.0.0",
                port=self._ts_port.value(),
            )
        # UDP
        return UdpConnection(
            bind_addr=self._udp_bind.text().strip() or "0.0.0.0",
            bind_port=self._udp_bind_port.value(),
            remote_host=self._udp_remote_host.text().strip(),
            remote_port=self._udp_remote_port.value(),
            multicast_group=self._udp_mcast.text().strip(),
            interface=self._udp_iface.text().strip(),
            broadcast=self._udp_broadcast.isChecked(),
        )

    def _build_serial_connection(self) -> SerialConnection:
        device = self._port_combo.currentData()
        if not device:
            raise ValueError("no serial port selected")
        try:
            baud = int(self._baud_combo.currentText().strip())
            if baud <= 0:
                raise ValueError
        except ValueError:
            raise ValueError("baud rate must be a positive integer")
        parity = _PARITY_OPTIONS[self._parity_combo.currentIndex()][1]
        flow = _FLOW_OPTIONS[self._flow_combo.currentIndex()][1]
        stop_text = self._stopbits_combo.currentText()
        stopbits = 1.5 if stop_text == "1.5" else int(stop_text)
        return SerialConnection(
            port=device,
            baudrate=baud,
            bytesize=int(self._bytesize_combo.currentText()),
            parity=parity,
            stopbits=stopbits,
            flow=flow,
        )

    # --- save / restore configuration ------------------------------------
    def get_config(self) -> dict:
        """Serialize all transport fields (every page) to a plain dict."""
        return {
            "transport": self._type_combo.currentText(),
            "serial": {
                "port": self._port_combo.currentData() or "",
                "baud": self._baud_combo.currentText(),
                "bytesize": self._bytesize_combo.currentText(),
                "parity": self._parity_combo.currentIndex(),
                "stopbits": self._stopbits_combo.currentText(),
                "flow": self._flow_combo.currentIndex(),
            },
            "tcp_client": {
                "host": self._tc_host.text(),
                "port": self._tc_port.value(),
                "reconnect": self._tc_reconnect.isChecked(),
            },
            "tcp_server": {
                "bind": self._ts_bind.text(),
                "port": self._ts_port.value(),
            },
            "udp": {
                "bind": self._udp_bind.text(),
                "bind_port": self._udp_bind_port.value(),
                "remote_host": self._udp_remote_host.text(),
                "remote_port": self._udp_remote_port.value(),
                "mcast": self._udp_mcast.text(),
                "iface": self._udp_iface.text(),
                "broadcast": self._udp_broadcast.isChecked(),
            },
        }

    def apply_config(self, cfg: dict) -> None:
        """Restore widget values from a config dict (only when disconnected)."""
        s = cfg.get("serial", {})
        self._baud_combo.setCurrentText(str(s.get("baud", "9600")))
        self._bytesize_combo.setCurrentText(str(s.get("bytesize", "8")))
        self._parity_combo.setCurrentIndex(int(s.get("parity", 0)))
        self._stopbits_combo.setCurrentText(str(s.get("stopbits", "1")))
        self._flow_combo.setCurrentIndex(int(s.get("flow", 0)))
        device = s.get("port", "")
        if device:
            idx = self._port_combo.findData(device)
            if idx < 0:
                # Keep the saved port even if it isn't currently present.
                self._port_combo.addItem(f"{device} (saved)", device)
                idx = self._port_combo.findData(device)
            if idx >= 0:
                self._port_combo.setCurrentIndex(idx)

        tc = cfg.get("tcp_client", {})
        self._tc_host.setText(str(tc.get("host", "127.0.0.1")))
        self._tc_port.setValue(int(tc.get("port", 4001)))
        self._tc_reconnect.setChecked(bool(tc.get("reconnect", False)))

        ts = cfg.get("tcp_server", {})
        self._ts_bind.setText(str(ts.get("bind", "0.0.0.0")))
        self._ts_port.setValue(int(ts.get("port", 4001)))

        u = cfg.get("udp", {})
        self._udp_bind.setText(str(u.get("bind", "0.0.0.0")))
        self._udp_bind_port.setValue(int(u.get("bind_port", 11000)))
        self._udp_remote_host.setText(str(u.get("remote_host", "")))
        self._udp_remote_port.setValue(int(u.get("remote_port", 0)))
        self._udp_mcast.setText(str(u.get("mcast", "")))
        self._udp_iface.setText(str(u.get("iface", "")))
        self._udp_broadcast.setChecked(bool(u.get("broadcast", False)))

        # Set transport last so the correct config page is shown.
        i = self._type_combo.findText(cfg.get("transport", "Serial"))
        if i >= 0:
            self._type_combo.setCurrentIndex(i)

    # --- state reflection -------------------------------------------------
    def set_connected(self, connected: bool) -> None:
        self._connected = connected
        self._connect_btn.setText("Disconnect" if connected else "Connect")
        self._connect_btn.setProperty("accent", not connected)
        # Re-polish so the dynamic 'accent' property restyles the button.
        self._connect_btn.style().unpolish(self._connect_btn)
        self._connect_btn.style().polish(self._connect_btn)
        # Fields are editable only when disconnected.
        self._type_combo.setEnabled(not connected)
        self._stack.setEnabled(not connected)
