from pathlib import Path
import sys, subprocess, concurrent.futures

R = Path(__file__).resolve().parent


def launch(log, *args):
    with (R / log).open("x") as f:
        subprocess.run(
            [
                sys.executable,
                "-B",
                *[str(R / a) if str(a).endswith(".py") else str(a) for a in args],
            ],
            stdout=f,
            stderr=subprocess.STDOUT,
            check=True,
        )


def parallel(label, *args):
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        tasks = [
            pool.submit(launch, f"{label}{s}.log", *args, s) for s in (241, 523, 809)
        ]
        for t in tasks:
            t.result()


if __name__ == "__main__":
    if sys.argv[1] == "train":
        (R / "fits").mkdir()
        parallel("fit", "train.py")
    else:
        k = sys.argv[1]
        parallel("eval_" + k, "evaluate.py", k)
        launch(k + ".txt", "summary.py", k)
        launch(k + "_audit.txt", "audit.py", k)
