import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from config import ConfigError, load_settings  # noqa: E402

ENV_VARS = (
    "DXBOT_ENV_FILE", "TELEGRAM_BOT_TOKEN", "TELNET_HOST", "TELNET_PORT", "TELNET_USER",
    "TELNET_PASSWORD", "RECONNECT_INTERVAL", "READ_TIMEOUT", "RADIUS_PREFIXES", "DATA_DIR", "LOG_DIR",
)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    # never pick up a real /etc/dx-cluster-bot/.env or ./.env during tests
    monkeypatch.setattr(config, "DEFAULT_ENV_FILES", ())


def write_env(tmp_path, text):
    path = tmp_path / ".env"
    path.write_text(text, encoding="utf-8")
    return path


def test_loads_values_from_env_file(tmp_path):
    env = write_env(tmp_path, (
        "TELEGRAM_BOT_TOKEN=123:abc\n"
        "TELNET_HOST=cluster.example\n"
        "TELNET_PORT=7300\n"
        "TELNET_USER=DL0ABC\n"
        "RADIUS_PREFIXES=dl, oe hb9\n"
        f"DATA_DIR={tmp_path / 'data'}\n"
    ))
    s = load_settings(str(env))
    assert s.bot_token == "123:abc"
    assert s.telnet_host == "cluster.example"
    assert s.telnet_port == 7300
    assert s.telnet_user == "DL0ABC"
    assert s.radius_prefixes == ("DL", "OE", "HB9")
    assert s.user_db_file == tmp_path / "data" / "user_config.json"
    assert s.log_dir == tmp_path / "data" / "log"
    assert s.env_file == env


def test_defaults(tmp_path):
    env = write_env(tmp_path, "TELEGRAM_BOT_TOKEN=x\nTELNET_HOST=h\n")
    s = load_settings(str(env))
    assert s.telnet_port == 23
    assert s.reconnect_interval == 10
    assert s.read_timeout == 600
    assert s.radius_prefixes == config.DEFAULT_RADIUS_PREFIXES
    assert s.data_dir == config.BASE_DIR


def test_env_file_from_variable(tmp_path, monkeypatch):
    env = write_env(tmp_path, "TELEGRAM_BOT_TOKEN=x\nTELNET_HOST=h\n")
    monkeypatch.setenv("DXBOT_ENV_FILE", str(env))
    assert load_settings().env_file == env


def test_process_environment_wins_over_file(tmp_path, monkeypatch):
    env = write_env(tmp_path, "TELEGRAM_BOT_TOKEN=from-file\nTELNET_HOST=h\n")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "from-env")
    assert load_settings(str(env)).bot_token == "from-env"


def test_missing_token(tmp_path):
    env = write_env(tmp_path, "TELNET_HOST=h\n")
    with pytest.raises(ConfigError, match="TELEGRAM_BOT_TOKEN"):
        load_settings(str(env))


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_settings(str(tmp_path / "nope.env"))


def test_invalid_number(tmp_path):
    env = write_env(tmp_path, "TELEGRAM_BOT_TOKEN=x\nTELNET_HOST=h\nTELNET_PORT=abc\n")
    with pytest.raises(ConfigError, match="TELNET_PORT"):
        load_settings(str(env))
