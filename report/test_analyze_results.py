"""Synthetic audit tests; no solver runs or real benchmark data."""
import unittest
from report.analyze_results import verify, build_report, EXPECTED_CONFIGS, EXPECTED_REPS, INSTANCES

def synthetic_matrix():
    return [
        dict(run_id=f"{m}|{c}|{i}|{r}", method=m, config=c,
             instance=i, repetition=r, seed=2026+1000*j+r,
             deadline=120, status="OK", feasible=True,
             objective=100.0, elapsed=119.0, commit="synthetic")
        for m,c in sorted(EXPECTED_CONFIGS)
        for j,i in enumerate(INSTANCES)
        for r in range(EXPECTED_REPS[m])
    ]

class AuditTests(unittest.TestCase):
    def test_complete(self):
        rows = synthetic_matrix()
        self.assertEqual(len(rows), 343)
        errors, warnings, groups = verify(rows)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(len(groups), 49)

    def test_missing_method(self):
        rows = [r for r in synthetic_matrix() if r["method"] != "vns_tabu"]
        errors, warnings, _ = verify(rows)
        self.assertFalse(errors)
        self.assertEqual(len(warnings), 7)

    def test_invalid_seed_and_deadline(self):
        rows = synthetic_matrix()
        rows[0].update(seed=-1, elapsed=120.1)
        errors, _, _ = verify(rows)
        self.assertTrue(any("seed" in e for e in errors))
        self.assertTrue(any("beyond deadline" in e for e in errors))

    def test_timeout_preserved(self):
        rows = synthetic_matrix()
        rows[0].update(status="TIMEOUT", feasible=False, objective=None, elapsed=120.1)
        errors, warnings, groups = verify(rows)
        self.assertFalse(errors)
        self.assertFalse(warnings)
        report = build_report(rows, errors, warnings, groups)
        self.assertIn("90.0", report)

    def test_nonfinite_time_and_conflicting_status(self):
        rows = synthetic_matrix()
        rows[0].update(elapsed=float("nan"))
        rows[1].update(status="TIMEOUT", objective=None, feasible=True)
        errors, _, _ = verify(rows)
        self.assertTrue(any("invalid elapsed" in e for e in errors))
        self.assertTrue(any("marked feasible" in e for e in errors))

    def test_pilot_rejected(self):
        rows = synthetic_matrix()[:1]
        rows[0]["deadline"] = 20
        errors, warnings, _ = verify(rows)
        self.assertTrue(errors)
        self.assertTrue(warnings)

if __name__ == "__main__":
    unittest.main()
