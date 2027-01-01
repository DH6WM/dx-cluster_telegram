"""Telegram side of the bot: commands, approvals and sending notifications.

All texts users see are German, on purpose (the bot serves a German club).
"""

from __future__ import annotations

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from .config import Settings
from .formatting import display_name, format_spot_message, md_code, md_escape
from .logs import log, log_error
from .spots import Spot
from .users import (
    FILTER_TYPES,
    STATUS_ACTIVE,
    STATUS_INACTIVE,
    STATUS_NEW,
    VALID_ROLES,
    UserStore,
    matching_users,
    parse_filter_values,
)

FILTER_USAGE = (
    "ℹ️ *Verwendung:* `/filter <prefix|suffix|call|radius> [Wert1 Wert2 ...]`\n\n"
    "📌 Beispiele:\n"
    "• `/filter prefix 3D2 ZS`\n"
    "• `/filter suffix DARC /QRP`\n"
    "• `/filter call T30TTT`\n"
    "• `/filter radius on`\n"
    "• `/filter <prefix|suffix|call>` (leert den Filter)\n\n"
    "Du kannst Filter mit *Leerzeichen* oder *Komma* trennen."
)

HELP_TEXT = (
    "📚 *Verfügbare Befehle:*\n\n"
    "/start - Cluster Benachrichtigungen aktivieren\n"
    "/stop - Cluster Benachrichtigungen pausieren\n"
    "/status - Zeigt deinen aktuellen Status und Filter\n"
    "/filter prefix <Filter1,Filter2 ...> - Setzt Prefix-Filter (leer = löschen)\n"
    "/filter suffix <Filter1,Filter2,...> - Setzt Suffix-Filter (leer = löschen)\n"
    "/filter call <Call1,Call2,...> - Setzt Filter für komplette Rufzeichen (leer = löschen)\n"
    "/filter radius <on|off> - der Spotter soll aus DL oder Nachbarland sein.\n"
    "/hilfe - Zeigt diese Hilfenachricht"
)


class DXBot:
    def __init__(self, settings: Settings, store: UserStore):
        self.settings = settings
        self.store = store
        self.application = Application.builder().token(settings.bot_token).build()
        self.application.add_handler(CommandHandler("start", self.cmd_start))
        self.application.add_handler(CommandHandler("stop", self.cmd_stop))
        self.application.add_handler(CommandHandler("status", self.cmd_status))
        self.application.add_handler(CommandHandler("filter", self.cmd_filter))
        self.application.add_handler(CommandHandler("hilfe", self.cmd_help))
        self.application.add_handler(CommandHandler("approve", self.cmd_approve))

    @property
    def bot(self):
        return self.application.bot

    # --- lifecycle ------------------------------------------------------------

    async def start(self) -> None:
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()

    async def stop(self) -> None:
        await self.application.updater.stop()
        await self.application.stop()
        await self.application.shutdown()

    # --- helpers --------------------------------------------------------------

    def save_users(self) -> None:
        try:
            self.store.save()
            log("Benutzerdaten gespeichert.")
        except Exception as e:
            log(f"Fehler beim Speichern der Benutzerdaten: {e}")
            log_error(e, context=f"Could not save {self.store.path}")

    async def send(self, text: str, target: str | int = "active", parse_mode: str | None = None) -> None:
        """Send a message.

        target: "active" (all users with status active), "admin" (all admins)
        or a single chat id (str or int, negative for groups).
        """
        if str(target).lstrip("-").isdigit():
            recipients = [str(target)]
        else:
            recipients = self.store.recipients(str(target))

        for chat_id in recipients:
            # Catch errors per recipient, so one user who blocked the bot does
            # not stop the delivery to everybody else.
            try:
                await self.bot.send_message(chat_id=chat_id, text=text, parse_mode=parse_mode)
            except Exception as e:
                log(f"Fehler beim Telegram-Versand an '{chat_id}': {e}")
                log_error(e, context=f"Sending to {chat_id} failed (target: {target})")

    async def notify_admins(self, text: str) -> None:
        await self.send(text, target="admin")

    async def on_spot(self, spot: Spot) -> None:
        """Called by the cluster connection for every parsed spot."""
        message = None
        for chat_id, data in matching_users(self.store, spot, self.settings.radius_prefixes):
            if message is None:
                message = format_spot_message(spot)
            name = data.get("username") or chat_id
            log(f"Treffer für {name}: {spot.target_call} auf {spot.frequency} kHz ({spot.band}, {spot.mode or 'n/a'})")
            try:
                await self.bot.send_message(chat_id=chat_id, text=message, parse_mode="Markdown")
            except Exception as e:
                log(f"Fehler beim Senden des Treffers an {chat_id}: {e}")
                log_error(e, context=f"Sending spot to {chat_id} failed")

    async def _check_user(self, update: Update) -> tuple[str | None, str | None]:
        """Common start of every command.

        Registers unknown users and tells the admins about them. Returns
        (chat_id, username) for approved users, (None, None) otherwise.
        """
        if not update.message:
            return None, None  # e.g. edited messages

        chat_id = str(update.message.chat.id)
        username = update.message.chat.username
        is_new, changed = self.store.ensure_user(chat_id, username)
        if changed:
            self.save_users()

        log(f"Befehl von {display_name(chat_id, username)}: {update.message.text}")

        if is_new:
            await self.notify_admins(
                f"📢 Neuer User {display_name(chat_id, username)} wurde hinzugefügt und wartet auf Freischaltung.\n"
                f"Freischalten mit: /approve {username or chat_id}"
            )
            contact = self.settings.admin_contact or "Ein Admin"
            await update.message.reply_text(
                f"🚫 Du bist nicht freigeschaltet. {contact} wurde über deine Anfrage informiert "
                f"und wird diese in Kürze bearbeiten."
            )
            return None, None

        if self.store.get(chat_id).get("status") == STATUS_NEW:
            return None, None  # still waiting for approval
        return chat_id, username

    # --- user commands --------------------------------------------------------

    async def cmd_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/start: turn notifications on."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        self.store.get(chat_id)["status"] = STATUS_ACTIVE
        self.save_users()
        await update.message.reply_text(
            "✅ Die Cluster-Meldungen wurden aktiviert. Du erhältst jetzt alle relevanten Updates."
        )

    async def cmd_stop(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/stop: pause notifications."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        self.store.get(chat_id)["status"] = STATUS_INACTIVE
        self.save_users()
        await update.message.reply_text("⛔ Die Cluster-Meldungen wurden gestoppt. Du erhältst keine Updates mehr.")

    async def cmd_status(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/status: show the user's notification status and filters."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        user = self.store.get(chat_id)

        def joined(key: str) -> str:
            return md_code(", ".join(user.get(key, [])) or "Keine")

        await update.message.reply_text(
            f"📡 *Dein aktueller Status:*\n"
            f"- Benachrichtigungen: `{md_code(user.get('status', STATUS_INACTIVE))}`\n"
            f"- Prefix-Filter     : `{joined('prefix')}`\n"
            f"- Suffix-Filter     : `{joined('suffix')}`\n"
            f"- Call-Filter        : `{joined('call')}`\n"
            f"- Radius-Filter     : `{md_code(user.get('radius', 'off'))}`\n\n"
            f"🌐 Verbunden mit: `{md_code(self.settings.telnet_host)}`\n\n"
            f"📝 Nutze /hilfe um alle verfügbaren Befehle zu sehen",
            parse_mode="Markdown",
        )

    async def cmd_filter(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/filter <prefix|suffix|call|radius> [values]: set or clear a filter."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        if not context.args:
            await update.message.reply_text(FILTER_USAGE, parse_mode="Markdown")
            return

        user = self.store.get(chat_id)
        filter_type = context.args[0].lower()
        values = context.args[1:]  # may be empty: clears the filter

        if filter_type == "radius":
            choice = values[0].lower() if values else ""
            if choice not in ("on", "off"):
                await update.message.reply_text(
                    "ℹ️ Radius-Filter muss `on` oder `off` sein. Beispiel: `/filter radius on`",
                    parse_mode="Markdown",
                )
                return
            user["radius"] = choice
            self.save_users()
            await update.message.reply_text(f"✅ Radius-Filter wurde auf `{choice}` gesetzt.", parse_mode="Markdown")
            return

        if filter_type not in FILTER_TYPES:
            await update.message.reply_text("❌ Unbekannter Filtertyp. Benutze prefix, suffix, call oder radius.")
            return

        user[filter_type] = parse_filter_values(values)
        self.save_users()
        await update.message.reply_text(
            f"✅ Dein {filter_type}-Filter wurde aktualisiert auf: "
            f"`{md_code(', '.join(user[filter_type]) or 'Keine')}`",
            parse_mode="Markdown",
        )

    async def cmd_help(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/hilfe: list all commands."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        await update.message.reply_text(HELP_TEXT, parse_mode="Markdown")

    # --- admin commands -------------------------------------------------------

    async def cmd_approve(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """/approve <username|chat_id> [user|admin]: approve a user or change the role."""
        chat_id, _ = await self._check_user(update)
        if not chat_id:
            return
        if self.store.get(chat_id).get("role") != "admin":
            await update.message.reply_text("🚫 Du hast keine Berechtigung für diesen Befehl.")
            return
        if not context.args:
            await update.message.reply_text("ℹ️ Verwendung: /approve <username|chat_id> [user|admin]")
            return

        target_arg = context.args[0]
        new_role = context.args[1].lower() if len(context.args) > 1 else "user"
        if new_role not in VALID_ROLES:
            await update.message.reply_text(f"❌ Unbekannte Rolle. Erlaubt sind: {', '.join(VALID_ROLES)}")
            return

        uid = self.store.find(target_arg)
        if uid is None:
            await update.message.reply_text(f"❌ Kein Benutzer mit dem Namen/der ID {target_arg.lstrip('@')} gefunden.")
            return

        user = self.store.get(uid)
        name_plain = display_name(uid, user.get("username"))
        name = md_escape(name_plain)
        current_status = user.get("status", STATUS_NEW)

        if current_status != STATUS_NEW:
            # Already approved: only the role can change
            if user.get("role") == new_role:
                await update.message.reply_text(
                    f"ℹ️ {name} wurde bereits freigeschaltet (Status: `{md_code(current_status)}`).",
                    parse_mode="Markdown",
                )
                return
            user["role"] = new_role
            self.save_users()
            await update.message.reply_text(
                f"✅ Benutzer {name} wurde eine neue Rolle zugewiesen. (Rolle: *{new_role}*).",
                parse_mode="Markdown",
            )
            await self.send(f"ℹ️ Hallo {name_plain}, deine Rolle wurde auf {new_role} geändert.", target=uid)
            return

        user["status"] = STATUS_INACTIVE
        user["role"] = new_role
        self.save_users()
        await update.message.reply_text(
            f"✅ Benutzer {name} wurde freigeschaltet (Status: *inactive*, Rolle: *{new_role}*).",
            parse_mode="Markdown",
        )
        await self.send(
            f"👋 Hallo {name_plain}, du wurdest soeben freigeschaltet! "
            f"Du kannst jetzt /start verwenden um den Bot zu aktivieren.",
            target=uid,
        )
