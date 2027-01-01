"""Telnet connection to the DX cluster.

monitor_cluster() connects, logs in, reads lines forever and reconnects after
errors or when no data arrives for READ_TIMEOUT seconds. Every parsed spot is
handed to the on_spot callback; connection state changes go to notify_admin.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import telnetlib3

from .config import Settings
from .logs import log, log_dx_spot, log_error
from .spots import Spot, is_spot_line, parse_spot

SpotHandler = Callable[[Spot], Awaitable[None]]
AdminNotifier = Callable[[str], Awaitable[None]]

# Commands sent after login: clear all server side filters so we get every spot.
INIT_COMMANDS = (
    "CLEAR/SPOTS",
    "CLEAR/ANN",
    "CLEAR/WCY",
    "CLEAR/WWV",
)
# Optional server side filters to reduce traffic, for example:
#   "ACCEPT/SPOTS CALL DL*", "REJECT/ANN all", "REJECT/WCY all", "REJECT/WWV all"
# Optional station info: "set/name ...", "set/qth ...", "set/qra ..."


# Pause (seconds) after login and after the init commands, to give the cluster
# time to answer before the next commands.
LOGIN_DELAY = 1.0


async def _login(writer, settings: Settings) -> None:
    writer.write(f"{settings.telnet_user}\n")
    writer.write(f"{settings.telnet_password}\n")
    await asyncio.sleep(LOGIN_DELAY)
    for command in INIT_COMMANDS:
        writer.write(f"{command}\n")
    await asyncio.sleep(LOGIN_DELAY)
    writer.write("SHOW/FILTER\n")


async def _handle_line(line: str, on_spot: SpotHandler) -> None:
    line = line.strip()
    if not is_spot_line(line):
        return  # announcements, prompts, WWV, ...

    try:
        spot = parse_spot(line)
    except ValueError as e:
        log(f"Parse-Fehler: {e}")
        log_error(e, context=f"Parse error: {line}")
        return

    if spot.band == "unknown":
        log(f"Warnung: Frequenz {spot.frequency} kHz passt zu keinem bekannten Band.")

    try:
        log_dx_spot(spot.frequency, spot.band, spot.mode, spot.sender_call, spot.target_call, spot.comment)
    except OSError as e:
        log_error(e, context="Could not write the DX spot log.")

    await on_spot(spot)


async def read_spots(reader, read_timeout: float, on_spot: SpotHandler) -> None:
    """Read lines until the connection drops or stays silent for read_timeout."""
    while True:
        try:
            # A timeout detects "dead" connections (e.g. half-open TCP)
            line = await asyncio.wait_for(reader.readline(), timeout=read_timeout)
        except asyncio.TimeoutError:
            raise ConnectionError(f"Seit {read_timeout} Sekunden keine Daten empfangen") from None
        if not line:
            raise ConnectionError("Verbindung unterbrochen")
        await _handle_line(line, on_spot)


async def monitor_cluster(settings: Settings, on_spot: SpotHandler, notify_admin: AdminNotifier) -> None:
    """Connect, read spots and reconnect forever (until cancelled)."""
    address = f"{settings.telnet_host}:{settings.telnet_port}"
    while True:
        writer = None
        try:
            log(f"Verbinde mit {address} ...")
            await notify_admin(f"Versuche Verbindung zu {address}")
            reader, writer = await telnetlib3.open_connection(settings.telnet_host, settings.telnet_port)
            log("Verbindung hergestellt.")
            await notify_admin("Telnet-Verbindung erfolgreich hergestellt.")

            await _login(writer, settings)
            await read_spots(reader, settings.read_timeout, on_spot)

        except asyncio.CancelledError:
            raise
        except Exception as e:
            log(f"Telnet-Fehler: {e}")
            log(f"Neuer Verbindungsversuch in {settings.reconnect_interval} Sekunden ...")
            log_error(e, context="Telnet connection lost")
            await notify_admin(f"❌ Telnet-Verbindung verloren: {e}")
            await asyncio.sleep(settings.reconnect_interval)
        finally:
            # Always close the old connection before reconnecting
            if writer is not None:
                try:
                    writer.close()
                except Exception:
                    pass
