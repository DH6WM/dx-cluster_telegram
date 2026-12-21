"""Entry point, kept so existing start commands (e.g. systemd units) keep working.

Equivalent to: python -m dxbot
"""

from dxbot.app import main

if __name__ == "__main__":
    main()
