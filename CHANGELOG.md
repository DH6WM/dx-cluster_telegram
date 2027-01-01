# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased] – 0.7.0

### Changed
- Settings moved from the script into a `.env` file outside the repository (`--env-file`, `DXBOT_ENV_FILE`, `/etc/dx-cluster-bot/.env` or `./.env`).
- The user database and logs can live outside the repository (`DATA_DIR`, `LOG_DIR`). Without them everything stays next to the script as before.
- Code split into the `dxbot` package; comments and documentation in English. Texts for Telegram users stay German.
- `user_config.json` is no longer in the repository; use `user_config.example.json` as a template. The file format is unchanged.
- README rewritten in English.

### Added
- `ADMIN_CONTACT` setting for the message new users get while waiting for approval.
- Clean shutdown on `SIGTERM` (e.g. `systemctl stop`).
- `requirements.txt`, `requirements-dev.txt`, pytest test suite and GitHub Actions.

### Fixed
- Bot start-up and shutdown with current python-telegram-bot versions.
- Crash when a user registered while a spot was being processed.
- `/approve` for users without a Telegram username, role check, Markdown errors with underscores in usernames.
- Spot parser accepts spotters like `DK9IP-#` and `OE1ABC/P`.
- Mode detection only matches whole words (e.g. "HELLO" is no longer HELL).
- Dead Telnet connections are detected with a read timeout; old connections are closed before reconnecting.
- A user who blocked the bot no longer stops notifications to everybody else.
- DX spots are written to the daily spot log again; the user database is written atomically.

## [0.6-beta] – 2025-07-06

- First public version.
