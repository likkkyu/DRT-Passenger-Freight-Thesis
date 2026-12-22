"""Compare historical normalization and training snapshot in separate processes."""

import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

source = "problem_mcvrptw_v2.py"
snapshot = Path("experiments/evaluation_alignment_20261103/snapshot")
if len(sys.argv) == 1:
    for version in ["a4e57d5", "snapshot"]:
        subprocess.run([sys.executable, "-B", __file__, version], check=True)
else:
    import torch

    torch.set_num_threads(1)
    version = sys.argv[1]
    code = (
        subprocess.check_output(["git", "show", version + ":" + source])
        if version != "snapshot"
        else (snapshot / source).read_bytes()
    )
    scope = dict(__name__="calibration_test", __file__=source)
    exec(compile(code, source, "exec"), scope)
    with tempfile.TemporaryDirectory() as d:
        profile = scope["calibrate_normalization"](50, output_path=d + "/n50.json")
    print(
        json.dumps(
            dict(
                version=version,
                sha256=hashlib.sha256(code).hexdigest(),
                profile=profile,
            )
        ),
        flush=True,
    )
