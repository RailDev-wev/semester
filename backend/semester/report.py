"""End-of-semester report: where the money went and what the risks really were.

Pure functions over Player.ledger / Player.weeks - easy to test, no web, no LLM.
"""

from collections import defaultdict

from .engine import rules
from .engine.job import semester_risk

CATEGORY_NAMES = {
    "rent": "Rent", "food_cook": "Cooking at home", "food_delivery": "Delivery food",
    "fine": "Fines", "burnout": "Hospital (burnout)", "event_fun": "Going out",
    "event_shopping": "Shopping", "event_scam": "Scams", "event_emergency": "Emergencies",
    "event_health": "Health", "event_food": "Snacks",
    "allowance": "Allowance", "job_legal": "Legal job", "job_illegal": "Cash job (illegal)",
    "event_savings": "Gifts and savings", "event_illegal": "Side cash (illegal)",
    "event_social": "Friends", "event_study": "Study costs", "world": "World events",
}


def category_name(key):
    """Readable name for a ledger category; unknown event tags become 'Other: tag'."""
    if key in CATEGORY_NAMES:
        return CATEGORY_NAMES[key]
    return "Other: " + key.removeprefix("event_").replace("_", " ")


def money_by_category(ledger):
    """Split the ledger into spending and income, summed per category."""
    spent, earned = defaultdict(int), defaultdict(int)
    for row in ledger:
        bucket = earned if row["amount"] > 0 else spent
        bucket[row["category"]] += abs(row["amount"])
    return dict(spent), dict(earned)


def illegal_work_summary(player):
    weeks = [w["job"] for w in player.weeks if w["job"]["kind"] == "illegal"]
    return {
        "weeks": len(weeks),
        "hours": sum(j["hours"] for j in weeks),
        "earned": sum(j["income"] for j in weeks),
        "unpaid_weeks": sum(j["unpaid"] for j in weeks),
        "times_caught": player.strikes,
        "risk_of_getting_caught": round(semester_risk(player.risks) * 100),
    }


def insights(player, spent, earned, illegal):
    """Short human-readable lessons. Each rule looks at one thing."""
    lines = []
    total_spent = sum(spent.values()) or 1
    delivery = spent.get("food_delivery", 0)
    if delivery / total_spent > 0.25:
        lines.append(f"{round(delivery / total_spent * 100)}% of your money went to delivery food. "
                     f"Cooking would have saved about {delivery - delivery * 45 // 95:,} won.")
    if illegal["weeks"]:
        extra = illegal["hours"] * (rules.ILLEGAL_WAGE - rules.MIN_WAGE)
        lines.append(f"Cash work paid about {extra:,} won more than legal work would have, "
                     f"but your chance of getting caught was {illegal['risk_of_getting_caught']}%.")
        if illegal["unpaid_weeks"]:
            lines.append(f"Your boss didn't pay you {illegal['unpaid_weeks']} time(s), "
                         f"and without a contract you couldn't complain.")
    if player.burnouts:
        first = next(w["week"] for w in player.weeks if any("Burnout" in n for n in w["notes"]))
        lines.append(f"You burned out {player.burnouts} time(s), first in week {first}. Rest is part of the plan.")
    if spent.get("event_scam"):
        lines.append(f"Scams cost you {spent['event_scam']:,} won. Never pay through links in messages.")
    if player.exams_failed:
        lines.append(f"You failed {player.exams_failed} exam(s). Study dropped when work hours went up.")
    if not lines:
        lines.append("A balanced semester. You'd make a good senior.")
    return lines


def semester_report(player):
    spent, earned = money_by_category(player.ledger)
    illegal = illegal_work_summary(player)
    return {
        "status": player.status,
        "score": player.score(),
        "final": player.stats.to_dict(),
        "spent": sorted(({"category": category_name(k), "amount": v} for k, v in spent.items()),
                        key=lambda r: r["amount"], reverse=True),
        "earned": sorted(({"category": category_name(k), "amount": v} for k, v in earned.items()),
                         key=lambda r: r["amount"], reverse=True),
        "illegal": illegal,
        "exams": {"passed": player.exams_passed, "failed": player.exams_failed},
        "burnouts": player.burnouts,
        "money_by_week": _money_by_week(player),
        "insights": insights(player, spent, earned, illegal),
    }


def _money_by_week(player):
    """Money at the end of each week, for a line chart."""
    money = rules.START["money"]
    result, by_week = [], defaultdict(int)
    for row in player.ledger:
        by_week[row["week"]] += row["amount"]
    for w in player.weeks:
        money += by_week[w["week"]]
        result.append({"week": w["week"], "money": money})
    return result
