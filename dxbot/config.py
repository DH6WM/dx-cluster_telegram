"""Runtime settings for the DX Cluster bot.

All settings are read from environment variables. They are usually stored in a
``.env`` file that lives *outside* the git repository, so that ``git pull``
never touches the bot token, passwords or the user database.

Where the ``.env`` file is looked up (first match wins):

1. the path given with ``--env-file PATH`` on the command line
2. the path in the environment variable ``DXBOT_ENV_FILE``
3. ``/etc/dx-cluster-bot/.env``
4. ``.env`` in the repository folder (handy for local development, git-ignored)

Variables that are already set in the process environment (for example via
``EnvironmentFile=`` in a systemd unit) take precedence over the ``.env`` file.
See ``.env.example`` for all available settings.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Repository root (one level above this package)
BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_ENV_FILES = (
    Path("/etc/dx-cluster-bot/.env"),
    BASE_DIR / ".env",
)

# Default "radius": Germany and its neighbouring countries. Only used when
# RADIUS_PREFIXES is not set in the environment.
DEFAULT_RADIUS_PREFIXES = (
    # Germany
    "DA", "DB", "DC", "DD", "DE", "DF", "DG", "DH", "DI", "DJ", "DK", "DL", "DM", "DN", "DO", "DQ", "DR",
    # Austria (OE1 to OE9)
    "OE",
    # Switzerland and Liechtenstein (HB3 = entry licence, HB0 = Liechtenstein)
    "HB9", "HB3", "HB0",
    # France (TM = special event stations, TO/TX often overseas territories)
    "F", "TM", "TO", "TX",
    # Luxembourg
    "LX",
    # Belgium (OO/OR/OT for events and special stations)
    "ON", "OO", "OR", "OT",
    # Netherlands
    "PA", "PB", "PC", "PD", "PE", "PF", "PG", "PH", "PI",
    # Denmark
    "OZ", "5P",
    # Poland
    "SP", "SN", "SQ", "SO", "HF", "3Z",
    # Czech Republic
    "OK", "OL",
)


class ConfigError(Exception):
    """Raised when the configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    bot_token: str
    telnet_host: str
    telnet_port: int
    telnet_user: str
    telnet_password: str
    reconnect_interval: int
    read_timeout: int
    radius_prefixes: tuple[str, ...]
    data_dir: Path
    log_dir: Path
    admin_contact: str
    env_file: Path | None

    @property
    def user_db_file(self) -> Path:
        """JSON file with the registered Telegram users and their filters."""
        return self.data_dir / "user_config.json"


def find_env_file(cli_path: str | None = None) -> Path | None:
    """Return the .env file to load, or None if there is none."""
    explicit = cli_path or os.environ.get("DXBOT_ENV_FILE")
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise ConfigError(f"Config file not found: {path}")
        return path
    for path in DEFAULT_ENV_FILES:
        if path.is_file():
            return path
    return None


def _get_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, got {raw!r}") from None
    if value <= 0:
        raise ConfigError(f"{name} must be greater than 0, got {value}")
    return value


def _get_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name, "").strip()
    return Path(raw).expanduser() if raw else default


def _parse_prefixes(raw: str) -> tuple[str, ...]:
    """Split a comma or whitespace separated list into upper case prefixes."""
    parts = raw.replace(",", " ").split()
    return tuple(p.upper() for p in parts)


def load_settings(cli_env_file: str | None = None) -> Settings:
    """Load the .env file (if any) and build the Settings object."""
    env_file = find_env_file(cli_env_file)
    if env_file:
        # override=False: real environment variables win over the file
        load_dotenv(env_file, override=False)

    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not bot_token:
        where = env_file or "the environment (no .env file found)"
        raise ConfigError(f"TELEGRAM_BOT_TOKEN is not set in {where}")

    telnet_host = os.environ.get("TELNET_HOST", "").strip()
    if not telnet_host:
        raise ConfigError("TELNET_HOST is not set")

    radius_raw = os.environ.get("RADIUS_PREFIXES", "").strip()
    radius = _parse_prefixes(radius_raw) if radius_raw else DEFAULT_RADIUS_PREFIXES

    # Without DATA_DIR everything stays next to the script, like before.
    data_dir = _get_path("DATA_DIR", BASE_DIR)
    log_dir = _get_path("LOG_DIR", data_dir / "log")

    return Settings(
        bot_token=bot_token,
        telnet_host=telnet_host,
        telnet_port=_get_int("TELNET_PORT", 23),
        telnet_user=os.environ.get("TELNET_USER", "").strip(),
        telnet_password=os.environ.get("TELNET_PASSWORD", ""),
        reconnect_interval=_get_int("RECONNECT_INTERVAL", 10),
        read_timeout=_get_int("READ_TIMEOUT", 600),
        radius_prefixes=radius,
        data_dir=data_dir,
        log_dir=log_dir,
        admin_contact=os.environ.get("ADMIN_CONTACT", "").strip(),
        env_file=env_file,
    )
