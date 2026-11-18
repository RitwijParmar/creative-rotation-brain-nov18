#!/usr/bin/env python3
"""Launch-forward cold-prior diagnostic; run: python3 checks/cold_priors.py."""

import csv
import json
import math
from pathlib import Path
import random
import statistics as st


DATA = Path(__file__).resolve().parents[1] / "data"
LAGS = (14, 7)
MIN_TRAIN = 5
PSEUDO_CREATIVES = 5
BOOTSTRAPS = 10_000
SEED = 20261118


def read(name):
    with (DATA / name).open(newline="") as handle:
        return list(csv.DictReader(handle))


def index(rows):
    result = {(int(r["day"]), r["creative_id"]): r for r in rows}
    if len(result) != len(rows):
        raise ValueError("Duplicate day/creative rows")
    return result


def total(rows, column):
    return sum(float(r[column]) for r in rows)


def quantile(values, probability):
    values = sorted(values)
    position = (len(values) - 1) * probability
    i = int(position)
    return values[i] + (values[min(i + 1, len(values) - 1)] - values[i]) * (position - i)


def training(windows, test, lag):
    return [w for w in windows if w["end"] <= test["launch"] - lag]


def evaluate(windows, tests, lag):
    predictions, counts = [], []
    supports = {key: [] for key in ("format", "hook_type")}
    for test in tests:
        train = training(windows, test, lag)
        if len(train) < MIN_TRAIN:
            raise ValueError("Insufficient mature launch support")
        counts.append(len(train))
        pooled = sum(w["revenue"] for w in train) / sum(w["budget"] for w in train)
        pseudo = PSEUDO_CREATIVES * st.median(w["budget"] for w in train)
        prediction = {"pooled": pooled}
        for key in supports:
            group = [w for w in train if w[key] == test[key]]
            supports[key].append(len(group))
            prediction[key] = (sum(w["revenue"] for w in group) + pseudo * pooled) / (
                sum(w["budget"] for w in group) + pseudo
            )
        predictions.append(prediction)

    result = {"lag_days": lag, "test_n": len(tests),
              "training_n_range": [min(counts), max(counts)], "models": {}}
    for model in ("pooled", "format", "hook_type"):
        errors = [p[model] - w["label"] for w, p in zip(tests, predictions)]
        metrics = {
            "mae": round(st.mean(map(abs, errors)), 6),
            "rmse": round(math.sqrt(st.mean(e * e for e in errors)), 6),
            "forecast_revenue": round(sum(w["budget"] * p[model]
                                          for w, p in zip(tests, predictions)), 2),
        }
        if model != "pooled":
            gains = [abs(p["pooled"] - w["label"]) - abs(p[model] - w["label"])
                     for w, p in zip(tests, predictions)]
            rng = random.Random(SEED)
            samples = [st.mean(rng.choices(gains, k=len(gains))) for _ in range(BOOTSTRAPS)]
            ns = supports[model]
            metrics.update(
                paired_mae_gain=round(st.mean(gains), 6),
                paired_gain_ci95=[round(quantile(samples, q), 6) for q in (0.025, 0.975)],
                group_n_min_median_max=[min(ns), st.median(ns), max(ns)],
                group_n_zero=ns.count(0),
                group_n_le_two=sum(n <= 2 for n in ns),
            )
        result["models"][model] = metrics
    return result


def delivery(rows):
    budget, spend = total(rows, "budget"), total(rows, "spend")
    return {"rows": len(rows), "allocated": round(budget, 2), "spent": round(spend, 2),
            "undelivered": round(budget - spend, 2), "delivery_pct": round(100 * spend / budget, 4)}


def main():
    creatives = read("creatives.csv")
    reported, final = read("daily_reported.csv"), read("daily_final.csv")
    ri, fi = index(reported), index(final)
    if ri.keys() != fi.keys():
        raise ValueError("Export row keys differ")
    windows, cold_rows = [], []
    revised = 0
    for creative in creatives:
        if not creative["launch_day"]:
            continue
        launch = int(creative["launch_day"])
        keys = [(d, creative["creative_id"]) for d in range(launch, launch + 3)]
        old, new = [ri[k] for k in keys], [fi[k] for k in keys]
        if any(a[c] != b[c] for a, b in zip(old, new) for c in ("budget", "spend")):
            raise ValueError("Launch delivery fields changed between exports")
        budget = total(old, "budget")
        if budget <= 0:
            raise ValueError("Launch window has no allocated budget")
        revised += sum(float(a["revenue"]) != float(b["revenue"]) for a, b in zip(old, new))
        windows.append(dict(creative, launch=launch, end=launch + 2, budget=budget,
                            revenue=total(old, "revenue"), label=total(new, "revenue") / budget,
                            rows=new))
        cold_rows.extend(new)
    windows.sort(key=lambda w: (w["launch"], w["creative_id"]))
    tests = [w for w in windows if len(training(windows, w, LAGS[0])) >= MIN_TRAIN]
    held_rows = [r for w in tests for r in w["rows"]]
    output = {
        "method": {"window_days": 3, "min_train": MIN_TRAIN, "pseudo_creatives": PSEUDO_CREATIVES,
                   "eligibility": "prior launch + 2 <= test launch - lag",
                   "target": "final revenue / allocated budget; training revenue from reported export",
                   "bootstrap": {"n": BOOTSTRAPS, "seed": SEED, "unit": "paired creative launch",
                                 "interval": "percentile, linear interpolation"},
                   "caveat": "Maturity-filtered proxy, not historical as-of snapshots; shared histories limit bootstrap inference"},
        "support": {"served": len(windows), "unserved": len(creatives) - len(windows),
                    "test_launch_range": [min(w["launch"] for w in tests), max(w["launch"] for w in tests)],
                    "test_launch_dates": len({w["launch"] for w in tests}),
                    "test_purchases": total(held_rows, "purchases"),
                    "test_zero_revenue": sum(w["label"] == 0 for w in tests),
                    "first3_revised_revenue_rows": revised,
                    "test_revenue": round(total(held_rows, "revenue"), 2)},
        "comparisons": [evaluate(windows, tests, lag) for lag in LAGS],
        "delivery": {"all": delivery(final), "first3": delivery(cold_rows),
                     "held": delivery(held_rows)},
    }
    print(json.dumps(output, separators=(",", ":"), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
