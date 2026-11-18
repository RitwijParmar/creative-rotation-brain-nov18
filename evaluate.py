"""Reproduce conditional paired forward-simulation evidence; no network needed."""
import argparse
import hashlib
import json
import math
import platform
import random
import statistics
import time
from pathlib import Path

from analyze import read
from baselines import Uniform, WindowedGreedy
from policy import Policy
from simulation import Clairvoyant, Environment, WORLDS


def quantile(values, q):
    values = sorted(values)
    place = (len(values) - 1) * q
    lo, hi = math.floor(place), math.ceil(place)
    return values[lo] * (hi - place) + values[hi] * (place - lo) if hi != lo else values[lo]


def paired_interval(a, b, repetitions=2000):
    """Resample whole seed pairs, not days or creatives; interval is conditional."""
    if len(a) != len(b) or not a:
        raise ValueError("nonempty paired samples required")
    differences = [x - y for x, y in zip(a, b)]
    rng = random.Random(24681357)
    boot = [statistics.mean(differences[rng.randrange(len(a))] for _ in a) for _ in range(repetitions)]
    return {"mean_difference": statistics.mean(differences),
            "ci95": [quantile(boot, .025), quantile(boot, .975)],
            "relative_lift": statistics.mean(a) / statistics.mean(b) - 1 if statistics.mean(b) else None,
            "seed_win_fraction": sum(d > 0 for d in differences) / len(differences)}


def gap_ratio(ours, uniform, oracle, repetitions=2000):
    numerator = [a - b for a, b in zip(ours, uniform)]
    denominator = [c - b for c, b in zip(oracle, uniform)]
    headroom = paired_interval(oracle, uniform, repetitions)
    mean_denominator = statistics.mean(denominator)
    estimate = statistics.mean(numerator) / mean_denominator if abs(mean_denominator) > 1e-9 else None
    stable = headroom["ci95"][0] > 0 or headroom["ci95"][1] < 0
    rng, boot = random.Random(987654), []
    if stable:
        for _ in range(repetitions):
            indices = [rng.randrange(len(ours)) for _ in ours]
            den = statistics.mean(denominator[i] for i in indices)
            if abs(den) > 1e-9:
                boot.append(statistics.mean(numerator[i] for i in indices) / den)
    return {"estimate": estimate, "ci95": [quantile(boot, .025), quantile(boot, .975)] if boot else None,
            "denominator_stable": stable, "oracle_minus_uniform": headroom,
            "meaning": "Gap to privileged $5-step myopic comparator, not fraction of horizon-optimal lift; ratios can exceed one."}


POLICIES = {"ours": {}, "no_maturity": {"use_maturity": False}, "mature_only": {"mature_only": True},
            "no_recency": {"use_recency": False}, "no_exploration": {"use_exploration": False},
            "no_capacity": {"use_capacity": False}}


def run_one(config, metadata, final, reported, seed, world, name):
    env = Environment(config, seed, world, final, reported)
    if name == "B1":
        policy = Uniform(metadata, config["daily_budget"], seed)
    elif name == "B2":
        policy = WindowedGreedy(metadata, config["daily_budget"], seed)
    elif name.startswith("clairvoyant"):
        policy = Clairvoyant(env, guarded=name.endswith("guarded"))
    else:
        policy = Policy(metadata, config["daily_budget"], seed, **POLICIES[name])
    max_time = 0.
    began = time.perf_counter()
    for day in range(61, 91):
        history = env.history(day)
        start = time.perf_counter()
        allocation = policy.allocate(day, history)
        elapsed = time.perf_counter() - start
        max_time = max(max_time, elapsed)
        if elapsed > 10:
            raise RuntimeError(f"{name}: decision exceeded10s")
        if abs(math.fsum(allocation.values()) - 1) > 1e-8:
            raise AssertionError("allocation not normalized")
        if name in POLICIES and max(allocation.values()) > .15 + 1e-9:
            raise AssertionError("policy concentration cap exceeded")
        env.advance(day, allocation)
    totals = {field: sum(r[field] for r in env.rows) for field in ("revenue", "spend", "impressions", "clicks", "purchases")}
    totals.update(seed=seed, max_decision_seconds=max_time, run_seconds=time.perf_counter() - began,
                  utilization=totals["spend"] / 60000)
    return totals


def summarize(samples, repetitions):
    revenues = {name: [r["revenue"] for r in rows] for name, rows in samples.items()}
    result = {"policies": {name: {
        "mean_revenue": statistics.mean(revenues[name]),
        "revenue_sd": statistics.stdev(revenues[name]) if len(rows) > 1 else 0,
        "mean_spend": statistics.mean(r["spend"] for r in rows),
        "mean_utilization": statistics.mean(r["utilization"] for r in rows),
        "utilization_p10_p90": [quantile([r["utilization"] for r in rows], q) for q in (.1, .9)],
        "max_decision_seconds": max(r["max_decision_seconds"] for r in rows),
    } for name, rows in samples.items()}}
    result["ours_minus_B1"] = paired_interval(revenues["ours"], revenues["B1"], repetitions)
    result["ours_minus_B2"] = paired_interval(revenues["ours"], revenues["B2"], repetitions)
    result["normalized_gap"] = gap_ratio(revenues["ours"], revenues["B1"], revenues["clairvoyant"], repetitions)
    result["ablations_minus_ours"] = {name: paired_interval(values, revenues["ours"], repetitions)
                                      for name, values in revenues.items() if name in POLICIES and name != "ours"}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="sim_config.json")
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--start-seed", type=int, default=1001)
    parser.add_argument("--worlds", nargs="+", choices=WORLDS, default=["calibrated"])
    parser.add_argument("--ablations", action="store_true")
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--output", default="evidence/headline.json")
    args = parser.parse_args()
    if args.seeds < 2 or args.bootstrap < 100:
        parser.error("need >=2seeds and >=100bootstrap draws")
    config = json.loads(Path(args.config).read_text())
    metadata, final, reported = read("creatives"), read("daily_final"), read("daily_reported")
    names = ["ours", "B1", "B2", "clairvoyant", "clairvoyant_guarded"]
    if args.ablations:
        names += [name for name in POLICIES if name != "ours"]
    output = {
        "seed_start": args.start_seed, "seed_count": args.seeds, "bootstrap_draws": args.bootstrap,
        "python": platform.python_version(),
        "source_sha256": {name: hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in
                          ("policy.py", "simulation.py", "baselines.py", "evaluate.py", args.config)},
        "interpretation": "Conditional paired Monte Carlo intervals under this calibrated simulator family. They exclude model misspecification, real-account causal lift, and superiority over an actual media buyer. B2 is a proxy. Raw seed-level outcomes are included.",
        "worlds": {},
    }
    for world in args.worlds:
        samples = {name: [] for name in names}
        for seed in range(args.start_seed, args.start_seed + args.seeds):
            for name in names:
                samples[name].append(run_one(config, metadata, final, reported, seed, world, name))
        summary = summarize(samples, args.bootstrap)
        output["worlds"][world] = {"summary": summary, "samples": samples}
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"world": world, **summary}, sort_keys=True), flush=True)
