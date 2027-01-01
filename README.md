# 📡 DX Cluster Monitor Bot

An async Python bot that connects to a Telnet DX cluster, watches the incoming DX spots and sends a Telegram message to every user whose personal filters match.
By ham radio operator **DH6WM**.

The bot is multi-user: people register by writing to the bot, an admin approves them, and each user sets their own filters. The messages users see in Telegram are in German.

---

## ✨ Features

- 🔍 Real-time parsing of `DX de ...` spot lines from any Telnet DX cluster
- 🧠 Band detection from the frequency, mode detection from the comment or typical FT8 frequencies
- 📬 Telegram notifications per user, filtered by callsign prefix, suffix or full callsign
- 📏 Optional radius filter: only spots reported by nearby spotters (default: Germany and neighbouring countries)
- 👥 User management with approval by an admin and two roles (`user`, `admin`)
- 🔁 Automatic reconnect when the cluster connection drops or stays silent
- 📈 Daily CSV logs of spots, messages and errors
- 🔒 All settings and user data outside the repository, so updates never overwrite them

---

## 🚀 Quick start

### Requirements

- Python **3.11** or newer
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- Access to a Telnet DX cluster (for example `db0erf.de:41113`)

### Installation

```bash
git clone https://github.com/DH6WM/dx-cluster_telegram.git
cd dx-cluster_telegram

python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### Configuration

All settings live in a `.env` file **outside** the repository:

```bash
sudo mkdir -p /etc/dx-cluster-bot
sudo cp .env.example /etc/dx-cluster-bot/.env
sudo chmod 600 /etc/dx-cluster-bot/.env
```

Edit the file and set at least `TELEGRAM_BOT_TOKEN` and `TELNET_HOST`.

The bot looks for the file in this order (first match wins):

1. `--env-file PATH` on the command line
2. the `DXBOT_ENV_FILE` environment variable
3. `/etc/dx-cluster-bot/.env`
4. `.env` in the repository folder (for development, ignored by git)

Variables that are already set in the environment take precedence over the file.

| Variable | Default | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | *(required)* | Token from @BotFather |
| `ADMIN_CONTACT` | *(empty)* | Shown to new users while they wait for approval, e.g. `@DH6WM`. Empty: "Ein Admin" |
| `TELNET_HOST` | *(required)* | DX cluster host name |
| `TELNET_PORT` | `23` | DX cluster port |
| `TELNET_USER` | *(empty)* | Login callsign |
| `TELNET_PASSWORD` | *(empty)* | Login password, if the cluster needs one |
| `RECONNECT_INTERVAL` | `10` | Seconds to wait before reconnecting |
| `READ_TIMEOUT` | `600` | Reconnect if no line arrived for this many seconds |
| `RADIUS_PREFIXES` | Germany + neighbours | Spotter prefixes for the radius filter, comma or space separated |
| `DATA_DIR` | repository folder | Folder for the user database `user_config.json` |
| `LOG_DIR` | `DATA_DIR/log` | Folder for the CSV logs |

Keeping `DATA_DIR` outside the repository (for example `/var/lib/dx-cluster-bot`) is recommended.

### First admin

The first admin has to be added by hand:

1. Put your token into `TELEGRAM_BOT_TOKEN` and start a chat with your bot.
2. Open `https://api.telegram.org/bot<BotToken>/getUpdates` in a browser (replace `<BotToken>` with your token) and find your chat ID under `result → message → from → id`.
3. Copy `user_config.example.json` to `user_config.json` in your `DATA_DIR` and replace `<your Chat ID>` with that ID.

All further users register themselves and are approved with `/approve`.

### Start

```bash
python dx-cluster_telegram.py
# or
python -m dxbot --env-file /path/to/.env
```

Stop the bot with Ctrl+C or `SIGTERM`; it shuts down cleanly.

### Running as a service (example)

A minimal systemd unit, adjust the user and paths to your system:

```ini
# /etc/systemd/system/dx-cluster-bot.service
[Unit]
Description=DX Cluster Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=dxbot
WorkingDirectory=/opt/dx-cluster_telegram
ExecStart=/opt/dx-cluster_telegram/.venv/bin/python dx-cluster_telegram.py --env-file /etc/dx-cluster-bot/.env
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now dx-cluster-bot
journalctl -u dx-cluster-bot -f
```

---

## 📲 Usage

### How users get access

1. A new user sends any command (e.g. `/start`) to the bot.
2. The bot registers them with status `new` and tells all admins, including the ready-made `/approve` command.
3. An admin approves them. The user's status becomes `inactive`.
4. The user sends `/start` to receive notifications and sets filters with `/filter`.

### Commands

**All approved users**

- `/start` – start receiving notifications
- `/stop` – pause notifications
- `/status` – show your status and filters
- `/filter prefix <values>` – callsign prefixes, e.g. `/filter prefix 3D2 ZS`
- `/filter suffix <values>` – callsign suffixes, e.g. `/filter suffix /QRP /MM`
- `/filter call <values>` – full callsigns, e.g. `/filter call T30TTT`
- `/filter radius <on|off>` – only spots from nearby spotters
- `/hilfe` – show the help text

Notes on filters:

- Several values can be separated by spaces or commas.
- A filter command without values clears that filter (e.g. `/filter call`).
- A spot matches if its DX callsign matches **any** prefix, suffix or call filter.
- With the radius filter on, the spotter must **also** start with one of the `RADIUS_PREFIXES`.
- ⚠️ **No filters = no messages.**

**Admins**

- `/approve <username|chat_id> [user|admin]` – approve a new user (default role `user`) or change the role of an existing one. Users without a Telegram username are approved by chat ID.

---

## 📂 Logs

CSV files in `LOG_DIR` (dates in UTC):

- `dx_log_YYYY-MM-DD.csv` – every parsed spot
- `messages_YYYY-MM-DD.csv` – everything the bot prints
- `error_log.csv` – errors

---

## 🛠 Development

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests need no network: the Telnet loop runs against a small fake cluster on localhost and the Telegram commands against a fake bot. GitHub Actions runs them for Python 3.11 to 3.13 on every pull request.

Project layout:

```
dx-cluster_telegram.py   entry point (same as python -m dxbot)
dxbot/
  app.py                 start-up and shutdown
  config.py              .env loading and settings
  cluster.py             Telnet connection, login, reconnect
  spots.py               spot parser, band and mode detection
  users.py               user database and filter matching
  telegram_bot.py        Telegram commands and notifications
  formatting.py          Markdown helpers and the spot message
  logs.py                console output and CSV logs
tests/                   pytest tests
```

See [CHANGELOG.md](CHANGELOG.md) for the version history.

---

## 📄 License

See [LICENSE](LICENSE).
