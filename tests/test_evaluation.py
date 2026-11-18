import copy
import json
import math
import unittest
from pathlib import Path

from analyze import read
from baselines import Uniform, WindowedGreedy
from evaluate import gap_ratio, paired_interval, run_one
from simulation import Clairvoyant, Environment, rng_for


class EvaluationTests(unittest.TestCase):
    def test_reported_day61_B2_golden(self):
        policy = WindowedGreedy(read("creatives"), 2000, 7)
        allocation = policy.allocate(61, read("daily_reported"))
        top = {"CR030", "CR046", "CR005", "CR039", "CR011"}
        self.assertEqual({cid for cid, x in allocation.items() if x > .1}, top)
        for cid in allocation:
            self.assertAlmostEqual(allocation[cid] * 2000, 300 if cid in top else 500 / 45)
        rows = [r for r in read("daily_reported") if 54 <= r["day"] <= 60]
        self.assertAlmostEqual(sum(r["revenue"] for r in rows), 12608.30)
        self.assertAlmostEqual(sum(r["spend"] for r in rows), 13629.77)

    def test_B2_1999_2000_impression_boundary(self):
        creatives = [{"creative_id": str(i)} for i in range(50)]
        rows = [{"creative_id": str(i), "day": 60, "revenue": 10 * (50 - i),
                 "spend": 100., "impressions": 2000} for i in range(50)]
        policy = WindowedGreedy(creatives, 2000, 7)
        # Four high rates plus 45 low rates: a pooled fallback is rank5, whereas
        # the observed zero rate is last. The threshold alone must change this.
        rows[0]["revenue"] = 0
        rows[0]["impressions"] = 1999
        for i in range(1, 50):
            rows[i]["revenue"] = 100 if i <= 4 else 1
        low = policy.allocate(61, rows)
        rows[0]["impressions"] = 2000
        high = policy.allocate(61, rows)
        self.assertEqual(low["0"], .15)
        self.assertAlmostEqual(high["0"], .25 / 45)

    def test_solvable_capacity_oracle_fairness(self):
        class Fixture:
            config = {"daily_budget": 2000}
            params = {str(i): {"aov": 1} for i in range(50)}

            def expected(self, cid, budget, day):
                index = int(cid)
                cap = 100 if index == 0 else 400 if index == 1 else 2000
                rate = 3 if index == 0 else 2 if index == 1 else 1
                spend = min(cap, budget)
                return spend, 0, rate * spend, 1

        env = Fixture()
        uniform = sum(env.expected(cid, 40, 61)[2] for cid in env.params)
        oracle_shares = Clairvoyant(env).allocate(61, [])
        oracle = sum(env.expected(cid, share * 2000, 61)[2] for cid, share in oracle_shares.items())
        top_only = env.expected("0", 2000, 61)[2]
        self.assertEqual(uniform, 2120)
        self.assertEqual(oracle, 2600)
        self.assertEqual(top_only, 300)
        self.assertAlmostEqual(math.fsum(oracle_shares.values()), 1)

    def test_paired_identical_samples_have_exact_zero_interval(self):
        result = paired_interval([10, 99, 35, 70], [10, 99, 35, 70], 100)
        self.assertEqual(result["mean_difference"], 0)
        self.assertEqual(result["ci95"], [0, 0])
        ratio = gap_ratio([1, 2], [1, 2], [1, 2], 100)
        self.assertIsNone(ratio["estimate"])
        self.assertFalse(ratio["denominator_stable"])

    def test_keyed_streams_do_not_depend_on_other_creatives(self):
        before = rng_for(1001, 61, "CR001", "clicks").random()
        for _ in range(100):
            rng_for(1001, 61, "CR002", "clicks").random()
        self.assertEqual(before, rng_for(1001, 61, "CR001", "clicks").random())

    def test_identical_policy_runs_pair_to_exact_zero(self):
        config = json.loads(Path("sim_config.json").read_text())
        metadata, final, reported = read("creatives"), read("daily_final"), read("daily_reported")
        first = run_one(config, metadata, final, reported, 1001, "calibrated", "B1")
        second = run_one(config, metadata, final, reported, 1001, "calibrated", "B1")
        for key in ("revenue", "spend", "impressions", "clicks", "purchases"):
            self.assertEqual(first[key], second[key])
        self.assertEqual(paired_interval([first["revenue"]] * 2, [second["revenue"]] * 2, 100)["ci95"], [0, 0])

    def test_asof_history_then_revision_and_subdollar_delivery(self):
        config = json.loads(Path("sim_config.json").read_text())
        final, reported = read("daily_final"), read("daily_reported")
        env = Environment(config, 1001, "calibrated", final, reported)
        self.assertEqual(env.history(61), reported)
        initial = {(r["day"], r["creative_id"]): r for r in env.history(61)}
        later = {(r["day"], r["creative_id"]): r for r in env.history(68)}
        self.assertLess(initial[60, "CR003"]["revenue"], later[60, "CR003"]["revenue"])
        shares = {cid: 0. for cid in config["creatives"]}
        shares["CR001"], shares["CR008"] = .9996, .0004
        rows = env.advance(61, shares)
        self.assertNotIn("CR008", {r["creative_id"] for r in rows})
        self.assertTrue(all(r["day"] < 62 for r in env.history(62)))

    def test_unseen_final_revenue_cannot_change_day61_observations(self):
        config = json.loads(Path("sim_config.json").read_text())
        final, reported = read("daily_final"), read("daily_reported")
        changed = copy.deepcopy(final)
        for row in changed:
            row["revenue"] *= 10
        a = Environment(config, 1001, "calibrated", final, reported)
        b = Environment(config, 1001, "calibrated", changed, reported)
        self.assertEqual(a.history(61), b.history(61))

    def test_scenario_config_changes_delivery_without_code_changes(self):
        config = json.loads(Path("sim_config.json").read_text())
        final, reported = read("daily_final"), read("daily_reported")
        config["scenarios"]["calibrated"]["capacity_scale"] = .01
        env = Environment(config, 1001, "calibrated", final, reported)
        spend, _, _, _ = env.expected("CR001", 1000, 61)
        self.assertAlmostEqual(spend, config["creatives"]["CR001"]["capacity"] * .01)


if __name__ == "__main__":
    unittest.main()
