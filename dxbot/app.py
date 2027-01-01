"""Start-up: read the configuration, start the Telegram bot and the cluster connection."""

from __future__ import annotations

import argparse
import asyncio
import signal
import sys

from . import __version__
from .cluster import monitor_cluster
from .config import ConfigError, Settings, load_settings
from .logs import log, log_error, log_message, set_log_dir
from .telegram_bot import DXBot
from .users import UserStore


async def run(settings: Settings, store: UserStore) -> None:
    # systemd stops the service with SIGTERM: cancel cleanly instead of dying
    task = asyncio.current_task()
    try:
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, task.cancel)
    except (NotImplementedError, RuntimeError):
        pass  # not available on Windows

    bot = DXBot(settings, store)
    await bot.start()
    try:
        await bot.notify_admins("🔄 DX-Cluster Monitor gestartet")
        # Runs until the program is stopped (Ctrl+C or systemctl stop)
        await monitor_cluster(settings, bot.on_spot, bot.notify_admins)
    finally:
        await bot.stop()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="DX Cluster -> Telegram bot")
    parser.add_argument(
        "--env-file",
        help="path to the .env config file (default: $DXBOT_ENV_FILE, /etc/dx-cluster-bot/.env, ./.env)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    try:
        settings = load_settings(args.env_file)
    except ConfigError as e:
        print(f"Config error: {e}", file=sys.stderr)
        sys.exit(2)

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    set_log_dir(settings.log_dir)
    log(f"DX-Cluster Bot {__version__} | Config: {settings.env_file or 'nur Umgebungsvariablen'} | "
        f"Daten: {settings.data_dir} | Logs: {settings.log_dir}")

    store = UserStore(settings.user_db_file)
    try:
        if store.load():
            log(f"{len(store.users)} Benutzer geladen aus {store.path}.")
        else:
            log(f"Keine Benutzerdatei unter {store.path} – Start mit leerer Benutzerliste.")
    except (OSError, ValueError) as e:
        print(f"Cannot read user database {store.path}: {e}", file=sys.stderr)
        log_error(e, context=f"Cannot read {store.path}")
        sys.exit(2)

    try:
        asyncio.run(run(settings, store))
    except asyncio.CancelledError:
        log("Beendet (SIGTERM).")
        log_message("Script beendet durch SIGTERM.", level="info")
    except KeyboardInterrupt:
        log("Beendet durch Benutzer.")
        log_message("Script beendet durch Benutzer.", level="info")
