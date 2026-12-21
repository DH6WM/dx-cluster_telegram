import json

from dxbot.spots import parse_spot
from dxbot.users import UserStore, matching_users, parse_filter_values, spot_matches_user

RADIUS = ("DL", "OE")


def spot(dx="3D2XYZ", spotter="DL1ABC"):
    return parse_spot(f"DX de {spotter}:  14025.0  {dx}  CW  1234Z")


def user(**kw):
    base = {"status": "active", "prefix": [], "suffix": [], "call": [], "radius": "off"}
    base.update(kw)
    return base


def test_filters():
    assert spot_matches_user(user(prefix=["3D2"]), spot(), RADIUS)
    assert spot_matches_user(user(suffix=["XYZ"]), spot(), RADIUS)
    assert spot_matches_user(user(call=["3D2XYZ"]), spot(), RADIUS)
    assert not spot_matches_user(user(call=["3D2XY"]), spot(), RADIUS)
    assert not spot_matches_user(user(), spot(), RADIUS)  # no filter, no message


def test_radius_needs_nearby_spotter():
    u = user(prefix=["3D2"], radius="on")
    assert spot_matches_user(u, spot(spotter="DL1ABC"), RADIUS)
    assert not spot_matches_user(u, spot(spotter="W1AW"), RADIUS)


def test_parse_filter_values():
    assert parse_filter_values(["dl,", "oe", "hb9,f"]) == ["DL", "OE", "HB9", "F"]
    assert parse_filter_values([]) == []


def test_store_roundtrip_and_existing_format(tmp_path):
    path = tmp_path / "user_config.json"
    path.write_text(json.dumps({"42": user(username="Willi", role="admin", prefix=["3D2"])}), encoding="utf-8")
    store = UserStore(path)
    assert store.load()
    assert store.find("@willi") == "42"
    assert store.find("42") == "42"
    assert store.recipients("admin") == ["42"]
    assert store.recipients("active") == ["42"]

    is_new, changed = store.ensure_user(99, "neu")
    assert is_new and changed
    store.save()
    assert json.loads(path.read_text(encoding="utf-8"))["99"]["status"] == "new"
    assert not (tmp_path / "user_config.json.tmp").exists()


def test_missing_file_is_empty(tmp_path):
    store = UserStore(tmp_path / "nope.json")
    assert not store.load()
    assert store.users == {}


def test_matching_users_skips_inactive(tmp_path):
    store = UserStore(tmp_path / "u.json")
    store.users = {
        "1": user(prefix=["3D2"]),
        "2": user(prefix=["3D2"], status="inactive"),
        "3": user(prefix=["ZS"]),
    }
    assert [cid for cid, _ in matching_users(store, spot(), RADIUS)] == ["1"]
