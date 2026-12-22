# Aborted MDW screen

The first MDW screening run stopped with an `InfeasibleSuffix` exception while
replaying a retained alternative plan. During intentional waiting, an
alternative can expire even though it was feasible when stored. The decision
loop did not yet discard expired alternatives. No `rows.jsonl` or
`summary.json` was produced. The corrected run revalidates every retained plan
at each decision epoch and skips expired alternatives.
