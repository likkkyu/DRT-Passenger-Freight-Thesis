# Aborted before experimental execution

The shared-case metadata guard stopped the run before any cases were executed because `--cases 16 --case-seed 861216` were not repeated alongside `--cases-file`. No `rows.jsonl`, protocol, or results were produced. The corrected formal arm is `dynamic_d2_component_ablation_d2_mp4_v2_corrected`.

