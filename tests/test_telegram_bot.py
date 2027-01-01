"""Command handlers, tested with a fake Telegram bot (no network)."""

from types import SimpleNamespace

import pytest

from dxbot.spots import parse_spot
from dxbot.telegram_bot import DXBot
from dxbot.users import UserStore


class FakeBot:
    def __init__(self, blocked=()):
        self.sent = []
        self.blocked = set(blocked)

    async def send_message(self, chat_id, text, parse_mode=None):
        if chat_id in self.blocked:
            raise RuntimeError("Forbidden: bot was blocked by the user")
        self.sent.append((chat_id, text))


class FakeMessage:
    def __init__(self, chat_id, username, text):
        self.chat = SimpleNamespace(id=chat_id, username=username)
        self.text = text
        self.replies = []

    async def reply_text(self, text, parse_mode=None):
        self.replies.append(text)


class BotUnderTest(DXBot):
    fake = None

    @property
    def bot(self):
        return self.fake


def make_bot(settings, users, blocked=()):
    store = UserStore(settings.user_db_file)
    store.users = users
    bot = BotUnderTest(settings, store)
    bot.fake = FakeBot(blocked)
    return bot


async def command(bot, handler, chat_id, username, *args):
    msg = FakeMessage(chat_id, username, " ".join(("/cmd",) + args))
    await handler(SimpleNamespace(message=msg), SimpleNamespace(args=list(args)))
    return msg


def admin():
    return {"username": "willi", "status": "active", "role": "admin",
            "prefix": [], "suffix": [], "call": [], "radius": "off"}


@pytest.mark.asyncio
async def test_new_user_is_registered_and_admin_notified(settings):
    bot = make_bot(settings, {"1": admin()})
    msg = await command(bot, bot.cmd_start, 2, None)
    assert bot.store.get("2")["status"] == "new"
    assert "@DH6WM" in msg.replies[0]
    assert bot.fake.sent[0][0] == "1" and "/approve 2" in bot.fake.sent[0][1]
    assert settings.user_db_file.exists()


@pytest.mark.asyncio
async def test_approve_by_chat_id_then_start_and_filter(settings):
    bot = make_bot(settings, {"1": admin()})
    await command(bot, bot.cmd_start, 2, None)           # registers
    await command(bot, bot.cmd_approve, 1, "willi", "2")
    assert bot.store.get("2")["status"] == "inactive"
    assert bot.store.get("2")["role"] == "user"

    await command(bot, bot.cmd_start, 2, None)
    msg = await command(bot, bot.cmd_filter, 2, None, "prefix", "3d2,", "zs")
    assert bot.store.get("2")["prefix"] == ["3D2", "ZS"]
    assert "3D2, ZS" in msg.replies[0]

    await bot.on_spot(parse_spot("DX de DL1ABC: 14025.0 3D2XYZ CW 1234Z"))
    assert bot.fake.sent[-1][0] == "2"
    assert "3D2XYZ" in bot.fake.sent[-1][1]


@pytest.mark.asyncio
async def test_non_admin_cannot_approve(settings):
    user = admin() | {"role": "user"}
    bot = make_bot(settings, {"1": user, "2": admin() | {"status": "new", "role": ""}})
    msg = await command(bot, bot.cmd_approve, 1, "willi", "2")
    assert "keine Berechtigung" in msg.replies[0]
    assert bot.store.get("2")["status"] == "new"


@pytest.mark.asyncio
async def test_invalid_role(settings):
    bot = make_bot(settings, {"1": admin()})
    msg = await command(bot, bot.cmd_approve, 1, "willi", "1", "boss")
    assert "Unbekannte Rolle" in msg.replies[0]


@pytest.mark.asyncio
async def test_radius_filter(settings):
    bot = make_bot(settings, {"1": admin()})
    await command(bot, bot.cmd_filter, 1, "willi", "radius", "on")
    assert bot.store.get("1")["radius"] == "on"
    msg = await command(bot, bot.cmd_filter, 1, "willi", "radius", "maybe")
    assert "on" in msg.replies[0] and bot.store.get("1")["radius"] == "on"


@pytest.mark.asyncio
async def test_blocked_user_does_not_stop_others(settings):
    users = {"1": admin(), "2": admin() | {"username": "b"}, "3": admin() | {"username": "c"}}
    bot = make_bot(settings, users, blocked={"2"})
    await bot.send("hallo", target="admin")
    assert [cid for cid, _ in bot.fake.sent] == ["1", "3"]
