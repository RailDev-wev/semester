"""Events: what happens to the player each week.

An event can come from the fallback deck (data/events.json) or from the LLM.
Both go through `Event.from_dict`, which checks the shape and clamps every
effect to EVENT_LIMITS - so the LLM can never break the game balance.
"""

import json
import random
from dataclasses import dataclass, field

from . import rules
from .errors import InvalidEvent
from .stats import STAT_NAMES


def clean_effects(raw):
    """Keep only known stats, convert to numbers, clamp to the allowed range."""
    if not isinstance(raw, dict):
        raise InvalidEvent("effects must be an object")
    effects = {}
    for name, value in raw.items():
        if name not in STAT_NAMES:
            continue
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise InvalidEvent(f"effect '{name}' is not a number") from None
        limit = rules.EVENT_LIMITS[name]
        value = max(-limit, min(limit, value))
        effects[name] = int(value) if name == "money" else round(value, 1)
    return effects


@dataclass
class Choice:
    label: str
    effects: dict
    tag: str = ""          # e.g. "delivery", "fun", "illegal" - used in the final report


@dataclass
class Event:
    id: str
    title: str
    text: str
    choices: list = field(default_factory=list)   # empty for world events
    effects: dict = field(default_factory=dict)   # applied to everyone (world events)
    source: str = "deck"                           # "deck" or "llm"

    @classmethod
    def from_dict(cls, data, source="deck"):
        if not isinstance(data, dict):
            raise InvalidEvent("event must be an object")
        title = str(data.get("title", "")).strip()[:80]
        text = str(data.get("text", "")).strip()[:400]
        if not title or not text:
            raise InvalidEvent("event needs a title and a text")

        choices = []
        for item in data.get("choices", []) or []:
            if not isinstance(item, dict) or not str(item.get("label", "")).strip():
                raise InvalidEvent("every choice needs a label")
            choices.append(Choice(str(item["label"]).strip()[:80],
                                  clean_effects(item.get("effects", {})),
                                  str(item.get("tag", "")).strip()[:20]))
        if choices and not 2 <= len(choices) <= 3:
            raise InvalidEvent("an event has 2 or 3 choices")

        return cls(str(data.get("id", title.lower().replace(" ", "-")))[:40], title, text,
                   choices, clean_effects(data.get("effects", {})), source)

    def to_dict(self, hide_effects=False):
        """hide_effects=True for players: they must decide without seeing the numbers."""
        choices = [{"label": c.label} if hide_effects else
                   {"label": c.label, "effects": c.effects, "tag": c.tag} for c in self.choices]
        return {"id": self.id, "title": self.title, "text": self.text, "source": self.source,
                "effects": self.effects, "choices": choices}


class Deck:
    """Fallback events loaded from JSON. Draws without repeating until the deck runs out."""

    def __init__(self, personal, world, rng=None):
        self.personal = personal
        self.world = world
        self.rng = rng or random.Random()
        self._used = set()

    @classmethod
    def load(cls, path, rng=None):
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            raise InvalidEvent(f"cannot load event deck {path}: {e}") from e
        personal = [Event.from_dict(e) for e in data.get("personal", [])]
        world = [Event.from_dict(e) for e in data.get("world", [])]
        if not personal or not world:
            raise InvalidEvent("deck needs personal and world events")
        return cls(personal, world, rng)

    def _draw(self, pool, fits=None):
        fresh = [e for e in pool if e.id not in self._used and (fits is None or fits(e))]
        if not fresh:
            fresh = [e for e in pool if fits is None or fits(e)] or pool
        event = self.rng.choice(fresh)
        self._used.add(event.id)
        return event

    def draw_world(self, week):
        return self._draw(self.world)

    def draw_personal(self, player, week):
        return self._draw(self.personal)
