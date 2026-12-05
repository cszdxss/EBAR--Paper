#!/usr/bin/env python3
"""Run install_window_witness.c and the adapter suite on two variants and write DIR/RESULT.json.

  without_check : the adapter with the installation version check removed (harness/mutate.py no-install-version-check)
  with_check    : the adapter of the tree
The test host gets a one-shot clock jump. Called by `bash run.sh install_window` as
`python3 build_and_run.py --out DIR`, with EBAR_OAI, EBAR_HOST_OVERLAY and EBAR_TOOLS set.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "common"))
import ebar_trees  # noqa: E402

BUILD = "final"   # name only; ebar_trees returns the tree in EBAR_OAI
SRCS = ["nr_ebar_f1_lifecycle.c", "nr_ebar_f1_lifecycle.h", "nr_ebar_deadline.c", "nr_ebar_deadline.h",
        "nr_ebar_deadline_oai.c", "nr_ebar_deadline_oai.h", "nr_ebar_deadline_rollback_gate.h",
        "nr_ebar_sc_exchange.h", "nr_ebar_r_claims.c", "nr_ebar_r_claims.h", "nr_ebar_release_state.h", "nr_ebar_e1x4_glue.h", "nr_ebar_e1_evidence.h"]
CLOCK_OLD = "static uint64_t vclock_ns = 1000ULL * 1000ULL * 1000ULL;"
CLOCK_NEW = CLOCK_OLD + "\nstatic uint64_t iw_jump_ns; /* fixture: one-shot jump after the next read */"
RET_OLD = "  t->tv_nsec = (long)(vclock_ns % 1000000000ULL);\n  return 0;"
RET_NEW = ("  t->tv_nsec = (long)(vclock_ns % 1000000000ULL);\n"
           "  if (iw_jump_ns) { vclock_ns += iw_jump_ns; iw_jump_ns = 0; }\n  return 0;")
FIX_OLD = "    if(rc==DL_OK && ebar_dl_watchdog(&cell,commit)!=DL_OK)rc=DL_BROKEN;\n"
FIX_NEW = (FIX_OLD +
           "    /*  the installation version check: the commit-time watchdog may have failed or quarantined a record and\n"
           "     * advanced the version; `candidate` was computed before that and must not replace\n"
           "     * it. Same rule as relocation_refresh(). */\n"
           "    if(rc==DL_OK && cell.version+1!=candidate.version)rc=DL_BAD_VERSION;\n")
CFLAGS = ["-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-Wall",
          "-Wextra", "-Wno-unused-parameter", "-Wno-unused-function", "-Wno-misleading-indentation", "-pthread"]


def read(p):
    return Path(p).read_bytes().decode("utf-8").replace("\r\n", "\n")


def prepare(work, nr, fix):
    host_dir = nr / "tests/adapter"
    shutil.copytree(host_dir / "stub", work, dirs_exist_ok=True)
    import os as _os
    shutil.copy2(Path(_os.environ["EBAR_HOST_OVERLAY"]) / "nr_rrc_defs.h", work / "nr_rrc_defs.h")
    shutil.copy2(Path(_os.environ["EBAR_HOST_OVERLAY"]) / "host_glue.c", work / "host_glue.c")
    for f in SRCS:
        shutil.copy2(nr / f, work / f)
    host = read(host_dir / "test_nr_ebar_deadline_oai.c")
    assert host.count(CLOCK_OLD) == 1 and host.count(RET_OLD) == 1, "clock fixture anchors"
    host = host.replace(CLOCK_OLD, CLOCK_NEW).replace(RET_OLD, RET_NEW)
    import os as _o, subprocess as _sp
    (work / "test_nr_ebar_deadline_oai.c").write_text(host)
    _sp.run([sys.executable, _o.environ["EBAR_TOOLS"] + "/host_knobs.py", str(work / "test_nr_ebar_deadline_oai.c")], check=True)
    host = read(work / "test_nr_ebar_deadline_oai.c")
    (work / "test_nr_ebar_deadline_oai.c").write_text(host)
    if (host_dir / "production_f1_entry.inc").exists():
        shutil.copy2(host_dir / "production_f1_entry.inc", work / "production_f1_entry.inc")
    if not fix:   # the tree has the check; the variant without_check removes it
        import os as _os
        subprocess.run([sys.executable, _os.environ["EBAR_TOOLS"] + "/mutate.py", "no-install-version-check", str(work / "nr_ebar_deadline_oai.c")], check=True)


def build(work, main_src, out, defines=()):
    cmd = ["gcc"] + CFLAGS + list(defines) + ["-I", str(work), "-o", str(work / out), str(main_src),
                                              str(work / "nr_ebar_deadline.c"), str(work / "nr_ebar_r_claims.c"), str(work / "host_glue.c")]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("build failed:\n" + p.stderr[-4000:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ebar-iw-src-") as srcdir:
        root, prov = ebar_trees.build_tree(BUILD, Path(srcdir) / "tree")
        nr = root / "openair2/RRC/NR"
        prov.pop("path", None)
        result = {"tree": prov, "variants": {}}
        for name, fix in [("without_check", False), ("with_check", True)]:
            with tempfile.TemporaryDirectory(prefix=f"ebar-iw-{name}-") as tmp:
                work = Path(tmp)
                prepare(work, nr, fix)
                shutil.copy2(HERE / "install_window_witness.c", work / "install_window_witness.c")
                build(work, work / "install_window_witness.c", "witness", ["-DIW_FIX"] if fix else [])
                w = subprocess.run([str(work / "witness")], capture_output=True, text=True)
                entry = {"witness_stdout": w.stdout.strip().splitlines(), "witness_rc": w.returncode,
                         "witness_stderr_tail": w.stderr[-1500:]}
                # the adapter suite, on the same host with the clock jump
                build(work, work / "test_nr_ebar_deadline_oai.c", "suite")
                s = subprocess.run([str(work / "suite")], capture_output=True, text=True)
                lines = (s.stdout + s.stderr).strip().splitlines()
                entry["suite_result"] = next((l for l in reversed(lines) if "checks=" in l), lines[-1] if lines else "")
                entry["suite_rc"] = s.returncode
                result["variants"][name] = entry
                print(name, json.dumps(entry, indent=1))
    (out / "RESULT.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
