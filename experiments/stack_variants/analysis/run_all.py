#!/usr/bin/env python3
"""Write results/ of experiments/stack_variants from runs/ and plan.tsv.

    python -B analysis/run_all.py          (from experiments/stack_variants; Python 3.10 or later, standard library)

Steps: variants_check.py (results/VARIANTS.md, variants.jsonl: series `variants`), source_complete_only.py
(results/SOURCE_COMPLETE_ONLY.md, source_complete_only.jsonl: series `source_complete_only`),
../../stack/analysis/release_check.py (results/RELEASE_CHECK.md, release_check.jsonl: every run of a handover that the
UE does not complete), ../../stack/analysis/ipsec_runs.py (results/IPSEC_RUNS.md, ipsec_runs.csv).  One line per step
with its exit code; exit code 0 when every step exits with 0.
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
    for cmd in ([str(HERE / "variants_check.py")], [str(HERE / "source_complete_only.py")],
                [str(STACK / "release_check.py"), "--dir", "stack_variants"], [str(STACK / "ipsec_runs.py"), "--dir", "stack_variants"]):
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
