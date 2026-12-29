"""PastiLBot - SukaRise bot, rebuilt from zero with Alireza (@CJ.AZ.1).

Feature 1 only: place memory. "ربات بیا" (bot owner / room owner /
room admins / bot admins) brings the bot to the caller and saves that
spot for this room forever in a JSON file; on startup the bot returns
to the saved spot of the room it entered. No other features, no chat
replies. Token and room come ONLY from env. Never put a token here.
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import time

from sukarisebot import Bot, Location, Position, User

OWNER_USERNAME = os.environ.get("OWNER_USERNAME", "CJ.AZ.1")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "PastiLBot")
STATE_FILE = os.environ.get("STATE_FILE", "state.json")
ROOM_ID = os.environ.get("SUKARISEBOT_ROOM_ID", "")
FACINGS = {"FrontRight", "FrontLeft", "BackRight", "BackLeft"}
RESTORE_DELAYS = (3, 5, 4)  # first wait, retry wait, walk settle wait


def _valid_spot(spot) -> Position | None:
    """Return a Position only if the saved spot is sane, else None."""
    try:
        x, y, z = float(spot["x"]), float(spot["y"]), float(spot["z"])
    except Exception:
        return None
    if not all(math.isfinite(v) and abs(v) <= 1000 for v in (x, y, z)):
        return None
    facing = spot.get("facing", "FrontRight")
    if facing not in FACINGS:
        facing = "FrontRight"
    return Position(x, y, z, facing)


class PastiLBot(Bot):
    def __init__(self) -> None:
        super().__init__()
        # SDK registers a built-in !help command; remove it.
        commands = getattr(self, "_commands", None)
        if commands is not None:
            commands._by_name.clear()
            commands._commands.clear()
        self._state = self._load_state()
        self._priv_cache: dict[str, tuple[float, bool]] = {}
        self._restore_task: asyncio.Task | None = None
        self._restore_done = False  # True only once arrival is verified
        self._seen: dict[str, tuple[float, Location]] = {}
        self._move_lock = asyncio.Lock()

    # ---- place memory: one permanent spot per room ----
    def _load_state(self) -> dict:
        print(f"[place] state file {os.path.abspath(STATE_FILE)} "
              f"exists={os.path.exists(STATE_FILE)}", flush=True)
        try:
            with open(STATE_FILE, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                if not isinstance(data.get("rooms"), dict):
                    data["rooms"] = {}
                if not isinstance(data.get("admins"), list):
                    data["admins"] = []
                return data
        except Exception:
            pass
        return {"rooms": {}, "admins": []}

    def _save(self) -> None:
        try:
            tmp = STATE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._state, fh, ensure_ascii=False)
            os.replace(tmp, STATE_FILE)
        except Exception as e:
            print(f"[place] save failed: {e!r}", flush=True)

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
        # Bot owner, bot admins, room owner, room admins (moderators).
        if user.username.lower() == OWNER_USERNAME.lower():
            return True
        if user.username.lower() in [str(a).lower()
                                      for a in self._state.get("admins", [])]:
            return True
        if self.session is not None and user.id == self.session.room_info.owner_id:
            return True
        cached = self._priv_cache.get(user.id)
        if cached and time.time() - cached[0] < 300:
            return cached[1]
        try:
            priv = await asyncio.wait_for(self.api.privileges(user.id), timeout=15)
            ok = bool(priv.moderator)
        except Exception as e:
            print(f"[place] privileges check failed for {user.username}: {e!r}",
                  flush=True)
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

    async def _go_to_spot(self, dest: Position) -> bool:
        # Walk ONLY, one move at a time. Exact caller Position first
        # (the object the server itself reported), then nearby offsets,
        # then the same points with floor height y=0. Teleporting the
        # bot made the server end the connection, so it stays removed.
        targets = [dest]
        for dx, dz in [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0),
                       (-1.0, -1.0), (1.5, 0.0), (-1.5, 0.0)]:
            targets.append(Position(dest.x + dx, dest.y, dest.z + dz,
                                    dest.facing))
        if dest.y != 0.0:
            targets += [Position(t.x, 0.0, t.z, t.facing) for t in targets]
        async with self._move_lock:
            for target in targets:
                print(f"[place] walk to x={target.x} y={target.y} "
                      f"z={target.z}", flush=True)
                if await self._call("move", self.api.move_to(target)):
                    print("[place] walk ok", flush=True)
                    return True
                await asyncio.sleep(1.0)
        print("[place] walk failed on all targets", flush=True)
        return False

    async def _own_position(self) -> Position | None:
        try:
            fresh = await asyncio.wait_for(
                self.api.list_room_users(), timeout=15)
            for entry in fresh:
                if entry.user.id == self._bot_id or \
                        entry.user.username.lower() == BOT_USERNAME.lower():
                    if isinstance(entry.location, Position):
                        return entry.location
        except Exception as e:
            print(f"[place] own position failed: {e!r}", flush=True)
        return None

    @staticmethod
    def _dist(a: Position, b: Position) -> float:
        return math.hypot(a.x - b.x, a.z - b.z)

    async def _restore(self, dest: Position) -> None:
        # Return to the saved spot after (re)start. Walk ack alone is
        # not arrival (path can be blocked), so verify own position
        # and retry a few times with pauses. NEVER clear the saved
        # spot on failure: memory must survive restarts.
        try:
            for attempt in range(1, 6):
                await asyncio.sleep(RESTORE_DELAYS[0] if attempt == 1 else RESTORE_DELAYS[1])
                own = await self._own_position()
                if own is not None:
                    d = self._dist(own, dest)
                    print(f"[place] restore attempt {attempt}: own "
                          f"x={own.x} z={own.z} dest x={dest.x} "
                          f"z={dest.z} dist={d:.2f}", flush=True)
                    if d <= 2.0:
                        print("[place] restore arrived", flush=True)
                        self._restore_done = True
                        return
                else:
                    print(f"[place] restore attempt {attempt}: own "
                          f"position unknown, walking anyway",
                          flush=True)
                await self._go_to_spot(dest)
                await asyncio.sleep(RESTORE_DELAYS[2])
                own = await self._own_position()
                if own is not None and self._dist(own, dest) <= 2.0:
                    print("[place] restore arrived", flush=True)
                    self._restore_done = True
                    return
                print(f"[place] restore attempt {attempt} not arrived "
                      f"yet", flush=True)
            print("[place] restore gave up this run, spot kept",
                  flush=True)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print(f"[place] restore error: {e!r}", flush=True)

    # ---- lifecycle ----
    async def on_start(self, session) -> None:
        print(f"[bot] online in {session.room_info.room_name} "
              f"subs={sorted(self._subscriptions())}", flush=True)
        if self._restore_done:
            print("[place] restore already arrived, skipping",
                  flush=True)
            return
        spot = self._room().get("com_spot")
        print(f"[place] restore check room={self._room_key()} "
              f"spot={spot!r}", flush=True)
        if not spot:
            return
        dest = _valid_spot(spot)
        if dest is None:
            print("[place] saved spot invalid, clearing it", flush=True)
            self._room().pop("com_spot", None)
            self._save()
            return
        if self._restore_task and not self._restore_task.done():
            self._restore_task.cancel()
        self._restore_task = asyncio.create_task(self._restore(dest))

    # Roster tracking: without these handlers the SDK never sends
    # join/leave/move events and caller positions go stale.
    async def on_user_join(self, user: User, position: Location) -> None:
        self._seen[user.id] = (time.time(), position)

    async def on_user_leave(self, user: User) -> None:
        self._seen.pop(user.id, None)

    async def on_user_move(self, user: User, position: Location) -> None:
        self._seen[user.id] = (time.time(), position)
        if user.username.lower() == OWNER_USERNAME.lower():
            print(f"[place] move event {user.username}: {position!r}",
                  flush=True)

    async def on_error(self, error: Exception, event) -> None:
        print(f"[bot] error: {error!r}", flush=True)

    async def on_chat(self, user: User, message: str) -> None:
        print(f"[chat] {user.username}: {message!r}", flush=True)
        text = " ".join((message or "").strip().lstrip("!").split())
        if text != "ربات بیا":
            return
        try:
            if not await self._is_privileged(user):
                print(f"[place] 'ربات بیا' denied for {user.username}",
                      flush=True)
                return
            # Roster positions went stale live (same coordinates after
            # the caller moved), so always ask the server fresh.
            roster = self.room.find(user.username)
            print(f"[place] roster {user.username}: "
                  f"{roster.location!r}" if roster else
                  f"[place] roster {user.username}: missing", flush=True)
            seen = self._seen.get(user.id)
            print(f"[place] last move event {user.username}: "
                  f"{seen[1]!r} age={time.time() - seen[0]:.1f}s"
                  if seen else
                  f"[place] last move event {user.username}: none",
                  flush=True)
            pos = None
            try:
                fresh = await asyncio.wait_for(
                    self.api.list_room_users(), timeout=15)
                for entry in fresh:
                    self._seen[entry.user.id] = (time.time(),
                                                  entry.location)
                    if entry.user.id == user.id:
                        print(f"[place] fresh server {user.username}: "
                              f"{entry.location!r}", flush=True)
                        if isinstance(entry.location, Position):
                            pos = entry.location
            except Exception as e:
                print(f"[place] fresh position failed: {e!r}", flush=True)
            if pos is None and seen and isinstance(seen[1], Position) \
                    and time.time() - seen[0] < 120:
                pos = seen[1]
                print("[place] using last move event position", flush=True)
            if pos is None:
                print(f"[place] caller {user.username} position not found",
                      flush=True)
                return
            if self._restore_task and not self._restore_task.done():
                self._restore_task.cancel()
            self._room()["com_spot"] = {"x": pos.x, "y": pos.y, "z": pos.z,
                                        "facing": pos.facing}
            self._save()
            print(f"[place] spot saved for {self._room_key()} "
                  f"by {user.username} at x={pos.x} y={pos.y} z={pos.z}",
                  flush=True)
            await self._go_to_spot(pos)
        except Exception as e:
            print(f"[place] 'ربات بیا' error: {e!r}", flush=True)
