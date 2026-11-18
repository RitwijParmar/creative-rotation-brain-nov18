# Pre-registration (append only)

## 2026-11-18 11:48 America/New_York — initial plan, before implementation

Clock verified through the panel: recording and running; started approximately
11:41, ends approximately 15:41. This entry and its audit are committed before
the 12:11 first checkpoint. Only this assessment's files were used.

### (a) Objective

Maximize expected total **revenue over days 61–90**, under $2,000 of daily
allocation that expires each day. This matches the panel's scoring answer.
Revenue per allocated dollar is the decision quantity: undelivered budget is
lost, so revenue/spend alone is insufficient. We do not claim profit without
margins or customer lifetime values. The horizon does not renew, so exploration
should decline as opportunities to learn and exploit disappear.

### (b) Observations, not causal claims

Reproduce with `python3 analyze.py`; committed printout: `evidence/audit.json`.

1. 1,784 unique day/creative rows, 40 served and 10 unserved creatives.
2. Delivery fields are identical across exports. Revenue rises from
   $195,631.86 to $205,057.68; purchases from 3,274 to 3,434. There are 167
   revised revenue rows and 75 revised purchase rows. The later export is a
   retrospective diagnostic/label, never a replacement for runtime history.
3. Recent revenue completeness (reported/final), for decision-day ages 1–7,
   is .372, .590, .745, .817, .882, .935, .977. Only one snapshot pair exists:
   this is a proposed maturity curve, not an identified universal delay law.
4. Revisions are not only a short delay: days 47,48,49 have aggregate revenue
   completeness .483,.516,.509, whereas days 50–53 have no revisions. The
   independent critic found all 21 affected older rows are story format, with
   reported revenue approximately a tenth of final. A monotone delay correction
   cannot explain this. We will stress reporting faults rather than equate a
   low reported rate with creative failure.
5. All 40 served creatives have lower last-seven-day CTR than first-seven-day
   CTR; median ratio .794. This is consistent with fatigue, but calendar,
   selection and spend changes confound it. Use recency; do not infer a precise
   causal fatigue coefficient from this alone.
6. 57 rows underdeliver; total spend/budget=.9722, or $3,334.58 unspent.
   CR030 alone accounts for 36 such rows. Linear budget scaling is unsafe.
7. Exploratory creative-held-out, shrunk group prediction of log lifetime ROAS:
   global MAE=.3710; format=.3261 (12.1% reduction), hook=.3569 (3.8%), exact
   primary text=.3781 (-1.9%). This uses retrospective lifetime labels and is
   only a screen. It does not establish that metadata predicts future cold
   starts. We will initially use a pooled cold prior, and omit text modeling.
8. There are only 22 competitor launches and no future competitor input in the
   protocol (panel confirmed). Historical associations cannot establish a
   deployable causal signal. We will document a small diagnostic/placebo check,
   but will not ship a live competitor feature on this evidence.

### (c) Build order and scope

1. Runnable, dependency-light `policy.py`, consuming only init metadata and the
   supplied as-of history. Recency-weighted, shrunk revenue estimates account
   for immature reporting; allocate across promising creatives with explicit
   cold exploration that tapers over the finite horizon. No simulator imports,
   simulator config reads, final-export reads, network or cross-run files.
2. Budget safety: valid finite normalized shares, concentration limit, cautious
   handling of observed delivery limits, malformed/missing/future/conflicting
   rows, skipped days and deterministic repeated requests. Add compact reasons
   and an optional explicit buyer override API; no dashboard.
3. A separate stochastic simulator with fitted parameters in an inspectable
   JSON config, explicit delivery caps, fatigue, conversion noise and delayed
   reporting. Provide B1 exactly uniform and B2 exactly as specified. A separate
   privileged clairvoyant uses the config; the policy never does. Fit only
   development data; run forward 61–90 from as-of histories, not a causal replay.
4. Paired multi-seed evaluation with 95% intervals on seed-level revenue
   differences versus both baselines, and (ours−B1)/(clairvoyant−B1). Use separate
   development and final seed sets. Report actual spend and oracle headroom.
   Add independent stress families (no delay, longer delay/reporting faults,
   altered fatigue/capacity and poor cold creatives) and component ablations.
5. Recorded read-only AI critic reviews design, implementation and tests. Parent
   reads every landed file, resolves actionable findings, runs protocol and
   targeted robustness tests, writes <=400-word README, then official submission
   with verified receipt. Make coherent commits throughout.

Time guide: first 30m audit/preregister; next 60m runnable policy/tests;
next 90m simulator/evidence; final 60m falsification, review and submission.
Cut UI, embeddings/LLMs, a learned competitor response, causal historical
off-policy evaluation, complex state persistence and production deployment.

### (d) Results that change the plan

- **Reporting correction:** compare raw, maturity-aware and mature-only variants;
  include a no-delay world and a real performance collapse that resembles a
  reporting outage. If correction consistently hurts, remove or weaken it and
  report the failed assumption. Do not hardcode anomalous dates or IDs.
- **Recency/exploration:** compare no-decay/no-exploration ablations and stress
  stationary, rapid-fatigue and all-cold-poor worlds. A persistent negative
  paired interval vs B2 means we cannot claim superiority and should simplify
  or append a reasoned change. No selecting final seeds after results.
- **Safety:** any negative/nonfinite allocation, overspend, cap violation or
  non-repeatable identical call blocks shipping until fixed. If a capacity rule
  strands budget, relax only the inferred limit while retaining hard bounds.
- **Metadata/competition:** do not promote an exploratory association to a
  feature without a blocked/held-out benefit over the pooled prior or placebo.
  The default is omission; omission is an explicit scope choice.
- **Simulator:** check fitted predictions against held-out days and perturb
  assumptions separately. If fit error is large or oracle headroom is small,
  widen/revise the world and label results as conditional, not real lift.
  A simulated win is never evidence of causal real-account improvement.
- **Oracle/evaluation:** pairing must compare the same scenario and seed with
  independent random streams by day/creative, not a single mutable RNG consumed
  differently by each policy. If the oracle is not a proven optimum, call it a
  clairvoyant comparator and state that limitation. Do not hide negative tests.

### Collaboration / ownership

The user authorized AI completion. The parent Codex agent owns audit,
pre-registration, integration, evaluation and final verification. A separately
recorded Codex critic is read-only. After this commit, a recorded Codex builder
will implement a bounded policy task in this same folder. Their model outputs
are AI contributions, not independent human review. Exact contributions and
review resolutions will be recorded before submission. No worktrees, previous
assessment material or external publication.


## 2026-11-18T11:44:50.596946-05:00 — blocked commit correction

The initial entry above describes an intended early commit; that commit did NOT succeed. `git add PREREG.md analyze.py evidence/audit.json` failed before staging with `fatal: Unable to create .../.git/index.lock: Operation not permitted`. This Codex session explicitly has read-only access to this repository’s `.git` directory. No policy or simulator implementation has started, no builder has been launched, and nothing has been submitted. The read-only AI critic completed its initial review. Stopping exercise work and attempting the official pause command pending a writable Git permission profile.


## 2026-11-18T11:46:20.346284-05:00 — verified host commit and resume

User performed the exact preregistration/audit host Git commit, verified locally as `50a57db214920c666d832394645ef4b49f7d04c8`, committed 2026-11-18 11:45:37 Eastern, before implementation and before the 12:11 deadline. The original initial heading saying 11:48 was inaccurate; it remains intact because this file is append-only. The pause attempt failed to reach the server; the panel now confirms recording/running with 3h55m remaining. Git writes and official kit network submission are handled host dependencies: the user will perform requested commits and submit if sandbox access fails. Proceeding without pausing; no earlier assessment is consulted.


## 2026-11-18T11:49:11.457339-05:00 — authorship clarification

Correction to the preceding host-commit attribution: the human authorized the work but did not execute Git, write code, perform review or submit. The supervising Codex agent executed the Mac host-side Git command that created commit `50a57db`. Future host Git and official kit actions will be attributed to that supervising agent. This parent Codex agent, builder, read-only critic, independent QA agent and evaluation reviewer are all AI agents; their contributions are not human implementation or independent human validation. The final contribution record will preserve this distinction.


## 2026-11-18T11:54:02.664065-05:00 — fixed evaluation plan and review fix

Implementation milestone `b0682f2` is verified. A read-only critic reproduced a strict delivery-boundary bug: nominal $1 shares could normalize below $1. Builder changed the telemetry/probe floor to $1.01 and added a regression that failed before the fix; the simulator threshold remains strict. Development seeds 1–10 were run before this fix and are retained as developmental evidence, not the headline. Defaults were not tuned to those outcomes. The held-out headline is fixed now to seeds 1001–1100, 2,000 paired bootstrap draws, with all five component ablations. Stress evidence will use seeds 1001–1030 in every named world, with the same ablations: calibrated, no_delay, slow_reporting, outage, real_collapse, no_fatigue, rapid_fatigue, tight_capacity, poor_cold, rank_switch. No seeds will be dropped based on outcomes. Later correctness changes require rerunning these same seed sets and recording why. Retain a pooled cold prior and no competitor feature: independent chronological cold tests and launch-week placebo intervals supplied by other recorded AI reviewers overlap zero. Their two scripts, checks/cold_priors.py and checks/competitor_placebo.py, are reserved to those reviewers and will be read and run before acceptance. Conditional simulator intervals exclude calibration error and real-world causal uncertainty; B2 is not an actual human buyer.


## 2026-11-18T12:03:06.333351-05:00 — simulator configuration review

The supervising/evaluation reviewers identified remaining baseline/scenario generating constants in simulator code. Moved latent CTR/order-value dispersion, maturity overrides, capacity/fatigue/cold-quality scales, outage/collapse/ranking dates and multipliers, and initial-revision repair parameters into sim_config.json. Calibration now preserves configured unserved CTR and renders assumptions from config. Values and formulas are unchanged. Compared 60 full before/after runs (10 worlds × 2 seeds × ours/uniform/clairvoyant): every history, allocation and final outcome matched exactly over 1,800 decisions. Refitting regenerates byte-identical config. Final fixed-seed studies are rerunning with final hashes; intermediate large outputs will not remain in the final checkout. Also adding an explicitly exploratory response-curvature sensitivity at flatter/steeper settings, requested by an independent reviewer because all ten preregistered worlds keep congestion=.10. This does not replace any preregistered world or change the policy defaults. Any unfavorable sensitivity will be reported.


## 2026-11-18T12:06:44.245016-05:00 — falsification result and deployment decision

The exploratory anchored curvature grid preserved observed delivery at per-creative reference spend while changing forward saturation. At congestion .40, ours minus uniform is -$2,045, 95% interval [-$5,956,+$2,472]. At .80, ours minus uniform is -$18,227 [-$21,003,-$15,138], with 29/30 losing seeds; ours still beats B2. This rejects a broad robustness/deployment claim for the greedy concentration heuristic. No policy default, seed set or preregistered world is changed in response. The failure remains visible beside the headline in README. Concrete buyer decision: retain control and use shadow recommendations; identify saturation with randomized spend-step experiments before autonomous $2,000/day allocation. The separate evaluation reviewer authored and ran checks/curvature.py; parent read the entire script, checked all input/source hashes against current files, and inspected every comparison and failure count. All four curvature settings completed all 30 paired seeds without run failures; the parent did not independently rerun the full grid.


## 2026-11-18T12:12:34.977844-05:00 — final fixed-seed results

Completed headline seeds1001–1100 and all ten preregistered worlds on seeds1001–1030 with all five ablations and 2,000 paired bootstrap draws. All runtime/config hashes match final files. Exactly matched 1,000 headline and 3,000 stress seed-policy outcome totals before/after config refactor; retained only a compact comparison and final studies. Headline ours−B2=$10,118 [9,352,10,901]; ours−uniform=$26,587 [23,504,29,905]; gap to privileged myopic comparator=.62886 [.60185,.65544]. No established B2 advantage under rapid fatigue (-$287 [-1,168,607]) or rank switch (+$24 [-1,368,1,512]). Maturity correction has inconclusive headline benefit; disabling it improves poor-cold by $626 [95,1,155] and rapid-fatigue by $1,050 [134,2,002]. This is a fragile assumption, not a validated improvement. Keep the benchmark candidate frozen rather than retune on final outcomes. Together with the exploratory steep-curvature loss, evidence supports shadow mode and buyer control, not unattended deployment. All30 tests passed in parent recorded reruns on Python3.11.15 and3.14.5. The supervising Codex agent additionally reported a clean local Git-archive6480081 test and full100seed reproduction in a fresh offline uv environment; this was its verification, not a human or parent-run clean archive.
