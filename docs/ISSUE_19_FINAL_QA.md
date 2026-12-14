# Final QA evidence — issue #19

Date: 2026-12-14. Base: main a1adc87; adapted test commit 26f9d7d.

Student-executed tests in Python 3.10 virtual environment:

| Suite | Tests passed | Seconds |
|---|---:|---:|
| Existing src tests | 30 | 1.428 |
| MILP interface QA | 7 | 0.084 |
| VNS incremental evaluation | 1 | 1.593 |
| MILP fixed-roster regression | 1 | 7.032 |
| VNS interface QA (NRP_QA_FULL=1) | 3 | 66.627 |
| Total | 42 | |

VNS interface QA returned feasible schedules for all seven instances, objectives 173, 195, 203, 244, 220, 68, 87 respectively, with approximately 9.5 s per instance. These are QA runs, not benchmark replacements.

Read-only audit of benchmark and sensitivity JSONL on main: 343 benchmark records (342 OK, one SCIP timeout on instance 06 repetition 2 at 120.016 s), 36 sensitivity records (all OK). No duplicate run IDs, seed mismatches or inconsistent OK records were detected in the checked fields (feasibility flag, finite objective, deadline and penalty sum). This is a consistency audit, not an independent reevaluation of saved rosters or a new experiment.

An isolated mocked shaking test also confirmed that an improvement from 100 to 90 can remain unregistered in the global incumbent. Real-run frequency and impact are unknown. No algorithm change or benchmark rerun was made; this finding is for the VNS author's consideration.

Tests were executed by Sergio; AI assisted with test generation, adaptation and documentation. No claim is made that every possible input or seed was tested.
