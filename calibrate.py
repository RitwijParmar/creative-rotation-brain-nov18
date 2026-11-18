"""Retrospective simulator calibration; this module is never imported by policy."""
import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

from analyze import read


def total(rows, field):
    return sum(r[field] for r in rows)


def fit(end_day=60):
    # The checked-in config is also the source of model/scenario assumptions.
    # Fitting replaces estimated fields, never silently resets those choices.
    settings = json.loads(Path("sim_config.json").read_text())
    fit_settings = settings["calibration_settings"]
    rows = [r for r in read("daily_final") if r["day"] <= end_day]
    metadata = read("creatives")
    groups = defaultdict(list)
    for row in rows:
        groups[row["creative_id"]].append(row)
    cpm = total(rows, "spend") * 1000 / total(rows, "impressions")
    ctr = total(rows, "clicks") / total(rows, "impressions")
    cvr = total(rows, "purchases") / total(rows, "clicks")
    aov = total(rows, "revenue") / total(rows, "purchases")
    # These two response assumptions are intentionally not claimed identified
    # by the observational allocation log. Both are varied in stress worlds.
    congestion = settings["congestion"]
    fatigue_scales = []
    for rs in groups.values():
        rs = sorted(rs, key=lambda r: r["day"])
        if len(rs) < 21:
            continue
        first, last = rs[:7], rs[-7:]
        a = total(first, "clicks") / max(1, total(first, "impressions"))
        b = total(last, "clicks") / max(1, total(last, "impressions"))
        midpoint_distance = total(rs[7:-7], "impressions") + (total(first, "impressions") + total(last, "impressions")) / 2
        if a > b > 0 and midpoint_distance > 0:
            fatigue_scales.append(midpoint_distance / math.log(a / b))
    fatigue_scale = max(fit_settings["minimum_fatigue_scale"], min(fit_settings["maximum_fatigue_scale"], statistics.median(fatigue_scales)))
    weekday = []
    for day in range(7):
        subset = [r for r in rows if (int(r["day"]) - 1) % 7 == day]
        weekday.append((total(subset, "purchases") + 500 * cvr) / (total(subset, "clicks") + 500) / cvr)
    mean = statistics.mean(weekday)
    weekday = [x / mean for x in weekday]
    params = {}
    for creative in metadata:
        cid = creative["creative_id"]
        rs = sorted(groups[cid], key=lambda r: r["day"])
        recent = [r for r in rs if r["day"] > end_day - 14]
        conv = [r for r in rs if r["day"] > end_day - 21]
        binders = [r for r in rs if r["budget"] >= 5 and r["spend"] < fit_settings["capacity_binding_ratio"] * r["budget"]]
        cap = (statistics.median(r["spend"] for r in binders) * fit_settings["capacity_margin"]
               if len(binders) >= fit_settings["capacity_minimum_binding_rows"] else fit_settings["unobserved_capacity"])
        # Invert the assumed congestion curve at observed spend, rather than
        # apply an extra congestion penalty on top of the measured CPM.
        base_cpm = statistics.median(
            r["spend"] * 1000 / r["impressions"] / (1 + congestion * r["spend"] / 100)
            for r in recent if r["impressions"] > 0 and r["spend"] > 0
        ) if any(r["impressions"] > 0 and r["spend"] > 0 for r in recent) else cpm
        recent_ctr = (total(recent, "clicks") + 2000 * ctr) / (total(recent, "impressions") + 2000)
        recent_cvr = (total(conv, "purchases") + 100 * cvr) / (total(conv, "clicks") + 100)
        creative_aov = (total(rs, "revenue") + 5 * aov) / (total(rs, "purchases") + 5)
        # Unknown creative quality is deliberately uncertain. No ground-truth
        # labels exist for the 10 unserved creatives; seeds resample their quality.
        params[cid] = {
            # Unserved CTR has no labels: preserve its explicit configured
            # assumption rather than silently imposing a fresh-creative boost.
            "cpm": base_cpm, "ctr": recent_ctr if rs else settings["creatives"][cid]["ctr"],
            "cvr": recent_cvr, "aov": creative_aov, "capacity": cap,
            "cold": not bool(rs), "fatigue_scale": fatigue_scale,
            "observed_spend_max": max((r["spend"] for r in rs), default=0),
            "binding_rows": len(binders), "format": creative["format"],
        }
    return {
        **settings,
        "fit_end_day": end_day, "start_day": end_day + 1,
        "congestion": congestion,
        "weekday_cvr": weekday, "creatives": params,
        "assumptions": [
            "Final export is a retrospective calibration label; only as-of observations reach policies.",
            f"Unobserved capacity={fit_settings['unobserved_capacity']:g} and congestion={format(congestion, '.2f').lstrip('0')} are assumptions, not identified causal effects.",
            "Fatigue per impression is a confounded extrapolation; stress includes none and 3x.",
            "Cold qualities have no labels: pooled lognormal draws, plus independent poor-cold stress.",
            "Fixed short reporting curve is proposed from a single export pair; wrong-delay and outage stress included.",
        ],
    }


def holdout():
    """Fit through45; forecast46–60 at actual allocated budgets, without target clicks.

    This is a retrospective response-model check, NOT an as-of historical
    policy replay: final labels on the training segment were obtained later.
    """
    config = fit(45)
    rows = [r for r in read("daily_final") if 46 <= r["day"] <= 60]
    cumulative = defaultdict(float)
    pred = defaultdict(float)
    actual = defaultdict(float)
    creative_revenue = defaultdict(lambda: {"predicted": 0., "actual": 0.})
    for r in sorted(rows, key=lambda x: (x["day"], x["creative_id"])):
        p = config["creatives"][r["creative_id"]]
        spend = min(r["budget"], p["capacity"]) if r["budget"] >= 1 else 0
        imps = 1000 * spend / p["cpm"] / (1 + config["congestion"] * spend / 100)
        clicks = imps * p["ctr"] * math.exp(-cumulative[r["creative_id"]] / p["fatigue_scale"])
        purchases = clicks * p["cvr"] * config["weekday_cvr"][(int(r["day"]) - 1) % 7]
        for field, value in (("spend", spend), ("impressions", imps), ("clicks", clicks), ("purchases", purchases), ("revenue", purchases * p["aov"])):
            pred[field] += value
            actual[field] += r[field]
        cumulative[r["creative_id"]] += imps
        creative_revenue[r["creative_id"]]["predicted"] += purchases * p["aov"]
        creative_revenue[r["creative_id"]]["actual"] += r["revenue"]
    return {"description": "Retrospective fit<=45, forecast46–60 under actual budgets; not causal replay or independent world validation.",
            "metrics": {k: {"predicted": pred[k], "actual": actual[k], "relative_error": pred[k] / actual[k] - 1} for k in pred},
            "creative_revenue_wape": sum(abs(v["predicted"] - v["actual"]) for v in creative_revenue.values()) / actual["revenue"],
            "creative_revenue": dict(creative_revenue)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="sim_config.json")
    args = parser.parse_args()
    Path(args.output).write_text(json.dumps(fit(), indent=2, sort_keys=True) + "\n")
    Path("evidence").mkdir(exist_ok=True)
    result = holdout()
    Path("evidence/calibration_holdout.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
