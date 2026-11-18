# Agent contributions and review record

The human authorized this work. They did **not** execute Git, implement code,
perform review or submit. Git author metadata is not evidence of human coding.
All implementation and review described below is AI work.

| Role | Contribution | Review boundary |
|---|---|---|
| Supervising Codex agent on the Mac | Executed host Git commands, launched additional local recorded agents, relayed their findings, and owns official submission/receipt verification | Host actions are attributed to this agent, not the human |
| Implementation coordinator, this Codex session | Read the brief, audited exports, wrote append-only preregistration, calibration, simulator, baselines, evaluation, evaluation tests, integration and documentation | Read builder/QA/check scripts before acceptance; ran reproduction and reviewed evidence |
| Recorded builder, `/root/builder` | Authored `policy.py`, `tests/test_policy.py`, `docs/policy.md`; fixed the normalization bug | Owned only those three files; no simulator inputs or Git writes |
| Recorded read-only critic, `/root/critic` | Independently found older story reporting revisions, challenged calibration and intervals, reviewed policy/simulator/tests, ran adversarial checks | No files modified; AI review, not human validation |
| Independent public-entry QA agent | Authored `test_protocol_external.py` | Four synthetic lifecycle/numeric/import-isolation checks; coordinator read the full file |
| Independent evaluation reviewer, relayed by supervisor | Supplied exact day-61 B2 and solvable capacity/oracle fixtures, checked unseen-final invariance, authored the authorized isolated experiment `checks/curvature.py` | Coordinator encoded/ran fixtures and read/verified the curvature script, output and current hashes; did not independently rerun the full curvature grid |
| Cold-start reviewer | Authored `checks/cold_priors.py`, chronological maturity-filtered launch checks | Coordinator read/reran it; sparse and shared-history uncertainty explicitly retained |
| Competitor analyst | Authored `checks/competitor_placebo.py`, fixed-roster launch/placebo diagnostic | Coordinator read/reran it; overlapping windows and six week blocks limit inference |

The supervising agent created preregistration commit `50a57db` at 11:45:37
Eastern, before implementation and the 12:11 checkpoint. The inaccurate 11:48
initial heading and intervening sandbox blocker remain intact in `PREREG.md`,
followed by timestamped corrections. No work was performed while paused; the
pause attempt failed and the panel confirmed the recorded clock was running.
Later host milestone commits are visible in the Git sequence.

Actionable review resolutions:

- **Strict delivery threshold:** a $1 floor normalized to less than $1 on
  199/900 independently tested seed-days. Builder changed floor/probe to $1.01;
  its regression failed before the fix and passes after. Critic rerun: 0/900
  lost probes. Simulator retains the strict protocol threshold.
- **Calibration accuracy:** added creative-level residuals and 22.81% revenue
  WAPE alongside 7.38% aggregate error, exposing cancellation rather than
  presenting aggregate fit alone.
- **Baseline/oracle fairness:** committed the independent B2 golden/1999–2000
  impression threshold fixture and the capacity fixture with known outcomes
  B1=$2,120, myopic oracle=$2,600, all-on-top=$300. Identical-policy paired runs
  have exactly zero differences.
- **Runtime independence:** public QA imports in an isolated process while
  denying project data reads and sockets; policy still runs. Full recomputation
  consumes revisions and handles retries/skips without accumulating history twice.
- **Simulator truth:** moved material latent/scenario parameters into
  `sim_config.json`; calibration preserves configured unserved CTR. Exact
  before/after comparison covered 60 full runs and 1,800 decisions in ten worlds.
- **Unsupported signals:** historical cold-prior improvement and competitor
  placebo intervals cross zero. Kept pooled cold priors and omitted competitor
  action; neither omission proves the feature has no effect.
- **Curvature failure:** the evaluation reviewer challenged the shared .10
  response curvature. Its anchored exploratory sweep preserves historical
  delivery at a reference spend point. At .80 the unchanged policy loses
  $18,227 versus uniform, 95% interval [−$21,003,−$15,138], while beating B2.
  This reverses the deployment recommendation: retain buyer control and use
  shadow mode until spend-response experiments establish saturation. No policy
  tuning or deletion of unfavorable seeds/worlds followed the failure.
- **Evidence integrity:** final evaluation uses the preregistered fixed seed
  sets and records runtime source/config hashes. Superseded large development
  outputs are removed from the final checkout; their executions remain recorded.

The official kit's collection preview matched local Codex sessions. No external
share links, email, GitHub publication or earlier assessment materials were used.
The coordinator does not claim submission merely from preparing this repository;
the supervising agent must run the official kit and verify its receipt.
