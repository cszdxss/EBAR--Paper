#!/usr/bin/env python3
"""Build ablation_driver.c against the tree's core with two compile-time hooks, run three variants (ASan/UBSan),
and write DIR/ABLATION_RESULT.json:
  baseline   no macro: the core as built
  ABLATE_A1  authorize_check() builds only the candidate's own claim (R1 removed)
  ABLATE_A3  confirm_book() marks the holding released and the task DONE at key confirmation (R3 removed)
Called by `bash run.sh rule_removal` as `python3 build_ablation.py --out DIR`, with EBAR_PORTABLE_DIR set.
"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = Path(os.environ.get("EBAR_PORTABLE_DIR") or (HERE.parent / "portable")).resolve()
STUB = PORT / "stub"
DRIVER = HERE / "ablation_driver.c"

# A1 hook: in authorize_check, gate the full-set claim building (ord_claims + the
# other-records loop) so ABLATE_A1 checks only the candidate's own claim.
A1_OLD = """  if(!ord_claims(c,v,&nv))return DL_CAPACITY;
  holders+=ord_holders(c);
  for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *s=&c->records[i];if(s==r)continue;"""
A1_NEW = """#ifndef ABLATE_A1
  if(!ord_claims(c,v,&nv))return DL_CAPACITY;
  holders+=ord_holders(c);
  for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *s=&c->records[i];if(s==r)continue;
#else
  if(0)for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *s=&c->records[i];if(s==r)continue;
#endif"""

# A3 hook: in confirm_book, ABLATE_A3 releases the holding at confirmation.
A3_OLD = """  r->security_confirmed=true;r->confirmed=now;
  if(r->resource_released)r->phase=DL_DONE;"""
A3_NEW = """  r->security_confirmed=true;r->confirmed=now;
#ifdef ABLATE_A3
  r->resource_released=true;r->phase=DL_DONE; /* release-at-confirm (rule A3 removed) */
#endif
  if(r->resource_released)r->phase=DL_DONE;"""


def make_core(work):
    src = (STUB / "nr_ebar_deadline.c").read_bytes().decode("utf-8").replace("\r\n", "\n")
    assert src.count(A1_OLD) == 1, "A1 anchor"
    assert src.count(A3_OLD) == 1, "A3 anchor"
    src = src.replace(A1_OLD, A1_NEW).replace(A3_OLD, A3_NEW)
    (work / "nr_ebar_deadline.c").write_text(src)


def build_run(work, macro):
    binary = work / ("ab_" + (macro or "baseline"))
    args = ["gcc", "-std=gnu11", "-O1", "-g", "-fsanitize=address,undefined",
            "-fno-omit-frame-pointer", "-pthread", "-Wno-unused-function",
            "-Wno-misleading-indentation", "-I", str(work)]
    if macro:
        args += ["-D" + macro]
    args += [str(work / DRIVER.name), str(work / "nr_ebar_deadline.c"), str(work / "nr_ebar_r_claims.c"),
             str(work / "host_glue.c"), "-o", str(binary)]
    subprocess.run(args, check=True)
    p = subprocess.run([str(binary)], capture_output=True, text=True)
    return p.stdout.strip().splitlines(), p.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ebar-ablation-") as folder:
        work = Path(folder)
        shutil.copytree(STUB, work, dirs_exist_ok=True)
        shutil.copytree(PORT / "tests", work / "tests")      # the adapter test host the driver includes
        shutil.copy2(DRIVER, work / DRIVER.name)
        make_core(work)
        res = {}
        for macro in [None, "ABLATE_A1", "ABLATE_A3"]:
            lines, rc = build_run(work, macro)
            res[macro or "baseline"] = {"lines": lines, "returncode": rc}
        result = {
            "core": "nr_ebar_deadline.c of the tree + A1/A3 ablation hooks",
            "variants": res,
        }
        (out / "ABLATION_RESULT.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
