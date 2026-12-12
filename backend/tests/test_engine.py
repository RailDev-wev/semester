"""Tests for the game rules. Run from backend/:  python -m pytest -q"""

import os
import random

import pytest

from semester.engine import rules
from semester.engine.errors import InvalidAction, InvalidEvent, WrongPhase
from semester.engine.events import Deck, Event, clean_effects
from semester.engine.game import CHOOSING, FINISHED, RESULTS, Game
from semester.engine.job import JobPlan, catch_risk, semester_risk
from semester.engine.player import DEPORTED, DROPPED_OUT
from semester.engine.stats import Stats

DECK = os.path.join(os.path.dirname(__file__), "..", "data", "events.json")


class FixedRng(random.Random):
    """random() always returns the same value - makes chance-based rules testable."""

    def __init__(self, value):
        super().__init__(0)
        self.value = value

    def random(self):
        return self.value


def new_game(rng_value=0.99, players=("Mina",)):
    game = Game(Deck.load(DECK, random.Random(1)), FixedRng(rng_value))
    ids = [game.add_player(n).id for n in players]
    game.start()
    return game, ids


# ---------- stats ----------
def test_stats_are_clamped_but_money_is_not():
    s = Stats()
    s.apply({"energy": 500, "stress": -500, "money": -2_000_000, "unknown": 5})
    assert s.energy == 100 and s.stress == 0 and s.money == rules.START["money"] - 2_000_000


# ---------- events ----------
def test_event_effects_are_clamped_to_limits():
    e = Event.from_dict({"title": "LLM went crazy", "text": "...",
                         "choices": [{"label": "a", "effects": {"money": 99_999_999, "energy": -999}},
                                     {"label": "b", "effects": {"hacker": 1}}]})
    assert e.choices[0].effects == {"money": rules.EVENT_LIMITS["money"], "energy": -rules.EVENT_LIMITS["energy"]}
    assert e.choices[1].effects == {}


@pytest.mark.parametrize("bad", [
    {"title": "", "text": "x"},
    {"title": "x", "text": "y", "choices": [{"label": "only one"}]},
    {"title": "x", "text": "y", "choices": [{"label": "a"}, {"label": ""}]},
    "not a dict",
])
def test_bad_events_are_rejected(bad):
    with pytest.raises(InvalidEvent):
        Event.from_dict(bad)


def test_non_numeric_effect_rejected():
    with pytest.raises(InvalidEvent):
        clean_effects({"money": "lots"})


def test_deck_loads_and_players_dont_see_effects():
    game, (pid,) = new_game()
    view = game.player_view(pid)
    assert all("effects" not in c for c in view["event"]["choices"])


# ---------- job ----------
def test_risk_grows_with_hours_and_streak_and_is_capped():
    assert catch_risk(10, 0) < catch_risk(30, 0) < catch_risk(30, 3)
    assert catch_risk(40, 100) == rules.RISK_MAX


def test_semester_risk():
    assert semester_risk([]) == 0
    assert semester_risk([0.5, 0.5]) == pytest.approx(0.75)


def test_jobplan_validation():
    assert JobPlan.from_dict({"kind": "none", "hours": 30}).hours == 0
    for bad in ({"kind": "crime", "hours": 5}, {"kind": "legal", "hours": -1},
                {"kind": "illegal", "hours": 0}, {"kind": "legal", "hours": "a"}):
        with pytest.raises(InvalidAction):
            JobPlan.from_dict(bad)


def test_legal_work_needs_permit_and_respects_limit():
    game, (pid,) = new_game()
    with pytest.raises(InvalidAction):
        game.submit(pid, {"job": {"kind": "legal", "hours": 10}, "choice": 0})
    game.submit(pid, {"job": {"kind": "apply_permit"}, "choice": 0})
    game.resolve(); game.next_week()
    assert game.get(pid).has_permit
    with pytest.raises(InvalidAction):
        game.submit(pid, {"job": {"kind": "legal", "hours": rules.LEGAL_HOURS_LIMIT + 1}, "choice": 0})
    game.submit(pid, {"job": {"kind": "legal", "hours": 10}, "choice": 0})
    res = game.resolve()[pid]
    assert res["job"]["income"] == 10 * rules.MIN_WAGE


def test_illegal_work_pays_when_not_caught():
    game, (pid,) = new_game(rng_value=0.99)
    game.submit(pid, {"job": {"kind": "illegal", "hours": 20}, "choice": 0})
    res = game.resolve()[pid]
    assert res["job"]["income"] == 20 * rules.ILLEGAL_WAGE and not res["job"]["caught"]
    assert game.get(pid).illegal_streak == 1


def test_caught_twice_means_deported():
    game, (pid,) = new_game(rng_value=0.0)    # always caught
    p = game.get(pid)
    p.stats.money = 5_000_000                 # enough money to survive the fines
    for _ in range(2):
        game.submit(pid, {"job": {"kind": "illegal", "hours": 10}, "choice": 0})
        game.resolve()
        if game.phase == RESULTS:
            game.next_week()
    assert p.strikes == 2 and p.status == DEPORTED
    assert any(row["category"] == "fine" for row in p.ledger)


# ---------- game flow ----------
def test_wrong_phase_and_unknown_choice():
    game, (pid,) = new_game()
    with pytest.raises(InvalidAction):
        game.submit(pid, {"choice": 7})
    with pytest.raises(WrongPhase):
        game.next_week()
    with pytest.raises(WrongPhase):
        game.add_player("Late")


def test_players_who_dont_choose_get_defaults():
    game, ids = new_game(players=("A", "B"))
    game.submit(ids[0], {"food": "delivery", "choice": 0})
    assert not game.all_submitted()
    game.resolve()
    assert game.phase == RESULTS


def test_debt_drops_player_out():
    game, (pid,) = new_game()
    game.get(pid).stats.money = rules.DEBT_LIMIT
    game.submit(pid, {"food": "delivery", "choice": 0})
    game.resolve()
    assert game.get(pid).status == DROPPED_OUT


def test_full_semester_finishes():
    game, ids = new_game(players=("A", "B", "C"))
    rng = random.Random(7)
    while game.phase != FINISHED:
        for pid in ids:
            p = game.get(pid)
            if p.active:
                n = len(p.event.choices) if p.event.choices else 1
                game.submit(pid, {"food": rng.choice(["cook", "delivery"]), "choice": rng.randrange(n)})
        game.resolve()
        if game.phase == RESULTS:
            game.next_week()
    assert game.week <= rules.WEEKS
    assert len(game.leaderboard()) == 3
