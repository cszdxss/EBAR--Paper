#!/usr/bin/env python3
"""Write results/ of the directed runs from runs/ and plan.tsv.

    python -B analysis/run_all.py            (from experiments/stack_directed/; Python 3.10 or later, standard library)

Steps: ../stack/analysis/e2e_summarize.py on these runs (results/runs.jsonl, RUNS.csv, checks.json),
../stack/analysis/e1_summary.py (results/e1_summary.jsonl),
../stack/analysis/ipsec_runs.py (results/IPSEC_RUNS.md, ipsec_runs.csv), then make_index.py (results/DIRECTED_INDEX.md,
DIRECTED_INDEX.csv), which also compares the values it reads from the logs of the twelve runs of the evaluated build
with results/e1_summary.jsonl and prints the number of values compared and of disagreements.  Exit code 0 when every
step exits with 0.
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
    for cmd in ([sys.executable, "-B", str(STACK / "e2e_summarize.py"), "--root", str(ROOT), "--plans", "plan.tsv", "--out", "results", "--records-only"],
                [sys.executable, "-B", str(STACK / "e1_summary.py"), "--root", str(ROOT), "--plans", "plan.tsv", "--out", "results", "--jsonl-only"],
                [sys.executable, "-B", str(STACK / "ipsec_runs.py"), "--dir", "stack_directed"],
                [sys.executable, "-B", str(HERE / "make_index.py")]):
        p = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        out = p.stdout.decode("utf-8", errors="replace")
        print(f"{Path(cmd[2]).name:18s} rc={p.returncode}")
        if p.returncode or cmd[2].endswith("make_index.py"):
            print(out if p.returncode else "\n".join(out.splitlines()[-3:]))
        bad += p.returncode != 0
    for p in (ROOT / "results").iterdir():
        b = p.read_bytes()
        if b"\r\n" in b:
            p.write_bytes(b.replace(b"\r\n", b"\n"))            # LF line ends on every platform
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
