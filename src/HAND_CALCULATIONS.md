# Hand-calculated evaluator cases

Each calculation was done by hand before the expected values were
encoded in `hand_cases.py`. Penalty order: demand, assignments, working_streaks, free_streaks, complete_weekends, same_shift_weekends, unwanted_patterns, days_off, shift_off.

## H01_feasible_reference

Feasible reference: 4 nurses, 2 shifts, every soft rule active and satisfied

- days: 7, nurses: 4, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'OFF', 'OFF'], ['L', 'L', 'L', 'L', 'L', 'OFF', 'OFF'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E', 'E'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'L', 'L']]`
- result: feasible
- non-zero penalties: none
- total: 0.0

```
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
Total = 0.
```

## H02_hard_missing_coverage

Hard: shift L has nobody on day 2

- days: 3, nurses: 2, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E'], ['L', 'L', 'OFF']]`
- result: INFEASIBLE (total = inf)
- non-zero penalties: {'demand': 1}
- total: inf

```
Hard: E is covered on days 0,1,2 (n0). L is covered on days 0,1 (n1) but not on
day 2 -> exactly one violation -> infeasible, total = inf.
Soft (still reported): demand E = |1-1| x 3 = 0; demand L = |1-1|+|1-1|+|0-1| = 1.
Nothing else is configured -> breakdown {demand: 1}.
```

## H03_hard_zero_demand_still_needs_coverage

Hard: coverage >= 1 is required even when the demand of the shift is 0

- days: 3, nurses: 1, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E']]`
- result: INFEASIBLE (total = inf)
- non-zero penalties: none
- total: inf

```
n0 works E on every day, nobody works L. Demand of L is 0, so the SOFT demand
term is |0-0| = 0 for the three days, and E is |1-1| = 0 -> every soft term is 0.
But coverage is a hard rule independent of the demand (the MILP uses
coverage >= 1), so L is uncovered on days 0, 1, 2 -> 3 violations -> infeasible.
```

## H04_hard_unqualified_assignment

Hard: a nurse without HeadNurse is assigned to the HeadNurse shift

- days: 3, nurses: 3, shifts: ['E', 'H']
- schedule: `[['H', 'H', 'H'], ['E', 'E', 'E'], ['OFF', 'OFF', 'H']]`
- result: INFEASIBLE (total = inf)
- non-zero penalties: {'demand': 1}
- total: inf

```
Coverage is fine: H is covered by the qualified n0 on all days, E by n1.
n2 (skill 'Nurse' only) works H on day 2 -> one 'lacks' violation, none else.
Soft: E counts [1,1,1] vs demand [1,1,1] -> 0; H counts [1,1,2] vs [1,1,1] ->
|2-1| = 1. Assignments are within [0,3] for everyone. Breakdown {demand: 1}.
```

## H05_hard_unqualified_does_not_cover

Hard: an unqualified assignment does not count as coverage

- days: 2, nurses: 1, shifts: ['H']
- schedule: `[['H', 'H']]`
- result: INFEASIBLE (total = inf)
- non-zero penalties: none
- total: inf

```
n0 only has 'Nurse' but works H (needs 'HeadNurse') on both days: 2 'lacks'
violations. Because n0 is not qualified, H is also uncovered on both days:
2 'no qualified nurse' violations -> 4 in total, in that order (nurse loop first,
coverage loop second). Demand: 1 nurse assigned vs 1 -> 0.
```

## S01_demand_under_and_over

Demand: under-staffing and over-staffing are penalised symmetrically

- days: 3, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E'], ['E', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'demand': 2}
- total: 2.0

```
Assigned E per day = [2, 1, 1]; demand = [3, 1, 0].
day 0: |2-3| = 1 (short); day 1: |1-1| = 0; day 2: |1-0| = 1 (over) -> 2.
n1 works 1 day (range [0,3]) -> assignments 0. Total = 2.
```

## S02_assignments_deficit_and_excess

Assignments: below min and above max both count, by the distance

- days: 4, nurses: 3, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E'], ['E', 'OFF', 'OFF', 'OFF'], ['E', 'E', 'E', 'OFF']]`
- result: feasible
- non-zero penalties: {'assignments': 4}
- total: 4.0

```
Counts per day: day0 n0+n1+n2 = 3, day1 n0+n2 = 2, day2 n0+n2 = 2, day3 n0 = 1
= demand [3,2,2,1] -> demand 0.
n0: 4 days in [0,4] -> 0. n1: 1 day, min 3 -> deficit 3-1 = 2.
n2: 3 days, max 1 -> excess 3-1 = 2. Total assignments = 4.
```

## S03_working_streaks_at_both_boundaries

Working streaks: a short run at day 0 and a long run touching the last day

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'OFF', 'E', 'E', 'E', 'E', 'E']]`
- result: feasible
- non-zero penalties: {'working_streaks': 3}
- total: 3.0

```
n1 working flags T F T T T T T -> runs: [day 0] length 1, [days 2-6] length 5.
Limits [2,3]. Run 1: min 2 - 1 = 1 (deficit; being at the horizon start does
not excuse it). Run 2: 5 - max 3 = 2 (excess; it ends at the horizon end).
Total 1 + 2 = 3. n0: one run of 7, limits [0,7] -> 0.
Assignments: 6 in [0,7] -> 0. Free run of 1 with min 0 -> 0.
Demand: n0 always, n1 on all but day 1 -> [2,1,2,2,2,2,2] = demand -> 0.
```

## S04_working_streaks_exact_limits_are_free

Working streaks: runs exactly equal to min or max are not penalised

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'E', 'OFF', 'E', 'E', 'E', 'OFF']]`
- result: feasible
- non-zero penalties: none
- total: 0.0

```
n1 runs: days 0-1 (length 2 = min) and days 3-5 (length 3 = max). Limits [2,3]
-> deficit 0 and excess 0 -> 0. Everything else open; demand matches
[2,2,1,2,2,2,1]. Total 0.
```

## S05_working_streaks_sum_over_runs

Working streaks: deviations of different runs add up

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'OFF', 'E', 'E', 'OFF', 'E', 'E']]`
- result: feasible
- non-zero penalties: {'working_streaks': 4}
- total: 4.0

```
n1 runs: [day 0] 1, [days 2-3] 2, [days 5-6] 2; limits [3,4].
Deficits: 3-1 = 2, 3-2 = 1, 3-2 = 1 -> 4. No run exceeds 4. Total 4.
```

## S06_free_streaks_at_both_boundaries

Free streaks: a short free run at day 0 and a long one touching the end

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'E', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'free_streaks': 3}
- total: 3.0

```
n1 free flags T F T T T T T -> free runs: [day 0] length 1, [days 2-6] length 5.
Limits [2,3]. Run 1: 2-1 = 1. Run 2: 5-3 = 2. Total 3.
Working run of 1 with min 0 -> 0. Assignments 1 in [0,7] -> 0.
n0 has no free day -> 0. Demand [1,2,1,1,1,1,1] matches.
```

## S07_free_streak_covers_whole_horizon

Free streaks: a nurse with no assignment has ONE free run of length D

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'free_streaks': 4}
- total: 4.0

```
n1 is OFF all 7 days: a single free run of length 7, limit max 3 -> 7-3 = 4.
No working run, assignments 0 in [0,7]. Demand: only n0 -> [1]*7 = demand. Total 4.
```

## S08_complete_weekends_two_weekends

Complete weekends: Sat worked/Sun free and Sat free/Sun worked both count

- days: 14, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E']]`
- result: feasible
- non-zero penalties: {'complete_weekends': 2}
- total: 2.0

```
D = 14 -> weekend pairs (5,6) and (12,13).
n1: weekend 1 = (E, OFF): exactly one worked -> 1. Weekend 2 = (OFF, E) -> 1.
Total 2. The flag same_shift_weekend is off -> 0. Free/working runs are within the
wide-open limits; demand: n0 always, n1 on days 5 and 13 -> matches.
```

## S09_weekend_rules_disabled

Weekend rules disabled: the very same schedule has no weekend penalty

- days: 14, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E']]`
- result: feasible
- non-zero penalties: none
- total: 0.0

```
Same schedule as S08 with both flags False: the rules are contractual
options, so a disabled flag gives 0 whatever the weekend looks like. Total 0.
```

## S10_truncated_weekend_is_ignored

Weekends: Saturday on day 12 without a Sunday inside the horizon is not a weekend

- days: 13, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E']]`
- result: feasible
- non-zero penalties: none
- total: 0.0

```
D = 13 -> range(5, 12, 7) = [5] -> only pair (5,6). Day 12 is a Saturday but
day 13 is outside the horizon, so there is no pair (12,13).
n1: pair (5,6) = (OFF, OFF) -> 0 for both rules. The lone worked Saturday is
ignored. Total 0.
```

## S11_same_shift_weekend

Same-shift weekend: Sat E / Sun L counts; Sat worked / Sun free does not

- days: 14, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E', 'L', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'L', 'OFF']]`
- result: feasible
- non-zero penalties: {'same_shift_weekends': 1}
- total: 1.0

```
n2 weekend 1 (5,6) = (E, L): both worked and different -> 1.
Weekend 2 (12,13) = (L, OFF): only one day worked -> same-shift needs two
worked days -> 0. complete_weekends is off -> 0. Total 1.
Demand: E has n0 + n2 on day 5; L has n1 + n2 on days 6 and 12 -> matches.
```

## S12_weekend_rules_are_independent

Complete weekend and same-shift weekend can fire on different weekends

- days: 14, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L', 'L'], ['OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'L', 'E']]`
- result: feasible
- non-zero penalties: {'complete_weekends': 1, 'same_shift_weekends': 1}
- total: 2.0

```
n2, both flags on.
Weekend 1 (5,6) = (E, OFF): one worked -> complete +1; not both worked -> same 0.
Weekend 2 (12,13) = (L, E): both worked -> complete 0; shifts differ -> same +1.
Total 2 = {complete_weekends: 1, same_shift_weekends: 1}.
```

## S13_patterns_overlapping_windows

Unwanted patterns: overlapping windows and several patterns are all counted

- days: 7, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'L', 'L', 'L'], ['E', 'L', 'E', 'L', 'E', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'unwanted_patterns': 4}
- total: 4.0

```
n2 = E L E L E - -
Pattern E-L-E (windows of 3, starts 0..4): [E L E] yes (0), [L E L] no,
  [E L E] yes (2), [L E -] no, [E - -] no -> 2. The windows at 0 and 2 SHARE
  the middle-day E: overlaps count.
Pattern E-L (windows of 2, starts 0..5): E L yes (0), L E no, E L yes (2),
  L E no, E - no, - - no -> 2.
Total 2 + 2 = 4. Demand: E = n0 + n2 on days 0,2,4 -> [2,1,2,1,2,1,1];
L = n1 + n2 on days 1,3 -> [1,2,1,2,1,1,1] -> 0.
```

## S14_patterns_at_horizon_boundaries

Unwanted patterns: windows touching day 0 and the last day are counted

- days: 7, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'L', 'L', 'L'], ['L', 'E', 'OFF', 'OFF', 'OFF', 'E', 'L']]`
- result: feasible
- non-zero penalties: {'unwanted_patterns': 2}
- total: 2.0

```
n2 = L E - - - E L
Pattern L-E: window (0,1) = L E yes; (5,6) = E L no -> 1.
Pattern E-L: window (5,6) = E L yes (ends exactly on the last day); (0,1) = L E no
  -> 1. All other windows contain OFF. Total 2.
The L of day 6 followed by an E of day 7 would be outside the horizon: ignored.
```

## S15_pattern_as_long_as_or_longer_than_horizon

Unwanted patterns: a pattern of length D matches once, length D+1 never

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'E', 'E', 'E', 'E', 'E', 'E']]`
- result: feasible
- non-zero penalties: {'unwanted_patterns': 1}
- total: 1.0

```
n1 = E x7. Pattern E-E-E-E-E-E-E (length 7): only start 0 fits -> 1.
Pattern with 8 E (length 8): range(7-8+1) is empty -> 0. Total 1.
Demand: 2 nurses every day = [2]*7 -> 0.
```

## S16_days_off_requests_at_both_boundaries

Days off: a requested day that is worked counts, including day 0 and the last day

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'OFF', 'OFF', 'OFF', 'OFF', 'OFF', 'E']]`
- result: feasible
- non-zero penalties: {'days_off': 2}
- total: 2.0

```
n1 = E - - - - - E; requests 0, 3, 6.
day 0 worked -> 1; day 3 is OFF -> 0; day 6 worked -> 1. Total 2.
```

## S17_days_off_duplicate_request_counts_twice

Days off: a request listed twice is counted twice

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['OFF', 'OFF', 'E', 'OFF', 'OFF', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'days_off': 2}
- total: 2.0

```
The evaluator sums over the LIST of requests: [2, 2] -> two terms, each worked
-> 2. (Real instances do not repeat days, so this only pins the convention
that the MILP, which also sums over the list, shares.)
```

## S18_shift_off_requests

Shift off: only a request whose shift is the one actually worked counts

- days: 7, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'L', 'L', 'L'], ['OFF', 'E', 'L', 'L', 'OFF', 'OFF', 'OFF']]`
- result: feasible
- non-zero penalties: {'shift_off': 3}
- total: 3.0

```
n2 = - E L L - - -
(day1,E): works E -> 1.   (day1,L): works E, not L -> 0.
(day2,L): works L -> 1.   (day3,E): works L, not E -> 0.
(day3,L): works L -> 1.   Total 3.
```

## S19_shift_off_outside_horizon_is_ignored

Shift off: requests with day < 0 or day >= D are ignored, day D-1 counts

- days: 7, nurses: 2, shifts: ['E']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['E', 'E', 'E', 'E', 'E', 'E', 'E']]`
- result: feasible
- non-zero penalties: {'shift_off': 1}
- total: 1.0

```
n1 works E every day. Requests on days 7, -1 and 99 fall outside [0, 6] and are
skipped (0 each). The request on day 6 (the last valid day) is worked -> 1.
```

## X01_all_nine_categories_combined

Combined: all nine soft components non-zero, total is their sum

- days: 7, nurses: 3, shifts: ['E', 'L']
- schedule: `[['E', 'E', 'E', 'E', 'E', 'E', 'E'], ['L', 'L', 'L', 'L', 'OFF', 'L', 'OFF'], ['L', 'L', 'L', 'L', 'L', 'E', 'L']]`
- result: feasible
- non-zero penalties: {'demand': 3, 'assignments': 2, 'working_streaks': 5, 'free_streaks': 2, 'complete_weekends': 1, 'same_shift_weekends': 1, 'unwanted_patterns': 2, 'days_off': 1, 'shift_off': 1}
- total: 18.0

```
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
Total = 3+2+5+2+1+1+2+1+1 = 18.
```
