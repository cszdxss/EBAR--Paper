#!/usr/bin/env python3
"""Append one record to STARTED.jsonl (when a run begins) or MANIFEST.jsonl (when it ends).

    record.py start FILE TAG SCENARIO LABEL IMAGE START_UTC OPTIONS PLAN PLAN_LINE ATTEMPT LOADAVG
    record.py end   FILE TAG SCENARIO LABEL IMAGE START_UTC END_UTC DRIVER_RC STATUS OPTIONS PLAN PLAN_LINE ATTEMPT LOADAVG_START LOADAVG_END

PLAN, PLAN_LINE and ATTEMPT are empty for a run that was started by hand.
"""
import json
import sys


def num(x):
    return int(x) if x not in ("", None) else None


kind, path = sys.argv[1], sys.argv[2]
a = sys.argv[3:]
if kind == "start":
    tag, scen, label, image, t0, opts, plan, line, attempt, load = a[:10]
    rec = dict(tag=tag, scenario=scen, label=label, image=image, start_utc=t0, options=opts, plan=plan or None,
               plan_line=num(line), attempt=num(attempt), loadavg_start=load)
else:
    tag, scen, label, image, t0, t1, rc, status, opts, plan, line, attempt, load0, load1 = a[:14]
    rec = dict(tag=tag, scenario=scen, label=label, image=image, start_utc=t0, end_utc=t1, driver_rc=int(rc), status=status,
               options=opts, plan=plan or None, plan_line=num(line), attempt=num(attempt), loadavg_start=load0, loadavg_end=load1)
with open(path, "a", encoding="utf-8") as fh:
    fh.write(json.dumps(rec) + "\n")
