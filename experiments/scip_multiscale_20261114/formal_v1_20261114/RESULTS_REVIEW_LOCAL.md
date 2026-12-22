# Formal local DRL–SCIP results review

Date: 2026-11-15 (Asia/Shanghai)

## Scope and integrity

- N25, N50 and N100 are complete: 30 new paired instances per size.
- N200 was frozen in the same protocol but was not run on the 16 GB local host.
- Independent experimental unit: one generated instance; `n=30` per size.
- All 90 DRL plans and all 90 SCIP incumbents passed the hard-constraint audit,
  independent route engine, scalar cost replay and tensor cost replay.
- No missing or duplicated instances and no outcome-based exclusions.
- All 90 SCIP runs reached the 300-second time limit; none proved optimal.
- SCIP improved the deterministic insertion warm start on 0/90 instances.  Thus
  the reported SCIP incumbent quality is exactly the insertion quality.
- Four scenario hashes and four checkpoint hashes remain unchanged.  The only
  post-freeze source drift is `analyze_results.py`, changed after execution to
  restrict analysis to the three locally completed sizes and add timing/cost
  fields.  Evaluation and solver sources did not drift.

Paired uncertainty uses 10,000 deterministic instance-level bootstrap resamples.
Intervals describe performance of the frozen checkpoints on this instance
distribution; they are not training-seed uncertainty.

## Main results

Lower objective is better.  Service differences and confidence intervals are
DRL minus SCIP, in percentage points.

| N | DRL service | SCIP service | paired service difference (95% CI) | DRL objective | SCIP objective | paired objective difference (95% CI) |
|---:|---:|---:|---:|---:|---:|---:|
| 25 | 92.13% | 96.27% | -4.13 [-6.13, -2.00] | 1134.22 | 539.64 | +594.58 [307.14, 882.03] |
| 50 | 95.73% | 97.67% | -1.93 [-3.20, -0.67] | 1230.68 | 673.83 | +556.85 [211.89, 920.94] |
| 100 | 93.07% | 99.27% | -6.20 [-7.57, -4.93] | 3990.66 | 424.63 | +3566.02 [2856.84, 4294.32] |

SCIP/insertion had the lower objective on 24/30, 23/30 and 29/30 instances for
N25, N50 and N100, respectively.  The main objective difference is driven by
rejection penalties, consistent with the service-rate differences.

## Runtime and scalability

All methods ran sequentially on the same Apple M2 CPU.  SCIP pipeline time
includes insertion construction, MILP build and the fixed 300-second solve.

| N | DRL inference | insertion only | SCIP pipeline | insertion / DRL | SCIP pipeline / DRL |
|---:|---:|---:|---:|---:|---:|
| 25 | 1.42 s | 0.36 s | 300.89 s | 0.26x | 211.98x |
| 50 | 4.68 s | 3.35 s | 305.39 s | 0.72x | 65.28x |
| 100 | 18.65 s | 36.06 s | 344.75 s | 1.93x | 18.49x |

DRL is not faster than insertion at N25 or N50.  It becomes 1.93 times faster
than insertion at N100 and is much faster than the full time-limited SCIP
pipeline at every size.  The latter ratio is partly determined by the fixed
solver cutoff and must not be presented as an intrinsic hardware-independent
speedup.

## Solver interpretation

- Median SCIP relative gaps (raw fractions) were 626.31, 1160.26 and 963.21
  for N25, N50 and N100.  These are extremely weak certificates.
- Median node counts were 1657, 3 and 1, showing rapid deterioration of the
  branch-and-bound search as N grows.
- The experiment supports a scalability claim: the neural constructor returns
  hard-feasible plans quickly while the MILP cannot certify or improve the warm
  start within 300 seconds.
- It does **not** support a solution-quality superiority claim for DRL.  The
  strong insertion baseline currently has better service and objective values.

## Defensible manuscript claim

Under the hard four-order dispatch rule, the frozen neural constructor produced
audited feasible solutions with inference time scaling from 1.42 seconds at N25
to 18.65 seconds at N100.  A one-thread SCIP formulation initialized by a strict
insertion solution failed to improve its incumbent or prove optimality within
300 seconds on any tested instance.  The insertion/SCIP incumbents nevertheless
achieved higher service rates and lower objective values, revealing a clear
quality–time trade-off rather than unconditional neural dominance.

## Remaining work

- Run the already frozen N200 data on a high-memory CPU host.
- If the paper claims robustness to training randomness, train/evaluate multiple
  independent seeds per size; the present inference comparison is conditional on
  one frozen checkpoint per size.
- Integrate these results only after deciding whether the paper narrative is the
  honest quality–time trade-off or whether the neural method will be improved and
  retrained before submission.
