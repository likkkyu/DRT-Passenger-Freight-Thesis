# Aborted D3 smoke run

This exploratory run was interrupted on 2026-11-09 after more than two minutes
for one paired instance. The initial D3 operator nested one-pair relocation
inside cross-vehicle enumeration and was therefore rejected as an online
neighborhood. No `rows.jsonl` or `summary.json` was produced. The replacement
D3 operator uses bounded order-preserving pair insertion after D2 fails.
