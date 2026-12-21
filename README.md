# 📡 DX Cluster Monitor Bot

A Python-based async Telegram bot that connects to a Telnet-based DX Cluster and monitors real-time amateur radio spot activity. The bot filters incoming DX spots based on user-defined rules and notifies you via Telegram when a match is found.  
By Ham Radio Operator **DH6WM**

---

## ✨ Features

- 🔍 Realtime DX spot parsing from Telnet clusters  
- 🧠 Band and mode detection based on frequency and comment  
- 📬 Telegram bot alerts for callsign matches  
- 📏 Optional filtering by callsign prefix, suffix, or region  
- 📈 Logging to daily CSV files (spots, messages, errors)  
- 📂 Logs stored in the `/log` folder, organized by type  

---

## 🚀 Quick Start

### Prerequisites

- Python **3.11+**  
- A Telegram bot token  
- Access to a Telnet-based DX Cluster (e.g. `dxc.cluster.net`)  

---

### Installation

```bash
git clone https://github.com/DH6WM/dx-cluster_telegram.git
cd dx-cluster_telegram

pip install -r requirements.txt
```

---

### Configuration

All settings live in a `.env` file **outside** the repository, so updates never overwrite your token or user data.

```bash
sudo mkdir -p /etc/dx-cluster-bot
sudo cp .env.example /etc/dx-cluster-bot/.env
sudo chmod 600 /etc/dx-cluster-bot/.env
```

Edit the file and set at least `TELEGRAM_BOT_TOKEN` and `TELNET_HOST`. See `.env.example` for all options (Telnet login, reconnect timing, radius prefixes, data and log folders).

The bot looks for the file in this order: `--env-file PATH`, the `DXBOT_ENV_FILE` environment variable, `/etc/dx-cluster-bot/.env`, `./.env`.

### Telegram Bot Setup

- Create a new bot by contacting [@BotFather](https://t.me/BotFather) on Telegram
- Follow the instructions and put the token into `TELEGRAM_BOT_TOKEN`
- Start a chat with your bot
- Open the following URL in your browser (replace `<BotToken>` with your token):  
`https://api.telegram.org/bot<BotToken>/getUpdates`
- Find your own chat ID under `result/message/from/id`
- Copy `user_config.example.json` to `user_config.json` in your `DATA_DIR` and replace `<your Chat ID>` with that ID

### Start Script:
```bash
python dx-cluster_telegram.py
# or with an explicit config file
python dx-cluster_telegram.py --env-file /path/to/.env
```

---

## 📲 Usage

### Commands

**For Role: User**
- `/start` – Start receiving cluster messages  
- `/stop` – Stop receiving cluster messages  
- `/status` – Show your current (personal) configuration. No filter = no Message
- `/filter` – Set up or adjust your personal filter settings  
  - `/filter prefix <value>` – Set a callsign prefix filter (e.g. `DL`, `HB9`)
  - `/filter suffix <value>` – Set a callsign suffix filter (e.g. `/QRP`, `/MM`)  
  - `/filter call <callsign>` – Monitor a specific callsign
    > ✅ Multiple values can be comma- or space-separated
    > 
    > 🧹 Leave input empty to clear the corresponding filter
    > 
    > ⚠️ **No active filters = No messages will be received!**
    > 
  - `/filter radius <on|off>` – Enable or disable radius-based filtering  
- `/hilfe` – Display the help page

**For Role: Admin**
- `/approve <username|chat_id> [user|admin]` – Approve a new user and assign permissions (users without a Telegram username can be approved by chat ID)
