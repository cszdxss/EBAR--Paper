#!/usr/bin/env python3
"""Build containment_witness.c against the tree's core and the adapter test host (ASan/UBSan), run it, and write
DIR/WITNESS_RESULT.json. One binary runs isolation off and on.

Called by `bash run.sh containment_witness` as `python3 build_and_run.py --out DIR`, with EBAR_PORTABLE_DIR set to
the portable directory that run.sh fills with the tree's files.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = Path(os.environ.get("EBAR_PORTABLE_DIR") or (HERE.parent / "portable")).resolve()
STUB = PORT / "stub"
WITNESS = HERE / "containment_witness.c"

OLD = """  bool was_committed=pending(r);r->phase=DL_FAILED;
  if(was_committed)break_hard(c); /* No silent cancellation of a commitment. */
  return DL_OK;"""
NEW = """  bool was_committed=pending(r);r->phase=DL_FAILED;
  /*  the per-UE containment (per-UE containment): a committed record still cannot be silently
   * cancelled, but with task-failure isolation ON we report the lost commitment
   * via quarantine + version bump instead of hard-stopping the whole cell,
   * mirroring task_failure(). Isolation OFF keeps the build without the per-UE containment behaviour. */
  if(was_committed){
    if(!c->isolate_task_failure){break_hard(c);}
    else {
      if(r->resource_held && !r->resource_released)r->holding_quarantined=true;
      if(c->version==UINT64_MAX)break_hard(c);else c->version++;
      if(!quarantine_preserves_all_claims(c))break_capacity(c);
    }
  }
  return DL_OK;"""



def build(work, patched):
    core = work / "nr_ebar_deadline.c"
    src = (STUB / "nr_ebar_deadline.c").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if patched:
        # match on code only, so the check does not depend on comment text
        code = [l.split("/*")[0].rstrip() for l in OLD.splitlines()]
        lines = src.splitlines(True)
        stripped = [l.split("/*")[0].rstrip() for l in lines]
        hits = [i for i in range(len(lines)) if stripped[i:i + 3] == code]
        assert len(hits) == 1, "OLD block not unique in stub core"
        src = "".join(lines[:hits[0]]) + NEW + "\n" + "".join(lines[hits[0] + 3:])
    core.write_text(src)
    binary = work / ("witness_on" if patched else "witness_baseline")
    args = ["gcc", "-std=gnu11", "-O1", "-g",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer", "-pthread",
            "-Wno-unused-function", "-Wno-misleading-indentation",
            "-I", str(work), str(work / WITNESS.name), str(core), str(work / "nr_ebar_r_claims.c"),
            str(work / "host_glue.c"), "-o", str(binary)]
    subprocess.run(args, check=True)
    return binary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE))
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ebar-witness-") as folder:
        work = Path(folder)
        shutil.copytree(STUB, work, dirs_exist_ok=True)
        shutil.copytree(PORT / "tests", work / "tests")      # the adapter test host the witness includes
        shutil.copy2(WITNESS, work / WITNESS.name)
        # the tree's core has the per-UE containment, so no edit; one binary runs isolation 0 and 1
        binary = build(work, patched=False)
        p = subprocess.run([str(binary)], capture_output=True, text=True)
        text = p.stdout + p.stderr
        result = {
            "core_source": "nr_ebar_deadline.c of the tree",
            "returncode": p.returncode,
            "stdout": p.stdout.strip().splitlines(),
            "asan_ubsan_clean": ("runtime error" not in text and "ERROR: AddressSanitizer" not in text),
            "pass": p.returncode == 0,
        }
        (out / "WITNESS_RESULT.json").write_text(json.dumps(result, indent=2))
        print(json.dumps(result, indent=2))
        return 0 if p.returncode == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
