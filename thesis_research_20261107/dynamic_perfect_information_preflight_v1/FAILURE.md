# Terminated at the frozen per-instance timeout

- Status: failed development run; no scientific result
- Exit: 130 (SIGINT issued at the frozen 10-minute per-instance cap)
- Completed instances: 0
- Failure location: `threshold_model.enumerate_small`, first N=8 instance
- Cause: the generic DFS enumerates complete routes for every partial order
  subset from four through eight orders.  Its search tree is much larger than
  the earlier local benchmark that permuted at most eight route nodes.
- Retry policy: this v1 method will not be rerun.  A separately frozen v2 may
  replace full optimization with an absolute-ceiling certificate: a fully
  audited plan serving all eight orders proves completion optimality because
  eight is the trivial global upper bound.

The directory retains the generated cases, protocol, and source snapshot.
