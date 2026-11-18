#!/usr/bin/env python3
"""Exploratory anchored congestion sensitivity; run from the kit root:

    python3.11 -B checks/curvature.py

Only evidence/curvature.json is written. The plan below is fixed before runs.
Uses evaluate.run_one / paired_interval and simulation.Environment unchanged.
"""
import copy
import hashlib
import json
import platform
import statistics
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

CONGESTIONS = (0.0, 0.10, 0.40, 0.80)
SEEDS = tuple(range(1001, 1031))
NAMES = ("B1", "B2", "ours")
BOOTSTRAPS = 2000
OUTPUT = ROOT / "evidence/curvature.json"
INPUTS = ("checks/curvature.py", "evaluate.py", "simulation.py", "policy.py",
          "baselines.py", "analyze.py", "calibrate.py", "sim_config.json",
          "data/creatives.csv", "data/daily_final.csv", "data/daily_reported.csv")
PLAN = {
    "status": "Exploratory sensitivity specified after preregistration; no policy retuning",
    "congestion": CONGESTIONS, "reference": 0.10, "seeds": SEEDS,
    "world": "calibrated", "policies": NAMES, "bootstrap_draws": BOOTSTRAPS,
    "anchor_window_inclusive": [47, 60],
    "anchor": "Per-creative median positive delivered spend with positive impressions; cold creatives use pooled median",
    "interpretation": "Alter forward curvature while preserving fitted effective CPM at each historical spend anchor; not fixed-base-CPM level shocks or a full all-row refit",
    "reparameterization": "base_cpm(g) = base_cpm(reference) * (1 + reference * anchor / 100) / (1 + g * anchor / 100)",
    "interval_unit": "paired whole-seed 30-day total revenue; percentile bootstrap via evaluate.paired_interval",
}


def fingerprints():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in INPUTS}


def anchored_config(reference, congestion, anchors):
    config = copy.deepcopy(reference)
    config["congestion"] = congestion
    for cid, p in config["creatives"].items():
        anchor = anchors[cid]
        p["cpm"] *= (1 + reference["congestion"] * anchor / 100) / (1 + congestion * anchor / 100)
    return config


def main():
    if sys.version_info < (3, 11):
        raise SystemExit("Python3.11+ required; run: python3.11 -B checks/curvature.py")
    if Path.cwd().resolve() != ROOT:
        raise SystemExit("Run from the recorded kit root: python3.11 -B checks/curvature.py")
    print(json.dumps({"prespecified_exploratory_plan": PLAN}), flush=True)
    before = fingerprints()
    # Import only after hashing; source changes during this process invalidate it.
    from analyze import read
    from evaluate import paired_interval, run_one
    from simulation import Environment

    reference = json.loads((ROOT / "sim_config.json").read_text())
    if reference["congestion"] != PLAN["reference"] or reference["fit_end_day"] != 60:
        raise ValueError("This fixed sensitivity requires reference congestion=.10 fitted through day60")
    metadata, final, reported = read("creatives"), read("daily_final"), read("daily_reported")
    anchor_rows = [r for r in final if 47 <= r["day"] <= 60 and r["spend"] > 0 and r["impressions"] > 0]
    pooled_anchor = statistics.median(r["spend"] for r in anchor_rows)
    anchors, anchor_info = {}, {}
    for cid, p in reference["creatives"].items():
        spends = [r["spend"] for r in anchor_rows if r["creative_id"] == cid]
        anchor = statistics.median(spends) if spends else pooled_anchor
        if anchor > p["capacity"]:
            raise ValueError(f"Historical anchor exceeds modeled capacity: {cid}")
        anchors[cid] = anchor
        anchor_info[cid] = {
            "spend": anchor, "support_rows": len(spends), "pooled_fallback": not bool(spends),
            "reference_base_cpm": p["cpm"],
            "reference_effective_cpm_at_anchor": p["cpm"] * (1 + reference["congestion"] * anchor / 100),
        }
    ref_env = Environment(reference, SEEDS[0], PLAN["world"], final, reported)
    output = {
        "plan": PLAN, "command": "python3.11 -B checks/curvature.py",
        "python": platform.python_version(), "source_sha256": before,
        "pooled_anchor_spend": pooled_anchor, "anchors": anchor_info,
        "limitations": [
            "Four exploratory comparisons, without multiplicity adjustment; not the preregistered headline.",
            "Intervals describe conditional Monte Carlo uncertainty, excluding calibration error and real-account causal uncertainty.",
            "Anchoring preserves one point per creative, not every historical response observation or its slope.",
            "Cold anchors are unsupported by creative-specific observations; all worlds retain the same functional form, capacity, fatigue and reporting assumptions.",
            "Changing impressions also changes subsequent fatigue; this is total forward sensitivity, not an isolated one-day derivative.",
            "No clairvoyant runs or horizon-optimality claims are included; policy remains unchanged.",
        ],
        "results": {},
    }
    for congestion in CONGESTIONS:
        config = anchored_config(reference, congestion, anchors)
        if congestion == PLAN["reference"] and config != reference:
            raise AssertionError("Reference reparameterization changed configuration")
        env = Environment(config, SEEDS[0], PLAN["world"], final, reported)
        errors = []
        for cid, anchor in anchors.items():
            a = ref_env.expected(cid, anchor, 61)[1]
            b = env.expected(cid, anchor, 61)[1]
            errors.append(abs(a - b) / max(1., abs(a)))
        if max(errors) > 1e-12 or env.history(61) != ref_env.history(61):
            raise AssertionError("Anchor delivery or initial as-of history changed")
        samples, failures = {name: [] for name in NAMES}, []
        for seed in SEEDS:
            for name in NAMES:
                try:
                    samples[name].append(run_one(config, metadata, final, reported, seed, PLAN["world"], name))
                except Exception as exc:
                    failures.append({"seed": seed, "policy": name, "type": type(exc).__name__, "message": str(exc)})
        result = {"congestion": congestion, "max_anchor_relative_impression_error": max(errors),
                  "run_failures": failures, "samples": samples, "comparisons": {}}
        result["policies"] = {name: {
            "mean_revenue": statistics.mean(r["revenue"] for r in rows) if rows else None,
            "mean_spend": statistics.mean(r["spend"] for r in rows) if rows else None,
            "completed_seeds": len(rows),
        } for name, rows in samples.items()}
        # Missing/failed runs must not silently become a selected complete-case sample.
        if not failures:
            for name in NAMES:
                if tuple(r["seed"] for r in samples[name]) != SEEDS:
                    raise AssertionError("Whole-seed pairing mismatch")
            ours = [r["revenue"] for r in samples["ours"]]
            for baseline in ("B1", "B2"):
                values = [r["revenue"] for r in samples[baseline]]
                interval = paired_interval(ours, values, BOOTSTRAPS)
                delta = [a - b for a, b in zip(ours, values)]
                interval.update(
                    seed_differences=[{"seed": seed, "revenue_difference": d} for seed, d in zip(SEEDS, delta)],
                    losing_seeds=[seed for seed, d in zip(SEEDS, delta) if d < 0],
                    mean_negative=interval["mean_difference"] < 0,
                    ci95_entirely_negative=interval["ci95"][1] < 0,
                    ci95_includes_zero=interval["ci95"][0] <= 0 <= interval["ci95"][1],
                )
                result["comparisons"]["ours_minus_" + baseline] = interval
        output["results"][str(congestion)] = result
        print(json.dumps({"congestion": congestion, "policies": result["policies"],
                          "run_failure_count": len(failures),
                          "comparisons": {k: {f: v[f] for f in ("mean_difference", "ci95", "losing_seeds")}
                                          for k, v in result["comparisons"].items()}}), flush=True)
    after = fingerprints()
    if after != before:
        changed = [name for name in INPUTS if before[name] != after[name]]
        raise SystemExit(f"Source/input drift invalidates this run; rerun in a fresh process: {changed}")
    output["source_sha256_after"] = after
    output["source_hashes_stable"] = True
    OUTPUT.write_text(json.dumps(output, indent=2, sort_keys=True, allow_nan=False) + "\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}; source/input hashes stable", flush=True)


if __name__ == "__main__":
    main()
