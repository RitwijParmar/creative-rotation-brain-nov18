# What the experiment establishes

The objective is finalized revenue over a nonrenewing 30-day horizon, with a
$2,000 daily allocation. Revenue/spend is a learning rate, but undelivered
allocation expires: this is why observed delivery ceilings affect allocation.
Margins, profit and customer lifetime value are unknown.

The exports describe one observational allocation trajectory. Buyer selections,
changing spend and creative age confound response estimates. Without randomized
logging probabilities or counterfactual delivery, a historical replay cannot
identify the revenue of another policy. The forward simulator supplies a
controlled **conditional** experiment, not evidence of actual buyer outperformance.

`calibrate.py` uses the later export as retrospective labels to fit CPM, recent
CTR/CVR, order values, weekday factors and repeated-binding delivery ceilings.
It fits through day 45 and forecasts 46–60 at actual budgets as a response-model
check; it does not feed target clicks or purchases into predictions. Training
labels were obtained retrospectively, so this is not an as-of policy backtest.
Aggregate revenue error is +7.38%, while creative-level WAPE is 22.81%; important
errors remain even where the aggregate cancels. `evidence/calibration_holdout.json`
contains every creative residual.

`sim_config.json` contains the fitted truth and explicit unidentifiable
assumptions: unobserved capacity, congestion, exposure fatigue, latent quality,
order-value dispersion, delay, historical revision repair and scenario changes.
Unknown creative quality has no labels; it is sampled around pooled assumptions.
The calibrated congestion curve and per-impression fatigue are extrapolations,
not causal effects measured from the CSVs. Stress worlds remove/increase fatigue,
tighten capacity, slow/remove reporting delay, introduce a reporting outage or a
real collapse, lower cold quality and change conversion rankings halfway through.
The separately labeled exploratory curvature experiment in `checks/curvature.py`
tests 0, .10, .40 and .80 on paired seeds 1001–1030. It reparameterizes CPM to
preserve expected impressions at each creative's recent median-spend anchor,
rather than merely lowering the whole revenue surface. Only one response point,
not every historical observation or its derivative, is preserved; cold creatives
use an unsupported pooled anchor. All other world assumptions remain shared.
The policy loses $18,227 versus uniform at .80, interval [−$21,003,−$15,138].
This is an actionable model-risk failure, even though B2 performs worse.
Keep buyer control and use shadow mode until randomized spend-step experiments
identify saturation. The exploratory failure was not used to tune policy defaults.

All deployable policies receive the same as-of initial snapshot in each world;
the calibrated world's day 61 input exactly equals `daily_reported.csv`. Recent
rows mature in later calls. The older observed reporting anomaly is assumed to
repair over three mornings; its true repair trajectory is not identified. Future
conversions have sampled values and reporting delays, while scoring uses their
final values, including purchases attributed to days 89–90 that report later.
Allocation below $1 does not deliver and is recorded as zero. Unspent allocation
is never redistributed or carried over.

B1 is exactly uniform. B2 uses the trailing seven calendar days' revenue/spend;
fewer than 2,000 impressions or zero spend uses the pooled trailing population
rate. Ties are lexicographic; top 5 split 75%, remaining 45 split 25%. It is a proxy,
not a measured human policy. Both see revisions and the same observation delays.

The clairvoyant alone sees hidden rates, delivery limits and the current market
factor. It greedily allocates $5 units by concave expected marginal revenue.
It does not know future conversion noise and is **not** a proven horizon optimum:
spending today changes future fatigue. The guarded comparator has the policy's
15% concentration bound. The reported gap ratio uses the unguarded comparator;
it can exceed one, and it is undefined/unstable when estimated oracle headroom
crosses zero. The known-capacity fixture verifies why an all-on-best oracle would
be wrong when delivery saturates.

Seeds are paired across policies. Separate hash-keyed streams for each seed,
day, creative and random channel avoid a policy's extra draw shifting another
creative's randomness. The 95% percentile intervals resample **whole seed pairs**
2,000 times. Ratio intervals jointly resample numerator/denominator seed tuples.
These intervals describe Monte Carlo variability in this family, including the
specified latent draws. They exclude model misspecification, observational
confounding, uncertain response-curve identification and real-account effects.
Scenario comparisons and many ablations are descriptive, not multiplicity-adjusted
confirmatory inference. Individual creative/day outcomes are not independent
replications. No final seeds are removed because of their outcomes.

Historical launch checks provide separate falsification evidence. Eighteen
maturity-filtered pseudo-cold launches give pooled MAE 1.39346, format 1.34226,
hook 1.30881, with both paired improvements' intervals crossing zero. The pooled
forecast is $5,961 versus $4,571 realized, warning of optimistic transfer.
The competitor diagnostic's 15 launches yield actual-minus-placebo contrast
−.05974 revenue/allocated dollar, week-bootstrap 95% interval [−.36970,+.23759].
Only six overlapping week blocks exist and other launches contaminate windows.
Neither result establishes no effect. Neither justifies a deployed metadata or
competitor signal here; no future competitor feed is available in the protocol.

The shipped policy is a bounded heuristic, not a correctly specified Bayesian
posterior. It does not detect or magically repair every reporting outage. Its
maturity curve comes from one export pair; the raw-rate and mature-only ablations
test dependence on that assumption. The explicit buyer override API and detached
explanations are small programmatic affordances, not a production UI/control plane.
