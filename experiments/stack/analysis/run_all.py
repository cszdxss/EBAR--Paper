#!/usr/bin/env python3
"""Write results/ (with results/figures/) from runs/ and plan.tsv.

    python -B analysis/run_all.py            (from experiments/stack/; Python 3.10 or later, numpy and matplotlib for the two
                                              figure steps)

The steps run in order; each reads the stored runs or the result files the steps before it wrote.  Steps 1-14 read
the main series, 15-19 the further series of this directory (step 18 also counts the EBAR_ROOM lines of every stored
run of the three directories); 20-24 also read the runs of experiments/stack_directed and experiments/stack_variants,
steps 20 and 22 those of all seven first-stack directories, and step 24 the results/ of stack_directed and
stack_variants (run their analysis/run_all.py first).  One line per step
with its exit code and duration; the console output of a step is printed only when it exits with a non-zero code.
Exit code 0 when every step exits with 0.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [("01_summarize", ["e2e_summarize.py", "--plans", "plan.tsv"]),
         ("02_four_mode_table", ["build_four_mode_table.py"]),
         ("03_key_numbers", ["key_numbers.py"]),
         ("04_lifecycle", ["lifecycle_extract.py"]),
         ("05_facts", ["stack_facts.py"]),
         ("06_fig_modes", ["fig_four_modes.py"]),
         ("07_fig_failure", ["fig_failure_case.py"]),
         ("08_e1_summary", ["e1_summary.py", "--plans", "plan.tsv"]),
         ("09_e1_groups", ["e1_groups.py"]),
         ("10_e1_numbers", ["e1_numbers.py"]),
         ("11_machine", ["make_machine_summary.py"]),
         ("12_probe_outage", ["probe_outage.py"]),
         ("13_probe_loss", ["probe_loss_location.py"]),
         ("14_e1_gate_cost", ["e1_gate_cost.py"]),
         ("15_further_series", ["further_series.py"]),
         ("16_setup_held", ["setup_answer_held.py"]),
         ("17_no_takeover", ["no_takeover.py"]),
         ("18_replanning", ["replanning.py"]),
         ("19_release_check", ["release_check.py"]),
         ("20_ipsec", ["ipsec_runs.py"]),
         ("21_extra", ["extra_quantities.py"]),
         ("22_counts_all_runs", ["counts_all_runs.py"]),
         ("23_all_runs", ["all_runs.py"]),
         ("24_outcomes", ["outcomes.py"])]


def main():
    bad = 0
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    for name, cmd in STEPS:
        t0 = time.time()
        p = subprocess.run([sys.executable, "-B", str(ROOT / "analysis" / cmd[0]), *cmd[1:]], cwd=ROOT,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        print(f"{name:20s} rc={p.returncode}  {time.time() - t0:6.1f} s", flush=True)
        if p.returncode:
            print(p.stdout.decode("utf-8", errors="replace"))
        bad += p.returncode != 0
    lf(ROOT / "results")
    print("results written to", ROOT / "results")
    return 1 if bad else 0


def lf(folder):
    """Text files with LF line ends on every platform (the csv module and Windows write CRLF)."""
    for p in Path(folder).rglob("*"):
        if p.is_file() and p.suffix in (".md", ".json", ".jsonl", ".csv", ".svg", ".txt"):
            b = p.read_bytes()
            if b"\r\n" in b:
                p.write_bytes(b.replace(b"\r\n", b"\n"))


if __name__ == "__main__":
    sys.exit(main())
