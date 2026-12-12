"""One player: stats plus everything the game remembers about them."""

from dataclasses import dataclass, field

from .stats import Stats

PLAYING, DEPORTED, DROPPED_OUT = "playing", "deported", "dropped_out"


@dataclass
class Player:
    id: str
    name: str
    stats: Stats = field(default_factory=Stats)
    status: str = PLAYING

    # work permit and illegal work
    has_permit: bool = False
    permit_ready_week: int | None = None   # week when the permit arrives
    illegal_streak: int = 0                # illegal weeks in a row
    strikes: int = 0                       # times caught

    # this week
    event: object = None                   # personal Event for this week
    decision: dict | None = None

    # history for the final report
    ledger: list = field(default_factory=list)   # {"week", "category", "amount"}
    weeks: list = field(default_factory=list)    # one summary dict per resolved week
    risks: list = field(default_factory=list)    # weekly catch risk when working illegally
    burnouts: int = 0
    exams_passed: int = 0
    exams_failed: int = 0

    @property
    def active(self):
        return self.status == PLAYING

    def book(self, week, category, amount):
        """Record a money movement and apply it."""
        if amount:
            self.ledger.append({"week": week, "category": category, "amount": int(amount)})
            self.stats.apply({"money": amount})

    def score(self):
        """Final score: balanced life beats being rich or being a robot."""
        s = self.stats
        points = (s.money / 5_000 + s.study + s.social + s.energy - s.stress
                  + 30 * self.exams_passed - 20 * self.burnouts)
        if not self.active:
            points /= 2
        return round(points)

    def public(self):
        """What other players and the host screen may see."""
        return {"id": self.id, "name": self.name, "status": self.status,
                "stats": self.stats.to_dict(), "score": self.score(),
                "ready": self.decision is not None}
