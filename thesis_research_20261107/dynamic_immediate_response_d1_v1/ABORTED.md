# ABORTED before simulation

The run stopped during common-case metadata validation. The frozen command in
`dynamic_immediate_response_ablation_protocol_20261110.md` omitted the explicit
`--cases 32 --case-seed 98110993` arguments required when `--cases-file` is
used. No `rows.jsonl`, summary, or simulation result was produced. This
directory is retained and must not be used for analysis.

The corrected protocol is
`dynamic_immediate_response_ablation_protocol_v2_20261110.md`; corrected output
uses a new `_v2` directory and does not overwrite this failed attempt.
