"""Part-time job (arbeit): legal work with a permit vs. illegal cash work with a risk of getting caught."""

from dataclasses import dataclass

from . import rules
from .errors import InvalidAction

JOB_KINDS = ("none", "apply_permit", "legal", "illegal")


@dataclass
class JobPlan:
    kind: str = "none"
    hours: int = 0

    @classmethod
    def from_dict(cls, data):
        data = data or {}
        kind = data.get("kind", "none")
        try:
            hours = int(data.get("hours", 0))
        except (TypeError, ValueError):
            raise InvalidAction("Hours must be a whole number") from None
        if kind not in JOB_KINDS:
            raise InvalidAction(f"Unknown job type: {kind}")
        if hours < 0:
            raise InvalidAction("Hours cannot be negative")
        if kind in ("none", "apply_permit"):
            hours = 0
        elif hours == 0:
            raise InvalidAction("Choose how many hours to work")
        return cls(kind, hours)


def catch_risk(hours, streak):
    """Chance of getting caught this week.

    streak = how many illegal weeks in a row BEFORE this one.
    More hours and a longer streak = higher risk, capped at RISK_MAX.
    """
    risk = rules.RISK_BASE + rules.RISK_PER_HOUR * hours + rules.RISK_PER_STREAK_WEEK * streak
    return min(risk, rules.RISK_MAX)


def semester_risk(weekly_risks):
    """Chance of being caught at least once over several weeks: 1 - P(never caught)."""
    never = 1.0
    for p in weekly_risks:
        never *= 1 - p
    return 1 - never


def work_week(player, plan, rng):
    """Resolve one week of work for `player`. `rng` is a random.Random (seeded in tests).

    Returns a dict describing what happened; the caller applies it to the player.
    """
    result = {"kind": plan.kind, "hours": plan.hours, "income": 0, "effects": {},
              "risk": 0.0, "caught": False, "unpaid": False}

    if plan.kind == "none":
        return result

    if plan.kind == "apply_permit":
        if player.has_permit or player.permit_ready_week is not None:
            raise InvalidAction("You already have or applied for a work permit")
        return result  # the Game sets permit_ready_week

    if plan.kind == "legal":
        if not player.has_permit:
            raise InvalidAction("You need a work permit for legal work")
        if plan.hours > rules.LEGAL_HOURS_LIMIT:
            raise InvalidAction(f"With a permit you can work at most {rules.LEGAL_HOURS_LIMIT} h/week")
        result["income"] = plan.hours * rules.MIN_WAGE

    if plan.kind == "illegal":
        if plan.hours > rules.ILLEGAL_MAX_HOURS:
            raise InvalidAction(f"At most {rules.ILLEGAL_MAX_HOURS} h/week")
        risk = catch_risk(plan.hours, player.illegal_streak)
        result["risk"] = risk
        if rng.random() < risk:
            result["caught"] = True          # no pay, fine applied by the Game
        elif rng.random() < rules.WAGE_THEFT_CHANCE:
            result["unpaid"] = True          # worked, but the boss kept the money
        else:
            result["income"] = plan.hours * rules.ILLEGAL_WAGE

    result["effects"] = {name: per_hour * plan.hours for name, per_hour in rules.PER_HOUR.items()}
    return result
