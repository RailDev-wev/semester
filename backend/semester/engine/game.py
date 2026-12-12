"""The game loop: lobby -> weeks (choosing -> results) -> finished.

The Game does not know where events come from. It only needs an object with
draw_world(week) and draw_personal(player, week): the fallback Deck or the
LLM generator. Both work the same way (duck typing / polymorphism).
"""

import random
import uuid

from . import rules
from .errors import InvalidAction, PlayerNotFound, WrongPhase
from .job import JobPlan, work_week
from .player import DEPORTED, DROPPED_OUT, PLAYING, Player

LOBBY, CHOOSING, RESULTS, FINISHED = "lobby", "choosing", "results", "finished"

# numbers the phone UI needs to show prices, limits and the risk level
PUBLIC_RULES = {
    "weeks": rules.WEEKS, "exam_weeks": list(rules.EXAM_WEEKS),
    "min_wage": rules.MIN_WAGE, "legal_hours_limit": rules.LEGAL_HOURS_LIMIT,
    "illegal_wage": rules.ILLEGAL_WAGE, "illegal_max_hours": rules.ILLEGAL_MAX_HOURS,
    "risk_base": rules.RISK_BASE, "risk_per_hour": rules.RISK_PER_HOUR,
    "risk_per_streak_week": rules.RISK_PER_STREAK_WEEK, "risk_max": rules.RISK_MAX,
    "food": {k: v["money"] for k, v in rules.FOOD.items()},
}


class Game:
    def __init__(self, events, rng=None, max_players=40):
        self.events = events
        self.rng = rng or random.Random()
        self.max_players = max_players
        self.players = {}          # id -> Player
        self.week = 0
        self.phase = LOBBY
        self.world_event = None
        self.last_results = {}     # id -> what happened to that player this week

    # ---------- lobby ----------
    def add_player(self, name):
        if self.phase != LOBBY:
            raise WrongPhase("The game has already started")
        name = (name or "").strip()[:20]
        if not name:
            raise InvalidAction("Enter a name")
        if len(self.players) >= self.max_players:
            raise InvalidAction("The room is full")
        if any(p.name.lower() == name.lower() for p in self.players.values()):
            raise InvalidAction("This name is taken")
        player = Player(uuid.uuid4().hex[:8], name)
        self.players[player.id] = player
        return player

    def get(self, player_id):
        try:
            return self.players[player_id]
        except KeyError:
            raise PlayerNotFound("Player not found") from None

    def active_players(self):
        return [p for p in self.players.values() if p.active]

    def start(self):
        if self.phase != LOBBY:
            raise WrongPhase("Already started")
        if not self.players:
            raise InvalidAction("Nobody has joined yet")
        self._start_week()

    # ---------- one week ----------
    def _start_week(self):
        self.week += 1
        self.phase = CHOOSING
        self.world_event = self.events.draw_world(self.week)
        for p in self.active_players():
            p.decision = None
            if p.permit_ready_week == self.week:
                p.has_permit, p.permit_ready_week = True, None
            world = dict(self.world_event.effects)
            p.book(self.week, "world", world.pop("money", 0))   # money goes through the ledger
            p.stats.apply(world)
            p.event = self.events.draw_personal(p, self.week)

    def submit(self, player_id, decision):
        """Store a player's choices for this week after checking them."""
        if self.phase != CHOOSING:
            raise WrongPhase("Choices are closed")
        player = self.get(player_id)
        if not player.active:
            raise WrongPhase("You are out of the game")

        food = decision.get("food", "cook")
        if food not in rules.FOOD:
            raise InvalidAction("Food must be 'cook' or 'delivery'")
        plan = JobPlan.from_dict(decision.get("job"))
        if plan.kind == "legal" and not player.has_permit:
            raise InvalidAction("You need a work permit for legal work")
        if plan.kind == "legal" and plan.hours > rules.LEGAL_HOURS_LIMIT:
            raise InvalidAction(f"With a permit you can work at most {rules.LEGAL_HOURS_LIMIT} h/week")
        if plan.kind == "illegal" and plan.hours > rules.ILLEGAL_MAX_HOURS:
            raise InvalidAction(f"At most {rules.ILLEGAL_MAX_HOURS} h/week")
        if plan.kind == "apply_permit" and (player.has_permit or player.permit_ready_week):
            raise InvalidAction("You already have or applied for a work permit")

        choice = 0
        if player.event and player.event.choices:
            try:
                choice = int(decision.get("choice", -1))
            except (TypeError, ValueError):
                choice = -1
            if not 0 <= choice < len(player.event.choices):
                raise InvalidAction("Pick one of the options")

        player.decision = {"food": food, "job": plan, "choice": choice}

    def all_submitted(self):
        return all(p.decision is not None for p in self.active_players())

    def resolve(self):
        """Apply everyone's choices. Players who didn't choose get safe defaults."""
        if self.phase != CHOOSING:
            raise WrongPhase("Nothing to resolve")
        self.last_results = {}
        for p in self.active_players():
            if p.decision is None:
                p.decision = {"food": "cook", "job": JobPlan(), "choice": 0}
            self.last_results[p.id] = self._resolve_player(p)
        self.phase = FINISHED if self.week >= rules.WEEKS or not self.active_players() else RESULTS
        return self.last_results

    def next_week(self):
        if self.phase != RESULTS:
            raise WrongPhase("Finish this week first")
        self._start_week()

    # ---------- rules for one player ----------
    def _resolve_player(self, p):
        w, d = self.week, p.decision
        log = {"week": w, "notes": []}
        before = p.stats.to_dict()

        # 1. fixed money flow
        p.book(w, "allowance", rules.ALLOWANCE)
        p.book(w, "rent", -rules.RENT)
        food = dict(rules.FOOD[d["food"]])
        p.book(w, f"food_{d['food']}", food.pop("money"))
        p.stats.apply(food)

        # 2. job
        plan = d["job"]
        job = work_week(p, plan, self.rng)
        if plan.kind == "apply_permit":
            p.permit_ready_week = w + rules.PERMIT_WAIT_WEEKS
            log["notes"].append("Permit application sent")
        p.stats.apply(job["effects"])
        p.book(w, f"job_{plan.kind}", job["income"])
        if plan.kind == "illegal":
            p.risks.append(job["risk"])
            p.illegal_streak += 1
            if job["caught"]:
                p.strikes += 1
                p.illegal_streak = 0
                p.book(w, "fine", -rules.FINE)
                p.stats.apply({"stress": 40})
                log["notes"].append("CAUGHT working illegally")
                if p.strikes >= rules.STRIKES_TO_DEPORT:
                    p.status = DEPORTED
            elif job["unpaid"]:
                p.stats.apply({"stress": 15})
                log["notes"].append("Boss didn't pay you")
        else:
            p.illegal_streak = 0
        log["job"] = {k: job[k] for k in ("kind", "hours", "income", "risk", "caught", "unpaid")}

        # 3. personal event choice
        if p.event and p.event.choices:
            chosen = p.event.choices[d["choice"]]
            money = chosen.effects.get("money", 0)
            p.book(w, f"event_{chosen.tag or 'other'}", money)
            p.stats.apply({k: v for k, v in chosen.effects.items() if k != "money"})
            log["choice"] = chosen.label

        # 4. exams
        if w in rules.EXAM_WEEKS:
            if p.stats.study >= rules.EXAM_PASS_STUDY:
                p.exams_passed += 1
                p.stats.apply({"stress": -10})
                log["notes"].append("Exam passed")
            else:
                p.exams_failed += 1
                p.stats.apply({"stress": 15})
                log["notes"].append("Exam failed")

        # 5. failure states
        if p.stats.stress >= rules.BURNOUT_STRESS:
            p.burnouts += 1
            p.book(w, "burnout", -rules.BURNOUT_COST)
            p.stats.stress, p.stats.energy = 60, 40
            log["notes"].append("Burnout - spent the weekend in hospital")
        if p.stats.money < rules.DEBT_LIMIT and p.status == PLAYING:
            p.status = DROPPED_OUT
            log["notes"].append("Too much debt - dropped out")

        after = p.stats.to_dict()
        log["change"] = {k: after[k] - before[k] for k in after if after[k] != before[k]}
        log["status"] = p.status
        p.weeks.append(log)
        return log

    # ---------- views ----------
    def leaderboard(self):
        return sorted((p.public() for p in self.players.values()), key=lambda r: r["score"], reverse=True)

    def player_view(self, player_id):
        p = self.get(player_id)
        return {"week": self.week, "phase": self.phase, "me": p.public(),
                "has_permit": p.has_permit, "permit_pending": p.permit_ready_week is not None,
                "strikes": p.strikes, "illegal_streak": p.illegal_streak,
                "world_event": self.world_event.to_dict() if self.world_event else None,
                "event": p.event.to_dict(hide_effects=True) if p.event and p.active else None,
                "last": self.last_results.get(p.id),
                "rules": PUBLIC_RULES}

    def host_view(self):
        return {"week": self.week, "weeks": rules.WEEKS, "phase": self.phase,
                "world_event": self.world_event.to_dict() if self.world_event else None,
                "players": self.leaderboard(),
                "headlines": [{"name": self.players[pid].name, "note": note}
                              for pid, log in self.last_results.items() for note in log["notes"]
                              if note != "Permit application sent"],
                "ready": sum(p.decision is not None for p in self.active_players()),
                "active": len(self.active_players())}
