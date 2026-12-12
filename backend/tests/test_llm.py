"""LLM generator tests with a fake API - no network, no key needed."""

import asyncio
import json
import os
import random

import httpx

from semester.engine.events import Deck
from semester.engine.game import Game
from semester.llm import LLMEvents, situation_of

DECK = os.path.join(os.path.dirname(__file__), "..", "data", "events.json")

GOOD = {"title": "Free concert", "text": "A free concert tonight.",
        "choices": [{"label": "Go", "effects": {"money": -999_999, "social": 10}, "tag": "fun"},
                    {"label": "Study", "effects": {"study": 5}, "tag": "study"}],
        "effects": {"stress": 99}}


def fake_api(payload=None, status=200, raw=None):
    def handler(request):
        content = raw if raw is not None else json.dumps(payload)
        return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})
    return httpx.MockTransport(handler)


def setup(transport, key="test-key"):
    deck = Deck.load(DECK, random.Random(1))
    gen = LLMEvents(deck, api_key=key, transport=transport)
    game = Game(gen, random.Random(1))
    game.add_player("A")
    return gen, game


def test_llm_events_are_used_and_clamped():
    gen, game = setup(fake_api(GOOD))
    asyncio.run(gen.prepare_week(1, game.active_players()))
    game.start()
    p = next(iter(game.players.values()))
    assert p.event.source == "llm" and p.event.choices[0].effects["money"] == -300_000
    assert game.world_event.choices == [] and game.world_event.effects["stress"] == 10


def test_bad_json_falls_back_to_deck():
    gen, game = setup(fake_api(raw="this is not json"))
    asyncio.run(gen.prepare_week(1, game.active_players()))
    game.start()
    assert next(iter(game.players.values())).event.source == "deck"


def test_api_error_falls_back_to_deck():
    gen, game = setup(fake_api(GOOD, status=429))
    asyncio.run(gen.prepare_week(1, game.active_players()))
    game.start()
    assert game.world_event.source == "deck"


def test_no_key_means_disabled():
    gen, game = setup(fake_api(GOOD), key="")
    asyncio.run(gen.prepare_week(1, game.active_players()))
    game.start()
    assert not gen.enabled and gen.stats["llm"] == 0


def test_situations():
    _, game = setup(fake_api(GOOD))
    p = next(iter(game.players.values()))
    assert situation_of(p) == "balanced"
    p.stats.money = 0
    assert situation_of(p) == "broke"
