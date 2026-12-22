# DRL canonicalization and retraining gate — 2026-11-15

## Material Passport

- Artifact type: reproducibility and implementation audit
- Status: `ANALYZED`; one deterministic replay was reproduced exactly
- Scope: frozen N100 DRL deployment, historical SA/GA alignment, and readiness for a new training campaign
- Out of scope: new training, model-selection changes, claims of optimality, or replacement of archived results
- Data access: local project files only; no external upload and no GPU use

## Decision

Do **not** redesign the neural architecture or alter SCIP merely because the
strict-insertion/SCIP incumbent is better.  The frozen DRL deployment produces
physically valid solutions under the common audit, and one fixed N100 replay is
bit-for-bit identical in actions and numerically identical in objective to the
archived formal result.

The current repository is nevertheless **not ready for GPU retraining**.  A new
training campaign requires a single frozen training/evaluation implementation.
At present:

1. the N100 checkpoint predates cost-semantics v4 and the dispatch-clock fix;
2. hard-four admission, completion protection and depot-noop behavior are
   installed as deployment-time patches rather than recorded training semantics;
3. the mutable root files contain uncommitted, mixed-purpose changes, including
   road-matrix support and post-decode cancellation of underfilled trips;
4. that post-decode cancellation is not equivalent to a learned pre-dispatch
   rejection decision and must not silently define the new training objective.

Thus the required correction is **training/deployment canonicalization**, not a
SCIP-driven change to the neural network.

## Deterministic N100 replay

Command used the existing frozen formal runner, formal plan, checkpoint and
scenario; it evaluated only instance 0 on CPU and wrote only to `/tmp`.

| Check | Reproduced value | Archived value | Result |
|---|---:|---:|---|
| Completed orders | 92 | 92 | exact |
| Rejected orders | 8 | 8 | exact |
| Objective | 4604.192937060566 | 4604.192937060566 | exact |
| Action count | 209 | 209 | exact |
| Action SHA256 | `dd0eaf3115a4eec33155a35073a00ef0f55c44c3ce7d51c7ac526fad20a25c4b` | same | exact |
| Hard violations | 0 | 0 | exact |
| Unfulfilled orders | 0 | 0 | exact |

The replay used 209 admission calls, certified 1,994 of 2,065 examined
candidates, reported 71 uncertified candidates, zero verification failures and
zero fail-closed events.  `uncertified` means that the bounded certificate search
did not find a continuation; it is not a proof of physical infeasibility.

Three-way replay errors were:

- scalar scorer versus independent route engine: `0`;
- tensor objective versus route engine: `6.60e-05`;
- tensor raw cost versus route engine: `3.89e-05`.

These are well below the formal `0.02` acceptance threshold.

## Existing correctness evidence

The following existing artifacts were re-read and hash-checked:

| Evidence | Status | SHA256 | What it proves |
|---|---|---|---|
| dispatch-clock boundary regression | passed | `c01c75bd60277111fda5aed7d286edf8029214a3999c57740961e7dfcbe22285` | fixed boundaries and recorded prefixes only |
| hard-four certificate validation | passed | `2707d15fd713999ba8b7b6325c861090622a599f870f600e268d5aaa840bfe44` | bounded constructive cases, not completeness |
| exact N4 SCIP/oracle validation | passed | `3104164a1e8bc0e85566abebbc1b5045ecaaed14b4b9d22fb329640d139bc184` | exact formulation agreement on the tested N4 domain |
| N100 DRL–SCIP alignment audit | reviewed | `6fbe353585850b315476a40a2387d48cfbb21c4658c2ecde44d2853c6e004039` | common physical model and final scorer, not identical internal search spaces |

## SA/GA interpretation

Historical aligned SA/GA records did use `max_open=6`, `min_dispatch=4`,
delivery viability and the DRL-aligned semantic mode.  They are therefore not
simple parameter-mismatch runs.  However, they reused the DRL state/mask/scorer,
expanded order-level chromosomes primarily as adjacent pickup-delivery pairs,
and could replace a masked proposed action with reject/depot/first-feasible.
Their agreement with DRL is evidence of a shared evaluation path, not an
independent proof that the path was correctly specified.  The confirmed SA
`two_opt` singleton-route deletion further prevents the old SA runs from serving
as a primary correctness control.

## GPU retraining gate

GPU rental is deferred until all mandatory items below pass locally.

| Gate | Current state | Required evidence |
|---|---|---|
| G1 Frozen canonical source | pass for isolated launcher | frozen snapshot and exact patch hashes are recorded; mutable root modules are excluded |
| G2 No post-hoc feasibility relabeling | pass in isolated launcher | underfilled trips are prevented by hard-four admission; root sanitizer is not imported |
| G3 Tiny exact/boundary regression | pass for deployment stack | clock, cost, completion and hard-four tests remain green after canonical integration |
| G4 Training smoke | pass, bounded N25 plumbing only | one optimizer epoch completed with finite reported loss/objective; four fixed routes passed independent audit and semantic versions were saved |
| G5 Fixed retraining protocol | pass for Stage A | seeds, data budgets, common validation rule, untouched confirmation seed, source hashes and a fail-closed Stage-A runner are frozen; the formal Stage-B timeout still awaits measured Stage-A timing |

Only after G1–G5 pass should an N100 three-seed GPU run be launched.  This
prevents paying for a run whose checkpoints cannot be described as trained and
evaluated under the same model.

### Bounded CPU training smoke

The isolated launcher completed one N25 epoch with 8 training and 4 validation
instances on CPU in 19.77 s.  This deliberately used a reduced 32-dimensional,
one-layer network and is only a plumbing test.  Reported training loss and
objective were finite; an optimizer step and checkpoint saves completed.  The
checkpoint records all six semantic versions, `business_clean=true`, hard-four
minimum 4, maximum open orders 6, and no post-decode underfilled sanitizer.

On four fixed N25 instances, independent route audit found zero violations and
zero unfulfilled requests.  Every dispatched trip completed exactly four
orders; tensor-versus-independent objective errors were between `1.88e-05` and
`1.06e-04`.  The repeated 20/25 service pattern is not performance evidence—it
is expected from an almost untrained tiny network.  Machine-readable results
are in `CPU_SMOKE.json`.

The separate canonical evaluator was then tested on two newly generated N25
plumbing cases with seed 2026111501.  It rejected checkpoints without the exact
semantic-version metadata, saved full actions, and passed both independent
audits: zero violations, zero residuals, every trip at least four orders, and a
maximum model/common objective error of `7.51e-05`.  This verifies the intended
post-training audit path before any GPU is rented.

## Next action

The isolated launcher, independent evaluator and source-hash guard are now
ready.  Run only Stage A on a single economical 32-GiB GPU using
`run_stage_a.sh`.  The runner refuses an existing output directory, streams
training progress, records five-second GPU telemetry, limits training to 90
minutes and the independent CPU audit to 30 minutes, and fails closed unless
the selected checkpoint exactly matches the predeclared architecture,
optimization budget, semantic versions and hard-constraint settings.  Stage A
is a timing/safety diagnostic and must not be reported as model-performance
evidence.  Do not start the three-seed Stage B unless its verdict is `passed`
and its measured throughput supports one finite, equal timeout for all seeds.

The Stage-A verifier was also exercised with synthetic positive and negative
fixtures.  A structurally complete 64-instance clean fixture passed, while the
same fixture with only `min_orders_per_dispatch` changed from 4 to 3 was
rejected with the expected parameter-drift error.  This test validates the
gate logic only; its synthetic values are not scientific results.

The independent evaluator no longer imports the SCIP comparison module or
`PySCIPOpt`.  Its solver-free adapter was compared against the original helper
path on a fixed N25 instance: configuration, normalization, audit settings and
full route verification matched, with zero scalar-cost difference.  This
removes an unnecessary cloud dependency without changing the scoring formula.

Because the full local project is about 14 GiB, `make_stage_a_bundle.sh`
constructs a source-only transfer archive and excludes checkpoints, logs and
caches.  A test archive contained 202 files, compressed to about 432 KiB,
passed all 14 frozen-source hashes after extraction, imported the evaluator
with solver imports explicitly blocked, and contained no SCIP directory.  The
cloud runner now records Python, NumPy, scikit-learn, PyTorch, CUDA, GPU model
and memory before starting the billed training phase; missing dependencies,
CUDA, or a GPU below the predeclared 32-GiB class fail immediately.

The first remote Stage-A launch exposed one fail-fast gap before an epoch was
completed: the frozen profile existed in the snapshot, but the trainer's
relative default path selected an absent project-root directory and fell back
to all-one normalization.  That run was paused and is excluded.  The launcher
now requires the exact frozen N100 profile and records its SHA256; the manifest,
training log, checkpoint and independent evaluator all check the same values.
A reduced one-instance N100 CPU regression reproduced the exact profile in all
four locations.  This is a configuration regression test, not performance
evidence.
# 2026-11-15 GPU timing and precision diagnosis

The corrected N100 Stage-A source loaded the frozen normalization profile, but
the declared full run was stopped after two batches because throughput was only
about 0.011 samples/s.  This stopped run is not model-performance evidence.

A one-batch full-model diagnosis showed that FP16 produced an empty Adam state
and PyTorch's scheduler-before-optimizer warning: GradScaler skipped the only
optimizer step.  A matched BF16 run created 89 optimizer-state entries, all at
step 1, and all saved model tensors were finite.  Stage A and Stage B therefore
use BF16 and the verifier now requires proof of at least one optimizer update.

Paired forward isolation on the same N100 checkpoint and instance took 86.95 s
with canonical admission versus 2.84 s with only the underlying mask.  The
canonical pass made 1,920 candidate checks, 11,519 target-mask queries and
259,382 bounded search-node visits.  The base-mask result is invalid as a
scientific method and is used only to attribute runtime.  Formal training stays
paused while an isolated lazy-certificate implementation is developed under the
gates in `LAZY_CERTIFICATION_DESIGN.md`.

# 2026-11-16 lazy-v4 GPU result and decision

The isolated lazy certificate policy passed the remote speed and safety gates.
On the same N100 checkpoint and seed, its forward pass was 9.56 times faster
than hard-four v3. A BF16 optimizer batch created all 89 expected Adam states,
and the independent route audit found no hard violation, residual order or
underfilled dispatched trip.

The bounded from-scratch Stage A was safe but failed its quality gate. Its
business-first checkpoint served 88.27% of orders on 64 fixed N100 instances;
the second epoch fell to 85.45%. This run is retained as negative diagnostic
evidence and is not a paper performance result.

The fixed legacy checkpoint was then wrapped with explicit provenance and
evaluated under the v4 runtime. It served 91.625% with zero hard violations.
Loading only those network weights, resetting Adam, and applying one
predeclared v4 fine-tuning epoch (256 instances, seed 1234, learning rate
1e-5) raised independent service to 94.266% and reduced mean objective from
4819.81 to 3301.73. All 64 audits were clean and every trip completed at least
four orders. Relative to the same legacy weights, the paired mean gain was
2.64 completed orders per instance (95% paired bootstrap interval 1.19 to
4.11; Wilcoxon two-sided p=0.00096). These statistics are development
evidence from one fine-tuning seed, not formal multi-seed inference.

The old ten-epoch from-scratch protocol is superseded because measured lazy-v4
throughput would make it unnecessarily expensive and the bounded experiment
supports semantic fine-tuning instead. The next GPU action is frozen in
`FORMAL_LAZY_V4_TRANSFER_PROTOCOL.json`: three new fine-tuning seeds, one fixed
legacy source checkpoint, one epoch of 256 instances per seed, followed only
after all checkpoint hashes are frozen by a previously unseen 100-instance
confirmation seed. The three seeds quantify adaptation variability
conditional on one legacy representation checkpoint; they must not be
described as three independent pretraining runs. Expected wall time on one
32-GiB-class GPU is 2.4--3.2 hours with a hard four-hour cap.

The formal executor is split deliberately. `run_lazy_transfer_formal_train.sh`
trains and independently audits the three declared adaptation seeds, then
`freeze_lazy_transfer_formal.py` records immutable checkpoint hashes.
`run_lazy_transfer_formal_test.sh` refuses pre-existing final-test directories,
rechecks every checkpoint hash, and only then evaluates seed 2026111901. The
per-seed verifier passed a synthetic positive fixture and rejected an otherwise
identical fixture whose minimum completed orders per trip was changed from four
to three. The checkpoint freezer and combined analyzer also completed a
synthetic plumbing fixture; those fabricated numbers are not scientific
results. `make_lazy_formal_bundle.sh` produced a 472-KiB source archive that
passed all 21 core and eight formal source hashes after extraction and contained
no checkpoint or evidence archive.

# 2026-11-16 formal lazy-v4 transfer confirmation

The predeclared three-seed transfer experiment completed without extending its
budget or reopening the final test. Each adaptation run used the same fixed
legacy source weights, fresh Adam state, one epoch of 256 N100 instances and
the declared BF16 configuration. The 64-instance validation audits passed for
all seeds. Service rates were 96.859%, 96.063% and 95.141%; every run had zero
hard violation, zero unfulfilled accepted order, at least four completed orders
in every dispatched trip, and all 89 Adam states at exactly 64 steps.

Only after the three selected checkpoint hashes were frozen did the evaluator
open the untouched 100-instance seed 2026111901. Final service rates were
97.210%, 95.960% and 94.930%, with mean unified objectives 1609.541, 2327.230
and 2920.152. Averaging seed predictions within each paired instance gave a
96.033% service rate (paired-instance bootstrap 95% CI 95.700%--96.363%) and a
mean objective of 2285.641 (95% CI 2096.005--2475.411). Between-seed service
rate standard deviation was 1.142 percentage points. Across all 300
model-instance evaluations, independent route audit found no hard violation,
unfulfilled accepted order, unexplained residual, non-finite objective or
underfilled dispatched trip.

The evidence supports the paper claim that the corrected neural constructor can
produce high-service, fully feasible N100 plans under the strict four-order trip
requirement. It does not convert the three adaptation seeds into three
independent pretraining replications, and it does not by itself establish
superiority over insertion, LNS or exact methods. Those comparative claims must
come from a shared-instance, shared-evaluator benchmark. Full results and
provenance are summarized in `FORMAL_LAZY_V4_TRANSFER_RESULT.md`; the immutable
evidence archive and three frozen models have been downloaded and hash-verified
under `remote_evidence/lazy_transfer_formal_20261116/`.

# 2026-11-16 shared baselines and hybrid confirmation

The exact 100-instance N100 final set was evaluated with strict insertion and a
fixed-seed 10-second LNS under the same cost semantics and independent route
audit. Strict insertion reached 98.960% service with objective 600.994; strong
LNS reached 99.990% with objective 8.579. Both had zero hard violations,
unfulfilled accepted orders or underfilled dispatched trips. These outcomes
show that the neural constructor is feasible but is not the strongest quality
method.

A separately frozen confirmation gave every one of the three neural outputs
and the insertion output the same 0.5-second LNS budget. The seed-averaged
neural hybrid reached 98.330% service and objective 964.699, improving raw
neural service by 2.297 percentage points (paired-bootstrap 95% CI
2.027--2.577) and reducing objective by 1320.942 (95% CI
1165.699--1481.940). The objective improved on 99/100 instances and service on
95/100, with no regression in either metric. The insertion hybrid remained
better at 99.150% service and objective 491.747. Therefore the defensible paper
claim is that bounded neighborhood search materially improves the neural
construction under the hard-four constraint, not that it dominates traditional
methods.

Cross-method runtime ratios are not yet publication evidence because neural
inference was timed on the AutoDL GPU and the traditional methods on the local
CPU. A same-machine timing-only benchmark is the remaining comparison step; no
additional training is required for it.

The timing protocol is now frozen under
`../lazy_v4_same_machine_timing_20261116/PROTOCOL.json`. It uses 30 randomly
predeclared members of the closed 100-instance set, three warm-up instances
excluded from statistics, CUDA synchronization, one CPU thread and exact action
identity checks against the frozen full reports. The corresponding source and
evidence bundles were extracted in a clean temporary directory, imported
successfully and reproduced all three checkpoint hashes. This benchmark changes
no model weights and cannot replace the full-set quality results.

The timing benchmark subsequently completed on an RTX 4090 D AutoDL node with
a 16-vCPU allocation. Seed-averaged batch-one neural construction took 9.183 s
per N100 instance; one-thread strict insertion took 53.888 s. The paired
ratio of means was 5.868 (bootstrap 95% CI 5.681--6.044). Adding the common
0.5-second LNS allowance yields derived pipeline means of 9.683 s for the
neural hybrid and 54.388 s for the insertion hybrid. Every timed action hash
matched the corresponding frozen report. Combined with the full-set quality
results, the defensible conclusion is a substantial deployment-latency benefit
for the neural hybrid at a measurable service and objective-quality cost.

