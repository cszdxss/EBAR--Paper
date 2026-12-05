#!/usr/bin/env python3
"""Remove the two unsetenv lines of reset_module() from a copy of the adapter test host.

reset_module() (called by boot()) would otherwise clear the isolation and reopening switches that the drivers of
portable, containment_witness, install_window and directed set before boot(). Driver builds only.
Usage: host_knobs.py <copy of test_nr_ebar_deadline_oai.c> [--check]
"""
import sys
from pathlib import Path

OLD = ('  unsetenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN");unsetenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE");\n'
       '  unsetenv("OAI_EBAR_DL_RESUME_AFTER_RELEASE");\n')
NEW = '  /* isolation and reopening switches are left to the driver */\n'
p = Path(sys.argv[1])
s = p.read_bytes().decode("utf-8")
n = s.count(OLD)
if n != 1:
    sys.exit(f"host edit: anchor found {n} times in {p}")
if "--check" not in sys.argv[2:]:
    p.write_bytes(s.replace(OLD, NEW).encode("utf-8"))
print("host edit", "anchor ok (check only)" if "--check" in sys.argv[2:] else "applied", p)
