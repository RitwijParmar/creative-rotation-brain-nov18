"""Reproduce the pre-registration audit; no policy or simulator imports."""
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path


def read(name):
    with open(Path("data") / (name + ".csv"), newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        for key in ("day", "budget", "spend", "impressions", "clicks", "purchases", "revenue"):
            if key in row:
                row[key] = float(row[key])
    return rows


def ratio(rows, numerator, denominator):
    return sum(r[numerator] for r in rows) / max(1e-9, sum(r[denominator] for r in rows))


def audit():
    reported, final, creatives = read("daily_reported"), read("daily_final"), read("creatives")
    keys = ("budget", "spend", "impressions", "clicks", "purchases", "revenue")
    lookup = {(r["day"], r["creative_id"]): r for r in final}
    by_creative = defaultdict(list)
    for r in final:
        by_creative[r["creative_id"]].append(r)
    result = {
        "rows": len(final), "unique_keys": len(lookup),
        "creatives": len(creatives), "cold_creatives": [c["creative_id"] for c in creatives if not c["launch_day"]],
        "totals": {k: {"reported": sum(r[k] for r in reported), "final": sum(r[k] for r in final)} for k in keys},
        "revised_rows": {k: sum(r[k] != lookup[r["day"], r["creative_id"]][k] for r in reported) for k in keys},
    }
    result["revision_by_day"] = []
    for day in range(1, 61):
        rs = [r for r in reported if r["day"] == day]
        fs = [lookup[r["day"], r["creative_id"]] for r in rs]
        if any(r["revenue"] != f["revenue"] or r["purchases"] != f["purchases"] for r, f in zip(rs, fs)):
            result["revision_by_day"].append({
                "day": day, "morning61_age": 61 - day,
                "revenue_completeness": sum(r["revenue"] for r in rs) / sum(r["revenue"] for r in fs),
                "purchase_completeness": sum(r["purchases"] for r in rs) / sum(r["purchases"] for r in fs),
                "revised_ids": [r["creative_id"] for r, f in zip(rs, fs) if r["revenue"] != f["revenue"]],
            })
    under = [r for r in final if r["spend"] < r["budget"] - .01]
    result["delivery"] = {
        "utilization": ratio(final, "spend", "budget"),
        "underdelivered_rows": len(under), "ids": dict(Counter(r["creative_id"] for r in under)),
        "max_budget": max(r["budget"] for r in final), "max_spend": max(r["spend"] for r in final),
    }
    fatigue = []
    for cid, rows in sorted(by_creative.items()):
        rows.sort(key=lambda r: r["day"])
        if len(rows) < 14:
            continue
        first, last = rows[:7], rows[-7:]
        fatigue.append({"creative_id": cid, "last7_first7_ctr": ratio(last, "clicks", "impressions") / ratio(first, "clicks", "impressions"),
                        "first7_roas": ratio(first, "revenue", "spend"), "last7_roas": ratio(last, "revenue", "spend")})
    result["fatigue"] = {"count": len(fatigue), "median_last7_first7_ctr": statistics.median(x["last7_first7_ctr"] for x in fatigue),
                         "creatives_with_lower_ctr": sum(x["last7_first7_ctr"] < 1 for x in fatigue), "rows": fatigue}
    # Creative-level leave-one-out: label is log lifetime final ROAS. This is
    # a screening diagnostic, NOT a time-held-out policy evaluation or a causal estimate.
    served = [c for c in creatives if c["creative_id"] in by_creative]
    rates = {c["creative_id"]: math.log(max(.05, ratio(by_creative[c["creative_id"]], "revenue", "spend"))) for c in served}
    comparisons = {}
    for feature in ("format", "hook_type", "primary_text"):
        errors, global_errors = [], []
        for c in served:
            others = [x for x in served if x["creative_id"] != c["creative_id"]]
            global_mean = statistics.mean(rates[x["creative_id"]] for x in others)
            peers = [rates[x["creative_id"]] for x in others if x[feature] == c[feature]]
            # Strong shrinkage, fixed before looking at this diagnostic.
            pred = (sum(peers) + 5 * global_mean) / (len(peers) + 5)
            errors.append(abs(pred - rates[c["creative_id"]]))
            global_errors.append(abs(global_mean - rates[c["creative_id"]]))
        comparisons[feature] = {"loo_log_roas_mae": statistics.mean(errors), "global_mae": statistics.mean(global_errors),
                                "relative_improvement": 1 - statistics.mean(errors) / statistics.mean(global_errors)}
    result["metadata_screen"] = comparisons
    return result


if __name__ == "__main__":
    output = audit()
    Path("evidence").mkdir(exist_ok=True)
    Path("evidence/audit.json").write_text(json.dumps(output, indent=2, sort_keys=True) + "\n")
    print(json.dumps(output, indent=2, sort_keys=True))
