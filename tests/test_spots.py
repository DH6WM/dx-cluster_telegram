import pytest

from dxbot.spots import detect_mode, get_band_from_frequency, parse_spot


@pytest.mark.parametrize("freq, band", [
    (1840, "160m"), (3573, "80m"), (5357, "60m"), (7074, "40m"), (10136, "30m"),
    (14074, "20m"), (18100, "17m"), (21074, "15m"), (24915, "12m"), (28074, "10m"),
    (50313, "6m"), (70154, "4m"), (144174, "2m"), (432100, "70cm"),
    (1000, "LW"), (1296000, "SHF"), (4000, "unknown"), (-1, "unknown"),
])
def test_band(freq, band):
    assert get_band_from_frequency(freq) == band


@pytest.mark.parametrize("comment, expected", [
    ("CW 599", "CW"),
    ("tnx qso ft8", "FT8"),
    ("C4FM repeater", "C4FM"),    # longest match first, not FM
    ("HELLO from JAMES", None),   # no partial words (HELL, AM)
    ("up 2 SSB", "SSB"),
])
def test_mode_from_comment(comment, expected):
    assert detect_mode(3700, comment, "80m") == expected


def test_mode_from_ft8_frequency():
    assert detect_mode(14075.5, "", "20m") == "FT8"
    assert detect_mode(14080, "", "20m") is None


def test_parse_regular_spot():
    spot = parse_spot("DX de DL1ABC:     14025.0  3d2xyz       CW up 1                        1234Z")
    assert spot.sender_call == "DL1ABC"
    assert spot.target_call == "3D2XYZ"
    assert spot.frequency == 14025.0
    assert spot.band == "20m"
    assert spot.mode == "CW"
    assert spot.comment == "CW up 1"
    assert spot.time_utc == "1234Z"


@pytest.mark.parametrize("spotter", ["DK9IP-#", "OE1ABC/P"])
def test_parse_special_spotters(spotter):
    spot = parse_spot(f"DX de {spotter}:  7074.0  JA1XYZ  FT8 -12 dB  0815Z")
    assert spot.sender_call == spotter


def test_parse_invalid_line():
    with pytest.raises(ValueError):
        parse_spot("DX de garbage")
    with pytest.raises(ValueError):
        parse_spot("WWV de W0MU <18>:   SFI=70, A=5, K=1")
