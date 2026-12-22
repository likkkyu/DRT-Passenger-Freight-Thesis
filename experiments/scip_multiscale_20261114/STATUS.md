# Multiscale SCIP comparison status (2026-11-14)

## Completed

- Rejected the archived Gurobi subset as a formal comparison because it forced
  every request to be served and did not implement the current hard four-order
  dispatch rule or unified objective/audit.
- Frozen one historical DRL checkpoint for each of N25/N50/N100/N200, including
  hashes, training epoch, training seed, normalization profile and checkpoint
  cleanliness metadata.
- Generalized the selective SCIP formulation to an explicit hard minimum of four
  completed requests on every dispatched trip.
- Added an explicit SCIP feasibility tolerance.  The formal candidate value is
  `1e-4` hours, equal to the independent route audit (0.36 seconds).
- Passed 7/7 tiny exhaustive-oracle cases.  SCIP/objective errors were below
  `1.5e-13`; tensor objective and raw-cost replay also passed.
- Passed three dedicated hard4 N4 exact-oracle cases (5,048 feasible route
  permutations checked in total): all four serviceable, one request impossible,
  and mixed passenger/cargo.  SCIP matched the exact optimum with zero objective
  error and correctly selected all-reject when four feasible completions did not
  exist.
- Passed one development case per scale under a common hard4 audit.

| N | DRL completed | insertion/SCIP completed | DRL CPU s | insertion s | SCIP build s | SCIP model variables | constraints |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 25 | 22 | 23 | 4.74 | 1.11 | 1.56 | 8,451 | 46,621 |
| 50 | 48 | 50 | 15.75 | 12.12 | 6.01 | 33,151 | 186,979 |
| 100 | 93 | 96 | 71.23 | 107.23 | 24.15 | 131,301 | 748,955 |
| 200 | 198 | 200 | 270.01 | 436.96 | 36.22 | 522,601 | 2,997,927 |

These are development observations only, not paper estimates.

## Solver-budget diagnostic

With a 30-second, one-thread SCIP solve budget, no scale improved the deterministic
strict-insertion incumbent.  N25/N50/N100 obtained finite but weak lower bounds;
N200 completed zero nodes and retained an infinite gap.  Therefore:

- a time-limit result must be labelled an incumbent, never an optimum;
- short-budget N200 is primarily a scalability/failure-to-certify observation;
- warm-start construction, MILP build, solve and final audit must be timed
  separately;
- inference speed should be measured on the intended DRL hardware, with hardware
  disclosed, rather than compared to the current local CPU diagnostic.

A separate N200 development run with a 300-second limit completed presolve and
reached one branch-and-bound node.  It produced a finite lower bound but retained
a 1919.46% gap, used about 10 GB memory, and did not improve the warm start.  A
formal N200 process should therefore reserve at least 12 GB memory.  The 300-second
cutoff is sufficient to expose MIP scaling behavior, not to establish near-optimality.

## Checkpoint limitation

The four checkpoints are historical frozen policies, not four models from one
new controlled training campaign.  N25/N50 have `business_clean=true`; N100/N200
have `business_clean=false`.  All predate cost-semantics version 4.  They may be
evaluated under the common v4 scorer, but the paper must disclose this and must
not describe evaluation seeds as independent training replicates.

## Formal runner readiness

- `freeze_and_generate.py` freezes 59 source hashes and four checkpoint hashes
  before generating data; it refuses to run without `--approved`.
- `evaluate_drl.py` and `evaluate_scip.py` passed an end-to-end N25 smoke test.
- Every output is checked by route audit, independent route engine, scalar cost,
  and tensor cost replay.
- `analyze_results.py` passed a paired-analysis smoke test and reports service,
  objective, timing, solver status/gap, warm-start improvement, and deterministic
  paired bootstrap intervals.

## Not yet completed

- The formal, previously unseen common test sets have not been generated.
- Formal sample counts and SCIP wall-clock budgets await user approval.
- No formal multiscale DRL-versus-SCIP table has been produced.
- No claim that DRL outperforms SCIP is currently supported.

