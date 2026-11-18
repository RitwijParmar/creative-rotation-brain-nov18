#!/usr/bin/env python3
"""Historical hook-matched launch/placebo diagnostic; standard library only.

Compare equal-creative revenue/allocated-dollar gaps on a fixed roster across
three seven-day windows. The placebo precedes the actual launch by eight days,
matching window spacing. Final-export revenue is a retrospective label.
Launch-week bootstrap intervals are descriptive: windows overlap across weeks,
there are only six blocks, and neither launches nor allocations are randomized.
"""

import csv
import json
import random
import statistics
from pathlib import Path


def main():
    data = Path(__file__).resolve().parents[1] / "data"

    def load(name):
        with (data / name).open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    meta = {r["creative_id"]: r for r in load("creatives.csv")}
    raw = load("daily_final.csv")
    rows = {(int(r["day"]), r["creative_id"]): r for r in raw}
    if len(rows) != len(raw):
        raise ValueError("Duplicate day/creative rows")
    launches = load("competitor_launches.csv")
    events, excluded, used = [], [], set()
    for launch in launches:
        day = int(launch["day"])
        if day - 15 < 1 or day + 7 > 60:
            excluded.append({"day": day, "reason": "incomplete_window"})
            continue
        windows = [range(day - 15, day - 8), range(day - 7, day),
                   range(day + 1, day + 8)]
        panel = [c for c in sorted(meta)
                 if all((t, c) in rows for w in windows for t in w)]
        matched = [c for c in panel
                   if meta[c]["hook_type"] == launch["hook_type"]]
        controls = [c for c in panel
                    if meta[c]["hook_type"] != launch["hook_type"]]
        if not matched or not controls:
            excluded.append({"day": day, "reason": "empty_matched_or_control"})
            continue

        def rate(creative, window):
            budget = sum(float(rows[t, creative]["budget"]) for t in window)
            if budget <= 0:
                raise ValueError("Nonpositive creative/window budget")
            return sum(float(rows[t, creative]["revenue"])
                       for t in window) / budget

        gaps = [statistics.mean(rate(c, w) for c in matched)
                - statistics.mean(rate(c, w) for c in controls) for w in windows]
        events.append({"day": day, "week": (day - 1) // 7 + 1,
                       "matched": len(matched), "controls": len(controls),
                       "actual": gaps[2] - gaps[1],
                       "placebo": gaps[1] - gaps[0],
                       "contrast": gaps[2] - 2 * gaps[1] + gaps[0]})
        used.update((t, c) for w in windows for t in w for c in panel)

    def mean(sample, key="contrast"):
        return statistics.mean(r[key] for r in sample)

    weeks = sorted({r["week"] for r in events})
    clusters = [[r for r in events if r["week"] == week] for week in weeks]
    rng = random.Random(20261118)
    bootstrap = sorted(mean([r for _ in clusters for r in rng.choice(clusters)])
                       for _ in range(20000))

    def quantile(p):
        position = (len(bootstrap) - 1) * p
        index = int(position)
        return bootstrap[index] + (bootstrap[index + 1] - bootstrap[index]) * (
            position - index)

    leave_one_out = [mean([r for r in events if r["week"] != week])
                     for week in weeks]
    result = {
        "units": "revenue_per_allocated_dollar",
        "windows_inclusive": [[-15, -9], [-7, -1], [1, 7]],
        "launches_total": len(launches), "launches_used": len(events),
        "event_days": [r["day"] for r in events], "excluded": excluded,
        "matched_creative_events": sum(r["matched"] for r in events),
        "control_creative_events": sum(r["controls"] for r in events),
        "unique_creatives": len({c for t, c in used}),
        "unique_days": len({t for t, c in used}),
        "unique_day_creative_rows": len(used), "launch_weeks": weeks,
        "actual_did": mean(events, "actual"),
        "placebo_did": mean(events, "placebo"), "contrast": mean(events),
        "week_bootstrap_95_percentile": [quantile(.025), quantile(.975)],
        "bootstrap_replicates": 20000, "bootstrap_seed": 20261118,
        "leave_one_week_out_range": [min(leave_one_out), max(leave_one_out)],
        "limitations": "Exploratory, noncausal; six overlapping week blocks; "
                       "other launches contaminate windows; hook matching only. "
                       "Harness supplies no future competitor launches.",
    }
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
