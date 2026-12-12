"""Event generator that uses an LLM (Groq API), with the fallback deck as a safety net.

Idea: we don't call the LLM once per player (20 players = 20 slow calls and a
rate-limit problem). Instead every player is put into a "situation" (broke,
exhausted, stressed, ...) and we generate ONE event per situation per week,
all in parallel. If anything fails - no key, timeout, bad JSON - that player
simply gets an event from the deck. The game never waits on the LLM.
"""

import asyncio
import json
import os

import httpx

from .engine.errors import InvalidEvent
from .engine.events import Event

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.3-70b-versatile"
TIMEOUT = 8.0
WORLD_LIMIT = {"money": 50_000, "energy": 10, "study": 10, "social": 10, "stress": 10}

SITUATIONS = {
    "broke": "almost out of money and tempted by easy money",
    "exhausted": "very tired, sleeping badly, energy is low",
    "stressed": "close to burnout, stress is very high",
    "behind": "falling behind in classes, grades are at risk",
    "grey_worker": "has been working an illegal cash job for weeks",
    "balanced": "doing okay, life is fairly balanced",
}

TAGS = ["fun", "food", "shopping", "savings", "study", "social", "health", "rest",
        "legal", "illegal", "scam", "emergency"]

SYSTEM_PROMPT = f"""You write short events for "Semester Survival", a life simulator about a
first-year international student in Seoul, Korea. The game teaches money management,
work-life balance and the risks of illegal part-time work.

Return ONLY a JSON object:
{{"title": str (max 6 words), "text": str (max 2 sentences),
  "choices": [2 or 3 objects {{"label": str (max 8 words),
              "effects": {{"money": int KRW between -300000 and 300000,
                          "energy": int -30..30, "study": int -30..30,
                          "social": int -30..30, "stress": int -30..30}},
              "tag": one of {TAGS}}}]}}

Rules: realistic Korean student life (prices in won). Every choice has a trade-off,
no obviously perfect option. Tempting options should have hidden costs. No real
company or person names. Friendly tone, sometimes funny."""


def situation_of(player):
    """Put a player into one bucket based on their stats. Order = priority."""
    s = player.stats
    if s.money < 100_000:
        return "broke"
    if s.stress > 70:
        return "stressed"
    if s.energy < 30:
        return "exhausted"
    if player.illegal_streak >= 2:
        return "grey_worker"
    if s.study < 40:
        return "behind"
    return "balanced"


class LLMEvents:
    """Same interface as Deck (draw_world / draw_personal), so the Game can use either."""

    def __init__(self, deck, api_key=None, model=None, transport=None):
        self.deck = deck
        self.transport = transport   # tests pass a fake transport instead of the real API
        self.api_key = api_key if api_key is not None else os.getenv("GROQ_API_KEY", "")
        self.model = model or os.getenv("GROQ_MODEL", DEFAULT_MODEL)
        self.enabled = bool(self.api_key)
        self._world = None           # event prepared for the next week
        self._personal = {}          # situation -> Event
        self.stats = {"llm": 0, "fallback": 0}

    async def _ask(self, client, user_prompt):
        response = await client.post(
            GROQ_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "temperature": 0.9,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                               {"role": "user", "content": user_prompt}]},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return Event.from_dict(json.loads(content), source="llm")   # validated + clamped

    async def _safe_ask(self, client, prompt):
        try:
            return await self._ask(client, prompt)
        except (httpx.HTTPError, KeyError, IndexError, ValueError, InvalidEvent):
            return None   # ValueError covers bad JSON

    async def prepare_week(self, week, players):
        """Generate the world event and one event per situation, all at once."""
        self._world, self._personal = None, {}
        if not self.enabled:
            return
        needed = sorted({situation_of(p) for p in players if p.active})
        prompts = [f"Week {week} of 10. Write a WORLD event that affects every student "
                   f"(no choices, use 'effects' at top level instead, small numbers)."]
        prompts += [f"Week {week} of 10. The student is {SITUATIONS[s]}. Write a personal event "
                    f"with choices that fits this situation." for s in needed]
        async with httpx.AsyncClient(transport=self.transport) as client:
            results = await asyncio.gather(*(self._safe_ask(client, p) for p in prompts))
        world, personal = results[0], results[1:]
        if world is not None:
            world.choices = []    # world events never have choices
            world.effects = {k: max(-WORLD_LIMIT[k], min(WORLD_LIMIT[k], v))
                             for k, v in world.effects.items()}   # world events stay small
            self._world = world
        self._personal = {s: e for s, e in zip(needed, personal) if e is not None}

    # ----- the Deck interface -----
    def draw_world(self, week):
        if self._world is not None:
            self.stats["llm"] += 1
            return self._world
        self.stats["fallback"] += 1
        return self.deck.draw_world(week)

    def draw_personal(self, player, week):
        event = self._personal.get(situation_of(player))
        if event is not None and event.choices:
            self.stats["llm"] += 1
            return event
        self.stats["fallback"] += 1
        return self.deck.draw_personal(player, week)
