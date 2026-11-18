# Policy mechanics and limits

`Policy(creatives, daily_budget, seed)` consumes only the current `history`
argument. It reads no data files or simulator configuration and imports no
simulator. Constructor flags `use_maturity`, `use_recency`, `use_exploration`
and `use_capacity` default to true. `mature_only=True` excludes conversion
observations younger than eight days, but still uses current click delivery.

For each creative, the score is shrunk revenue/click times recent clicks/spend.
The conversion component uses a 14-day half life and maturity-adjusted click
exposure: ages 1–7 use .40,.60,.75,.82,.88,.94,.98 completeness, older rows 1.
Age means `decision_day - row_day`. Shrinkage adds 100 pooled clicks; the
click-delivery component uses seven recent days and adds $50 of pooled exposure.
This separates immediately observed clicks from delayed reported revenue.
These are bounded heuristics, not a correctly specified Bayesian posterior.
The constants are assumptions screened from one snapshot pair, not ground truth.

An early 12% reserve targets creatives with <$100 lifetime spend or <120
weighted maturity-adjusted clicks, weighted toward least exposed. It declines
linearly to zero on day 90. A $1.01 participation floor remains for telemetry;
this costs up to $50.50/day even at the horizon. The extra cent keeps probes
above the strict $1 delivery threshold after external floating-point share
normalization. Remaining allocation is greedy
by estimated revenue per delivered dollar, capped at 15% per creative. Ties use
seed/day/ID hashes; retries do not consume RNG state.

Only three or more materially binding rows in the preceding fortnight suggest
a delivery limit: 1.1 times median delivered spend. A single high spend is never
treated as capacity. Repeated complete non-delivery is limited to a $1.01 probe.
If inferred limits cannot absorb the budget they relax,
with a diagnostic, while the hard concentration bound remains. These limits
can still be wrong when delivery varies with calendar or allocation.

Every request rebuilds statistics from the supplied snapshot, so corrected rows
are consumed and skipped/repeated days do not corrupt state. Exact duplicates
are counted once; conflicting duplicate keys are discarded entirely. Unknown,
future, malformed, negative and nonfinite rows are ignored and counted in
`explain()`. No usable spend produces a uniform allocation.
Fractional counts and fields above one trillion are rejected as corrupt input;
the numeric ceiling is a broad guard against overflow, not a business estimate.

`set_overrides(fixed_shares={id: fraction}, blocked={ids})` atomically replaces
buyer instructions. Fixed fractions are exact and may override inferred
capacity, but never the hard cap. Unknown IDs, conflicting or infeasible
instructions raise `ValueError`, preserving the previous valid instructions.
Call `set_overrides()` to clear them. `explain()` returns detached per-creative
scores, dollars, reasons, capacity estimates and rejected-row diagnostics.
This is a programmatic buyer interface, not a dashboard or production control
plane. Metadata and competitor text have no influence on allocations.

To hold uniform allocation under buyer control, set every known creative's fixed
share to `1 / len(creatives)` using `set_overrides(fixed_shares=...)`. Call
`set_overrides()` to release those instructions. The exploratory steep-curvature
loss means this candidate should run in shadow mode until spend-response is
identified, rather than control real budget unattended. The evaluation policy
defaults remain unchanged after that failure.
