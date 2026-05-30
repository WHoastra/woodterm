"""Hex formatting utilities for display and for parsing user send input."""

from __future__ import annotations

from typing import List

# Printable ASCII range for the "ascii" column of a hex dump.
_PRINTABLE_MIN = 0x20
_PRINTABLE_MAX = 0x7E


def bytes_to_hex_display(data: bytes, group: int = 1, uppercase: bool = True) -> str:
    """Render ``data`` as space-separated hex pairs, e.g. ``24 47 50 47``.

    ``group`` controls how many bytes are joined before inserting a wider gap
    (``group=1`` gives the classic byte-by-byte spacing).
    """
    fmt = "{:02X}" if uppercase else "{:02x}"
    hexes = [fmt.format(b) for b in data]
    if group <= 1:
        return " ".join(hexes)

    chunks: List[str] = []
    for i in range(0, len(hexes), group):
        chunks.append("".join(hexes[i : i + group]))
    return " ".join(chunks)


def hex_string_to_bytes(hex_str: str) -> bytes:
    """Parse a user-entered hex string into bytes.

    Accepts a wide variety of separators and prefixes::

        "24 47 50"      -> b'$GP'
        "24,47,50"      -> b'$GP'
        "0x24 0x47"     -> b'$G'
        "244750"        -> b'$GP'

    Raises ``ValueError`` on odd digit counts or non-hex characters so the UI
    can surface a clear message.
    """
    if hex_str is None:
        raise ValueError("empty hex input")

    cleaned = (
        hex_str.replace("0x", " ")
        .replace("0X", " ")
        .replace(",", " ")
        .replace("-", " ")
        .replace(":", " ")
        .replace("\t", " ")
        .replace("\n", " ")
    )
    tokens = cleaned.split()

    if tokens and all(len(tok) <= 2 for tok in tokens):
        # Space/comma separated byte tokens like "24 47 50" or "2 47".
        normalized = "".join(tok.zfill(2) for tok in tokens)
    else:
        # Treat as one continuous hex run (with separators removed).
        normalized = "".join(tokens)

    if len(normalized) % 2 != 0:
        raise ValueError(f"hex string has odd digit count: {normalized!r}")

    try:
        return bytes.fromhex(normalized)
    except ValueError as exc:
        raise ValueError(f"invalid hex input: {exc}") from exc


def _ascii_cell(b: int) -> str:
    return chr(b) if _PRINTABLE_MIN <= b <= _PRINTABLE_MAX else "."


def mixed_dump(data: bytes, width: int = 16, base_offset: int = 0) -> List[str]:
    """Classic hex-editor dump: ``offset | hex bytes | ascii``.

    Returns a list of formatted lines (one per ``width`` bytes).
    """
    lines: List[str] = []
    for i in range(0, len(data), width):
        chunk = data[i : i + width]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        # Pad hex column so the ascii column lines up on short final rows.
        hex_part = hex_part.ljust(width * 3 - 1)
        ascii_part = "".join(_ascii_cell(b) for b in chunk)
        lines.append(f"{base_offset + i:08X}  {hex_part}  {ascii_part}")
    return lines
