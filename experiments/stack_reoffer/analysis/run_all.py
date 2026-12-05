#!/usr/bin/env python3
"""Write results/ of experiments/stack_reoffer from runs/ and plan.tsv.

    python -B analysis/run_all.py          (from experiments/stack_reoffer; Python 3.10 or later, standard library)

Steps: armfail_summary.py (results/ARMFAIL.md, ARMFAIL.json), ../../stack/analysis/run_check.py (results/RUN_CHECK.txt: each run against the outcome its
scenario is designed to produce), ../../stack/analysis/ipsec_runs.py (results/IPSEC_RUNS.md, ipsec_runs.csv).  One line
per step with its exit code; exit code 0 when every step exits with 0.
"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STACK = ROOT.parent / "stack" / "analysis"


def main():
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    bad = 0
    for cmd in ([str(HERE / "armfail_summary.py")], [str(STACK / "run_check.py"), "stack_reoffer"],
                [str(STACK / "ipsec_runs.py"), "--dir", "stack_reoffer"]):
        p = subprocess.run([sys.executable, "-B", *cmd], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        print(f"{Path(cmd[0]).name:24s} rc={p.returncode}")
        if p.returncode:
            print(p.stdout.decode("utf-8", errors="replace"))
        bad += p.returncode != 0
    for p in (ROOT / "results").iterdir():
        b = p.read_bytes()
        if b"\r\n" in b:
            p.write_bytes(b.replace(b"\r\n", b"\n"))            # LF line ends on every platform
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
