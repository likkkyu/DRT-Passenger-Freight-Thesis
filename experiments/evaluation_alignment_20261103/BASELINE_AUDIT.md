# Baseline protocol audit — read-only findings

No existing source or old experiment was overwritten. Findings describe code, not new baseline research results.

1. `baseline_utils.py::_build_eval_meta` defines hard feasibility from passenger pickup, total ride and excess ride violation counters only. It does not independently replay all capacity, delivery precedence, return-with-open-orders, operation end, trip time, vehicle budget and unfinished-order constraints. `strict` alone therefore cannot certify full route feasibility.
2. SA defaults to `scoring_mode=pax_lex`: a lexicographic-like mixture of hard violation count, passenger delay and raw cost. This differs from the neural training objective unless explicitly overridden. Historic CLI/run configs must be checked; do not assume all old results used the default.
3. GA/SA search order-level route representations. Aligned mask replay can replace forbidden planned actions with rejection, depot or the first feasible node, and advances the plan cursor. This can alter actual node routes; a `drl_aligned` label by itself does not establish equal search expressiveness or equal scoring.
4. Mask replay appends a final depot action if its step limit expires before completion. Independent full audit must check that this does not silently return with open orders. Do not treat the legacy scalar cost alone as certification.
5. Cost4 and completion guard1 are isolated runtime installers, absent from default baseline CLI entry. The final common evaluator must explicitly apply versioned semantics and record them for all methods.
6. The minimum-four-dispatch setting is a construction target in the declared paper audit. It must be reported separately, not silently switched between a hard constraint and a soft target across methods.

Pending user confirmation: whether to introduce a node-level pickup/delivery insertion heuristic as primary traditional baseline while retaining existing SA/GA as auxiliary, or first adapt existing SA/GA. No new baseline was implemented or run while this design question remains pending.

Independent work authorized and performed: frozen-source local CPU preflight of existing six checkpoints on the same two N50 instances, with mandatory cost4, guard1, policy recovery, complete route export and independent audit. This is plumbing validation, not a final test set or evidence of solver superiority. See PREFLIGHT_REPORT.json for machine status.

## Superseding detailed review

See ../baseline_review_20261103/REVIEW_FINDINGS.md. Aligned SA/GA outputs do include interleaved pickup/delivery; no baseline replacement is presumed. Existing results/configuration and current GitHub branches were checked. The six-model subprocess preflight failed due to an OpenMP shared-memory environment error; it has not passed. No new baseline was implemented.
