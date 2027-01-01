"""Parsing of DX cluster spot lines, band and mode detection.

Everything in here is pure (no network, no files) so it is easy to test.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Amateur radio bands as allowed in Germany (kHz). Other countries may have
# slightly different edges, but spots outside these ranges are not usable here.
BANDS: dict[str, tuple[float, float]] = {
    "160m": (1800, 2000),
    "80m": (3500, 3800),
    "60m": (5351.5, 5366.5),
    "40m": (7000, 7200),
    "30m": (10100, 10150),
    "20m": (14000, 14350),
    "17m": (18068, 18168),
    "15m": (21000, 21450),
    "12m": (24890, 24990),
    "10m": (28000, 29700),
    "6m": (50000, 54000),
    "4m": (70000, 70500),
    "2m": (144000, 146000),
    "70cm": (430000, 440000),
}

KNOWN_MODES = [
    # Digital modes
    "FT8", "FT4", "JT65", "JT9", "PSK31", "PSK63", "PSK125", "RTTY", "OLIVIA",
    "MFSK", "MSK144", "JS8", "ROS", "THOR", "THROB", "CONTESTIA", "DOMINOEX",
    "HELL", "SSTV", "CW", "PACKET", "PACTOR", "WINMOR", "VARA", "ARDOP", "ATV",
    # Voice modes
    "SSB", "LSB", "USB", "AM", "FM", "DV", "DSTAR", "FREEDV", "C4FM", "DMR",
    # Satellite / telemetry modes
    "BPSK", "AFSK", "FSK", "GMSK", "QPSK", "AX.25",
    # Special / exotic modes
    "WSPR", "FSQ", "MT63", "FELDHELL", "Q15X25", "NBEMS", "EASYPAL",
]

# Fixed order (longest first, e.g. C4FM before FM) and whole words only, so
# that "HELLO" is not detected as HELL and "JAMES" not as AM.
MODE_PATTERNS = [
    (mode, re.compile(rf"(?<![A-Z0-9]){re.escape(mode)}(?![A-Z0-9])"))
    for mode in sorted(dict.fromkeys(KNOWN_MODES), key=len, reverse=True)
]

# FT8 centre frequencies per band (kHz), used when the comment names no mode.
FT8_FREQS_BY_BAND: dict[str, list[float]] = {
    "160m": [1840],
    "80m": [3573],
    "60m": [5357],
    "40m": [7074],
    "30m": [10136],
    "20m": [14074],
    "17m": [18100],
    "15m": [21074],
    "12m": [24915],
    "10m": [28074],
    "6m": [50313, 50323],
    "4m": [70154],
    "2m": [144174],
}
FT8_TOLERANCE_LOW = 0.2   # kHz below the centre frequency
FT8_TOLERANCE_HIGH = 3.0  # kHz above the centre frequency (FT8 audio passband)

# "DX de <spotter>: <freq> <dx call> <comment> <hhmm>Z"
# The spotter may contain '/', '-' and '#' (e.g. OE1ABC/P, DK9IP-# from the RBN).
SPOT_RE = re.compile(
    r"^DX de ([A-Z0-9/#-]+):\s+([0-9.]+)\s+([A-Z0-9/]+)\s+(.*?)\s*(\d{4}Z)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Spot:
    sender_call: str
    frequency: float  # kHz
    target_call: str
    comment: str
    time_utc: str     # e.g. "1234Z"
    band: str
    mode: str | None


def get_band_from_frequency(freq_khz: float) -> str:
    """Return the band name, "LW" below 160m, "SHF" above 70cm or "unknown"."""
    if freq_khz < 0:
        return "unknown"
    if freq_khz < 1800:
        return "LW"
    if freq_khz > 440000:
        return "SHF"
    for band, (fmin, fmax) in BANDS.items():
        if fmin <= freq_khz <= fmax:
            return band
    return "unknown"


def detect_mode(frequency_khz: float, comment: str, band: str) -> str | None:
    """Guess the mode from the spot comment, or from typical FT8 frequencies."""
    comment_upper = comment.upper()
    for mode, pattern in MODE_PATTERNS:
        if pattern.search(comment_upper):
            return mode

    for center in FT8_FREQS_BY_BAND.get(band, []):
        if center - FT8_TOLERANCE_LOW <= frequency_khz <= center + FT8_TOLERANCE_HIGH:
            return "FT8"
    return None


def is_spot_line(line: str) -> bool:
    return line.startswith("DX de ")


def parse_spot(line: str) -> Spot:
    """Parse one "DX de ..." line. Raises ValueError if it does not match."""
    match = SPOT_RE.match(line.strip())
    if not match:
        raise ValueError(f"Not a valid DX spot line: {line!r}")

    sender_call, frequency_str, target_call, comment, time_utc = match.groups()
    frequency = float(frequency_str)
    band = get_band_from_frequency(frequency)
    comment = comment.strip()
    return Spot(
        # Upper case, because user filters are stored in upper case
        sender_call=sender_call.upper(),
        frequency=frequency,
        target_call=target_call.upper(),
        comment=comment,
        time_utc=time_utc,
        band=band,
        mode=detect_mode(frequency, comment, band),
    )
