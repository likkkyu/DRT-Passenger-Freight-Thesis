## Material Passport

- Origin Skill: experiment-agent
- Origin Mode: run + validate
- Origin Date: 2026-11-09
- Verification Status: VERIFIED
- Version Label: dynamic_event_result_v1

## Experiment Result

- **ID**: dynamic-event-prototype-20261109
- **Type**: simulation
- **Status**: completed
- **Working Directory**: `/Users/researcher/Downloads/project-vrp-v6-4-main`
- **Environment**: Python 3.12.9, CPU
- **Duration**: 12.5 seconds for compilation, two deterministic small-case runs, full suffix replay, and the retained threshold regression
- **Exit Code**: 0

### Commands

```sh
python -m py_compile thesis_research_20261107/dynamic_suffix.py thesis_research_20261107/dynamic_events.py thesis_research_20261107/audit_dynamic_events.py thesis_research_20261107/check_dynamic_suffix_cases.py thesis_research_20261107/check_dynamic_suffix_replay.py thesis_research_20261107/check_dynamic_events.py
python thesis_research_20261107/check_dynamic_suffix_cases.py
python thesis_research_20261107/check_dynamic_events.py
python thesis_research_20261107/check_dynamic_suffix_replay.py --output /tmp/dynamic_suffix_replay_rerun.json
python thesis_research_20261107/check_tiny_threshold.py /tmp/tiny_threshold_dynamic_regression.json
```

The two small-case scripts were each executed twice. Their standard output and SHA-256 certificate hashes matched exactly. The saved suffix replay certificate and the rerun file matched byte for byte.

### Output Files

| File | Size | SHA-256 |
| --- | ---: | --- |
| `dynamic_suffix_cases_v1.json` | 1,282 bytes | `d6a964066e3b6c5d422ab43d8f1f37a4f3e4a9cc3b2a8d11bcdc594331a8dff5` |
| `dynamic_event_cases_v1.json` | 24,275 bytes | `f5206b9486efdd5fbc5de9e20dcf2dc91c8b821cdc399d8275349935d04cef2e` |
| `dynamic_suffix_replay_v1.json` | 355 bytes | `e30e5ada382afcf347b35643f434a3e3d8347e7c8033f24a0e6d8c5b25367f4a` |

### Output Summary

- D0 whole-trip locking completed the four initially accepted orders and rejected the fifth order released at minute 1.5.
- D1 order-preserving insertion completed all five orders. At the release epoch, the vehicle was committed to node 6; node 6 remained the first service after release.
- With an order released at the exact minute of a service completion, the recorded order was `service`, `release`, `accept`, `leg_start`.
- With a three-minute node service, an order released during service did not interrupt that operation; node 1 completed at minute 4 before the inserted order was served.
- The independent auditor rejected three corrupted logs: changed locked service node, changed turnaround completion, and removed dynamic-order delivery.
- The archived threshold plans produced 47,178 valid mid-arc suffix replays; maximum service-start and return error was `5.684341886080802e-14` minutes.
- The pre-existing four tiny threshold cases remained successful.

### Reproducibility

- **Method**: deterministic rerun with exact stdout, hash, and byte comparisons
- **Verdict**: REPRODUCIBLE

### Anomalies and Boundaries

- The shell emitted a locale fallback warning for `C.UTF-8`; it did not alter exit status or output hashes.
- This receipt describes the retained deterministic mechanism tests. Later work added depot batching, later trips after turnaround, answer deadlines, and a bounded D2 one-pair relocation neighborhood; D3 cross-vehicle reassignment is still not implemented.
- These are mechanism and regression tests, not evidence that D1 improves performance on the planned N50 dynamic experiment.

## Exploratory N50 Pilot Addendum

- **Version**: `dynamic_pilot_v2`
- **Status**: completed and independently audited
- **Scale**: 3 new N50 instances, 144 policy arms
- **Factors**: dynamic share 0/25/50/75%, fleet 5/6, answer window 15/45 minutes, D0/D1/D2
- **Rows SHA-256**: `ed6481fcd1bb99dd343c726306f1c8f252744a48d845bd5085ecf132e3746227`
- **Scenario SHA-256**: `6de456e7f7ced66e098742be62241aefdbfa9c01d8573af3d40863a7f71c2b93`
- **Verification**: all 144 rows passed `audit_dynamic_events.py`; exact physical instances were not reused from six listed experiment archives; see `dynamic_pilot_v2/verification.json`.

The pilot is exploratory and too small for inferential claims. It identified admission myopia as the next modeling issue: feasible-now irrevocable acceptance can reduce later completed requests. The next experiment should compare routing policies only after adding a common nonmyopic admission/holding layer.
