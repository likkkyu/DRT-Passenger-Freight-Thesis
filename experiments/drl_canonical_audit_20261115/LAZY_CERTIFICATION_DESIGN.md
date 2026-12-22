# Hard-four admission acceleration: frozen design before implementation

## Problem isolated by the 2026-11-15 diagnostic

The version-3 admission wrapper certifies every currently unmasked service node
before the policy selects an action.  On one frozen N100 validation instance it
made 1,920 candidate checks, 11,519 target-mask queries and 259,382 bounded
search-node visits.  The same network forward took 86.95 s with the canonical
wrapper and 2.84 s with only the underlying mask.  Removing admission is not a
valid model; this comparison only identifies the engineering bottleneck.

## Candidate semantics

Keep the same base physical mask, scalar certificate search, search-node budget,
float32 replay verification and fail-closed rule.  Change only when a candidate
is certified:

1. Compute base policy logits without exposing an under-four depot return.
2. Order proposals using the policy distribution.
3. Certify the proposed action with the unchanged version-3 oracle.
4. If certification fails, mask that proposal and draw/select again; never pass
   it to `State.update`.
5. Stop at the first certified proposal.  A state with no certified action is a
   hard failure, not an excuse to emit an invalid route.

The frozen attention model uses the mask inside its glimpse attention, not only
in the final categorical softmax.  Consequently, logits computed from the base
mask are not generally equal to logits computed from the complete certificate
mask, even for actions that both masks permit.  A paired N50 trace proved this:
the state hashes and feasibility of nodes 10/34 matched, but masking two other
nodes changed their logit order.  The lazy method is therefore a new
certificate-filtered proposal policy, not an implementation-equivalent speedup.
It must be retrained and compared as a separate neural variant.

For sampling, proposals are drawn without replacement after each rejected
action.  The training likelihood must include the sum of conditional log
probabilities of the complete internal proposal sequence, not merely the last
accepted action.  This yields a valid likelihood-ratio estimator for the
augmented policy.  Reusing the old selected-action log probability would be
incorrect and is prohibited.

## Required gates

- Fixed-state exhaustive bit comparison between the reused certificate oracle
  and version 3 for every queried proposal.
- Archived-weight tests must show complete hard validity and quantify, rather
  than conceal, action/objective differences from version 3.  Equality is not a
  gate because the mask-conditioned attention makes it mathematically false.
- Sampling unit test on a small enumerated action set: empirical accepted-action
  frequencies must match the exact categorical distribution restricted to valid
  actions, with a predeclared tolerance and seed.
- Gradient test: proposal-sequence likelihood is finite, at least one parameter
  gradient is finite and nonzero, and a BF16 optimizer step changes parameters.
- N100 paired timing on the same checkpoint/instance, reporting oracle calls,
  search nodes, wall time and GPU memory.  No Stage-A restart unless the speedup
  is material and every hard audit passes.
- The old version-3 implementation and all diagnostics remain immutable; the
  candidate receives a new semantic version and isolated directory.

## Interpretation boundary

Both greedy and sampling decoders define a new augmented proposal policy.  The
sampling implementation must use the exact joint likelihood of its internal
rejection sequence.  Final method comparisons must use a retrained checkpoint,
label the admission version explicitly, and must not mix it with historical
weights or attribute its effects solely to engineering acceleration.
