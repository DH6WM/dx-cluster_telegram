"""User database (user_config.json) and per-user spot filters.

The file format is unchanged from earlier versions, so an existing
user_config.json keeps working:

    {
        "<chat id>": {
            "username": "...",
            "status": "new" | "inactive" | "active",
            "role": "" | "user" | "admin",
            "prefix": [...], "suffix": [...], "call": [...],
            "radius": "on" | "off"
        }
    }
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable, Iterator
from pathlib import Path

from .spots import Spot

VALID_ROLES = ("user", "admin")
FILTER_TYPES = ("prefix", "suffix", "call")

STATUS_NEW = "new"            # registered, waiting for an admin to approve
STATUS_INACTIVE = "inactive"  # approved, notifications paused (/stop)
STATUS_ACTIVE = "active"      # approved, receives notifications (/start)


def new_user(username: str | None) -> dict:
    return {
        "username": username or "",
        "status": STATUS_NEW,
        "role": "",
        "prefix": [],
        "suffix": [],
        "call": [],
        "radius": "off",
    }


class UserStore:
    """Holds all users in memory and writes every change to the JSON file."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.users: dict[str, dict] = {}

    # --- file handling --------------------------------------------------------

    def load(self) -> bool:
        """Load the file. Returns False if it does not exist (empty database)."""
        if not self.path.exists():
            self.users = {}
            return False
        with open(self.path, encoding="utf-8") as f:
            self.users = json.load(f)
        return True

    def save(self) -> None:
        """Write atomically: temp file first, then replace, so a crash while
        writing never leaves a broken file behind."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.users, f, indent=4, ensure_ascii=False)
        os.replace(tmp, self.path)

    # --- access ---------------------------------------------------------------

    def get(self, chat_id) -> dict | None:
        return self.users.get(str(chat_id))

    def __contains__(self, chat_id) -> bool:
        return str(chat_id) in self.users

    def items(self) -> list[tuple[str, dict]]:
        """A copy of all users. Safe to iterate while awaiting, even if a new
        user registers in the meantime."""
        return list(self.users.items())

    def ensure_user(self, chat_id, username: str | None = None) -> tuple[bool, bool]:
        """Create the user if unknown. Returns (is_new, changed)."""
        chat_id = str(chat_id)
        user = self.users.get(chat_id)
        if user is None:
            self.users[chat_id] = new_user(username)
            return True, True
        if username and not user.get("username"):
            # Fill in the username if it was empty when the user registered
            user["username"] = username
            return False, True
        return False, False

    def find(self, name_or_id: str) -> str | None:
        """Find a user by chat id or Telegram username (without @, any case)."""
        key = name_or_id.lstrip("@")
        if key in self.users:
            return key
        key = key.lower()
        for chat_id, data in self.users.items():
            if (data.get("username") or "").lower() == key:
                return chat_id
        return None

    def recipients(self, target: str) -> list[str]:
        """Chat ids for "active" (status active) or "admin" (role admin)."""
        result = []
        for chat_id, data in self.items():
            if target == "active" and data.get("status", STATUS_NEW) == STATUS_ACTIVE:
                result.append(chat_id)
            elif target == "admin" and data.get("role", "user") == "admin":
                result.append(chat_id)
        return result


def parse_filter_values(args: Iterable[str]) -> list[str]:
    """Split command arguments on commas and spaces, upper case, drop empties."""
    combined = " ".join(args)
    return [part.upper() for part in combined.replace(",", " ").split()]


def spot_matches_user(user: dict, spot: Spot, radius_prefixes: Iterable[str]) -> bool:
    """True if the spot's DX call matches one of the user's filters.

    With the radius filter on, the spotter must also be "nearby", i.e. its
    callsign starts with one of radius_prefixes.
    """
    target = spot.target_call
    filter_match = (
        any(target.startswith(p) for p in user.get("prefix", []))
        or any(target.endswith(s) for s in user.get("suffix", []))
        or target in user.get("call", [])
    )
    if not filter_match:
        return False
    if user.get("radius") == "on":
        return any(spot.sender_call.startswith(r) for r in radius_prefixes)
    return True


def matching_users(store: UserStore, spot: Spot, radius_prefixes: Iterable[str]) -> Iterator[tuple[str, dict]]:
    """All active users whose filters match the spot."""
    radius_prefixes = tuple(radius_prefixes)
    for chat_id, data in store.items():
        if data.get("status") == STATUS_ACTIVE and spot_matches_user(data, spot, radius_prefixes):
            yield chat_id, data
