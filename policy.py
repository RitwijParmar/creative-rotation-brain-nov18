"""Budget policy using only the caller's current, as-of reporting snapshot.

No training files, simulator configuration, network or cross-run state are read.
The optional keyword flags support explicit, reproducible component ablations.
"""
from __future__ import annotations

import copy
import hashlib
import math
import statistics
from collections import defaultdict


class Policy:
    """Allocate a daily budget; returns normalized, finite, nonnegative shares.

    A valid 50-creative account has a hard 15% per-creative limit. For fewer
    than seven creatives the limit increases to 1/n, avoiding infeasibility.
    No-history decisions are uniform. The seed only resolves equal scores.
    """

    MATURITY = (.40, .60, .75, .82, .88, .94, .98)
    # Harness normalization can turn exactly $1 into .9999999999999998.
    # Keep a cent above the strict $1 delivery boundary.
    TELEMETRY_DOLLARS = 1.01
    FIELDS = ("budget", "spend", "impressions", "clicks", "purchases", "revenue")

    def __init__(self, creatives, daily_budget, seed, *, use_maturity=True,
                 use_recency=True, use_exploration=True, use_capacity=True,
                 mature_only=False):
        self.ids = sorted({c["creative_id"] for c in creatives
                           if isinstance(c, dict) and isinstance(c.get("creative_id"), str)
                           and c["creative_id"].strip()})
        if not self.ids:
            raise ValueError("at least one valid creative_id is required")
        self.daily_budget = self._finite(daily_budget)
        if not 0 < self.daily_budget <= 1e9:
            raise ValueError("daily_budget must be finite, positive and at most $1 billion")
        self.seed = str(seed)
        self.max_share = max(.15, 1.0 / len(self.ids))
        self.use_maturity = bool(use_maturity)
        self.use_recency = bool(use_recency)
        self.use_exploration = bool(use_exploration)
        self.use_capacity = bool(use_capacity)
        self.mature_only = bool(mature_only)
        self.fixed = {}
        self.blocked = set()
        self.last_explanation = None

    @staticmethod
    def _finite(value):
        if isinstance(value, bool):
            raise ValueError("booleans are not numeric observations")
        try:
            value = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("expected a finite number") from exc
        if not math.isfinite(value):
            raise ValueError("expected a finite number")
        return value

    def set_overrides(self, fixed_shares=None, blocked=None):
        """Atomically replace buyer overrides; call with no args to clear.

        Fixed shares are exact fractions, not relative weights. They override
        inferred capacity but cannot exceed the hard concentration limit.
        Invalid/infeasible overrides raise ValueError and preserve prior ones.
        """
        fixed = dict(fixed_shares or {})
        blocked = set(blocked or ())
        if not set(fixed).issubset(self.ids) or not blocked.issubset(self.ids):
            raise ValueError("overrides contain unknown creative_id")
        if set(fixed) & blocked:
            raise ValueError("a creative cannot be both fixed and blocked")
        for cid in fixed:
            fixed[cid] = self._finite(fixed[cid])
            if not 0 <= fixed[cid] <= self.max_share:
                raise ValueError("fixed shares must respect the hard concentration limit")
        total = math.fsum(fixed.values())
        free = set(self.ids) - set(fixed) - blocked
        if total > 1 + 1e-12 or total + len(free) * self.max_share < 1 - 1e-12:
            raise ValueError("overrides leave no feasible full-budget allocation")
        self.fixed, self.blocked = fixed, blocked

    def _clean(self, day, history):
        diagnostics = {"invalid_rows": 0, "future_rows": 0, "unknown_rows": 0,
                       "exact_duplicates": 0, "conflicting_keys": 0}
        seen, conflicts = {}, set()
        if not isinstance(history, (list, tuple)):
            history = []
            diagnostics["invalid_rows"] += 1
        for row in history:
            try:
                if not isinstance(row, dict):
                    raise ValueError("not a row")
                cid = row.get("creative_id")
                if cid not in self.ids:
                    diagnostics["unknown_rows"] += 1
                    continue
                row_day = self._finite(row.get("day"))
                if row_day != int(row_day) or row_day < 1:
                    raise ValueError("invalid day")
                if row_day >= day:
                    diagnostics["future_rows"] += 1
                    continue
                values = tuple(self._finite(row.get(k)) for k in self.FIELDS)
                # Broad sanity bounds reject numerical bombs/units corruption;
                # all count fields must be integer observations, not fractions.
                if min(values) < 0 or max(values) > 1e12 or values[3] > values[2] or values[4] > values[3]:
                    raise ValueError("negative or inconsistent observation")
                if any(values[i] != int(values[i]) for i in (2, 3, 4)):
                    raise ValueError("fractional count observation")
                key = (int(row_day), cid)
                if key in seen:
                    if seen[key] == values:
                        diagnostics["exact_duplicates"] += 1
                    else:
                        conflicts.add(key)
                else:
                    seen[key] = values
            except (TypeError, ValueError, OverflowError):
                diagnostics["invalid_rows"] += 1
        diagnostics["conflicting_keys"] = len(conflicts)
        cleaned = []
        for (row_day, cid), values in sorted(seen.items()):
            if (row_day, cid) not in conflicts:
                cleaned.append(dict(zip(self.FIELDS, values), day=row_day, creative_id=cid))
        return cleaned, diagnostics

    def _tie(self, day, cid):
        return hashlib.sha256((self.seed + ":" + str(day) + ":" + cid).encode()).digest()

    @staticmethod
    def _spread(alloc, caps, candidates, amount, weights=None):
        """Capped water filling; mutates shares and returns amount assigned."""
        remaining = max(0.0, amount)
        active = [cid for cid in candidates if caps[cid] - alloc[cid] > 1e-12]
        while active and remaining > 1e-12:
            weights_now = {cid: max(0.0, weights.get(cid, 0)) if weights else 1.0 for cid in active}
            norm = math.fsum(weights_now.values())
            if norm <= 0:
                weights_now = {cid: 1.0 for cid in active}
                norm = float(len(active))
            used = 0.0
            for cid in active:
                addition = min(caps[cid] - alloc[cid], remaining * weights_now[cid] / norm)
                alloc[cid] += addition
                used += addition
            remaining = max(0.0, remaining - used)
            active = [cid for cid in active if caps[cid] - alloc[cid] > 1e-12]
            if used <= 1e-15:
                break
        return amount - remaining

    def allocate(self, day, history):
        day_number = self._finite(day)
        if day_number < 1 or day_number != int(day_number):
            raise ValueError("day must be a positive integer")
        day = int(day_number)
        rows, diagnostics = self._clean(day, history)
        stats = {cid: defaultdict(float) for cid in self.ids}
        binding = defaultdict(list)
        for row in rows:
            cid, age = row["creative_id"], day - row["day"]
            stat = stats[cid]
            weight = 2 ** (-(age - 1) / 14) if self.use_recency else 1.0
            maturity = self.MATURITY[age - 1] if self.use_maturity and age <= 7 else 1.0
            if not self.mature_only or age >= 8:
                stat["revenue"] += weight * row["revenue"]
                stat["effective_clicks"] += weight * row["clicks"] * maturity
            if age <= 7 or not self.use_recency:
                stat["recent_clicks"] += weight * row["clicks"]
                stat["recent_spend"] += weight * row["spend"]
            stat["all_clicks"] += weight * row["clicks"]
            stat["all_spend"] += weight * row["spend"]
            stat["lifetime_spend"] += row["spend"]
            # A maximum spend is NOT a capacity estimate. Require repeated
            # materially binding allocations in the recent fortnight, including
            # complete non-delivery against a positive allocated budget.
            if age <= 14 and row["budget"] >= 20 and row["spend"] < .85 * row["budget"]:
                binding[cid].append(row["spend"])

        total_effective = math.fsum(s["effective_clicks"] for s in stats.values())
        total_revenue = math.fsum(s["revenue"] for s in stats.values())
        global_rpv = total_revenue / total_effective if total_effective > 0 else .5
        global_recent_spend = math.fsum(s["recent_spend"] for s in stats.values())
        global_recent_clicks = math.fsum(s["recent_clicks"] for s in stats.values())
        if global_recent_spend <= 0:
            global_recent_spend = math.fsum(s["all_spend"] for s in stats.values())
            global_recent_clicks = math.fsum(s["all_clicks"] for s in stats.values())
        global_cpd = global_recent_clicks / max(1.0, global_recent_spend) if global_recent_spend > 0 else 2.0

        caps, scores, details = {}, {}, {}
        low_exposure = []
        for cid in self.ids:
            stat = stats[cid]
            rpv = (stat["revenue"] + 100 * global_rpv) / (stat["effective_clicks"] + 100)
            clicks, spend = stat["recent_clicks"], stat["recent_spend"]
            if spend <= 0:
                clicks, spend = stat["all_clicks"], stat["all_spend"]
            cpd = (clicks + 50 * global_cpd) / (spend + 50)
            scores[cid] = max(0.0, rpv * cpd)
            cap_dollars = None
            if self.use_capacity and len(binding[cid]) >= 3:
                cap_dollars = max(self.TELEMETRY_DOLLARS, statistics.median(binding[cid]) * 1.10)
            caps[cid] = min(self.max_share, cap_dollars / self.daily_budget) if cap_dollars else self.max_share
            uncertain = stat["lifetime_spend"] < 100 or stat["effective_clicks"] < 120
            if uncertain:
                low_exposure.append(cid)
            details[cid] = {
                "score_revenue_per_delivered_dollar": scores[cid], "revenue_per_click": rpv,
                "clicks_per_dollar": cpd, "effective_clicks": stat["effective_clicks"],
                "lifetime_spend": stat["lifetime_spend"], "low_exposure": uncertain,
                "inferred_capacity_dollars": cap_dollars,
            }

        alloc = {cid: 0.0 for cid in self.ids}
        alloc.update(self.fixed)
        free = [cid for cid in self.ids if cid not in self.fixed and cid not in self.blocked]
        remainder = max(0.0, 1.0 - math.fsum(alloc.values()))
        relaxed = False
        if math.fsum(caps[cid] for cid in free) < remainder - 1e-12:
            # Inferred limits are uncertain; never strand budget because of them.
            caps.update({cid: self.max_share for cid in free})
            relaxed = True
        fallback = global_recent_spend <= 0
        exploration_fraction = .12 * min(1.0, max(0.0, (90 - day) / 29)) if self.use_exploration else 0.0
        exploration_assigned = 0.0
        if fallback:
            self._spread(alloc, caps, free, remainder)
        else:
            # A $1.01 participation floor preserves telemetry after external
            # normalization. This fixed safety
            # cost is separate from the learning reserve, which is zero on day90.
            for cid in free:
                alloc[cid] = min(self.TELEMETRY_DOLLARS / self.daily_budget, caps[cid], remainder / max(1, len(free)))
            remainder = max(0.0, 1.0 - math.fsum(alloc.values()))
            candidates = [cid for cid in low_exposure if cid in free]
            weights = {cid: max(0.0, 1 - stats[cid]["lifetime_spend"] / 100)
                       + .5 * max(0.0, 1 - stats[cid]["effective_clicks"] / 120) for cid in candidates}
            reserve = min(remainder, exploration_fraction)
            exploration_assigned = self._spread(alloc, caps, candidates, reserve, weights)
            remainder = max(0.0, 1.0 - math.fsum(alloc.values()))
            ranked = sorted(free, key=lambda cid: (-scores[cid], self._tie(day, cid)))
            for cid in ranked:
                addition = min(remainder, max(0.0, caps[cid] - alloc[cid]))
                alloc[cid] += addition
                remainder = max(0.0, remainder - addition)

        # Correct roundoff without renormalizing exact buyer fixed shares.
        residual = 1.0 - math.fsum(alloc.values())
        if abs(residual) > 1e-15:
            for cid in free:
                if 0 <= alloc[cid] + residual <= caps[cid] + 1e-12:
                    alloc[cid] += residual
                    break
        for cid in self.ids:
            reason = "buyer_fixed" if cid in self.fixed else "buyer_blocked" if cid in self.blocked else "uniform_no_spend" if fallback else "low_exposure_reserve_and_score" if cid in low_exposure and exploration_assigned else "revenue_score_with_limits"
            details[cid].update({"share": alloc[cid], "dollars": alloc[cid] * self.daily_budget, "reason": reason})
        self.last_explanation = {
            "day": day, "daily_budget": self.daily_budget,
            "allocated_dollars": math.fsum(alloc.values()) * self.daily_budget,
            "hard_max_share": self.max_share, "mode": "uniform_fallback" if fallback else "learned",
            "used_history_rows": len(rows), **diagnostics,
            "exploration_fraction_target": exploration_fraction,
            "exploration_fraction_assigned": exploration_assigned,
            "inferred_capacity_limits_relaxed": relaxed,
            "creatives": details,
        }
        return alloc

    def explain(self):
        """Return a detached explanation of the latest decision, or None."""
        return copy.deepcopy(self.last_explanation)
