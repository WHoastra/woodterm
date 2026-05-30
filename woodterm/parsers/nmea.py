"""NMEA-0183 sentence detection and checksum validation.

NMEA-0183 sentences begin with ``$`` (conventional) or ``!`` (encapsulation,
e.g. AIS) and are optionally terminated by a ``*XX`` checksum where ``XX`` is
the two-hex-digit XOR of every character between the leading delimiter and the
``*``.

This module is intentionally dependency-free so it can be unit tested and reused
outside the GUI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class NmeaResult:
    """Outcome of inspecting a single line of text for NMEA content."""

    is_nmea: bool
    has_checksum: bool
    checksum_valid: Optional[bool]  # None when there is no checksum to validate
    talker: str = ""
    sentence_type: str = ""
    expected: Optional[int] = None  # computed checksum (int) when has_checksum
    received: Optional[int] = None  # checksum read from the sentence


def _strip(line: str) -> str:
    """Strip line endings and surrounding whitespace."""
    return line.strip().rstrip("\r\n").strip()


def is_nmea_sentence(line: str) -> bool:
    """Return True if ``line`` looks like an NMEA-0183 sentence."""
    s = _strip(line)
    return len(s) >= 1 and s[0] in ("$", "!")


def compute_checksum(payload: str) -> int:
    """XOR every character in ``payload`` (the part between ``$``/``!`` and ``*``)."""
    cs = 0
    for ch in payload:
        cs ^= ord(ch)
    return cs & 0xFF


def parse(line: str) -> NmeaResult:
    """Inspect ``line`` and return a :class:`NmeaResult`.

    Never raises — malformed input simply yields ``is_nmea=False`` or
    ``checksum_valid=False`` as appropriate.
    """
    s = _strip(line)
    if not s or s[0] not in ("$", "!"):
        return NmeaResult(is_nmea=False, has_checksum=False, checksum_valid=None)

    body = s[1:]  # everything after the leading delimiter

    talker = ""
    sentence_type = ""
    # Address field is up to the first comma.
    addr = body.split(",", 1)[0]
    addr = addr.split("*", 1)[0]
    if len(addr) >= 5:
        talker = addr[:2]
        sentence_type = addr[2:5]
    elif len(addr) >= 3:
        # Proprietary 'P' sentences (e.g. PGRMC) or short forms.
        talker = addr[:1]
        sentence_type = addr[1:]
    else:
        sentence_type = addr

    if "*" not in body:
        return NmeaResult(
            is_nmea=True,
            has_checksum=False,
            checksum_valid=None,
            talker=talker,
            sentence_type=sentence_type,
        )

    payload, _, cs_text = body.partition("*")
    cs_text = cs_text.strip()[:2]
    expected = compute_checksum(payload)

    received: Optional[int]
    try:
        received = int(cs_text, 16)
    except ValueError:
        received = None

    valid = received is not None and received == expected
    return NmeaResult(
        is_nmea=True,
        has_checksum=True,
        checksum_valid=valid,
        talker=talker,
        sentence_type=sentence_type,
        expected=expected,
        received=received,
    )


def validate_checksum(line: str) -> Optional[bool]:
    """Convenience wrapper: True/False if a checksum is present, else None."""
    result = parse(line)
    return result.checksum_valid
