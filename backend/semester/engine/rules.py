"""All game balance numbers in one place.

Changing difficulty = changing numbers here, not hunting through the code.
Real-world values (minimum wage, work-hour limit) must be checked against
official sources (minimumwage.go.kr, hikorea.go.kr) before submission.
"""

WEEKS = 10                    # one semester = 10 rounds
EXAM_WEEKS = (5, 10)          # midterm and final

# ---- starting state ----
START = {"money": 600_000, "energy": 70, "study": 50, "social": 50, "stress": 30}
STAT_MIN, STAT_MAX = 0, 100   # for every stat except money

# ---- fixed weekly money flow ----
ALLOWANCE = 120_000           # money from parents / scholarship, every week
RENT = 110_000                # goshiwon / dorm, every week
FOOD = {                      # player chooses each week
    "cook":     {"money": -45_000, "energy": -4, "stress": 0},
    "delivery": {"money": -95_000, "energy": 4,  "stress": -3},
}

# ---- part-time job (arbeit) ----
MIN_WAGE = 10_320             # KRW per hour, 2026 Korean minimum wage (verify)
LEGAL_HOURS_LIMIT = 25        # weekly cap with a work permit (verify on HiKorea)
ILLEGAL_WAGE = 13_000         # cash, no contract
ILLEGAL_MAX_HOURS = 40
PERMIT_WAIT_WEEKS = 1         # applying takes one week, no work that week

PER_HOUR = {"energy": -0.9, "study": -0.3, "stress": 0.45}

# risk of getting caught working illegally, per week
RISK_BASE = 0.03
RISK_PER_HOUR = 0.002
RISK_PER_STREAK_WEEK = 0.015  # each extra week in a row raises the risk
RISK_MAX = 0.35
WAGE_THEFT_CHANCE = 0.12      # boss just doesn't pay this week
FINE = 500_000
STRIKES_TO_DEPORT = 2

# ---- limits on what an event is allowed to do (protects against the LLM) ----
EVENT_LIMITS = {"money": 300_000, "energy": 30, "study": 30, "social": 30, "stress": 30}

# ---- failure states ----
DEBT_LIMIT = -500_000         # below this the player drops out
BURNOUT_STRESS = 100
BURNOUT_COST = 100_000        # hospital visit
EXAM_PASS_STUDY = 45          # study needed to pass an exam
