import copy
import math
import unittest
from unittest.mock import patch

from policy import Policy


CREATIVES = [{"creative_id": "CR%03d" % i, "format": "story", "launch_day": "1"}
             for i in range(1, 51)]


def row(cid="CR001", day=60, spend=100, revenue=100, **changes):
    item = {"day": day, "creative_id": cid, "budget": spend, "spend": spend,
            "impressions": 10000, "clicks": 100, "purchases": 2, "revenue": revenue}
    item.update(changes)
    return item


def history(n=40, day=50):
    return [row("CR%03d" % i, day=day, revenue=100 + i) for i in range(1, n + 1)]


class PolicyTests(unittest.TestCase):
    def assert_valid(self, shares):
        self.assertEqual(set(shares), {c["creative_id"] for c in CREATIVES})
        self.assertTrue(all(math.isfinite(x) and 0 <= x <= .15 + 1e-12 for x in shares.values()))
        self.assertAlmostEqual(math.fsum(shares.values()), 1.0, places=12)
        self.assertAlmostEqual(math.fsum(x * 2000 for x in shares.values()), 2000, places=8)

    def test_uniform_fallback_and_protocol(self):
        policy = Policy(CREATIVES, 2000, 7)
        shares = policy.allocate(61, [])
        self.assert_valid(shares)
        self.assertTrue(all(abs(x - .02) < 1e-12 for x in shares.values()))
        self.assertEqual(policy.explain()["mode"], "uniform_fallback")

    def test_cold_creatives_get_deliverable_budget(self):
        policy = Policy(CREATIVES, 2000, 7)
        shares = policy.allocate(61, history())
        self.assert_valid(shares)
        for i in range(41, 51):
            self.assertGreaterEqual(shares["CR%03d" % i] * 2000, 1 - 1e-9)
        self.assertGreater(policy.explain()["exploration_fraction_assigned"], 0)

    def test_retries_order_and_skipped_days_are_deterministic(self):
        policy = Policy(CREATIVES, 2000, 7)
        observations = history()
        first = policy.allocate(61, observations)
        self.assertEqual(first, policy.allocate(61, list(reversed(observations))))
        policy.allocate(62, observations)
        fresh = Policy(CREATIVES, 2000, 7)
        self.assertEqual(policy.allocate(70, observations), fresh.allocate(70, observations))

    def test_revision_is_consumed_instead_of_cached(self):
        observations = history(50)
        observations[0]["revenue"] = 0
        policy = Policy(CREATIVES, 2000, 7)
        before = policy.allocate(61, observations)
        revised = copy.deepcopy(observations)
        revised[0]["revenue"] = 1000
        after = policy.allocate(61, revised)
        self.assertGreater(after["CR001"], before["CR001"])
        self.assertEqual(after, Policy(CREATIVES, 2000, 7).allocate(61, revised))

    def test_future_unknown_and_malformed_rows_cannot_change_valid_decision(self):
        observations = history()
        policy = Policy(CREATIVES, 2000, 7)
        expected = policy.allocate(61, observations)
        bad = [row(day=61, revenue=1e10), row(cid="unknown", revenue=1e10),
               row(spend=float("nan")), row(revenue=-1), {"creative_id": "CR001"}, "bad"]
        self.assertEqual(policy.allocate(61, observations + bad), expected)
        self.assertGreaterEqual(policy.explain()["invalid_rows"], 4)
        self.assertEqual(policy.explain()["future_rows"], 1)

    def test_duplicate_and_conflicting_rows_are_order_independent(self):
        observations = history()
        policy = Policy(CREATIVES, 2000, 7)
        original = policy.allocate(61, observations)
        self.assertEqual(policy.allocate(61, observations + [observations[0]]), original)
        conflict = dict(observations[0], revenue=999)
        expected = policy.allocate(61, observations[1:])
        self.assertEqual(policy.allocate(61, observations + [conflict]), expected)
        self.assertEqual(policy.allocate(61, [conflict] + observations), expected)
        self.assertEqual(policy.explain()["conflicting_keys"], 1)

    def test_maturity_restores_known_delayed_rate(self):
        observations = history(50)
        observations[0] = row(day=60, revenue=40)
        corrected = Policy(CREATIVES, 2000, 7)
        raw = Policy(CREATIVES, 2000, 7, use_maturity=False)
        corrected.allocate(61, observations)
        raw.allocate(61, observations)
        corrected_score = corrected.explain()["creatives"]["CR001"]["score_revenue_per_delivered_dollar"]
        raw_score = raw.explain()["creatives"]["CR001"]["score_revenue_per_delivered_dollar"]
        self.assertGreater(corrected_score, raw_score)

    def test_mature_only_ignores_unmatured_revenue(self):
        observations = history(50)
        policy = Policy(CREATIVES, 2000, 7, mature_only=True)
        expected = policy.allocate(61, observations + [row(day=60, revenue=10)])
        self.assertEqual(expected, policy.allocate(61, observations + [row(day=60, revenue=100000)]))

    def test_capacity_requires_repeated_binding_rows(self):
        observations = history(50)
        repeated = [row(day=d, spend=100, budget=300, revenue=1000) for d in (57, 58, 59)]
        policy = Policy(CREATIVES, 2000, 7)
        policy.allocate(61, observations + repeated[:1])
        self.assertIsNone(policy.explain()["creatives"]["CR001"]["inferred_capacity_dollars"])
        limited = policy.allocate(61, observations + repeated)
        self.assertLessEqual(limited["CR001"] * 2000, 110 + 1e-8)
        self.assert_valid(limited)
        uncapped = Policy(CREATIVES, 2000, 7, use_capacity=False).allocate(61, observations + repeated)
        self.assertGreater(uncapped["CR001"], limited["CR001"])

    def test_infeasible_inferred_limits_relax_without_stranding_budget(self):
        observations = [row("CR%03d" % i, day=d, spend=1, budget=100, revenue=3)
                        for i in range(1, 51) for d in (57, 58, 59)]
        policy = Policy(CREATIVES, 2000, 7)
        shares = policy.allocate(61, observations)
        self.assert_valid(shares)
        self.assertTrue(policy.explain()["inferred_capacity_limits_relaxed"])

    def test_numeric_bombs_and_fractional_counts_are_rejected(self):
        policy = Policy(CREATIVES, 2000, 7)
        bad = [row(revenue=1e308), row(clicks=.5), row(spend=1e308), row(revenue=float("inf"))]
        shares = policy.allocate(61, bad)
        self.assert_valid(shares)
        self.assertEqual(policy.explain()["invalid_rows"], 4)
        self.assertEqual(policy.explain()["mode"], "uniform_fallback")

    def test_repeated_complete_non_delivery_gets_only_probe(self):
        observations = history(50)
        failed = [row(day=d, budget=100, spend=0, impressions=0, clicks=0, purchases=0, revenue=0)
                  for d in (57, 58, 59)]
        policy = Policy(CREATIVES, 2000, 7)
        shares = policy.allocate(61, observations + failed)
        self.assert_valid(shares)
        self.assertAlmostEqual(shares["CR001"] * 2000, 1.01)

    def test_telemetry_floor_survives_external_normalization(self):
        # This fixture reproduced sum(shares)=1.0000000000000002 with the old
        # $1 floor: dividing by that sum dropped probes below strict delivery.
        observations = history(50)
        policy = Policy(CREATIVES, 2000, 0, use_exploration=False)
        shares = policy.allocate(73, observations)
        for normalize in (sum, math.fsum):
            norm = normalize(shares.values())
            for share in shares.values():
                self.assertGreaterEqual(share / norm * 2000, 1.0)

        failed = [row(day=d, budget=100, spend=0, impressions=0, clicks=0, purchases=0, revenue=0)
                  for d in (69, 70, 71)]
        shares = policy.allocate(73, observations + failed)
        for normalize in (sum, math.fsum):
            self.assertGreaterEqual(shares["CR001"] / normalize(shares.values()) * 2000, 1.0)

    def test_learning_reserve_tapers_to_zero_at_horizon(self):
        policy = Policy(CREATIVES, 2000, 7)
        policy.allocate(61, history())
        early = policy.explain()["exploration_fraction_target"]
        policy.allocate(80, history())
        middle = policy.explain()["exploration_fraction_target"]
        self.assertGreater(early, middle)
        shares = policy.allocate(90, history())
        self.assert_valid(shares)
        self.assertEqual(policy.explain()["exploration_fraction_target"], 0)
        self.assertEqual(policy.explain()["exploration_fraction_assigned"], 0)

    def test_buyer_overrides_are_exact_and_bounded(self):
        policy = Policy(CREATIVES, 2000, 7)
        policy.set_overrides({"CR001": .10}, {"CR002"})
        shares = policy.allocate(61, history())
        self.assert_valid(shares)
        self.assertEqual(shares["CR001"], .10)
        self.assertEqual(shares["CR002"], 0)
        with self.assertRaises(ValueError):
            policy.set_overrides({"CR001": .16})
        self.assertEqual(policy.allocate(61, history()), shares)
        with self.assertRaises(ValueError):
            policy.set_overrides(blocked={"CR%03d" % i for i in range(1, 45)})
        with self.assertRaises(ValueError):
            policy.set_overrides({"CR001": float("nan")})
        policy.set_overrides()
        self.assertNotEqual(policy.allocate(61, history()), shares)

    def test_no_runtime_files_read_and_explanation_is_detached(self):
        with patch("builtins.open", side_effect=AssertionError("policy attempted file IO")):
            policy = Policy(CREATIVES, 2000, 7)
            shares = policy.allocate(61, history())
        self.assert_valid(shares)
        info = policy.explain()
        info["creatives"]["CR001"]["share"] = 999
        self.assertNotEqual(policy.explain()["creatives"]["CR001"]["share"], 999)

    def test_input_objects_unchanged(self):
        observations = history()
        original = copy.deepcopy(observations)
        policy = Policy(CREATIVES, 2000, 7)
        policy.allocate(61, observations)
        self.assertEqual(observations, original)


if __name__ == "__main__":
    unittest.main()
