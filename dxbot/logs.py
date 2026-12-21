"""Console output and CSV log files.

Three kinds of CSV files are written to the log folder:

* ``dx_log_YYYY-MM-DD.csv``   every parsed DX spot (one file per day, UTC)
* ``messages_YYYY-MM-DD.csv`` every console message (one file per day, UTC)
* ``error_log.csv``           all errors in one file
"""

from __future__ import annotations

import csv
import os
from datetime import datetime, timezone
from pathlib import Path

# Default log folder in the repository. main() calls set_log_dir() at start-up
# with the folder from the configuration (LOG_DIR / DATA_DIR).
_log_dir = Path(__file__).resolve().parent.parent / "log"

DX_HEADERS = ["timestamp", "frequency_khz", "band", "mode", "de_call", "dx_call", "comment"]
MESSAGE_HEADERS = ["timestamp", "level", "message"]
ERROR_HEADERS = ["timestamp", "exception_type", "exception_msg", "details"]


def set_log_dir(path: str | os.PathLike) -> None:
    """Use another folder for all log files (created on first write)."""
    global _log_dir
    _log_dir = Path(path)


def get_log_dir() -> Path:
    return _log_dir


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _date_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _append_row(path: Path, headers: list[str], row: list) -> None:
    """Append one row, creating the folder and the header line if needed."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, mode="w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(headers)
    with open(path, mode="a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(row)


def log(message: str) -> None:
    """Print a message with the local time and write it to the messages log."""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {message}", flush=True)
    try:
        log_message(message, level="log")
    except OSError as e:
        # Never let a full disk or missing permissions stop the bot.
        print(f"[log] could not write messages log: {e}", flush=True)


def log_dx_spot(frequency_khz, band, mode, de_call, dx_call, comment) -> None:
    """Write one DX spot to the daily spot log."""
    path = _log_dir / f"dx_log_{_date_str()}.csv"
    _append_row(path, DX_HEADERS, [_timestamp(), frequency_khz, band, mode, de_call, dx_call, comment])


def log_message(message: str, level: str = "INFO") -> None:
    """Write a message to the daily messages log."""
    path = _log_dir / f"messages_{_date_str()}.csv"
    _append_row(path, MESSAGE_HEADERS, [_timestamp(), level.upper(), message])


def log_error(exc_or_msg: BaseException | str, context: str = "") -> None:
    """Write an exception or an error text to error_log.csv."""
    if isinstance(exc_or_msg, BaseException):
        exc_type = type(exc_or_msg).__name__
    else:
        exc_type = "ManualError"
    try:
        _append_row(_log_dir / "error_log.csv", ERROR_HEADERS,
                    [_timestamp(), exc_type, str(exc_or_msg), context])
    except OSError as e:
        print(f"[log] could not write error log: {e}", flush=True)
