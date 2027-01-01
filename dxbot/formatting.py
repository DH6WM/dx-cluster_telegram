"""Helpers for Telegram messages (parse_mode="Markdown", legacy Markdown)."""

from __future__ import annotations

from .spots import Spot


def md_escape(text) -> str:
    """Escape special characters for Markdown text outside of `code`."""
    text = str(text)
    for ch in ("\\", "_", "*", "`", "["):
        text = text.replace(ch, "\\" + ch)
    return text


def md_code(text) -> str:
    """Content for `code` spans: backticks cannot be escaped there, so replace them."""
    return str(text).replace("`", "'")


def display_name(chat_id, username: str | None = None) -> str:
    """@username if there is one, otherwise the chat id."""
    return f"@{username}" if username else f"ID {chat_id}"


def format_spot_message(spot: Spot) -> str:
    """The notification a user gets for a matching spot (German)."""
    return (
        f"📡 *DX-Cluster Treffer:*\n"
        f"• *Call:* `{md_code(spot.target_call)}`\n"
        f"• *Frequenz:* `{spot.frequency:.1f} kHz`\n"
        f"• *Band:* `{md_code(spot.band)}`\n"
        f"• *Betriebsart:* `{md_code(spot.mode or 'n/a')}`\n"
        f"• *Kommentar:* `{md_code(spot.comment) or '-'}`\n"
        f"• *Von:* `{md_code(spot.sender_call)}` um `{md_code(spot.time_utc)}`"
    )
