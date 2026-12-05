#!/usr/bin/env python3
"""Write one source directory per rule-removal arm.

Usage: make_arms.py SRC OUT MUTATE_PY

SRC holds nr_ebar_deadline.{c,h}, nr_ebar_sc_exchange.h and nr_ebar_deadline_rollback_gate.h from the patched
tree; OUT/<arm>/ gets a copy with one edit, anchored on text that occurs exactly once.  The R1 and R3 edits are
those of experiments/host_tests/rule_removal/build_ablation.py, the per-UE containment removal is
mutate.py's no-per-ue-containment, and the permit-at-timeout edit is the core hunk of
src/oai/variants/permit-at-timeout.patch.  Writes OUT/arms.json: arm -> files changed, compile macros, unified diff.
"""
import difflib, json, shutil, subprocess, sys
from pathlib import Path

SRC, OUT, MUTATE = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
FILES = ["nr_ebar_deadline.c", "nr_ebar_deadline.h", "nr_ebar_sc_exchange.h", "nr_ebar_deadline_rollback_gate.h"]

def once(s, a, what):
    n = s.count(a)
    if n != 1:
        sys.exit(f"{what}: anchor found {n} times, expected 1")

def sub(s, old, new, what):
    once(s, old, what)
    return s.replace(old, new)

# R1 (build_ablation.py A1_OLD/A1_NEW): authorize_check builds only the candidate's own claim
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
# R3 (build_ablation.py A3_OLD/A3_NEW): the key confirmation settles the holding
A3_OLD = """  r->security_confirmed=true;r->confirmed=now;
  if(r->resource_released)r->phase=DL_DONE;"""
A3_NEW = """  r->security_confirmed=true;r->confirmed=now;
#ifdef ABLATE_A3
  r->resource_released=true;r->phase=DL_DONE; /* release-at-confirm (rule A3 removed) */
#endif
  if(r->resource_released)r->phase=DL_DONE;"""
# the two halves of R1 separately (SPIN rows A1c and N1), at the end of authorize_check only
AUTH_TAIL = """  if(holders>=c->cap_k)return DL_BUSY;
  return caps_check(c,v,nv);
}
ebar_dl_result ebar_dl_authorize("""
COV_NEW = """  if(holders>=c->cap_k)return DL_BUSY;
  return DL_OK; /* arm A1c: coverage removed, holders gate kept */
}
ebar_dl_result ebar_dl_authorize("""
HG_NEW = """  return caps_check(c,v,nv); /* arm N1: holders gate removed, coverage kept */
}
ebar_dl_result ebar_dl_authorize("""
# resumption without its complete-family test (SPIN row N2)
RS_OLD = "  if(!quarantine_preserves_all_claims(c))return;\n  c->version++;c->resume_count++;"
RS_NEW = "  /* arm N2: no complete-family test */\n  c->version++;c->resume_count++;"
# permit-at-timeout.patch, core hunk
PTO1_OLD = "{ return !o->carried && (o->state==DL_ORD_BOOKED || o->state==DL_ORD_TIMEOUT); }"
PTO1_NEW = "{ return !o->carried && o->state==DL_ORD_BOOKED; }  /* a timed-out booking returns its permit */"
PTO2_OLD = """  if(c->isolate_ordinary_overrun && o->state==DL_ORD_TIMEOUT)
    out->hi=UINT64_MAX;  /* unknown release: never reuse its promised end */
"""
PTO2_NEW = "  /* no UINT64_MAX claim for a timed-out booking */\n"
# rule R4 removed: the rollback gate ignores the stage (gated on the missing CU evidence alone)
R4_OLD = """  return stage == EBAR_DL_XN_FAIL_PREPARATION
         && origin == EBAR_DL_RIDE_XN"""
R4_NEW = """  (void)stage; /* arm A4: rule R4 removed, any stage is eligible */
  return origin == EBAR_DL_RIDE_XN"""

ARMS = {
    "base": ({}, []),
    "A1": ({"nr_ebar_deadline.c": [(A1_OLD, A1_NEW)]}, ["-DABLATE_A1"]),
    "A1c": ({"nr_ebar_deadline.c": [(AUTH_TAIL, COV_NEW)]}, []),
    "N1": ({"nr_ebar_deadline.c": [(AUTH_TAIL, HG_NEW)]}, []),
    "A3": ({"nr_ebar_deadline.c": [(A3_OLD, A3_NEW)]}, ["-DABLATE_A3"]),
    "N2": ({"nr_ebar_deadline.c": [(RS_OLD, RS_NEW)]}, []),
    "PTO": ({"nr_ebar_deadline.c": [(PTO1_OLD, PTO1_NEW), (PTO2_OLD, PTO2_NEW)]}, []),
    "A4": ({"nr_ebar_deadline_rollback_gate.h": [(R4_OLD, R4_NEW)]}, ["-DOAI_EBAR_XN_ROLLBACK"]),
    "XRB": ({}, ["-DOAI_EBAR_XN_ROLLBACK"]),   # unmodified, rollback compiled in (CMake option ON)
    "A2": ({}, ["-DARM_R2"]),                   # explorer: settlement keyed on the phase (see explore_room.c)
    "X2": ("mutate:no-per-ue-containment", []),
}

report = {}
OUT.mkdir(parents=True, exist_ok=True)
for arm, (edits, macros) in ARMS.items():
    d = OUT / arm
    if d.exists():
        shutil.rmtree(d)
    d.mkdir()
    for f in FILES:
        shutil.copy2(SRC / f, d / f)
    diffs = []
    if isinstance(edits, str):
        name = edits.split(":", 1)[1]
        before = (d / "nr_ebar_deadline.c").read_text()
        subprocess.run([sys.executable, str(MUTATE), name, str(d / "nr_ebar_deadline.c")], check=True,
                       stdout=subprocess.DEVNULL)
        after = (d / "nr_ebar_deadline.c").read_text()
        diffs.append("".join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                                  "a/nr_ebar_deadline.c", "b/nr_ebar_deadline.c")))
    else:
        for f, pairs in edits.items():
            before = (d / f).read_text().replace("\r\n", "\n")
            s = before
            for old, new in pairs:
                s = sub(s, old, new, f"{arm}:{f}")
            (d / f).write_text(s)
            diffs.append("".join(difflib.unified_diff(before.splitlines(True), s.splitlines(True), "a/" + f, "b/" + f)))
    report[arm] = {"macros": macros, "diff": "".join(diffs)}
(OUT / "arms.json").write_text(json.dumps(report, indent=1))
print(" ".join(ARMS))
