# Current-model alignment evaluation status

Date: 2026-11-16 (Asia/Shanghai)

## Frozen scope

Three cost-v4 lazy-certificate N100 checkpoints are being evaluated on the exact
30-instance scenario set used by the existing strict-insertion and 300-second
SCIP comparison. Seed regeneration and the frozen `.pt` file matched exactly for
every key and tensor before evaluation.

## First launch

The first launch ran the three checkpoints concurrently on the local CPU.

- Training seed `314159`: passed, 30/30 instances, mean service rate 96.70%,
  mean unified objective 1902.4746.
- Training seed `161803`: passed, 30/30 instances, mean service rate 94.90%,
  mean unified objective 2937.1813.
- Training seed `271828`: failed before evaluating any instance.

All 60 completed plans have zero hard-constraint violations, zero unfulfilled
accepted orders, finite objectives, and at least four completed orders in every
dispatched trip.

The failed process encountered a file-generation race while concurrent workers
materialized the same deterministic `generated_target_mask_v4.py` helper. The
failure occurred before model inference and does not constitute a failed model
or invalid solution. Its failed report is retained at
`results/seed_271828/report.json`; it must not be counted as an evaluated seed.

## Runner correction

The original shell runner used a bare `wait`, which allowed a failed background
job to be hidden by the exit status of another successful job. The runner now
records every PID, waits for each PID explicitly, and returns nonzero if any job
fails. This correction changes orchestration only; it does not alter a model,
scenario, evaluator, or completed result.

## Completed recovery and analysis

With explicit user approval, seed `271828` was rerun once, serially, into
`results/seed_271828_serial_retry1`. It passed all 30 instances. The original
failed report remains preserved and is excluded by the analysis gate.

The final three-seed raw comparison and fixed-budget 0.5-second LNS alignment
both passed. The hybrid pipeline reached 97.90% service in 2.55 seconds on the
local Apple M2 CPU; strict insertion reached 99.27% in 36.06 seconds. All 30
SCIP runs reached 300 seconds, proved no optimum and improved no warm start.

Authoritative summaries are `PAIRED_ANALYSIS.json`,
`HYBRID_PAIRED_ANALYSIS.json`, `RESULT.md`, and `VALIDATION_REPORT.md`.
