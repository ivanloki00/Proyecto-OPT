"""Hand-calculated reference cases for ``schedule_evaluator``.

Every case is a tiny instance in the real JSON format, one schedule, and the
expected result.  The expected numbers were derived BY HAND first (see the
``manual`` text of each case) and only afterwards encoded here.

Conventions used by the evaluator (confirmed by reading it):
  * day 0 is a Monday, so weekends are the pairs (5, 6), (12, 13), ...
    ``weekend_pairs(D)`` = [(d, d + 1) for d in range(5, D - 1, 7)]
  * coverage is a HARD rule: every (day, shift) needs >= 1 qualified nurse,
    whatever its demand is.  Demand is only a SOFT target: sum |assigned - d|.
  * every maximal run of working days (or free days) is checked against its
    own [min, max] limits; runs touching the horizon edge are NOT excused.
  * unwanted patterns count every window, overlapping windows included.

Run ``python hand_cases.py`` to (re)write the JSON fixtures and the
human-readable calculation sheet next to this file.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

OFF = "OFF"

PENALTY_KEYS = (
    "demand",
    "assignments",
    "working_streaks",
    "free_streaks",
    "complete_weekends",
    "same_shift_weekends",
    "unwanted_patterns",
    "days_off",
    "shift_off",
)

# Keys of the real instances (checked against public_instances/01.json).
INSTANCE_KEYS = {"number_of_days", "skills", "shifts", "nurses"}
SHIFT_KEYS = {"shift_id", "needed_skill", "demand"}
NURSE_KEYS = {
    "nurse_id", "skills", "days_off_requests", "shift_off_requests",
    "max_assignments", "min_assignments", "min_consecutive_days",
    "max_consecutive_days", "max_consecutive_free_days",
    "min_consecutive_free_days", "complete_weekends", "same_shift_weekend",
    "unwanted_patterns",
}


# ---------------------------------------------------------------------------
# Builders.  Nurses default to "wide open" rules so that only the rule under
# test can produce a penalty.
# ---------------------------------------------------------------------------
def shift(shift_id, demand, needed_skill="Nurse"):
    return {"shift_id": shift_id, "needed_skill": needed_skill, "demand": list(demand)}


def nurse(nurse_id, days, **overrides):
    data = {
        "nurse_id": nurse_id,
        "skills": ["Nurse"],
        "days_off_requests": [],
        "shift_off_requests": [],
        "max_assignments": days,
        "min_assignments": 0,
        "min_consecutive_days": 0,
        "max_consecutive_days": days,
        "max_consecutive_free_days": days,
        "min_consecutive_free_days": 0,
        "complete_weekends": False,
        "same_shift_weekend": False,
        "unwanted_patterns": [],
    }
    data.update(overrides)
    return data


def instance(days, shifts, nurses, skills=("Nurse",)):
    return {
        "number_of_days": days,
        "skills": list(skills),
        "shifts": shifts,
        "nurses": nurses,
    }


def demand_of(days, value=1, **changes):
    """``demand_of(7, 1, d5=2)`` -> [1, 1, 1, 1, 1, 2, 1]."""
    demand = [value] * days
    for key, amount in changes.items():
        demand[int(key[1:])] = amount
    return demand


def row(days, **assignments):
    """``row(7, d0="E", d6="E")`` -> E OFF OFF OFF OFF OFF E."""
    result = [OFF] * days
    for key, shift_id in assignments.items():
        result[int(key[1:])] = shift_id
    return result


@dataclass(frozen=True)
class HandCase:
    case_id: str
    title: str
    instance: dict
    schedule: list
    feasible: bool
    penalties: dict = field(default_factory=dict)  # only the non-zero ones
    violations: tuple = ()
    manual: str = ""

    @property
    def full_penalties(self):
        return {key: self.penalties.get(key, 0) for key in PENALTY_KEYS}

    @property
    def total(self):
        return float(sum(self.full_penalties.values())) if self.feasible else math.inf


CASES: list[HandCase] = []


def add(case):
    assert case.case_id not in {c.case_id for c in CASES}, case.case_id
    CASES.append(case)


# ===========================================================================
# H: feasible reference and HARD constraints
# ===========================================================================
_D = 7
add(HandCase(
    "H01_feasible_reference",
    "Feasible reference: 4 nurses, 2 shifts, every soft rule active and satisfied",
    instance(_D, [shift("E", [1] * _D), shift("L", [1] * _D)], [
        nurse(0, _D, min_assignments=5, max_assignments=5, min_consecutive_days=5,
              max_consecutive_days=5, min_consecutive_free_days=2,
              max_consecutive_free_days=2, complete_weekends=True,
              same_shift_weekend=True, unwanted_patterns=["L-E"],
              days_off_requests=[5], shift_off_requests=[{"day": 0, "shift_type": "L"}]),
        nurse(1, _D, min_assignments=5, max_assignments=5, min_consecutive_days=5,
              max_consecutive_days=5, min_consecutive_free_days=2,
              max_consecutive_free_days=2, complete_weekends=True,
              same_shift_weekend=True, unwanted_patterns=["E-L"],
              days_off_requests=[6], shift_off_requests=[{"day": 6, "shift_type": "E"}]),
        nurse(2, _D, min_assignments=2, max_assignments=2, min_consecutive_days=2,
              max_consecutive_days=2, min_consecutive_free_days=5,
              max_consecutive_free_days=5, complete_weekends=True,
              same_shift_weekend=True,
              shift_off_requests=[{"day": 0, "shift_type": "E"}]),
        nurse(3, _D, min_assignments=2, max_assignments=2, min_consecutive_days=2,
              max_consecutive_days=2, min_consecutive_free_days=5,
              max_consecutive_free_days=5, complete_weekends=True,
              same_shift_weekend=True),
    ]),
    [
        ["E"] * 5 + [OFF, OFF],
        ["L"] * 5 + [OFF, OFF],
        [OFF] * 5 + ["E", "E"],
        [OFF] * 5 + ["L", "L"],
    ],
    True,
    {},
    manual="""\
Hard: E is worked by n0 on days 0-4 and by n2 on days 5-6; L by n1 on days 0-4
and by n3 on days 5-6 -> all 14 (day, shift) slots covered; everyone has the
'Nurse' skill; one entry per day -> feasible.
Demand: every slot has exactly 1 nurse and demand is 1 -> 0.
n0 [E E E E E - -]: assignments 5 in [5,5] -> 0; work run 5 in [5,5] -> 0; free
  run 2 in [2,2] -> 0; weekend (OFF,OFF) is not 'one worked day' -> 0; same
  shift needs both days worked -> 0; pattern L-E: no L -> 0; day-off 5 is OFF
  -> 0; shift-off (day 0, L): worked E -> 0.
n1: mirror image with L -> all 0 (pattern E-L absent, shift-off E on day 6 is OFF).
n2 [- - - - - E E]: assignments 2 in [2,2]; work run 2 in [2,2]; free run 5 in
  [5,5]; weekend (E,E) both worked -> 0, same shift -> 0; shift-off (0,E) is OFF.
n3: mirror image with L -> 0.
Total = 0.""",
))

_D = 3
add(HandCase(
    "H02_hard_missing_coverage",
    "Hard: shift L has nobody on day 2",
    instance(_D, [shift("E", [1] * _D), shift("L", [1] * _D)],
             [nurse(0, _D), nurse(1, _D)]),
    [["E"] * 3, ["L", "L", OFF]],
    False,
    {"demand": 1},
    violations=("shift 'L' has no qualified nurse on day 2",),
    manual="""\
Hard: E is covered on days 0,1,2 (n0). L is covered on days 0,1 (n1) but not on
day 2 -> exactly one violation -> infeasible, total = inf.
Soft (still reported): demand E = |1-1| x 3 = 0; demand L = |1-1|+|1-1|+|0-1| = 1.
Nothing else is configured -> breakdown {demand: 1}.""",
))

add(HandCase(
    "H03_hard_zero_demand_still_needs_coverage",
    "Hard: coverage >= 1 is required even when the demand of the shift is 0",
    instance(_D, [shift("E", [1] * _D), shift("L", [0] * _D)], [nurse(0, _D)]),
    [["E"] * 3],
    False,
    {},
    violations=tuple(f"shift 'L' has no qualified nurse on day {d}" for d in range(3)),
    manual="""\
n0 works E on every day, nobody works L. Demand of L is 0, so the SOFT demand
term is |0-0| = 0 for the three days, and E is |1-1| = 0 -> every soft term is 0.
But coverage is a hard rule independent of the demand (the MILP uses
coverage >= 1), so L is uncovered on days 0, 1, 2 -> 3 violations -> infeasible.""",
))

add(HandCase(
    "H04_hard_unqualified_assignment",
    "Hard: a nurse without HeadNurse is assigned to the HeadNurse shift",
    instance(_D, [shift("E", [1] * _D), shift("H", [1] * _D, "HeadNurse")],
             [nurse(0, _D, skills=["Nurse", "HeadNurse"]), nurse(1, _D),
              nurse(2, _D)],
             skills=("Nurse", "HeadNurse")),
    [["H"] * 3, ["E"] * 3, [OFF, OFF, "H"]],
    False,
    {"demand": 1},
    violations=("nurse 2 lacks 'HeadNurse' for shift 'H' on day 2",),
    manual="""\
Coverage is fine: H is covered by the qualified n0 on all days, E by n1.
n2 (skill 'Nurse' only) works H on day 2 -> one 'lacks' violation, none else.
Soft: E counts [1,1,1] vs demand [1,1,1] -> 0; H counts [1,1,2] vs [1,1,1] ->
|2-1| = 1. Assignments are within [0,3] for everyone. Breakdown {demand: 1}.""",
))

_D = 2
add(HandCase(
    "H05_hard_unqualified_does_not_cover",
    "Hard: an unqualified assignment does not count as coverage",
    instance(_D, [shift("H", [1] * _D, "HeadNurse")], [nurse(0, _D)],
             skills=("Nurse", "HeadNurse")),
    [["H", "H"]],
    False,
    {},
    violations=(
        "nurse 0 lacks 'HeadNurse' for shift 'H' on day 0",
        "nurse 0 lacks 'HeadNurse' for shift 'H' on day 1",
        "shift 'H' has no qualified nurse on day 0",
        "shift 'H' has no qualified nurse on day 1",
    ),
    manual="""\
n0 only has 'Nurse' but works H (needs 'HeadNurse') on both days: 2 'lacks'
violations. Because n0 is not qualified, H is also uncovered on both days:
2 'no qualified nurse' violations -> 4 in total, in that order (nurse loop first,
coverage loop second). Demand: 1 nurse assigned vs 1 -> 0.""",
))

# ===========================================================================
# S: one soft category at a time (feasible schedules).  n0 (and n1 when two
# shifts exist) is an "anchor" that works every day so coverage always holds.
# ===========================================================================
_D = 3
add(HandCase(
    "S01_demand_under_and_over",
    "Demand: under-staffing and over-staffing are penalised symmetrically",
    instance(_D, [shift("E", [3, 1, 0])], [nurse(0, _D), nurse(1, _D)]),
    [["E"] * 3, ["E", OFF, OFF]],
    True,
    {"demand": 2},
    manual="""\
Assigned E per day = [2, 1, 1]; demand = [3, 1, 0].
day 0: |2-3| = 1 (short); day 1: |1-1| = 0; day 2: |1-0| = 1 (over) -> 2.
n1 works 1 day (range [0,3]) -> assignments 0. Total = 2.""",
))

_D = 4
add(HandCase(
    "S02_assignments_deficit_and_excess",
    "Assignments: below min and above max both count, by the distance",
    instance(_D, [shift("E", [3, 2, 2, 1])], [
        nurse(0, _D),
        nurse(1, _D, min_assignments=3, max_assignments=4),
        nurse(2, _D, min_assignments=0, max_assignments=1),
    ]),
    [["E"] * 4, ["E", OFF, OFF, OFF], ["E", "E", "E", OFF]],
    True,
    {"assignments": 4},
    manual="""\
Counts per day: day0 n0+n1+n2 = 3, day1 n0+n2 = 2, day2 n0+n2 = 2, day3 n0 = 1
= demand [3,2,2,1] -> demand 0.
n0: 4 days in [0,4] -> 0. n1: 1 day, min 3 -> deficit 3-1 = 2.
n2: 3 days, max 1 -> excess 3-1 = 2. Total assignments = 4.""",
))

_D = 7
add(HandCase(
    "S03_working_streaks_at_both_boundaries",
    "Working streaks: a short run at day 0 and a long run touching the last day",
    instance(_D, [shift("E", [2, 1, 2, 2, 2, 2, 2])], [
        nurse(0, _D),
        nurse(1, _D, min_consecutive_days=2, max_consecutive_days=3),
    ]),
    [["E"] * 7, ["E", OFF, "E", "E", "E", "E", "E"]],
    True,
    {"working_streaks": 3},
    manual="""\
n1 working flags T F T T T T T -> runs: [day 0] length 1, [days 2-6] length 5.
Limits [2,3]. Run 1: min 2 - 1 = 1 (deficit; being at the horizon start does
not excuse it). Run 2: 5 - max 3 = 2 (excess; it ends at the horizon end).
Total 1 + 2 = 3. n0: one run of 7, limits [0,7] -> 0.
Assignments: 6 in [0,7] -> 0. Free run of 1 with min 0 -> 0.
Demand: n0 always, n1 on all but day 1 -> [2,1,2,2,2,2,2] = demand -> 0.""",
))

add(HandCase(
    "S04_working_streaks_exact_limits_are_free",
    "Working streaks: runs exactly equal to min or max are not penalised",
    instance(_D, [shift("E", [2, 2, 1, 2, 2, 2, 1])], [
        nurse(0, _D),
        nurse(1, _D, min_consecutive_days=2, max_consecutive_days=3),
    ]),
    [["E"] * 7, ["E", "E", OFF, "E", "E", "E", OFF]],
    True,
    {},
    manual="""\
n1 runs: days 0-1 (length 2 = min) and days 3-5 (length 3 = max). Limits [2,3]
-> deficit 0 and excess 0 -> 0. Everything else open; demand matches
[2,2,1,2,2,2,1]. Total 0.""",
))

add(HandCase(
    "S05_working_streaks_sum_over_runs",
    "Working streaks: deviations of different runs add up",
    instance(_D, [shift("E", [2, 1, 2, 2, 1, 2, 2])], [
        nurse(0, _D),
        nurse(1, _D, min_consecutive_days=3, max_consecutive_days=4),
    ]),
    [["E"] * 7, ["E", OFF, "E", "E", OFF, "E", "E"]],
    True,
    {"working_streaks": 4},
    manual="""\
n1 runs: [day 0] 1, [days 2-3] 2, [days 5-6] 2; limits [3,4].
Deficits: 3-1 = 2, 3-2 = 1, 3-2 = 1 -> 4. No run exceeds 4. Total 4.""",
))

add(HandCase(
    "S06_free_streaks_at_both_boundaries",
    "Free streaks: a short free run at day 0 and a long one touching the end",
    instance(_D, [shift("E", [1, 2, 1, 1, 1, 1, 1])], [
        nurse(0, _D),
        nurse(1, _D, min_consecutive_free_days=2, max_consecutive_free_days=3),
    ]),
    [["E"] * 7, [OFF, "E", OFF, OFF, OFF, OFF, OFF]],
    True,
    {"free_streaks": 3},
    manual="""\
n1 free flags T F T T T T T -> free runs: [day 0] length 1, [days 2-6] length 5.
Limits [2,3]. Run 1: 2-1 = 1. Run 2: 5-3 = 2. Total 3.
Working run of 1 with min 0 -> 0. Assignments 1 in [0,7] -> 0.
n0 has no free day -> 0. Demand [1,2,1,1,1,1,1] matches.""",
))

add(HandCase(
    "S07_free_streak_covers_whole_horizon",
    "Free streaks: a nurse with no assignment has ONE free run of length D",
    instance(_D, [shift("E", [1] * _D)], [
        nurse(0, _D),
        nurse(1, _D, min_consecutive_free_days=0, max_consecutive_free_days=3),
    ]),
    [["E"] * 7, [OFF] * 7],
    True,
    {"free_streaks": 4},
    manual="""\
n1 is OFF all 7 days: a single free run of length 7, limit max 3 -> 7-3 = 4.
No working run, assignments 0 in [0,7]. Demand: only n0 -> [1]*7 = demand. Total 4.""",
))

_D = 14
add(HandCase(
    "S08_complete_weekends_two_weekends",
    "Complete weekends: Sat worked/Sun free and Sat free/Sun worked both count",
    instance(_D, [shift("E", demand_of(14, 1, d5=2, d13=2))], [
        nurse(0, _D),
        nurse(1, _D, complete_weekends=True),
    ]),
    [["E"] * 14, row(14, d5="E", d13="E")],
    True,
    {"complete_weekends": 2},
    manual="""\
D = 14 -> weekend pairs (5,6) and (12,13).
n1: weekend 1 = (E, OFF): exactly one worked -> 1. Weekend 2 = (OFF, E) -> 1.
Total 2. The flag same_shift_weekend is off -> 0. Free/working runs are within the
wide-open limits; demand: n0 always, n1 on days 5 and 13 -> matches.""",
))

add(HandCase(
    "S09_weekend_rules_disabled",
    "Weekend rules disabled: the very same schedule has no weekend penalty",
    instance(_D, [shift("E", demand_of(14, 1, d5=2, d13=2))], [
        nurse(0, _D),
        nurse(1, _D, complete_weekends=False, same_shift_weekend=False),
    ]),
    [["E"] * 14, row(14, d5="E", d13="E")],
    True,
    {},
    manual="""\
Same schedule as S08 with both flags False: the rules are contractual
options, so a disabled flag gives 0 whatever the weekend looks like. Total 0.""",
))

_D = 13
add(HandCase(
    "S10_truncated_weekend_is_ignored",
    "Weekends: Saturday on day 12 without a Sunday inside the horizon is not a weekend",
    instance(_D, [shift("E", demand_of(13, 1, d12=2))], [
        nurse(0, _D),
        nurse(1, _D, complete_weekends=True, same_shift_weekend=True),
    ]),
    [["E"] * 13, row(13, d12="E")],
    True,
    {},
    manual="""\
D = 13 -> range(5, 12, 7) = [5] -> only pair (5,6). Day 12 is a Saturday but
day 13 is outside the horizon, so there is no pair (12,13).
n1: pair (5,6) = (OFF, OFF) -> 0 for both rules. The lone worked Saturday is
ignored. Total 0.""",
))

_D = 14
add(HandCase(
    "S11_same_shift_weekend",
    "Same-shift weekend: Sat E / Sun L counts; Sat worked / Sun free does not",
    instance(_D, [shift("E", demand_of(14, 1, d5=2)),
                  shift("L", demand_of(14, 1, d6=2, d12=2))], [
        nurse(0, _D), nurse(1, _D),
        nurse(2, _D, same_shift_weekend=True),
    ]),
    [["E"] * 14, ["L"] * 14, row(14, d5="E", d6="L", d12="L")],
    True,
    {"same_shift_weekends": 1},
    manual="""\
n2 weekend 1 (5,6) = (E, L): both worked and different -> 1.
Weekend 2 (12,13) = (L, OFF): only one day worked -> same-shift needs two
worked days -> 0. complete_weekends is off -> 0. Total 1.
Demand: E has n0 + n2 on day 5; L has n1 + n2 on days 6 and 12 -> matches.""",
))

add(HandCase(
    "S12_weekend_rules_are_independent",
    "Complete weekend and same-shift weekend can fire on different weekends",
    instance(_D, [shift("E", demand_of(14, 1, d5=2, d13=2)),
                  shift("L", demand_of(14, 1, d12=2))], [
        nurse(0, _D), nurse(1, _D),
        nurse(2, _D, complete_weekends=True, same_shift_weekend=True),
    ]),
    [["E"] * 14, ["L"] * 14, row(14, d5="E", d12="L", d13="E")],
    True,
    {"complete_weekends": 1, "same_shift_weekends": 1},
    manual="""\
n2, both flags on.
Weekend 1 (5,6) = (E, OFF): one worked -> complete +1; not both worked -> same 0.
Weekend 2 (12,13) = (L, E): both worked -> complete 0; shifts differ -> same +1.
Total 2 = {complete_weekends: 1, same_shift_weekends: 1}.""",
))

_D = 7
add(HandCase(
    "S13_patterns_overlapping_windows",
    "Unwanted patterns: overlapping windows and several patterns are all counted",
    instance(_D, [shift("E", [2, 1, 2, 1, 2, 1, 1]),
                  shift("L", [1, 2, 1, 2, 1, 1, 1])], [
        nurse(0, _D), nurse(1, _D),
        nurse(2, _D, unwanted_patterns=["E-L-E", "E-L"]),
    ]),
    [["E"] * 7, ["L"] * 7, ["E", "L", "E", "L", "E", OFF, OFF]],
    True,
    {"unwanted_patterns": 4},
    manual="""\
n2 = E L E L E - -
Pattern E-L-E (windows of 3, starts 0..4): [E L E] yes (0), [L E L] no,
  [E L E] yes (2), [L E -] no, [E - -] no -> 2. The windows at 0 and 2 SHARE
  the middle-day E: overlaps count.
Pattern E-L (windows of 2, starts 0..5): E L yes (0), L E no, E L yes (2),
  L E no, E - no, - - no -> 2.
Total 2 + 2 = 4. Demand: E = n0 + n2 on days 0,2,4 -> [2,1,2,1,2,1,1];
L = n1 + n2 on days 1,3 -> [1,2,1,2,1,1,1] -> 0.""",
))

add(HandCase(
    "S14_patterns_at_horizon_boundaries",
    "Unwanted patterns: windows touching day 0 and the last day are counted",
    instance(_D, [shift("E", [1, 2, 1, 1, 1, 2, 1]),
                  shift("L", [2, 1, 1, 1, 1, 1, 2])], [
        nurse(0, _D), nurse(1, _D),
        nurse(2, _D, unwanted_patterns=["E-L", "L-E"]),
    ]),
    [["E"] * 7, ["L"] * 7, ["L", "E", OFF, OFF, OFF, "E", "L"]],
    True,
    {"unwanted_patterns": 2},
    manual="""\
n2 = L E - - - E L
Pattern L-E: window (0,1) = L E yes; (5,6) = E L no -> 1.
Pattern E-L: window (5,6) = E L yes (ends exactly on the last day); (0,1) = L E no
  -> 1. All other windows contain OFF. Total 2.
The L of day 6 followed by an E of day 7 would be outside the horizon: ignored.""",
))

add(HandCase(
    "S15_pattern_as_long_as_or_longer_than_horizon",
    "Unwanted patterns: a pattern of length D matches once, length D+1 never",
    instance(_D, [shift("E", [2] * 7)], [
        nurse(0, _D),
        nurse(1, _D, unwanted_patterns=["-".join(["E"] * 7), "-".join(["E"] * 8)]),
    ]),
    [["E"] * 7, ["E"] * 7],
    True,
    {"unwanted_patterns": 1},
    manual="""\
n1 = E x7. Pattern E-E-E-E-E-E-E (length 7): only start 0 fits -> 1.
Pattern with 8 E (length 8): range(7-8+1) is empty -> 0. Total 1.
Demand: 2 nurses every day = [2]*7 -> 0.""",
))

add(HandCase(
    "S16_days_off_requests_at_both_boundaries",
    "Days off: a requested day that is worked counts, including day 0 and the last day",
    instance(_D, [shift("E", [2, 1, 1, 1, 1, 1, 2])], [
        nurse(0, _D),
        nurse(1, _D, days_off_requests=[0, 3, 6]),
    ]),
    [["E"] * 7, row(7, d0="E", d6="E")],
    True,
    {"days_off": 2},
    manual="""\
n1 = E - - - - - E; requests 0, 3, 6.
day 0 worked -> 1; day 3 is OFF -> 0; day 6 worked -> 1. Total 2.""",
))

add(HandCase(
    "S17_days_off_duplicate_request_counts_twice",
    "Days off: a request listed twice is counted twice",
    instance(_D, [shift("E", [1, 1, 2, 1, 1, 1, 1])], [
        nurse(0, _D),
        nurse(1, _D, days_off_requests=[2, 2]),
    ]),
    [["E"] * 7, row(7, d2="E")],
    True,
    {"days_off": 2},
    manual="""\
The evaluator sums over the LIST of requests: [2, 2] -> two terms, each worked
-> 2. (Real instances do not repeat days, so this only pins the convention
that the MILP, which also sums over the list, shares.)""",
))

add(HandCase(
    "S18_shift_off_requests",
    "Shift off: only a request whose shift is the one actually worked counts",
    instance(_D, [shift("E", [1, 2, 1, 1, 1, 1, 1]),
                  shift("L", [1, 1, 2, 2, 1, 1, 1])], [
        nurse(0, _D), nurse(1, _D),
        nurse(2, _D, shift_off_requests=[
            {"day": 1, "shift_type": "E"}, {"day": 1, "shift_type": "L"},
            {"day": 2, "shift_type": "L"}, {"day": 3, "shift_type": "E"},
            {"day": 3, "shift_type": "L"},
        ]),
    ]),
    [["E"] * 7, ["L"] * 7, [OFF, "E", "L", "L", OFF, OFF, OFF]],
    True,
    {"shift_off": 3},
    manual="""\
n2 = - E L L - - -
(day1,E): works E -> 1.   (day1,L): works E, not L -> 0.
(day2,L): works L -> 1.   (day3,E): works L, not E -> 0.
(day3,L): works L -> 1.   Total 3.""",
))

add(HandCase(
    "S19_shift_off_outside_horizon_is_ignored",
    "Shift off: requests with day < 0 or day >= D are ignored, day D-1 counts",
    instance(_D, [shift("E", [2] * 7)], [
        nurse(0, _D),
        nurse(1, _D, shift_off_requests=[
            {"day": 7, "shift_type": "E"}, {"day": -1, "shift_type": "E"},
            {"day": 99, "shift_type": "E"}, {"day": 6, "shift_type": "E"},
        ]),
    ]),
    [["E"] * 7, ["E"] * 7],
    True,
    {"shift_off": 1},
    manual="""\
n1 works E every day. Requests on days 7, -1 and 99 fall outside [0, 6] and are
skipped (0 each). The request on day 6 (the last valid day) is worked -> 1.""",
))

# ===========================================================================
# X: every category at once
# ===========================================================================
_D = 7
add(HandCase(
    "X01_all_nine_categories_combined",
    "Combined: all nine soft components non-zero, total is their sum",
    instance(_D, [shift("E", [1] * 7), shift("L", [2, 2, 2, 1, 1, 1, 2])], [
        nurse(0, _D),
        nurse(1, _D, min_assignments=6, max_assignments=7,
              min_consecutive_days=2, max_consecutive_days=3,
              min_consecutive_free_days=2, max_consecutive_free_days=3,
              complete_weekends=True, days_off_requests=[4, 5],
              shift_off_requests=[{"day": 0, "shift_type": "L"},
                                  {"day": 5, "shift_type": "E"}]),
        nurse(2, _D, min_assignments=0, max_assignments=6,
              min_consecutive_days=1, max_consecutive_days=4,
              same_shift_weekend=True, unwanted_patterns=["L-E", "E-L"]),
    ]),
    [
        ["E"] * 7,
        ["L", "L", "L", "L", OFF, "L", OFF],
        ["L", "L", "L", "L", "L", "E", "L"],
    ],
    True,
    {"demand": 3, "assignments": 2, "working_streaks": 5, "free_streaks": 2,
     "complete_weekends": 1, "same_shift_weekends": 1, "unwanted_patterns": 2,
     "days_off": 1, "shift_off": 1},
    manual="""\
Hard: E is covered every day by n0; L on days 0-3 by n1/n2, day 4 by n2,
day 5 by n1, day 6 by n2; all are 'Nurse' -> feasible.
Demand. E counts = [1,1,1,1,1,2,1] vs [1]*7 -> only day 5: 1.
  L counts = [2,2,2,2,1,1,1] vs [2,2,2,1,1,1,2] -> day 3: 1, day 6: 1 -> 2. Sum 3.
Assignments. n1 works 5, range [6,7] -> 1. n2 works 7, range [0,6] -> 1. Sum 2.
Working streaks. n1 flags T T T T F T F, limits [2,3]: run 4 -> excess 1;
  run [day 5] 1 -> deficit 1 -> 2. n2 one run of 7, limits [1,4] -> excess 3.
  n0 open -> 0. Sum 5.
Free streaks. n1 free flags F F F F T F T, limits [2,3]: [day 4] 1 -> deficit 1;
  [day 6] 1 (touches the end) -> deficit 1 -> 2. n2, n0 have no free day. Sum 2.
Complete weekends. n1 (5,6) = (L, OFF) -> 1. (n2's flag is off.)
Same-shift weekends. n2 (5,6) = (E, L) both worked, different -> 1.
Patterns (n2 = L L L L L E L): L-E window (4,5) -> 1; E-L window (5,6) -> 1 -> 2.
Days off. n1 requests days 4 (OFF -> 0) and 5 (works L -> 1) -> 1.
Shift off. n1: (0,L) works L -> 1; (5,E) works L -> 0 -> 1.
Total = 3+2+5+2+1+1+2+1+1 = 18.""",
))


# ---------------------------------------------------------------------------
# Exports
# ---------------------------------------------------------------------------
def expected_dict(case: HandCase) -> dict[str, Any]:
    return {
        "schedule": case.schedule,
        "feasible": case.feasible,
        "penalties": case.full_penalties,
        "total_penalty": None if not case.feasible else case.total,
        "violations": list(case.violations),
    }


def write_fixtures(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        (directory / f"{case.case_id}.json").write_text(
            json.dumps(case.instance, indent=1) + "\n", encoding="utf-8")
        (directory / f"{case.case_id}.expected.json").write_text(
            json.dumps(expected_dict(case), indent=1) + "\n", encoding="utf-8")


def write_calculation_sheet(path: Path) -> None:
    lines = ["# Hand-calculated evaluator cases", "",
             "Each calculation was done by hand before the expected values were",
             "encoded in `hand_cases.py`. Penalty order: " + ", ".join(PENALTY_KEYS) + ".", ""]
    for case in CASES:
        status = "feasible" if case.feasible else "INFEASIBLE (total = inf)"
        lines += [f"## {case.case_id}", "", case.title, "",
                  f"- days: {case.instance['number_of_days']}, "
                  f"nurses: {len(case.instance['nurses'])}, "
                  f"shifts: {[s['shift_id'] for s in case.instance['shifts']]}",
                  f"- schedule: `{case.schedule}`", f"- result: {status}",
                  f"- non-zero penalties: {case.penalties or 'none'}",
                  f"- total: {case.total}", "", "```", case.manual, "```", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    here = Path(__file__).parent
    write_fixtures(here / "hand_case_fixtures")
    write_calculation_sheet(here / "HAND_CALCULATIONS.md")
    print(f"{len(CASES)} cases written")
