"""End-to-end: create room, two players join over HTTP, play a whole semester over WebSockets."""

from fastapi.testclient import TestClient

from semester.server import app

client = TestClient(app)


def test_full_game_over_websockets(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    room = client.post("/api/rooms").json()
    code, token = room["code"], room["host_token"]
    ids = [client.post(f"/api/rooms/{code}/join", json={"name": n}).json()["player_id"] for n in ("Mina", "Jun")]
    assert client.post(f"/api/rooms/{code}/join", json={"name": "mina"}).status_code == 400

    with client.websocket_connect(f"/ws/{code}/host?token={token}") as host, \
         client.websocket_connect(f"/ws/{code}/player/{ids[0]}") as p1, \
         client.websocket_connect(f"/ws/{code}/player/{ids[1]}") as p2:
        for ws in (host, p1, p2):
            assert ws.receive_json()["type"] == "state"

        def drain():
            last = {}
            for ws, key in ((host, "host"), (p1, "p1"), (p2, "p2")):
                last[key] = ws.receive_json()
            return last

        host.send_json({"type": "start"})
        state = drain()
        assert state["host"]["state"]["phase"] == "choosing"

        p1.send_json({"type": "submit", "decision": {"food": "pizza"}})
        assert p1.receive_json()["type"] == "error"

        for week in range(1, 11):
            p1.send_json({"type": "submit", "decision": {"food": "cook", "job": {"kind": "illegal", "hours": 20}, "choice": 0}})
            drain()
            p2.send_json({"type": "submit", "decision": {"food": "delivery", "choice": 1}})
            state = drain()   # last submit auto-resolves
            phase = state["host"]["state"]["phase"]
            if phase == "finished":
                break
            assert phase == "results"
            host.send_json({"type": "next"})
            drain()

        assert state["host"]["state"]["phase"] == "finished"
        report = state["p1"]["state"]["report"]
        assert report["illegal"]["weeks"] >= 1 and report["insights"]


def test_wrong_host_token_rejected():
    code = client.post("/api/rooms").json()["code"]
    with client.websocket_connect(f"/ws/{code}/host?token=nope") as ws:
        assert ws.receive_json()["type"] == "error"


def test_solo_game(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    data = client.post("/api/solo", json={"name": "Chase"}).json()
    with client.websocket_connect(f"/ws/{data['code']}/player/{data['player_id']}") as ws:
        state = ws.receive_json()["state"]
        assert state["phase"] == "choosing" and state["solo"]
        for _ in range(10):
            ws.send_json({"type": "submit", "decision": {"food": "cook", "choice": 0}})
            state = ws.receive_json()["state"]
            if state["phase"] == "finished":
                break
            ws.send_json({"type": "next"})
            ws.receive_json()
        assert state["phase"] == "finished" and state["report"]


def test_next_is_not_allowed_in_multiplayer():
    room = client.post("/api/rooms").json()
    pid = client.post(f"/api/rooms/{room['code']}/join", json={"name": "A"}).json()["player_id"]
    with client.websocket_connect(f"/ws/{room['code']}/player/{pid}") as ws:
        ws.receive_json()
        ws.send_json({"type": "next"})
        assert ws.receive_json()["type"] == "error"
