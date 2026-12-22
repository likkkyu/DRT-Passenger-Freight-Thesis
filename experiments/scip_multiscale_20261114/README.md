# Frozen DRL versus SCIP: multiscale protocol

This directory contains an isolated, staged comparison for N25/N50/N100/N200.
It does **not** reuse the old Gurobi subset as publication evidence.

Rules:

1. One historical DRL checkpoint per size is frozen before generating formal data.
2. DRL and SCIP receive the same instance and normalization profile.
3. Every dispatched trip must complete at least four requests; unfinished pickups
   and all other physical violations invalidate the result.
4. SCIP receives the same deterministic strict-insertion warm start.  The warm
   start, model build, solve and independent audit times are reported separately.
5. A time-limit incumbent is not called optimal.  Status, primal bound, dual
   bound and gap are retained.
6. Development instances are separate from the future formal test set.

Run the bounded development preflight with `python run_preflight.py`.  Formal
sample counts and solver budgets are intentionally not selected until the build
and solve scaling evidence has been reviewed.

