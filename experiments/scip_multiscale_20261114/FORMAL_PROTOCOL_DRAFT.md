# Formal protocol draft — requires budget lock before data generation

Recommended defensible design:

- 30 previously unseen instances at each of N25/N50/N100/N200.
- The checkpoint registry and all source hashes are frozen before generation.
- One deterministic instance seed stream; every method sees exactly the same
  instance at each paired index.
- DRL greedy decoding, strict insertion warm start, and SCIP with one CPU thread.
- SCIP receives the insertion solution only; it never receives the DRL result.
- Candidate solver limit: 300 seconds per instance for every size.  This fixed
  limit makes scaling comparisons interpretable.  A separate 30-second anytime
  checkpoint may be retained from the SCIP log where available.
- Report DRL inference, insertion construction, MILP build, MILP solve and audit
  separately.  Also report an end-to-end SCIP pipeline time.
- Primary outcomes: completed-request rate, common v4 objective, raw cost
  components, hard-valid fraction, and runtime.
- Solver outcomes: status, incumbent, dual bound, relative gap, node count, and
  improvement over the insertion start.  Infinite gaps remain visible.
- Paired instance-level differences and 95% bootstrap confidence intervals are
  reported within each N.  Instances are the experimental units; evaluation
  seeds are not training replicates.
- No instance is removed after outcomes are observed.  Any audit failure stops
  the run and preserves evidence.

Estimated one-thread CPU time is roughly 14–18 hours for 120 instances, dominated
by N200 insertion and the 300-second SCIP limit.  Independent instances can be
parallelized across CPU cores while each SCIP process remains single-threaded.
GPU is useful only for DRL evaluation, not for SCIP.  Each parallel N200 SCIP
process should reserve at least 12 GB RAM; do not start multiple N200 shards on a
host without the corresponding aggregate memory.

