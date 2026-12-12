"""Rooms: one Game + the WebSocket connections watching it."""

import asyncio
import random
import secrets
import string

from .engine.errors import GameError
from .engine.events import Deck
from .engine.game import CHOOSING, FINISHED, LOBBY, RESULTS, Game
from .llm import LLMEvents
from .report import semester_report


class Room:
    def __init__(self, code, deck_path, solo=False):
        self.code = code
        self.solo = solo             # solo room: the player controls the weeks, no host screen
        self.host_token = secrets.token_urlsafe(12)
        self.events = LLMEvents(Deck.load(deck_path, random.Random()))
        self.game = Game(self.events)
        self.host_sockets = set()
        self.player_sockets = {}     # player_id -> set of websockets (a phone may reconnect)
        self.lock = asyncio.Lock()   # one action at a time per room

    # ----- actions (called by the server, always under self.lock) -----
    async def start(self):
        await self.events.prepare_week(1, self.game.active_players())
        self.game.start()

    async def resolve(self):
        self.game.resolve()

    async def next_week(self):
        if self.game.phase != RESULTS:
            raise GameError("Finish this week first")
        await self.events.prepare_week(self.game.week + 1, self.game.active_players())
        self.game.next_week()

    # ----- what each screen sees -----
    def host_state(self):
        state = self.game.host_view()
        state.update(code=self.code, llm=self.events.enabled, solo=self.solo)
        return {"type": "state", "role": "host", "state": state}

    def player_state(self, player_id):
        state = self.game.player_view(player_id)
        if self.game.phase == FINISHED:
            state["report"] = semester_report(self.game.get(player_id))
            state["rank"] = 1 + [r["id"] for r in self.game.leaderboard()].index(player_id)
        state["solo"] = self.solo
        return {"type": "state", "role": "player", "state": state}

    async def broadcast(self):
        """Send the fresh state to every connected screen. Dead sockets are dropped."""
        async def send(ws, message, bucket):
            try:
                await ws.send_json(message)
            except Exception:          # client went away - forget it
                bucket.discard(ws)
        jobs = [send(ws, self.host_state(), self.host_sockets) for ws in list(self.host_sockets)]
        for pid, sockets in self.player_sockets.items():
            message = self.player_state(pid)
            jobs += [send(ws, message, sockets) for ws in list(sockets)]
        await asyncio.gather(*jobs)


class RoomManager:
    def __init__(self, deck_path, max_rooms=200):
        self.deck_path = deck_path
        self.max_rooms = max_rooms
        self.rooms = {}

    def create(self, solo=False):
        if len(self.rooms) >= self.max_rooms:
            # forget the oldest finished or empty rooms first
            for code in [c for c, r in self.rooms.items() if r.game.phase in (FINISHED, LOBBY)][:50]:
                del self.rooms[code]
        while True:
            code = "".join(random.choices(string.ascii_uppercase.replace("O", "").replace("I", ""), k=4))
            if code not in self.rooms:
                break
        room = Room(code, self.deck_path, solo=solo)
        self.rooms[code] = room
        return room

    def get(self, code):
        room = self.rooms.get((code or "").upper())
        if room is None:
            raise GameError("Room not found")
        return room


__all__ = ["Room", "RoomManager", "CHOOSING", "RESULTS", "FINISHED", "LOBBY"]
