# Final results and reproduction

All dollar values below are finalized 30-day revenue. Intervals are conditional paired seed-bootstrap intervals, not real-account confidence bounds. Policy defaults were not retuned after the exploratory failure.

## Headline: seeds 1001–1100

| Policy | Mean revenue | Mean spend |
|---|---:|---:|
| B1 | $83,206 | $60,000 |
| B2 | $99,676 | $56,271 |
| ours | $109,794 | $58,271 |
| clairvoyant | $125,485 | $60,000 |
| clairvoyant_guarded | $124,840 | $60,000 |

Ours minus B1: $26,587 [23,504, 29,905]. Ours minus B2: $10,118 [9,352, 10,901].

Normalized gap to the privileged myopic comparator: .62886, 95% interval [.60185,.65544]. The guarded comparator has the same 15% limit; its mean is only $645 below the unguarded comparator. Thus that ceiling does not explain most of the remaining gap. Hidden quality, sparse/delayed observations and allocation-response assumptions still matter; these are possible contributors, not an additive causal decomposition.

## Exploratory curvature: a deployment failure

Anchored sensitivity, seeds 1001–1030. Historical expected delivery at each reference spend point is preserved; slopes and future fatigue paths change. This was added after preregistration, uses overlapping seeds, and is not a confirmatory held-out test.

| Congestion | Ours minus uniform, 95% interval | Ours minus B2, 95% interval |
|---|---:|---:|
| 0.0 | $41,668 [34,205, 50,073] | $10,196 [8,523, 11,839] |
| 0.1 | $24,918 [19,086, 31,469] | $10,580 [9,307, 11,973] |
| 0.4 | −$2,045 [-5,956, 2,472] | $7,293 [6,330, 8,280] |
| 0.8 | −$18,227 [-21,003, -15,138] | $2,603 [1,402, 3,743] |

**At .80, 29/30 seeds lose to uniform; the mean loss is $18,227.** At .40, 21/30 lose and the interval includes zero. Beating B2 does not make concentration safe. Retain buyer control and run the candidate in shadow mode until randomized spend-step experiments establish saturation. The policy is unchanged, and no unfavorable seeds are dropped. All four curvature settings completed without run failures.

## Ten preregistered worlds: seeds 1001–1030

| World | Ours minus uniform, 95% interval | Ours minus B2, 95% interval |
|---|---:|---:|
| calibrated | $24,918 [19,086, 31,469] | $10,580 [9,307, 11,973] |
| no_delay | $25,364 [19,140, 32,109] | $9,755 [7,949, 11,399] |
| no_fatigue | $49,983 [40,914, 60,614] | $22,632 [20,479, 24,830] |
| outage | $24,420 [18,671, 31,049] | $10,925 [9,594, 12,254] |
| poor_cold | $11,700 [9,992, 13,555] | $7,868 [6,751, 9,081] |
| rank_switch | $6,687 [3,133, 10,898] | $24 [-1,368, 1,512] |
| rapid_fatigue | $3,638 [963, 6,715] | −$287 [-1,168, 607] |
| real_collapse | $20,532 [14,596, 27,053] | $3,996 [2,329, 5,764] |
| slow_reporting | $23,808 [18,269, 30,339] | $12,739 [11,672, 13,831] |
| tight_capacity | $17,016 [11,374, 23,365] | $11,407 [9,812, 12,928] |

Rapid fatigue and ranking changes leave no established advantage versus B2. These worlds share the baseline curvature, so passing them does not repair the separate steep-curvature failure.

## Component ablations in the headline world

Differences below are ablation minus the shipped policy. They are not additive contributions: decisions change later histories.

| Removed/replaced component | Revenue difference, 95% interval |
|---|---:|
| mature_only | −$2,451 [-3,076, -1,822] |
| no_capacity | −$5,091 [-5,573, -4,658] |
| no_exploration | −$4,364 [-5,483, -3,432] |
| no_maturity | −$453 [-981, 47] |
| no_recency | −$3,144 [-3,780, -2,483] |

The incremental maturity-correction interval crosses zero; its advantage is unestablished. It also fails two stress comparisons: disabling maturity adds $626 [$95, $1,155] in poor-cold and $1,050 [$134, $2,002] under rapid fatigue. The curve is a fragile assumption, not a validated improvement. Defaults remain frozen rather than selected again on these final outcomes. The other headline ablations favor retaining recency, early exploration and delivery limits conditionally on this model. The no-exploration variant retains the small telemetry floor; mature-only retains recent delivery signals.

## Reproduce from the repository root

Python 3.11+ and uv; no third-party Python dependencies.

```sh
uv run python evaluate.py --ablations
uv run python evaluate.py --seeds 30 --ablations --worlds calibrated no_delay slow_reporting outage real_collapse no_fatigue rapid_fatigue tight_capacity poor_cold rank_switch --output evidence/stress.json
uv run python checks/curvature.py
uv run python -m unittest discover -v
```

Historical/calibration diagnostics:

```sh
uv run python analyze.py
uv run python calibrate.py
uv run python checks/cold_priors.py > evidence/cold_priors.json
uv run python checks/competitor_placebo.py > evidence/competitor_placebo.json
```

Raw evidence is in `evidence/headline.json`, `evidence/stress.json` and `evidence/curvature.json`, including every seed outcome and current runtime source/config hashes. `evidence/parameter_refactor_check.json` retains the small exact pre/post comparison instead of redundant interim studies. See `docs/methodology.md` for assumptions, calibration error and interval limitations, and `CONTRIBUTIONS.md` for AI roles and review findings.
