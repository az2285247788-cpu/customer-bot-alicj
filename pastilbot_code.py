"""PastiLBot - SukaRise bot, rebuilt from zero with Alireza (@CJ.AZ.1).

Step 1: no features at all. The bot only connects with the token and
room from env (SUKARISEBOT_TOKEN, SUKARISEBOT_ROOM_ID), enters the
room, and stays online. Features will be added one by one.
Never put a token in this file.
"""
from sukarisebot import Bot


class PastiLBot(Bot):
    def __init__(self) -> None:
        super().__init__()
        # SDK registers a built-in !help command; remove it so the bot
        # truly has no commands and never replies.
        self._commands._by_name.clear()
        self._commands._commands.clear()

    async def on_start(self, session) -> None:
        print(f"[bot] online in {session.room_info.room_name}", flush=True)
