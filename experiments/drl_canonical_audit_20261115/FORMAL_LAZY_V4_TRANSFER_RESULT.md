# Formal lazy-v4 transfer result

## Scientific scope

This experiment tests whether one fixed legacy N100 representation can be
adapted reproducibly to the corrected cost semantics and strict hard-four trip
constraint. The three runs are independent **fine-tuning** seeds from the same
fixed source checkpoint; they are not independent pretraining runs. The
experimental unit for uncertainty estimation is the paired N100 instance, not
the individual model prediction.

## Frozen protocol

- Adaptation seeds: 314159, 271828, 161803.
- Each run: one epoch, 256 training instances, batch size 4, POMO size 1,
  learning rate `1e-5`, BF16, fresh Adam state.
- Fixed validation: 64 N100 instances, seed 2026111501.
- Untouched confirmation test: 100 N100 instances, seed 2026111901.
- Checkpoint selection and all three hashes were frozen before the confirmation
  test was opened.
- Hard constraints include pickup-before-delivery, capacity and time windows,
  completed delivery for every accepted pickup, no unexplained residual order,
  and at least four completed passenger-plus-cargo orders in every dispatched
  trip.

## Validation gate

| Fine-tuning seed | Service rate | Mean unified objective | Hard violations | Unfulfilled | Every trip >= 4 |
|---:|---:|---:|---:|---:|:---:|
| 314159 | 96.859% | 1811.025 | 0 | 0 | yes |
| 271828 | 96.063% | 2268.254 | 0 | 0 | yes |
| 161803 | 95.141% | 2798.794 | 0 | 0 | yes |

All 89 Adam states in every run reached exactly 64 optimizer steps. The maximum
model-versus-independent-evaluator objective error was `2.34e-4`.

## Untouched confirmation result

| Fine-tuning seed | Service rate | Mean unified objective |
|---:|---:|---:|
| 314159 | 97.210% | 1609.541 |
| 271828 | 95.960% | 2327.230 |
| 161803 | 94.930% | 2920.152 |

After averaging the three seed predictions within each paired instance, the
mean service rate was **96.033%** (paired-instance bootstrap 95% CI
**95.700%--96.363%**) and the mean unified objective was **2285.641** (95% CI
**2096.005--2475.411**). The between-seed service-rate standard deviation was
1.142 percentage points. Mean inference time was **8.429 s per N100 instance**
(95% CI 8.308--8.557 s); independent audit overhead averaged 0.163--0.169 s per
instance.

Across all 300 model-instance evaluations, the independent evaluator found zero
hard violations, zero unfulfilled accepted orders, finite objectives, and no
trip with fewer than four completed orders. The maximum tensor-versus-common
objective error was `2.36e-4`.

## Paper-facing interpretation

The formal result establishes a reproducible neural construction policy under
the corrected cost semantics and the operational requirement that every
dispatched trip completes at least four orders. Its strongest evidence is the
combination of high service, complete route feasibility, and bounded N100
inference time. Comparative claims against insertion, LNS and exact methods
remain a separate paired benchmark question and must use the same immutable
instances and unified evaluator.

## Shared-instance comparison and hybrid confirmation

The subsequent shared-instance benchmark used the exact same 100 N100 instance
identities and unified evaluator. Strict insertion achieved 98.960% service and
a mean objective of 600.994; insertion initialized 10-second LNS achieved
99.990% and 8.579. A frozen 0.5-second LNS confirmation then applied the same
search seed and budget to each neural output and the insertion output. The
seed-averaged neural hybrid improved from 96.033% to 98.330% service and reduced
the objective from 2285.641 to 964.699. Paired bootstrap intervals placed the
service gain at 2.027--2.577 percentage points and the objective reduction at
1165.699--1481.940. All independently audited routes remained feasible and
each dispatched trip completed at least four orders.

The matched insertion hybrid remained stronger (99.150% service, objective
491.747). Accordingly, the evidence supports the effectiveness of short
neighborhood improvement after neural construction, not a neural quality
superiority claim.

A subsequent frozen same-node timing benchmark sampled 30 predeclared members
of the closed test set. On one RTX 4090 D / 16-vCPU AutoDL node, batch-one
neural construction averaged 9.183 s, while one-thread strict insertion
averaged 53.888 s. The insertion-to-neural ratio of means was 5.868
(paired-instance bootstrap 95% CI 5.681--6.044). Adding the identical
0.5-second LNS budget gave derived pipeline means of 9.683 s and 54.388 s,
respectively. All 120 timed action sequences matched the frozen reports. These
figures describe natural-resource deployment latency on the stated hardware;
they do not establish a hardware-neutral complexity advantage.

## Evidence

- Raw immutable bundle:
  `remote_evidence/lazy_transfer_formal_20261116/drl_lazy_v4_transfer_formal_20261116_evidence.tgz`
- Bundle SHA-256:
  `1c6acbb6d382b507953a951c8b4f1ed03403e0e979e0dda24c8730d4077a3574`
- Extracted reports and frozen models:
  `remote_evidence/lazy_transfer_formal_20261116/drl_lazy_v4_transfer_formal_20261116/`
- Deterministic post-analysis:
  `analyze_lazy_transfer_formal_evidence.py`
- Derived statistics:
  `remote_evidence/lazy_transfer_formal_20261116/drl_lazy_v4_transfer_formal_20261116/FORMAL_FINAL_STATISTICS.json`
- Hybrid confirmation:
  `../lazy_v4_hybrid_confirmation_20261116/RESULT.md`
- Same-node timing:
  `../lazy_v4_same_machine_timing_20261116/RESULT.md`

