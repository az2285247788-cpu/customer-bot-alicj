"""PastiLBot - SukaRise bot, rebuilt from zero with Alireza (@CJ.AZ.1).

Feature 1 only: place memory. "@PastiLBot com" (bot owner / room owner /
room admins) brings the bot to the caller and saves that spot for this
room forever in a JSON file; on startup the bot returns to the saved
spot of the room it entered. No other features, no chat replies.
Token and room come ONLY from env. Never put a token in this file.
"""
from __future__ import annotations

import asyncio
import json
import os
import time

from sukarisebot import Bot, Position, User

OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "CJ.AZ.1")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "PastiLBot")
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
ROOM_ID = os.environ.get("SUKARISEBOT_ROOM_ID", "")


class PastiLBot(Bot):
    def __init__(self) -> None:
        super().__init__()
        # SDK registers a built-in !help command; remove it.
        self._commands._by_name.clear()
        self._commands._commands.clear()
        self._state = self._load_state()
        self._priv_cache: dict[str, tuple[float, bool]] = {}

    # ---- place memory: one permanent spot per room ----
    def _load_state(self) -> dict:
        try:
            with open(STATE_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                data.setdefault("rooms", {})
                return data
        except Exception:
            pass
        return {"rooms": {}}

    def _save(self) -> None:
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self._state, fh, ensure_ascii=False)
        os.replace(tmp, STATE_FILE)

    def _room_key(self) -> str:
        if ROOM_ID:
            return ROOM_ID
        if self.session is not None:
            return self.session.room_info.room_name or "default"
        return "default"

    def _room(self) -> dict:
        return self._state["rooms"].setdefault(self._room_key(), {})

    @property
    def _bot_id(self) -> str:
        return self.session.user_id if self.session else ""

    async def _is_privileged(self, user: User) -> bool:
        if user.username.lower() == OWNER_USERNAME.lower():
            return True
        if self.session is not None and user.id == self.session.room_info.owner_id:
            return True
        cached = self._priv_cache.get(user.id)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        try:
            priv = await asyncio.wait_for(self.api.privileges(user.id), timeout=15)
            ok = bool(priv.moderator)
        except Exception:
            ok = False
        self._priv_cache[user.id] = (time.time(), ok)
        return ok

    async def _call(self, label: str, coro) -> bool:
        try:
            await asyncio.wait_for(coro, timeout=15)
            return True
        except Exception as e:
            print(f"[{label}] failed: {e!r}", flush=True)
            return False

    async def _go_to_spot(self, dest: Position) -> None:
        # Walk first, then teleport self exact as the last action so the
        # bot ends standing exactly on the spot; retry a few times.
        for attempt in range(3):
            await self._call("move", self.api.move_to(dest))
            await asyncio.sleep(2)
            if await self._call("teleport",
                                 self.api.teleport_user(self._bot_id, dest)):
                print("[place] at saved spot", flush=True)
                return
            await asyncio.sleep(3)

    # ---- lifecycle ----
    async def on_start(self, session) -> None:
        print(f"[bot] online in {session.room_info.room_name}", flush=True)
        spot = self._room().get("com_spot")
        if spot:
            dest = Position(spot["x"], spot["y"], spot["z"],
                            spot.get("facing", "FrontRight"))
            asyncio.create_task(self._go_to_spot(dest))

    async def on_chat(self, user: User, message: str) -> None:
        text = (message or "").strip().lower()
        if text not in (f"@{BOT_USERNAME.lower()} com",
                        f"@{BOT_USERNAME.lower()}com"):
            return
        if not await self._is_privileged(user):
            return
        entry = self.room.find(user.username)
        if entry is None or not isinstance(entry.location, Position):
            return
        pos = entry.location
        room = self._room()
        room["com_spot"] = {"x": pos.x, "y": pos.y, "z": pos.z,
                            "facing": pos.facing}
        self._save()
        print(f"[place] spot saved for {self._room_key()} "
              f"by {user.username}", flush=True)
        await self._go_to_spot(pos)
