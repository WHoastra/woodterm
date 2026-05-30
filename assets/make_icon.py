"""Generate assets/woodterm_icon.png (and optionally .ico) with stdlib only.

Run once to (re)create the app icon — no Pillow required::

    python assets/make_icon.py

Design: deep-navy background, an accent-bordered panel, and a cyan "signal"
waveform evoking a sensor data stream, with a magenta marker dot.
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

SIZE = 256

# Palette (matches woodterm/ui/theme.py).
BG = (0x1A, 0x1A, 0x2E)
PANEL = (0x16, 0x21, 0x3E)
ACCENT = (0x0F, 0x34, 0x60)
HIGHLIGHT = (0xE9, 0x45, 0x60)
CYAN = (0x4F, 0xC3, 0xF7)
PURPLE = (0xCE, 0x93, 0xD8)


def new_canvas(color):
    return [[list(color) for _ in range(SIZE)] for _ in range(SIZE)]


def fill_rect(px, x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(SIZE, y1)):
        row = px[y]
        for x in range(max(0, x0), min(SIZE, x1)):
            row[x] = list(color)


def border_rect(px, x0, y0, x1, y1, color, w):
    fill_rect(px, x0, y0, x1, y0 + w, color)
    fill_rect(px, x0, y1 - w, x1, y1, color)
    fill_rect(px, x0, y0, x0 + w, y1, color)
    fill_rect(px, x1 - w, y0, x1, y1, color)


def plot(px, x, y, color):
    if 0 <= x < SIZE and 0 <= y < SIZE:
        px[y][x] = list(color)


def thick_dot(px, cx, cy, r, color):
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                plot(px, cx + dx, cy + dy, color)


def draw_wave(px, color, amp, phase, baseline, thickness):
    for x in range(28, SIZE - 28):
        t = (x - 28) / (SIZE - 56)
        y = baseline + int(amp * math.sin(2 * math.pi * (1.6 * t) + phase))
        for ty in range(-thickness, thickness + 1):
            plot(px, x, y + ty, color)


def write_png(path: Path, px) -> None:
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)  # filter type 0
        for x in range(SIZE):
            raw.extend(px[y][x])
    compressed = zlib.compress(bytes(raw), 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)  # 8-bit RGB
    with open(path, "wb") as f:
        f.write(sig)
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", compressed))
        f.write(chunk(b"IEND", b""))


def main() -> None:
    px = new_canvas(BG)
    # Panel.
    fill_rect(px, 24, 24, SIZE - 24, SIZE - 24, PANEL)
    border_rect(px, 24, 24, SIZE - 24, SIZE - 24, ACCENT, 6)
    # Signal waveforms.
    draw_wave(px, CYAN, 34, 0.0, 118, 2)
    draw_wave(px, PURPLE, 20, 1.2, 168, 1)
    # Marker dot at a wave crest.
    thick_dot(px, 92, 84, 9, HIGHLIGHT)

    out_dir = Path(__file__).resolve().parent
    write_png(out_dir / "woodterm_icon.png", px)
    print(f"wrote {out_dir / 'woodterm_icon.png'}")


if __name__ == "__main__":
    main()
