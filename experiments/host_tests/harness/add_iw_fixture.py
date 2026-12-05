#!/usr/bin/env python3
"""Add the one-shot clock jump `iw_jump_ns` to a copy of the tree's adapter test host; directed_tests.c (FB-A) uses it.

The edits are those of ../install_window/build_and_run.py (CLOCK_OLD/RET_OLD).
Usage: add_iw_fixture.py <copy of tests/adapter/test_nr_ebar_deadline_oai.c> [--check]
"""
import sys
from pathlib import Path

CLOCK_OLD = "static uint64_t vclock_ns = 1000ULL * 1000ULL * 1000ULL;"
CLOCK_NEW = CLOCK_OLD + "\nstatic uint64_t iw_jump_ns; /* fixture: one-shot jump after the next read */"
RET_OLD = "  t->tv_nsec = (long)(vclock_ns % 1000000000ULL);\n  return 0;"
RET_NEW = ("  t->tv_nsec = (long)(vclock_ns % 1000000000ULL);\n"
           "  if (iw_jump_ns) { vclock_ns += iw_jump_ns; iw_jump_ns = 0; }\n  return 0;")

p = Path(sys.argv[1])
s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
if "iw_jump_ns" in s:
    sys.exit("host already has iw_jump_ns")
for a in (CLOCK_OLD, RET_OLD):
    if s.count(a) != 1:
        sys.exit(f"anchor found {s.count(a)} times: {a[:50]!r}")
if "--check" not in sys.argv[2:]:
    p.write_text(s.replace(CLOCK_OLD, CLOCK_NEW).replace(RET_OLD, RET_NEW))
print("iw fixture", "anchors ok (check only)" if "--check" in sys.argv[2:] else "added", p)
