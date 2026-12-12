# Semester Survival

A multiplayer life simulator about a first-year international student in Seoul. Players join from their phones with a QR code and try to survive a 10-week semester: pay rent, pass exams, avoid burnout, and decide whether a cash job with no contract is worth the risk.

At the end every player gets a personal report: where the money went, how much the illegal job really paid, and the actual chance of getting caught.

> Final project for Computer Programming, Korea University, Fall 2026.

## The real-world problem

- First-year students often have no budgeting experience: delivery food and small purchases quietly eat the money for rent.
- International students in Korea can only work with a permit and within an hour limit. Cash jobs without a contract pay more, but carry fines, possible deportation, and the risk of simply not being paid.

The game lets players make these mistakes safely and shows them the numbers afterwards.

## Features

- **Rooms with QR join**: the host screen shows a QR code, players join from any phone.
- **Live multiplayer** over WebSockets, results and leaderboard update instantly.
- **AI-generated events** (Groq LLM): each player gets an event that fits their situation (broke, exhausted, stressed…). The LLM only writes text; all numbers are validated and clamped by the Python engine.
- **Fallback event deck**: if there is no API key, the API is slow, or the LLM returns bad JSON, the game uses `data/events.json`. The game never waits on the LLM.
- **Part-time job system**: legal work needs a permit (one week wait) and has an hour limit; cash work pays more, but every week carries a risk of inspection that grows with hours and streak. Two catches = deportation.
- **End-of-semester report** with spending breakdown, money chart and personalised lessons.

## Architecture

```
 phones / host screen (React)
        │  REST: create & join rooms
        │  WebSocket: live game state
        ▼
 server.py (FastAPI) ── rooms.py (Room: Game + connections)
                              │
        ┌─────────────────────┼──────────────────────┐
     llm.py                engine/                 report.py
  LLMEvents (Groq)     rules, stats, job,       final report
  + Deck fallback      events, player, game     (pure functions)
```

`engine/` has no web or LLM code at all: it is pure game rules and is fully unit-tested.

## Run it

Requirements: Python 3.10+, Node 18+.

```bash
# backend
cd backend
pip install -r requirements.txt
cp .env.example .env          # optional: add your GROQ_API_KEY
python -m pytest -q           # 27 tests
uvicorn semester.server:app --reload --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                   # open http://localhost:5173
```

Phones on the same Wi-Fi can join through your computer's local IP (shown by `npm run dev` as "Network").

### Single-server mode (for deployment)

```bash
cd frontend && npm run build          # creates frontend/dist
cd ../backend && uvicorn semester.server:app --host 0.0.0.0 --port 8000
```

FastAPI then serves the React app too, so one URL is enough.

## Project structure

```
backend/
  semester/engine/   rules.py, stats.py, job.py, events.py, player.py, game.py, errors.py
  semester/llm.py    LLM event generator with fallback
  semester/report.py end-of-semester report
  semester/rooms.py  rooms and connections
  semester/server.py FastAPI app
  data/events.json   fallback event deck
  tests/             pytest tests (engine, LLM with a fake API, report, full game over WebSockets)
frontend/
  src/pages/         Home, Host (big screen), Play (phone)
  src/components/    StatBars, JobPicker, Report
```

## Sources and acknowledgements

- Minimum wage and permit rules: values in `backend/semester/engine/rules.py` must be checked against minimumwage.go.kr and hikorea.go.kr; game numbers are simplified for balance.
- Libraries: FastAPI, Uvicorn, httpx, python-dotenv, pytest, React, Vite, react-router-dom, qrcode.react.
- LLM: Groq API.
- An AI assistant (Claude, Anthropic) was used to help draft backend(partly) and draft documentation.
