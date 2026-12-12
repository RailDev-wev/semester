"""A player's five stats and the one safe way to change them."""

from dataclasses import asdict, dataclass

from . import rules

BOUNDED = ("energy", "study", "social", "stress")  # money is the only unbounded stat
STAT_NAMES = ("money",) + BOUNDED


@dataclass
class Stats:
    money: int = rules.START["money"]
    energy: float = rules.START["energy"]
    study: float = rules.START["study"]
    social: float = rules.START["social"]
    stress: float = rules.START["stress"]

    def apply(self, effects):
        """Add a dict of changes, e.g. {"money": -45000, "energy": -4}.

        Unknown keys are ignored; bounded stats are clamped to 0..100.
        Returns the changes that were actually applied (after clamping).
        """
        applied = {}
        for name, delta in effects.items():
            if name not in STAT_NAMES or not delta:
                continue
            before = getattr(self, name)
            after = before + delta
            if name in BOUNDED:
                after = max(rules.STAT_MIN, min(rules.STAT_MAX, after))
            else:
                after = int(round(after))
            setattr(self, name, after)
            if after != before:
                applied[name] = after - before
        return applied

    def to_dict(self):
        data = asdict(self)
        for name in BOUNDED:
            data[name] = round(data[name])
        return data
