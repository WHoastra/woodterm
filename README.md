# Wood Term

**Wood Term** is a cross-platform serial + network terminal for offshore survey
device testing — real-time ingestion, display, and logging of serial and
IP-based sensor data (GNSS, gyro, MRU, USBL, echo sounders, DP systems).

*Author: Woody Straley / Whoastra Labs*

---

## Features

- **Four transports**, all behind one `Connection` abstraction:
  - **Serial** (pyserial) — arbitrary baud, configurable framing & flow control,
    live port enumeration with descriptions/hwid.
  - **TCP client** — connect out, optional auto-reconnect with backoff.
  - **TCP server** — accept one client at a time, shows the connected peer.
  - **UDP** — unicast, **multicast** (`IP_ADD_MEMBERSHIP`, interface bind for
    multi-NIC rigs), and **broadcast** (`SO_BROADCAST`); source address shown
    per datagram.
- **Concurrency**: every connection runs its blocking read loop in a dedicated
  `QThread` worker. The GUI thread only renders. Each chunk is timestamped at
  ingestion with `time.perf_counter()` (ground truth for rate/latency).
- **Tabbed UI** — each tab is an independent session with its own connection,
  data view, and logging.
- **Data view** — ASCII / HEX / Mixed (hex-editor) display modes, line vs raw
  stream modes with configurable delimiter (CR/LF/CRLF), per-line timestamps,
  auto-scroll, pause/resume, right-click copy/copy-as-hex/clear, 50k-line
  rolling buffer.
- **NMEA-0183** checksum validation inline (green ✓ / red ✗) in line mode.
- **Message rate (Hz)** over a rolling 1-second window, plus RX/TX byte counts
  and elapsed time, per session.
- **Logging** — raw byte log (`.raw`) and timestamped text log (`.log`), with
  optional size-based rotation.
- **Dark theme** styled for survey/offshore use.

## Requirements

- Python 3.11+
- [PySide6](https://pypi.org/project/PySide6/)
- [pyserial](https://pypi.org/project/pyserial/)

## Install & Run (development)

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -e .
woodterm
```

Or run directly without installing:

```bash
pip install PySide6 pyserial
python -m woodterm.app
```

## Build a single-file Windows .exe

```bash
pip install -e ".[dev]"
pyinstaller woodterm.spec
# -> dist/WoodTerm.exe
```

(An optional `assets/woodterm_icon.ico` is picked up automatically for the exe
icon if present.)

## Project layout

```
woodterm/
├── woodterm/
│   ├── app.py                # QApplication entry point
│   ├── transports/           # Connection abstraction + serial/tcp/udp transports
│   ├── ui/                   # main window, session tab, panels, data view
│   ├── parsers/              # NMEA-0183 + hex formatting
│   └── logging/              # raw + timestamped session logging
├── assets/woodterm_icon.png
├── pyproject.toml
├── woodterm.spec             # PyInstaller build config
└── README.md
```

## Architecture notes

- **No asyncio.** All concurrency is `QThread` workers communicating with the
  GUI via Qt signals — see `woodterm/transports/base.py`.
- The UI never knows which transport is underneath; it talks only to
  `Connection` (`open` / `close` / `send` / `is_open` / `config_summary`) and
  the `data_received` / `status_changed` / `error_occurred` signals.
- Timestamps are captured the instant data arrives in the reader thread, before
  any processing.
