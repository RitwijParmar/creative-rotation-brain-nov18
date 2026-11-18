# Creative Rotation Brain

### Running this private checkout

Run `python3 -m unittest tests.test_policy test_protocol_external` for the standalone policy tests. To reproduce the full assessment benchmark and test suite below, copy the four original CSVs from the submitted kit’s `data/` directory into a local `data/` directory here. Git ignores those inputs. The benchmark results from the submission are in [docs/results.md](docs/results.md).

Built the runnable policy first to optimize revenue over the remaining 30 days.
`policy.py` uses only supplied as-of history: recent delivery, shrunk revenue/click,
maturity exposure, declining cold exploration, delivery limits and a 15% ceiling.
It supplies explanations and buyer overrides; retries/revisions recompute from
the snapshot. It reads no files or simulator truth.

Python 3.11+; standard library only. From the repository root:

```sh
uv run python evaluate.py --ablations
uv run python -m unittest discover -v
```

The first command reproduces `evidence/headline.json`: 100 paired seeds,
2,000 bootstrap draws. Mean 30-day revenue: ours $109,794, uniform $83,206,
B2 $99,676. Paired gains: $26,587 [95% CI $23,504–$29,905] and $10,118
[$9,352–$10,901]. Spend: $58,271/$60,000. The myopic clairvoyant earns $125,485;
normalized gap .629 [.602,.655], not a fraction of proven horizon-optimal lift.

**A material failure:** exploratory anchored curvature .40 gives −$2,045 versus
uniform [−$5,956,+$2,472]; .80 gives **−$18,227 [−$21,003,−$15,138]**. The policy
still beats B2, but concentrating spend can be wrong. Defaults were not retuned.
**Buyer decision: retain control and run this policy in shadow mode until
randomized spend-step experiments establish saturation; do not enable unattended
allocation.** The override API can force a uniform split.

Intervals describe conditional simulation uncertainty, excluding model error and
real-account causal uncertainty. B2 is a proxy, not a measured human buyer.
Calibration aggregate revenue error is +7.4%, creative-level WAPE 22.8%; maturity
correction's incremental benefit is inconclusive. Ten preregistered worlds,
ablations, the curvature experiment and commands are in `docs/results.md` and
`docs/methodology.md`; raw outcomes and hashes are retained.
The advantage over B2 is inconclusive under rapid fatigue and ranking changes.
Disabling maturity correction improves two stress cases; it remains a fragile assumption.

Skipped dashboard, metadata/text transfer, competitor action and causal replay.
Launch-forward metadata and competitor-placebo intervals cross zero; the pooled
cold forecast is optimistic. Those findings support restraint, not no-effect claims.

All 30 tests include independent entry-point QA and known-answer baseline/oracle
fixtures. A critic found the normalized $1 delivery bug; the $1.01 fix has a
regression. All implementation/review is AI work; roles are in `CONTRIBUTIONS.md`.

With one more day: identify spend-response/reporting uncertainty, then test
curve-aware conservative allocation on new seeds/worlds before real spend.
