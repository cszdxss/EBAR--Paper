"""The runs of the series, shared by the analysis scripts.

plan.tsv lists the runs, one line per plan line in the order of the plan: run id, series, scenario, label, image
symbol, options, start and end (UTC) and the host's load average at start and end.  The run id is the directory name
in runs/.  The scripts of the main series read the lines of series `main`; runs.py reads the others.
"""
import json
import re
from pathlib import Path

SUMMARY = "results"                                    # default output directory of the scripts
PLAN = "plan.tsv"
INTERNAL_FIELDS = ("counted", "not_counted_reason", "manifest_status")


def plan_rows(path, series="main"):
    """The lines of plan.tsv of one series (all lines when series is None) as dicts, in plan order; plan_line is the
    1-based position within the series."""
    lines = [x for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    head = lines[0].split("\t")
    rows = []
    for x in lines[1:]:
        f = x.split("\t")
        r = dict(zip(head, f + [""] * (len(head) - len(f))))
        if series is not None and r.get("series", series) != series:
            continue
        r["plan_line"] = len(rows) + 1
        rows.append(r)
    return rows


def plan_lines(path):
    """The plan lines (scenario, label, options) in order."""
    return [(r["scenario"], r["label"], " ".join(r.get("options", "").split())) for r in plan_rows(path)]


def run_status(run_dir):
    """The driver's status of a run (`status` of runs/<run id>/result.json), or None without a readable result.json."""
    try:
        return json.loads((Path(run_dir) / "result.json").read_text(encoding="utf-8")).get("status")
    except (OSError, ValueError):
        return None


def manifest(path, relabel=True):
    """The runs of plan.tsv as records (tag = run id, scenario, label, options, plan, plan_line, start/end, load, and
    the status read from runs/<run id>/result.json next to plan.tsv), in the order in which they ran (by start time)."""
    path = Path(path)
    out = []
    for r in plan_rows(path):
        out.append({"tag": r["run_id"], "scenario": r["scenario"], "label": r["label"], "options": r.get("options", ""),
                    "plan": path.name, "plan_line": r["plan_line"], "start_utc": r.get("start_utc") or None,
                    "end_utc": r.get("end_utc") or None, "status": run_status(path.parent / "runs" / r["run_id"]),
                    "loadavg_start": r.get("loadavg_start") or None, "loadavg_end": r.get("loadavg_end") or None})
    return sorted(out, key=lambda m: (m["start_utc"] or "", m["plan_line"]))


def counted(r):
    """True for a run that enters the tables (status OK in its result.json)."""
    return r.get("counted", True)


def public(rec):
    """A record as written: without the scripts' internal fields."""
    return {k: v for k, v in rec.items() if k not in INTERNAL_FIELDS}


HEX8 = re.compile(r"^[0-9a-f]{8}$")


def mask_key_tags(rec):
    """e1_summary record with the key tags of the CU-UP replaced by the names old / new / other<N>."""
    cu = rec.get("cuup") or {}
    names = {}
    if cu.get("old_tag"):
        names[cu["old_tag"]] = "old"
    if cu.get("new_tag") or (rec.get("e1_request") or {}).get("new_tag"):
        names[cu.get("new_tag") or rec["e1_request"]["new_tag"]] = "new"

    def name(v):
        if isinstance(v, str) and HEX8.match(v):
            names.setdefault(v, f"other{sum(n.startswith('other') for n in names.values()) + 1}")
            return names[v]
        return v

    def walk(o, key=None):
        if isinstance(o, dict):
            return {k: walk(v, k) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v, key) for v in o]
        return name(o) if key in ("old_tag", "new_tag", "from", "to") else o

    out = dict(rec)
    for k in ("cuup", "e1_request"):
        if k in out:
            out[k] = walk(out[k])
    return out
