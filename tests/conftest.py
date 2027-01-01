from pathlib import Path

import pytest

from dxbot import logs
from dxbot.config import Settings


@pytest.fixture(autouse=True)
def tmp_log_dir(tmp_path):
    """Never write log files into the repository during tests."""
    old = logs.get_log_dir()
    logs.set_log_dir(tmp_path / "log")
    yield tmp_path / "log"
    logs.set_log_dir(old)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        bot_token="123456:TEST",
        telnet_host="127.0.0.1",
        telnet_port=7300,
        telnet_user="DL0TEST",
        telnet_password="",
        reconnect_interval=1,
        read_timeout=5,
        radius_prefixes=("DL", "DK", "OE"),
        data_dir=tmp_path / "data",
        log_dir=tmp_path / "log",
        admin_contact="@DH6WM",
        env_file=Path("/dev/null"),
    )
