"""FastAPI server: REST to create/join rooms, WebSockets for live play.

Run from backend/:  uvicorn semester.server:app --reload
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .engine.errors import GameError
from .engine.game import CHOOSING
from .rooms import RoomManager

load_dotenv()
BASE = Path(__file__).resolve().parent.parent
DECK_PATH = os.getenv("DECK_PATH", str(BASE / "data" / "events.json"))
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", BASE.parent / "frontend" / "dist"))

app = FastAPI(title="Semester Survival")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
rooms = RoomManager(DECK_PATH)


class JoinRequest(BaseModel):
    name: str


@app.post("/api/rooms")
def create_room():
    room = rooms.create()
    return {"code": room.code, "host_token": room.host_token, "llm": room.events.enabled}


@app.post("/api/rooms/{code}/join")
async def join_room(code: str, body: JoinRequest):
    try:
        room = rooms.get(code)
        async with room.lock:
            player = room.game.add_player(body.name)
    except GameError as e:
        raise HTTPException(400, str(e))
    await room.broadcast()
    return {"player_id": player.id, "name": player.name, "code": room.code}


@app.post("/api/solo")
async def play_solo(body: JoinRequest):
    """One-player game: create a room, join it and start week 1 right away."""
    room = rooms.create(solo=True)
    try:
        async with room.lock:
            player = room.game.add_player(body.name)
            await room.start()
    except GameError as e:
        raise HTTPException(400, str(e))
    return {"player_id": player.id, "name": player.name, "code": room.code}


@app.get("/api/health")
def health():
    return {"ok": True, "rooms": len(rooms.rooms)}


async def _receive_loop(ws, room, handle):
    """Read messages until the client disconnects; game errors go back to that client only."""
    try:
        while True:
            message = await ws.receive_json()
            try:
                async with room.lock:
                    await handle(message)
            except GameError as e:
                await ws.send_json({"type": "error", "message": str(e)})
                continue
            await room.broadcast()
    except (WebSocketDisconnect, RuntimeError):
        pass


@app.websocket("/ws/{code}/host")
async def host_socket(ws: WebSocket, code: str, token: str = ""):
    await ws.accept()
    try:
        room = rooms.get(code)
    except GameError as e:
        await ws.send_json({"type": "error", "message": str(e)})
        return await ws.close()
    if token != room.host_token:
        await ws.send_json({"type": "error", "message": "Not the host"})
        return await ws.close()

    room.host_sockets.add(ws)
    await ws.send_json(room.host_state())

    async def handle(message):
        action = message.get("type")
        if action == "start":
            await room.start()
        elif action == "resolve":
            await room.resolve()
        elif action == "next":
            await room.next_week()
        else:
            raise GameError(f"Unknown action: {action}")

    await _receive_loop(ws, room, handle)
    room.host_sockets.discard(ws)


@app.websocket("/ws/{code}/player/{player_id}")
async def player_socket(ws: WebSocket, code: str, player_id: str):
    await ws.accept()
    try:
        room = rooms.get(code)
        room.game.get(player_id)
    except GameError as e:
        await ws.send_json({"type": "error", "message": str(e)})
        return await ws.close()

    room.player_sockets.setdefault(player_id, set()).add(ws)
    await ws.send_json(room.player_state(player_id))

    async def handle(message):
        action = message.get("type")
        if action == "next" and room.solo:      # in solo mode the player moves on by themselves
            await room.next_week()
            return
        if action != "submit":
            raise GameError("Unknown action")
        room.game.submit(player_id, message.get("decision") or {})
        if room.game.phase == CHOOSING and room.game.all_submitted():
            await room.resolve()          # everyone is ready - no need to wait for the host

    await _receive_loop(ws, room, handle)
    room.player_sockets.get(player_id, set()).discard(ws)


# ----- serve the built React app (single deploy) -----
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        file = FRONTEND_DIST / path
        if path and file.is_file() and FRONTEND_DIST in file.resolve().parents:
            return FileResponse(file)
        return FileResponse(FRONTEND_DIST / "index.html")
