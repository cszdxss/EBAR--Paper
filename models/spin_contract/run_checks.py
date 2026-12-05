#!/usr/bin/env python3
"""Run the SPIN configurations of ebar.pml and write RESULTS.json and trails/ (event lists).

Each row expects PASS or a VIOLATION of a named property; a violation is searched again for the shortest trail
(-DREACH, pan -i) and replayed with spin -t -p -g.

Usage (Linux, SPIN 6.5.2 and gcc):
    python3 run_checks.py --out DIR                  # every row -> DIR/RESULTS.json, DIR/trails/
    python3 run_checks.py --out DIR --only C1,A1     # selected rows, merged into DIR/RESULTS.json
    python3 run_checks.py --out DIR --memlim 3000    # memory bound in MB for every selected row
Without --out, DIR is this directory. The SPIN binary is taken from $SPIN, else from PATH.

Storage, fixed per row (both store every state exactly):
    collapse  gcc -DCOLLAPSE, pan -w24
    ma        minimized automaton, gcc -DMA=<state-vector bytes>; the size is read from a short COLLAPSE run
Compile: gcc -O2 -DSAFETY -DNOREDUCE -DMEMLIM=<bound> <storage> [-DREACH] -o pan pan.c; run: pan -m100000 [-i].
A run that reaches its memory bound or the depth bound is recorded as not completed.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPIN = os.environ.get("SPIN") or shutil.which("spin") or "spin"
MODEL = HERE / "ebar.pml"
OUT = HERE
TRAILS = OUT / "trails"
MEMLIM = 5000
DEPTH = 100000

EVAL = {"ISOLATE": 1, "FIX_INV": 1, "RESUME": 1, "ROLLBACK": 0}
# The evaluated design. C: dedicated refresh and consuming F1 handover, with the collection of a refresh that fails
# before authorization (B2) and its report rule (REPORT). X: dedicated refresh and outgoing Xn handover that takes
# the refresh over (XNRIDE, B1), with Xn answers naming their preparation (XNANS), re-establishment before the
# commit point (XREEST), the deferred re-install (XDEFER), and the collection rules.
C = dict(B2=1, REPORT=1)
X = dict(XNRIDE=1, B1=1, XNANS=1, XREEST=1, XDEFER=1, B2=1, REPORT=1)
F1 = dict(FAULTS=1, FMASK=1, MAXF=1)   # one fault, on UE1 (UE0 in the model)

# (name, group, defines, expect, expected_property, storage, purpose)
MATRIX = [
    # --- the evaluated rules: dedicated refresh and consuming F1 handover ---------------------------------------
    ("C1", "contract", dict(KCAP=1, CHECK_COMPLETE=1, **C), "pass", None, "collapse",
     "healthy, two refreshes, K=1: invariants and completion"),
    ("C2", "contract", dict(KCAP=1, ORD=1, CHECK_COMPLETE=1, **C), "pass", None, "collapse",
     "healthy, two refreshes plus an ordinary booking, K=1: invariants and completion"),
    ("C3", "contract", dict(KCAP=2, ORD=1, CHECK_COMPLETE=1, **C), "pass", None, "collapse",
     "healthy, three claimants at K=2 (capacity contends): invariants and completion"),
    ("C4", "contract", dict(KCAP=1, FAULTS=1, FMASK=3, MAXF=2, **C), "pass", None, "ma",
     "faults on both refreshes, K=1: invariants and termination"),
    ("C5", "contract", dict(KCAP=1, ORD=1, FAULTS=1, FMASK=7, MAXF=2, **C), "pass", None, "ma",
     "faults on all three claimants, K=1: invariants and termination"),
    ("C6", "contract", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=8, **C), "pass", None, "ma",
     "one fault on any of three claimants, K=2 (capacity contends): invariants and termination"),
    ("C6d7", "contract", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=7, **C), "pass", None, "ma",
     "C6 with the deadline DL=7"),
    ("C6d6", "contract", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=6, **C), "pass", None, "ma",
     "C6 with the deadline DL=6"),
    ("C7", "contract", dict(KCAP=2, FAULTS=1, FMASK=1, MAXF=3, CHECK_CONTAIN=1, **C), "pass", None, "ma",
     "two refreshes at K=2, up to three faults on UE1: no hard stop reaches UE2"),
    ("C8", "contract", dict(KCAP=1, **F1, **C), "pass", None, "collapse",
     "one fault on UE1, K=1: a refresh that fails before authorization is reported, collected and offered again"),
    ("D1", "contract", dict(KCAP=1, ORD=1, FAULTS=1, FMASK=7, MAXF=2, ISOLATE=0, RESUME=0, FIX_INV=0, **C), "pass", None,
     "collapse", "default flags (isolation and resumption off): invariants and termination"),
    # --- the evaluated rules: Xn handover that takes the refresh over --------------------------------------------
    ("XN0", "xn", dict(KCAP=1, CHECK_COMPLETE=1, **X), "pass", None, "collapse",
     "Xn takeover, healthy, K=1: invariants, ONCE, DERIV, KEYOPEN, PREPEND, NHACC, G1 and completion"),
    ("XN1", "xn", dict(KCAP=1, FAULTS=1, FMASK=3, MAXF=2, **X), "pass", None, "ma",
     "Xn takeover, faults on both refreshes (two), K=1"),
    ("XN2", "xn", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=8, **X), "pass", None, "ma",
     "Xn takeover with an ordinary booking at K=2, one fault on any of three claimants"),
    ("XN2d7", "xn", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=7, **X), "pass", None, "ma",
     "XN2 with the deadline DL=7"),
    ("XN2d6", "xn", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=6, **X), "pass", None, "ma",
     "XN2 with the deadline DL=6"),
    ("XN2d5", "xn", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=5, **X), "pass", None, "ma",
     "XN2 with the deadline DL=5"),
    ("XN2d4", "xn", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=7, MAXF=1, DL=4, **X), "pass", None, "ma",
     "XN2 with the deadline DL=4"),
    ("XN3", "xn", dict(KCAP=1, **F1, **X), "pass", None, "collapse",
     "Xn takeover, one fault on UE1, K=1"),
    ("XN4", "xn", dict(KCAP=1, FAULTS=1, FMASK=1, MAXF=2, **X), "pass", None, "ma",
     "Xn takeover, two faults on UE1, K=1"),
    # --- a check that the other checks may cover -----------------------------------------------------------------
    ("N1", "redundancy", dict(KCAP=1, ORD=1, FAULTS=1, FMASK=7, MAXF=2, ABL_HG=1, **C), "pass", None, "ma",
     "holders gate removed, coverage kept: every invariant including FEAS still holds"),
    ("N2", "redundancy", dict(KCAP=1, ORD=1, FAULTS=1, FMASK=7, MAXF=2, ABL_RS=1, **C), "pass", None, "ma",
     "resumption without its complete-family test: no observable effect (with at most three claims and K<=2 a release never leaves an infeasible family, so the test cannot be exercised)"),
    ("N2p", "redundancy", dict(KCAP=1, ORD=1, FAULTS=1, FMASK=7, MAXF=2, ABL_RS=1, CHK_FEAS=0, **C), "pass", None, "ma",
     "same, physical invariants only: the check anchored at the authorized claim still prevents a physical violation"),
    ("A5a", "redundancy", dict(KCAP=1, ABL_COLA=1, CHK_COLL=0, FAULTS=1, FMASK=1, MAXF=2, **C), "pass", None, "collapse",
     "collection without the 'never authorized' condition: the model does not distinguish this condition"),
    ("A5h", "redundancy", dict(KCAP=1, ABL_COLH=1, CHK_COLL=0, FAULTS=1, FMASK=1, MAXF=2, **C), "pass", None, "collapse",
     "collection without the 'holds nothing' condition: the model does not distinguish this condition"),
    # --- one rule removed ------------------------------------------------------------------------------------------
    ("A1", "removal", dict(KCAP=1, ABL_R1=1, CHK_FEAS=0, **C), "violation", "CAP", "collapse",
     "no cross-claim recheck at authorization (holders gate and coverage removed): two live holders"),
    ("A1f", "removal", dict(KCAP=1, ABL_R1=1, **C), "violation", "FEAS", "collapse",
     "same removal, all invariants: the open account first holds an infeasible family"),
    ("A1c", "removal", dict(KCAP=1, ABL_COV=1, CHECK_COMPLETE=1, CHK_FEAS=0, **C), "violation", "COMPLETE", "collapse",
     "coverage removed, holders gate kept: a replacement takes another task's reserved window"),
    ("A1cf", "removal", dict(KCAP=1, ABL_COV=1, **C), "violation", "FEAS", "collapse",
     "same removal, all invariants: the open account holds an infeasible family"),
    ("A2", "removal", dict(KCAP=1, ABL_R2=1, **C), "violation", "SOUND", "collapse",
     "R2 removed on the same-cell exchange: a delayed command response settles a live holding"),
    ("A3", "removal", dict(KCAP=1, ABL_R3=1, **C), "violation", "SOUND", "collapse",
     "R3 removed: key confirmation settles the holding before release"),
    # SOUND and CAP are not checked in A4: with them on, the shortest trail violates CAP first.
    ("A4", "removal", dict(KCAP=2, ABL_R4=1, CHK_SOUND=0, CHK_CAP=0, **F1, **X), "violation", "ONCE", "collapse",
     "re-arm after the commit point (stage test removed; SOUND and CAP not checked)"),
    ("A5", "removal", dict(KCAP=1, ABL_COLA=1, ABL_COLH=1, CHK_COLL=0, FAULTS=1, FMASK=1, MAXF=2, **C), "violation", None,
     "collapse", "collection of any failed record (both conditions removed), all invariants"),
    ("A5o", "removal", dict(KCAP=1, ABL_COLA=1, ABL_COLH=1, CHK_COLL=0, CHK_SOUND=0, CHK_CAP=0, FAULTS=1, FMASK=1, MAXF=2, **C),
     "violation", "ONCE", "collapse",
     "same, SOUND and CAP not checked (with them, the shortest trail violates SOUND first): the NH is sent twice"),
    ("A5s", "removal", dict(KCAP=1, ABL_COLA=1, ABL_COLH=1, CHK_COLL=0, CHK_ONCE=0, FAULTS=1, FMASK=1, MAXF=2, **C),
     "violation", "SOUND", "collapse", "same, ONCE not checked: a record that still holds a live procedure is collected"),
    ("A5r", "removal", dict(KCAP=1, ABL_COLA=1, ABL_COLR=1, CHK_COLL=0, FAULTS=1, FMASK=1, MAXF=2, **C), "violation", "ONCE",
     "collapse", "collection of an authorized record that is released and unconfirmed ('holds nothing' read as no unreleased holding)"),
    ("A6", "removal", dict(KCAP=1, ABL_LATE=1, **F1, **C), "violation", "G1", "collapse",
     "a second task accepted after the last authorization instant"),
    ("A7", "removal", dict(KCAP=1, ABL_F3=1, **F1, **C), "violation", "REPORTED", "collapse",
     "collection callable at any step, before the failure is reported"),
    ("A8", "removal", dict(KCAP=1, ABL_R5=1, CHK_DERIV=0, **F1, **X), "violation", "ONCE", "collapse",
     "pair test removed: a second derivation toward the same cell parameters is allowed and used"),
    ("A8d", "removal", dict(KCAP=1, ABL_R5=1, CHK_ONCE=0, **F1, **X), "violation", "DERIV", "collapse",
     "pair test removed, ONCE not checked: a derivation toward cell parameters whose key was given away"),
    ("A9", "removal", dict(KCAP=1, ABL_KEEP5=1, CHK_DERIV=0, **F1, **X), "violation", "ONCE", "collapse",
     "the set of used cell parameters cleared at a new offer instead of staying with the material"),
    ("A10", "removal", dict(KCAP=1, ABL_F2=1, **F1, **X), "violation", None, "collapse",
     "an Xn answer is applied to the preparation open now, all checks"),
    ("A10o", "removal", dict(KCAP=1, ABL_F2=1, CHK_KO=0, **F1, **X), "violation", "ONCE", "collapse",
     "same, KEYOPEN not checked"),
    ("A10k", "removal", dict(KCAP=1, ABL_F2=1, CHK_ONCE=0, **F1, **X), "violation", "KEYOPEN", "collapse",
     "same, ONCE not checked (ONCE and KEYOPEN break in the same step; ONCE is asserted first)"),
    ("A11", "removal", dict(KCAP=1, ABL_F1=1, **F1, **X), "violation", "PREPEND", "collapse",
     "only a re-establishment in the source cell ends the preparation"),
    ("A12", "removal", dict(KCAP=1, ABL_F4=1, **F1, **X), "violation", "NHACC", "collapse",
     "while the re-install is pending the UE counts as having no task"),
    # --- boundaries of containment -------------------------------------------------------------------------------
    ("X1", "boundary", dict(KCAP=2, FAULTS=1, FMASK=1, MAXF=1, CHECK_CONTAIN=1, ISOLATE=0, **C), "violation", "CONTAIN",
     "collapse", "isolation off (default): UE1 in the fault set, its fallback expires unauthorized and stops UE2's accepted refresh"),
    ("X2", "boundary", dict(KCAP=2, FAULTS=1, FMASK=1, MAXF=1, CHECK_CONTAIN=1, FIX_INV=0, **C), "violation", "CONTAIN",
     "collapse", "isolation on, invalidation without the per-UE containment: clearing UE1's context stops UE2"),
    ("X3", "boundary", dict(KCAP=1, FAULTS=1, FMASK=1, MAXF=1, CHECK_CONTAIN=1, **C), "violation", "CONTAIN", "collapse",
     "K=1: UE1's quarantined holding blocks UE2's overlapping refresh"),
    ("X4", "boundary", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=4, MAXF=1, CHECK_CONTAIN=1, **C), "violation", "CONTAIN",
     "collapse", "K=2: a third UE's timed-out ordinary booking is quarantined and stops the account for both refreshes"),
    ("X5", "boundary", dict(KCAP=1, DELAY1=1, CHECK_COMPLETE=1, **C), "violation", "COMPLETE", "collapse",
     "healthy but evidence may lag one slot: release booked at the holding end fails the task"),
    # --- reachability witnesses ----------------------------------------------------------------------------------
    ("W1", "witness", dict(KCAP=1, CHECK_COMPLETE=1, WIT=1, **C), "violation", "WITNESS", "collapse",
     "a consuming handover completes the accepted refresh"),
    ("W2", "witness", dict(KCAP=1, CHECK_COMPLETE=1, WIT=2, **C), "violation", "WITNESS", "collapse",
     "a movement is refused for capacity and the preserved fallback completes"),
    ("W3", "witness", dict(KCAP=1, CHECK_COMPLETE=1, WIT=3, **C), "violation", "WITNESS", "collapse",
     "a command response arrives after key confirmation and gets no settlement authority"),
    ("W5", "witness", dict(KCAP=1, FAULTS=1, FMASK=1, MAXF=1, WIT=5, **C), "violation", "WITNESS", "collapse",
     "capacity stop after a committed failure, reopened by late release evidence, UE2 completes"),
    ("W6", "witness", dict(KCAP=2, FAULTS=1, FMASK=1, MAXF=1, WIT=6, **C), "violation", "WITNESS", "collapse",
     "UE1's committed refresh fails and UE2 is authorized afterwards and completes"),
    ("W7", "witness", dict(KCAP=2, ORD=1, FAULTS=1, FMASK=4, MAXF=1, WIT=7, **C), "violation", "WITNESS", "collapse",
     "an ordinary booking times out, stops the account, and its late release reopens it"),
    ("W8", "witness", dict(KCAP=1, WIT=8, **F1, **C), "violation", "WITNESS", "collapse",
     "UE1's first task fails ARMED, is collected, a second task on the same NH completes"),
    ("W9", "witness", dict(KCAP=1, WIT=9, **F1, **X), "violation", "WITNESS", "collapse",
     "refused preparation, re-armed, the refresh completes"),
    ("W10", "witness", dict(KCAP=1, WIT=10, **F1, **X), "violation", "WITNESS", "collapse",
     "preparation unanswered at the end of the holding, cancelled and re-armed, the refresh completes"),
    ("W11", "witness", dict(KCAP=1, WIT=11, **F1, **X), "violation", "WITNESS", "collapse",
     "failure after the commit point: one failure record, no re-arm"),
    ("W12", "witness", dict(KCAP=1, WIT=12, **F1, **X), "violation", "WITNESS", "collapse",
     "Xn authorization undone, the task fails ARMED, is collected, a second task completes; the set of used cell parameters is non-empty"),
]

PROPS = [  # (substring in the violated assertion, name); first match wins
    ("zKO", "KEYOPEN"), ("zPE", "PREPEND"), ("zRP", "REPORTED"), ("zNA", "NHACC"),
    ("zG1", "G1"), ("zCOL", "COLLECT"), ("zDER", "DERIV"), ("zW", "WITNESS"),
    ("||broken)", "FEAS"), ("use[0]", "ONCE"), ("ph[0]!=3", "DONE"), ("gdone", "ABSORB"),
    ("held[0]&& !(rel[0])", "SOUND"), ("(ordlive) ?", "CAP"), ("now==", "HORIZON"),
    ("(ph[0]>=3)", "TERMINATION"), ("grefused", "WITNESS"), ("glateack", "WITNESS"),
    ("grolled", "WITNESS"), ("gcapstop", "WITNESS"), ("gresumed", "WITNESS"), ("gauthafter", "WITNESS"),
    ("pk[", "WITNESS"), ("(ph[0]==3)&&(ph[1]==3)", "COMPLETE"), ("(ph[1]==3)", "CONTAIN"),
]


def classify(text):
    """Property of a failed assertion. pan prints conditional expressions as `a ? b : c` and spin -t as
    `a -> b : c`, with different spacing; both are normalized before the substrings above are matched."""
    norm = lambda t: t.replace("->", "?").replace(" ", "")
    t = norm(text)
    return next((n for s, n in PROPS if norm(s) in t), "UNKNOWN")


def defines(d):
    full = dict(EVAL)
    full.update(d)
    return [f"-D{k}={v}" for k, v in full.items()]


def sh(args, cwd, timeout=None):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def parse(out):
    r = {}
    m = re.search(r"State-vector (\d+) byte, depth reached (\d+), errors: (\d+)", out)
    if m:
        r["state_vector_bytes"], r["depth"], r["errors"] = map(int, m.groups())
    for key, pat in [("states_stored", r"([\d.e+]+) states, stored"),
                     ("states_matched", r"([\d.e+]+) states, matched"),
                     ("transitions", r"([\d.e+]+) transitions")]:
        m = re.search(pat, out)
        if m:
            r[key] = int(float(m.group(1)))
    m = re.search(r"([\d.]+)\s+total actual memory usage", out)
    if m:
        r["memory_mb"] = float(m.group(1))
    m = re.findall(r"elapsed time ([\d.e+]+) seconds", out)
    if m:
        r["search_seconds"] = float(m[-1])
    m = re.search(r"assertion violated (.*?) \(at depth", out)
    if m:
        r["violated"] = classify(m.group(1))
        r["assertion"] = m.group(1)[:400]
    r["search_complete"] = ("Full statespace search for" in out and "search not completed" not in out
                            and "reached -DMEMLIM bound" not in out and "out of memory" not in out
                            and "max search depth too small" not in out)
    return r


STEP_WORDS = [
    # Xn answers, re-establishment, deferred re-install
    (r"ps\[(\d)\]=P_ACKD", "env: the target acknowledges preparation {0} (the Acknowledge is in flight)"),
    (r"msg\[\d+\]=0; cu_ack\((\d),(\d)\)", "CU: handles an Xn Acknowledge / command response naming UE{0} procedure {1}"),
    (r"greest\[CUR\((\d)\)\]=1; xn_failed", "UE{0} re-establishes before the commit point: ending, cancel, re-arm"),
    (r"greest\[CUR\((\d)\)\]=1; update", "UE{0} re-establishes in another cell: the preparation goes on (removal)"),
    (r"gout\[(\d)\]=1", "UE{0}: plain handover during the pending re-install takes the NH (removal)"),
    # Xn takeover and collection (their lines also contain the patterns below)
    (r"REP_OK\((\d)\) && R5OK\(\d,(\d)\)", "UE{0}: Xn handover authorized, key derived toward cell parameters {1}, Handover Request sent"),
    (r"ps\[(\d)\]=P_SENT; use\[\d\]\+\+; if :: \(gaw", "procedure {0} passes its commit point: command with the key sent to the UE"),
    (r"COLLECTABLE\((\d)\)", "CU: UE{0}'s failed record is collected"),
    (r"REOFFER_OK\((\d),(\d+)\)", "caller: a second task on the same NH is accepted for UE{0}, planned start {1}"),
    (r"ph\[(\d)\]==T_ARMED -> fl\+\+; task_failure", "fault: UE{0} loses qualification while ARMED"),
    (r"REP_OK\((\d)\)", "UE{0}: qualified movement replaces the fallback (opportunistic authorization, consuming handover dispatched)"),
    (r"FB_OK\((\d)\)", "UE{0}: timer authorizes the dedicated fallback"),
    (r"cu_ack\((\d),(\d)\)", "CU: command-delivery response of UE{0} procedure {1}"),
    (r"cu_conf\((\d),(\d)\)", "CU: key confirmation of UE{0} procedure {1}"),
    (r"cu_ret\((\d),(\d)\)", "CU: release evidence of UE{0} procedure {1}"),
    (r"cu_pfail\((\d),(\d)\)", "CU: preparation-failure report of UE{0} procedure {1}"),
    (r"cu_cfail\((\d),(\d)\)", "CU: after-command failure report of UE{0} procedure {1}"),
    (r"now\+\+", "tick (+1 slot) and watchdog"),
    (r"ps\[(\d)\]=P_SENT", "env: procedure {0} derives the key from the accepted NH, command sent"),
    (r"ps\[(\d)\]=P_APPLIED", "env: UE applies the key of procedure {0}"),
    (r"ps\[(\d)\]==P_APPLIED -> ps\[\d\]=P_REL", "env: procedure {0} physically released"),
    (r"ps\[(\d)\]=P_PFAIL", "fault: procedure {0} preparation refused"),
    (r"ps\[(\d)\]=P_CFAIL", "fault: procedure {0} fails after the command was built"),
    (r"ps\[(\d)\]==P_SENT -> ps\[\d\]=P_REL", "fault: procedure {0} released without the UE applying"),
    (r"ps\[(\d)\]==P_CFAIL -> ps\[\d\]=P_REL", "env: procedure {0} silently cleaned up"),
    (r"req\[(\d)\]=1", "env: movement request for UE{0}"),
    (r"invalidate\((\d)\)", "fault: UE{0} context cleared"),
    (r"msg\[(\d+)\]=0; fl\+\+", "fault: evidence message {0} lost"),
    (r"due\[0\]=i", "choose UE0 due"), (r"due\[1\]=i", "choose UE1 due"),
    (r"ph\[0\]=T_ARMED", "both activations accepted (install)"),
    (r"timeout", "quiescent at the horizon"),
]


def render(trail_text, src_lines):
    steps = []
    for line in trail_text.splitlines():
        m = re.search(r"ebar\.pml:(\d+)", line)
        if not m or "proc" not in line:
            continue
        src = src_lines[int(m.group(1)) - 1].strip()
        for pat, words in STEP_WORDS:
            mm = re.search(pat, src)
            if mm:
                steps.append(words.format(*mm.groups()))
                break
    out, prev = [], None
    for s in steps:
        if s != prev:
            out.append(s)
        prev = s
    return out


def vector_bytes(work, flags):
    """State-vector size of a row: a COLLAPSE build with a 64 MB bound stops at once and prints it."""
    w = Path(tempfile.mkdtemp(prefix="ebar-vec-"))
    shutil.copy(work / "ebar.pml", w / "ebar.pml")
    sh([SPIN, "-a"] + flags + ["ebar.pml"], w)
    sh(["gcc", "-O2", "-DSAFETY", "-DNOREDUCE", "-DMEMLIM=64", "-DCOLLAPSE", "-o", "pan", "pan.c"], w)
    p = sh(["./pan", f"-m{DEPTH}", "-w18"], w, timeout=600)
    shutil.rmtree(w)
    m = re.search(r"State-vector (\d+) byte", p.stdout)
    if not m:
        raise RuntimeError("no state-vector size: " + p.stdout[-800:])
    return int(m.group(1))


def run(name, d, expect, storage, workroot):
    work = workroot / name
    work.mkdir()
    shutil.copy(MODEL, work / "ebar.pml")
    flags = defines(d)
    t0 = time.time()
    a = sh([SPIN, "-a"] + flags + ["ebar.pml"], work)
    if a.returncode:
        return {"error": "spin -a failed", "stderr": a.stderr[-2000:]}
    viol = expect == "violation"
    cc = ["gcc", "-O2", "-DSAFETY", "-DNOREDUCE", f"-DMEMLIM={MEMLIM}"] + (["-DREACH"] if viol else [])
    cc += ["-DCOLLAPSE"] if storage == "collapse" else [f"-DMA={vector_bytes(work, flags)}"]
    cc += ["-o", "pan", "pan.c"]
    c = sh(cc, work)
    if c.returncode:
        return {"error": "gcc failed", "stderr": c.stderr[-2000:]}
    pan = ["./pan", f"-m{DEPTH}"] + (["-w24"] if storage == "collapse" else []) + (["-i"] if viol else [])
    p = sh(pan, work)
    res = parse(p.stdout)
    res.update({"storage": {"collapse": "COLLAPSE", "ma": "minimized automaton"}[storage],
                "spin_a": "spin -a " + " ".join(flags) + " ebar.pml", "compile": " ".join(cc), "pan": " ".join(pan),
                "seconds": round(time.time() - t0, 1), "pan_tail": p.stdout[-1500:]})
    if res.get("errors") and (work / "ebar.pml.trail").exists():
        t = sh([SPIN, "-t", "-p", "-g"] + flags + ["ebar.pml"], work)
        TRAILS.mkdir(parents=True, exist_ok=True)
        (TRAILS / f"{name}.trail.txt").write_text(t.stdout)
        res["trace"] = render(t.stdout, (work / "ebar.pml").read_text().splitlines())
        (TRAILS / f"{name}.events.txt").write_text("\n".join(res["trace"]) + "\n")
        # With pan -i the saved trail is the last (shortest) error, which may violate a different assertion than
        # the first one pan printed; the property is taken from the replayed trail.
        res["first_reported"] = res.get("violated")
        m = re.search(r"spin: text of failed assertion: (.*)", t.stdout)
        if m:
            res["violated"] = classify(m.group(1))
            res["assertion"] = m.group(1)[:400]
        m = re.search(r"trail ends after (\d+) steps", t.stdout)
        if m:
            res["trail_steps"] = int(m.group(1))
    return res


def main():
    import argparse
    global OUT, TRAILS, MEMLIM
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated row names; rerun them and merge into RESULTS.json")
    ap.add_argument("--out", help="output directory for RESULTS.json and trails/ (default: this directory)")
    ap.add_argument("--memlim", type=int, help=f"memory bound in MB for every row (default {MEMLIM})")
    args = ap.parse_args()
    if args.memlim:
        MEMLIM = args.memlim
    only = set(args.only.split(",")) if args.only else None
    if args.out:
        OUT = Path(args.out).resolve()
        OUT.mkdir(parents=True, exist_ok=True)
        TRAILS = OUT / "trails"
    subprocess.run(["python3", str(HERE / "gen_model.py")], check=True)
    version = sh([SPIN, "-V"], HERE).stdout.strip()
    results = []
    if only and (OUT / "RESULTS.json").exists():
        results = [r for r in json.loads((OUT / "RESULTS.json").read_text())["runs"] if r["name"] not in only]
    with tempfile.TemporaryDirectory(prefix="ebar-spin-") as tmp:
        root = Path(tmp)
        for name, group, d, expect, prop, storage, purpose in MATRIX:
            if only and name not in only:
                continue
            r = run(name, d, expect, storage, root)
            got = "violation" if r.get("errors") else ("pass" if r.get("errors") == 0 else "error")
            if got == "pass" and not r.get("search_complete"):
                got = "not completed"
            ok = (got == expect) and (prop is None or r.get("violated") == prop)
            rec = {"name": name, "group": group, "defines": dict(EVAL, **d), "expect": expect,
                   "expected_property": prop, "purpose": purpose, "outcome": got, "as_expected": ok,
                   "memlim_mb": MEMLIM, **r}
            results.append(rec)
            (OUT / "RESULTS.json").write_text(json.dumps({"spin": version, "runs": results}, indent=1))
            print(f"{name:6} {group:10} expect={expect:9} got={got:13} prop={r.get('violated', '-'):9} "
                  f"states={r.get('states_stored', '?'):>11} depth={r.get('depth', '?'):>3} t={r.get('seconds', '?')}s "
                  f"{r.get('storage', '?')}  {'OK' if ok else '*** UNEXPECTED ***'}", flush=True)
    order = [m[0] for m in MATRIX]
    results.sort(key=lambda r: order.index(r["name"]))
    (OUT / "RESULTS.json").write_text(json.dumps({"spin": version, "model": "ebar.pml (written by gen_model.py)",
                                                  "runs": results}, indent=1))


if __name__ == "__main__":
    main()
