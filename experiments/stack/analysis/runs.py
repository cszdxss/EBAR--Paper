"""The stored runs of the first-stack directories as records (DIRS: stack, stack_directed, stack_variants; ALL_DIRS: the
seven directories, with stack_reest, stack_du_release, stack_xn and stack_reoffer).

Each directory has plan.tsv (one line per run: run id, series, scenario, label, image symbol, options, start and end in
UTC, load average) and runs/<run id>/.  records() gives one dict per run: tag (the run id), scenario, label, image (the
symbol of the RAN image: EVAL, NO_REQUEST_CHECK, PERMIT_AT_TIMEOUT, BOOKINGS_BY_F1_ID, CUUP_ORIGINAL_ANSWER,
DEADLINE_15S, SOURCE_COMPLETE_ONLY, NO_REQUALIFY), options, series, directory, run_dir, start_utc, end_utc and status (the driver's
status in result.json).
"""
import json
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]
DIRS = ("stack", "stack_directed", "stack_variants")
ALL_DIRS = DIRS + ("stack_reest", "stack_du_release", "stack_xn", "stack_reoffer")


def plan(directory):
    lines = [x for x in (EXP / directory / "plan.tsv").read_text(encoding="utf-8").splitlines() if x.strip()]
    head = lines[0].split("\t")
    return [dict(zip(head, x.split("\t") + [""] * (len(head) - len(x.split("\t"))))) for x in lines[1:]]


def status(run_dir):
    try:
        return json.loads((run_dir / "result.json").read_text(encoding="utf-8")).get("status")
    except (OSError, ValueError):
        return None


def records(dirs=DIRS, series=None, scenarios=None):
    """The runs of the given directories in the order of their plan.tsv; series and scenarios filter when given."""
    out = []
    for dn in dirs:
        for r in plan(dn):
            if series is not None and r.get("series", "directed") not in series:
                continue
            if scenarios is not None and r["scenario"] not in scenarios:
                continue
            d = EXP / dn / "runs" / r["run_id"]
            out.append({"tag": r["run_id"], "scenario": r["scenario"], "label": r["label"], "image": r.get("image") or "EVAL",
                        "options": " ".join(r.get("options", "").split()), "series": r.get("series", "directed"),
                        "directory": dn, "run_dir": d, "start_utc": r.get("start_utc"), "end_utc": r.get("end_utc"),
                        "status": status(d)})
    return out


def arg(name, default):
    import sys
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default
