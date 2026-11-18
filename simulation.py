"""Stochastic delivery model and privileged myopic comparator, isolated from policy.

All fitted truth and material scenario parameters are passed in from
sim_config.json. The deployable policy never imports this module or config.
"""
import hashlib
import heapq
import math
import random
from collections import defaultdict


WORLDS = ("calibrated", "no_delay", "slow_reporting", "outage", "real_collapse",
          "no_fatigue", "rapid_fatigue", "tight_capacity", "poor_cold", "rank_switch")


def rng_for(seed, *parts):
    digest = hashlib.blake2b("|".join(map(str, (seed,) + parts)).encode(), digest_size=16).digest()
    return random.Random(int.from_bytes(digest, "big"))


def poisson(lam, rng):
    """Exact independent Poisson chunks avoid underflow for large means."""
    count = 0
    while lam > 0:
        chunk = min(20., lam)
        limit, product, k = math.exp(-chunk), 1., 0
        while product > limit:
            product *= rng.random()
            k += 1
        count += k - 1
        lam -= chunk
    return count


class Environment:
    def __init__(self, config, seed, world, initial_final, initial_reported):
        if world not in WORLDS:
            raise ValueError("unknown stress world: " + world)
        self.config, self.seed, self.world = config, seed, world
        self.scenario = {**config["scenario_defaults"], **config["scenarios"][world]}
        self.initial_final = initial_final
        self.initial_reported = {(r["day"], r["creative_id"]): r for r in initial_reported}
        self.rows, self.events = [], {}
        self.market = {}
        self.cumulative = defaultdict(float)
        self.served = {r["creative_id"] for r in initial_final}
        self.params = {}
        for cid, source in sorted(config["creatives"].items()):
            p = dict(source)
            sigma = config["cold_quality_sigma"] if p["cold"] else config["quality_sigma"]
            quality_rng = rng_for(seed, cid, "hidden-quality")
            p["cvr"] = min(config["latent_model"]["maximum_cvr"], p["cvr"] * quality_rng.lognormvariate(-sigma * sigma / 2, sigma))
            ctr_sigma = config["latent_model"]["ctr_sigma"]
            p["ctr"] *= quality_rng.lognormvariate(-ctr_sigma ** 2 / 2, ctr_sigma)
            if p["cold"]:
                aov_sigma = config["latent_model"]["cold_aov_sigma"]
                p["aov"] *= quality_rng.lognormvariate(-aov_sigma ** 2 / 2, aov_sigma)
                p["cvr"] *= self.scenario["cold_cvr_scale"]
            p["capacity"] *= self.scenario["capacity_scale"]
            self.params[cid] = p
        rank_change = self.scenario["rank_change"]
        top_n = rank_change["top_n"] if rank_change else 0
        self.original_top = set(sorted(self.params, key=lambda cid: -(self.params[cid]["ctr"] * self.params[cid]["cvr"] * self.params[cid]["aov"] / self.params[cid]["cpm"]))[:top_n])

    def maturity(self, age):
        curve = self.scenario.get("maturity_cdf", self.config["maturity_cdf"])
        return curve[min(max(int(age) - 1, 0), len(curve) - 1)]

    def expected(self, cid, budget, day):
        p = self.params[cid]
        if budget < 1:
            return 0., 0., 0., 0.
        spend = min(budget, p["capacity"])
        if day not in self.market:
            self.market[day] = rng_for(self.seed, day, "market").lognormvariate(-self.config["day_noise_sigma"] ** 2 / 2, self.config["day_noise_sigma"])
        shock = self.market[day]
        imps = 1000 * spend / (p["cpm"] * shock) / (1 + self.config["congestion"] * spend / 100)
        fatigue = self.scenario["fatigue_multiplier"]
        clicks = imps * p["ctr"] * math.exp(-fatigue * self.cumulative[cid] / p["fatigue_scale"])
        cvr = p["cvr"] * self.config["weekday_cvr"][(day - 1) % 7]
        rank_change = self.scenario["rank_change"]
        collapse = self.scenario["performance_collapse"]
        if rank_change and day >= rank_change["first_day"]:
            cvr *= rank_change["top_scale"] if cid in self.original_top else rank_change["other_scale"]
        if collapse and day >= collapse["first_day"] and p["format"] == collapse["format"]:
            cvr *= collapse["cvr_scale"]
        return spend, imps, clicks, min(self.config["latent_model"]["maximum_daily_cvr"], cvr)

    def advance(self, day, shares):
        if set(shares) - set(self.params):
            raise ValueError("unknown creative in allocation")
        if not shares or any(not math.isfinite(v) or v < 0 for v in shares.values()):
            raise ValueError("invalid allocation")
        scale = sum(shares.values())
        if scale <= 0:
            raise ValueError("zero allocation")
        daily_rows = []
        for cid in sorted(self.params):
            allocation = shares.get(cid, 0.) / scale * self.config["daily_budget"]
            allocation = allocation if allocation >= 1 else 0.
            if allocation > 0:
                self.served.add(cid)
            if cid not in self.served:
                continue
            spend, imps, expected_clicks, cvr = self.expected(cid, allocation, day)
            clicks = min(round(imps), poisson(expected_clicks, rng_for(self.seed, day, cid, "clicks")))
            purchases = min(clicks, poisson(clicks * cvr, rng_for(self.seed, day, cid, "purchases")))
            values_rng = rng_for(self.seed, day, cid, "values")
            delays_rng = rng_for(self.seed, day, cid, "delays")
            events = []
            for _ in range(purchases):
                shape = self.config["latent_model"]["order_value_gamma_shape"]
                value = values_rng.gammavariate(shape, self.params[cid]["aov"] / shape)
                quantile = delays_rng.random()
                age = 1
                while self.maturity(age) < quantile:
                    age += 1
                events.append((value, age))
            self.events[day, cid] = events
            row = {"day": day, "creative_id": cid, "budget": allocation, "spend": spend,
                   "impressions": round(imps), "clicks": clicks, "purchases": purchases,
                   "revenue": sum(value for value, _ in events)}
            daily_rows.append(row)
            self.cumulative[cid] += imps
        self.rows.extend(daily_rows)
        return daily_rows

    def history(self, day):
        output = []
        for final in self.initial_final:
            if final["day"] >= day:
                continue
            reported = self.initial_reported[final["day"], final["creative_id"]]
            row = dict(final)
            if self.maturity(1) < 1:
                initial = self.config["initial_history"]
                age0, age = initial["snapshot_morning"] - final["day"], day - final["day"]
                for key in ("revenue", "purchases"):
                    if final[key] == reported[key]:
                        continue
                    if age0 > initial["older_revision_age_threshold"]:
                        progress = min(1., max(0., (day - initial["snapshot_morning"]) / initial["older_revision_recovery_days"]))
                    else:
                        base = self.maturity(age0)
                        progress = min(1., max(0., (self.maturity(age) - base) / max(1e-9, 1 - base)))
                    row[key] = reported[key] + progress * (final[key] - reported[key])
                row["purchases"] = round(row["purchases"])
            output.append(row)
        for final in self.rows:
            if final["day"] >= day:
                continue
            row = dict(final)
            events = [(v, delay) for v, delay in self.events[final["day"], final["creative_id"]] if delay <= day - final["day"]]
            row["purchases"] = len(events)
            row["revenue"] = sum(v for v, _ in events)
            outage = self.scenario["reporting_outage"]
            if (outage and outage["first_row_day"] <= final["day"] <= outage["last_row_day"]
                    and day < outage["recovery_morning"] and self.params[final["creative_id"]]["format"] == outage["format"]):
                row["revenue"] *= outage["revenue_scale"]
                row["purchases"] = int(row["purchases"] * outage["purchase_scale"])
            output.append(row)
        return output


class Clairvoyant:
    """Privileged myopic comparator, NOT a proven 30-day optimal policy.

    $5 concave marginal allocation; knows hidden current expected rates and
    current market factor, not future noise. A guarded variant has the same
    15% concentration ceiling. Neither is imported by the deployable policy.
    """
    def __init__(self, environment, guarded=False):
        self.env, self.guarded = environment, guarded

    def allocate(self, day, history):
        allocation = {cid: 0. for cid in self.env.params}
        step, heap = 5., []
        ceiling = self.env.config["daily_budget"] * (.15 if self.guarded else 1.)

        def gain(cid, amount):
            if amount + step > ceiling:
                return -math.inf
            _, _, old_clicks, old_cvr = self.env.expected(cid, amount, day)
            _, _, new_clicks, new_cvr = self.env.expected(cid, amount + step, day)
            return (new_clicks * new_cvr - old_clicks * old_cvr) * self.env.params[cid]["aov"]

        for cid in allocation:
            heapq.heappush(heap, (-gain(cid, 0), cid))
        for _ in range(round(self.env.config["daily_budget"] / step)):
            _, cid = heapq.heappop(heap)
            allocation[cid] += step
            heapq.heappush(heap, (-gain(cid, allocation[cid]), cid))
        return {cid: amount / self.env.config["daily_budget"] for cid, amount in allocation.items()}
