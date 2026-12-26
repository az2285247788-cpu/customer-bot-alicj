"""Start the bot. Secrets come from environment variables, never from code.

Set these before running (see README-fa.md):
  HIGHRISE_API_TOKEN  - bot API token (secret!)
  HIGHRISE_ROOM_ID    - room the bot should join
  OWNER_USERNAME      - optional, defaults to 89.67.13
"""
import asyncio
import os
import sys
import time

from highrise.__main__ import BotDefinition, main


def load_dotenv(path: str = ".env") -> None:
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


# Load .env BEFORE importing bot: bot.py reads HIGHRISE_ROOM_ID and
# OWNER_* at import time, and on SillyDev they live only in .env.
load_dotenv()
from bot import Bot

if __name__ == "__main__":
    token = os.environ.get("HIGHRISE_API_TOKEN", "")
    room_id = os.environ.get("HIGHRISE_ROOM_ID", "")
    if not token or not room_id:
        sys.exit("Set HIGHRISE_API_TOKEN and HIGHRISE_ROOM_ID first (see README-fa.md).")
    while True:
        try:
            asyncio.run(main([BotDefinition(Bot(), room_id, token)]))
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print(f"Bot disconnected ({exc}); reconnecting in 10 seconds...")
            time.sleep(10)
