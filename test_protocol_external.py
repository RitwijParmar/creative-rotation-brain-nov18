"""Independent protocol QA; this author owns only this file, never policy.py.

Run: python3 -B -m unittest -v test_protocol_external
Only synthetic inputs and the public Policy constructor/allocate API are used.
The harness normalizes shares, so tests permit unnormalized positive weights.
Author tests already cover isolated retries, skips, revisions and bad rows;
these add their combined lifecycle, numeric edge cases and import isolation.
"""

import copy
import importlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parent
CREATIVES = [
    dict(creative_id=f"QA{i:03d}", format=("image", "video", "story")[i % 3],
         hook_type="demo", headline=f"Fixture {i}", primary_text="Synthetic QA",
         cta="Shop Now", launch_day="1" if i < 40 else "")
    for i in range(50)
]
IDS = {c["creative_id"] for c in CREATIVES}


def row(day, creative_id, revenue=100.0, purchases=1):
    return dict(day=day, creative_id=creative_id, budget=50.0, spend=50.0,
                impressions=1000, clicks=20, purchases=purchases, revenue=revenue)


HISTORY = [row(58, "QA000", 180.0, 3), row(58, "QA001", 40.0),
           row(59, "QA000", 150.0, 2), row(59, "QA001", 30.0),
           row(60, "QA000", 60.0), row(60, "QA001", 0.0, 0)]


def feedback(day, shares):
    """Record an actually allocated amount, as required for days 61 onward."""
    creative_id = max(shares, key=shares.get)
    budget = 2000.0 * (shares[creative_id] / sum(shares.values()))
    return dict(row(day, creative_id, 220.0, 4), budget=budget, spend=budget)


class PublicProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.Policy = importlib.import_module("policy").Policy

    def policy(self):
        return self.Policy(copy.deepcopy(CREATIVES), daily_budget=2000.0, seed=7)

    def assert_feasible(self, shares):
        self.assertIsInstance(shares, dict, "allocate must return the share mapping")
        self.assertTrue(set(shares) <= IDS, "allocation contains unknown IDs")
        for creative_id, value in shares.items():
            self.assertIsInstance(value, (int, float), creative_id)
            self.assertTrue(math.isfinite(value), creative_id)
            self.assertGreaterEqual(value, 0.0, creative_id)
        total = sum(shares.values())
        self.assertTrue(math.isfinite(total))
        self.assertGreater(total, 0.0, "all-zero allocations cannot be normalized")
        dollars = [2000.0 * (value / total) for value in shares.values()]
        self.assertAlmostEqual(sum(dollars), 2000.0, places=7)

    def test_revisions_retries_future_rows_and_skips_in_one_lifecycle(self):
        policy = self.policy()
        first = policy.allocate(61, copy.deepcopy(HISTORY))
        self.assert_feasible(first)
        revised = copy.deepcopy(HISTORY)
        revised[-1].update(revenue=420.0, purchases=7)
        revised.append(feedback(61, first))
        current = policy.allocate(62, copy.deepcopy(revised))
        self.assert_feasible(current)
        self.assertEqual(current, self.policy().allocate(62, copy.deepcopy(revised)))
        # A repeated request can itself carry a corrected dashboard snapshot.
        revised[-1].update(revenue=20.0, purchases=1)
        corrected = policy.allocate(62, copy.deepcopy(revised))
        self.assert_feasible(corrected)
        self.assertEqual(corrected,
                         self.policy().allocate(62, copy.deepcopy(revised)))
        self.assertEqual(policy.allocate(62, copy.deepcopy(revised)), corrected)
        contaminated = revised + [row(day, "QA040", 1e12, 20)
                                  for day in (62, 90, 100)]
        self.assertEqual(policy.allocate(62, contaminated), corrected,
                         "current/future rows must not poison the revised request")
        later = revised + [feedback(62, corrected)]
        actual = policy.allocate(67, copy.deepcopy(later))
        self.assert_feasible(actual)
        self.assertEqual(actual, self.policy().allocate(67, copy.deepcopy(later)))
        self.assertEqual(actual, policy.allocate(67, copy.deepcopy(later)))
        self.assert_feasible(policy.allocate(90, copy.deepcopy(later)))

    def test_returned_allocation_cannot_corrupt_a_retry(self):
        policy = self.policy()
        returned = policy.allocate(61, copy.deepcopy(HISTORY))
        expected = copy.deepcopy(returned)
        self.assert_feasible(expected)
        returned.clear()
        self.assertEqual(policy.allocate(61, copy.deepcopy(HISTORY)), expected)

    def test_additional_dirty_numeric_fields_are_safe(self):
        bad_rows = [row(60.5, "QA003"), row(float("nan"), "QA003"),
                    row(float("inf"), "QA003"), row(60, "QA004", float("nan")),
                    row(60, "QA005", float("inf")),
                    dict(row(60, "QA006"), budget=float("inf")),
                    dict(row(60, "QA007"), spend="bad-number"),
                    dict(row(60, "QA008"), impressions=float("inf")),
                    dict(row(60, "QA009"), clicks=-1),
                    dict(row(60, "QA010"), purchases=float("nan"))]
        for bad in bad_rows:
            with self.subTest(row=bad):
                dirty = copy.deepcopy(HISTORY) + [bad]
                before = json.dumps(dirty, sort_keys=True)
                policy = self.policy()
                actual = policy.allocate(61, dirty)
                self.assert_feasible(actual)
                self.assertEqual(policy.allocate(61, copy.deepcopy(dirty)), actual)
                self.assertEqual(json.dumps(dirty, sort_keys=True), before)

    def test_clean_process_import_and_cold_decision_need_no_project_data(self):
        # Keep source imports available (shared utilities are allowed), but deny
        # project data reads before import, even via __file__-relative paths.
        script = r'''
import json, math, os, pathlib, sys
root = pathlib.Path(sys.argv[1]).resolve()
creatives = json.loads(sys.argv[2])
sys.path.insert(0, str(root))
def guard(event, args):
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = pathlib.Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(root) and path.suffix not in (".py", ".pyc"):
            raise PermissionError("project data unavailable: " + str(path))
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise PermissionError("network unavailable")
sys.addaudithook(guard)
from policy import Policy
shares = Policy(creatives, daily_budget=2000.0, seed=7).allocate(61, [])
assert isinstance(shares, dict)
assert set(shares) <= {c["creative_id"] for c in creatives}
assert all(isinstance(v, (int, float)) and math.isfinite(v) and v >= 0
           for v in shares.values())
assert math.isfinite(sum(shares.values())) and sum(shares.values()) > 0
'''
        with tempfile.TemporaryDirectory(prefix="policy-protocol-qa-") as empty:
            result = subprocess.run(
                [sys.executable, "-I", "-B", "-c", script, str(ROOT),
                 json.dumps(CREATIVES)], cwd=empty, capture_output=True,
                text=True, timeout=15)
        self.assertEqual(result.returncode, 0,
                         f"clean import/decision failed:\n{result.stdout}\n{result.stderr}")


if __name__ == "__main__":
    unittest.main()
