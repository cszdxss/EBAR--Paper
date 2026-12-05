#!/usr/bin/env python3
"""Copy the counted runs from the launcher's directory into an experiment directory.

    python3 store_runs.py LAUNCH_DIR EXPERIMENT_DIR [--manifest FILE] [--series NAME] [--lines A-B[,C-D...]]
                          [--scenarios NAME[,NAME...]] [--dry-run]

LAUNCH_DIR is the directory in which run_one.sh left runs/<run id>/ and MANIFEST.jsonl (testbed/oai); --manifest names
another manifest file.  EXPERIMENT_DIR is, for example, experiments/stack.  Every manifest record with status OK whose
run id is not yet in EXPERIMENT_DIR/plan.tsv is copied, restricted to the plan lines of --lines and the scenarios of
--scenarios when they are given, to EXPERIMENT_DIR/runs/<run id>/ in the form of the stored runs:

  - the logs of ebarxn-amf, ebarxn-smf, ebarxn-upf and ebarxn-source-cuup are not copied (no analysis reads them);
  - result.json loses the keys image, image_id, target_cucp_image, container_images and ue_images, and the image
    reference and image identity of each entry of containers (the switches read back from each container stay);
  - staged_fixture.json keeps the names of the staged files only;
  - every other file is copied unchanged.

Then one line per copied run is added to EXPERIMENT_DIR/plan.tsv, whose lines are kept in plan-line order (the file is
created when it does not exist).  The columns are those of the existing file; a new file gets run_id, series (only with --series),
scenario, label, image, options, plan_line, start_utc, end_utc.  image is the symbol of the RAN image (the --ran-image
option of the run; EVAL without it).  label is the plan line's label: for the second run of a plan line (attempt 2) the
suffix "r" that campaign.sh appends is removed; the run id keeps it.  plan_line is the line of plans/plan.tsv.  cell
(experiments/stack_reest) is the scenario followed by "evaluated" on EVAL and "control" on any other build.

The commands that filed the stored runs of the seven directories (from testbed/oai/):

  python3 scripts/store_runs.py . ../../experiments/stack --series main --lines 1-377
  python3 scripts/store_runs.py . ../../experiments/stack --series refresh_offered_again --lines 378-403 --scenarios RESUBMIT
  python3 scripts/store_runs.py . ../../experiments/stack --series deadline_15s --lines 378-403 --scenarios LW_ED,LW_WD,LW_MR,LW_WC
  python3 scripts/store_runs.py . ../../experiments/stack --series setup_answer_held --lines 497-506
  python3 scripts/store_runs.py . ../../experiments/stack --series no_takeover --lines 507-526
  python3 scripts/store_runs.py . ../../experiments/stack --series replanning --lines 527-546
  python3 scripts/store_runs.py . ../../experiments/stack_directed --lines 404-417
  python3 scripts/store_runs.py . ../../experiments/stack_variants --series variants --lines 418-466
  python3 scripts/store_runs.py . ../../experiments/stack_variants --series source_complete_only --lines 467-496
  python3 scripts/store_runs.py . ../../experiments/stack_reest --lines 547-606
  python3 scripts/store_runs.py . ../../experiments/stack_du_release --lines 607-616
  python3 scripts/store_runs.py . ../../experiments/stack_xn --lines 617-686
  python3 scripts/store_runs.py . ../../experiments/stack_reoffer --lines 687-706

(experiments/stack_reest/plan.tsv has the columns run_id, cell, scenario, label, image, options, plan_line, start_utc,
end_utc; the plan.tsv files of stack, stack_directed and stack_variants have run_id, [series,] scenario, label, image,
options, start_utc, end_utc, loadavg_start, loadavg_end.)
"""
import json
import shutil
import sys
from pathlib import Path

NOT_STORED = {"ebarxn-amf.log.gz", "ebarxn-smf.log.gz", "ebarxn-upf.log.gz", "ebarxn-source-cuup.log.gz"}
DROP_RESULT = ("image", "image_id", "target_cucp_image", "container_images", "ue_images")
DROP_CONTAINER = ("image_ref", "image_id")
NEW_COLS = ["run_id", "series", "scenario", "label", "image", "options", "plan_line", "start_utc", "end_utc"]


def arg(name):
    if name in sys.argv:
        i = sys.argv.index(name); v = sys.argv[i + 1]; del sys.argv[i:i + 2]; return v
    return None


def manifest(path):
    out = []
    for x in Path(path).read_text(encoding="utf-8").splitlines():
        if x.strip():
            out.append(json.loads(x))
    return out


def symbol(options):
    w = options.split()
    for i in range(len(w) - 1):
        if w[i] == "--ran-image":
            return w[i + 1]
    return "EVAL"


def line_set(spec):
    if not spec:
        return None
    out = set()
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return out


def store_result(src, dst):
    r = json.loads(src.read_text(encoding="utf-8"))
    conts = r.get("containers") if isinstance(r.get("containers"), dict) else {}
    changed = (any(k in r for k in DROP_RESULT) or (isinstance(r.get("cfg"), dict) and "paper" in r["cfg"])
               or any(isinstance(v, dict) and any(k in v for k in DROP_CONTAINER) for v in conts.values()))
    if not changed:
        shutil.copyfile(src, dst); return
    for k in DROP_RESULT:
        r.pop(k, None)
    for v in conts.values():
        if isinstance(v, dict):
            for k in DROP_CONTAINER:
                v.pop(k, None)
    if isinstance(r.get("cfg"), dict) and "paper" in r["cfg"]:
        r["cfg"] = {("four_mode" if k == "paper" else k): v for k, v in r["cfg"].items()}
    dst.write_text(json.dumps(r, indent=2) + "\n", encoding="utf-8", newline="\n")


def store_run(src, dst):
    dst.mkdir(parents=True)
    n = 0
    for f in sorted(src.iterdir()):
        if not f.is_file() or f.name in NOT_STORED:
            continue
        if f.name == "result.json":
            store_result(f, dst / f.name)
        elif f.name == "staged_fixture.json":
            names = json.loads(f.read_text(encoding="utf-8"))
            (dst / f.name).write_text(json.dumps({k: {} for k in names}, indent=2) + "\n", encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(f, dst / f.name)
        n += 1
    return n


def main():
    man = arg("--manifest"); series = arg("--series"); lines = line_set(arg("--lines"))
    scen = arg("--scenarios"); scen = set(scen.split(",")) if scen else None
    dry = "--dry-run" in sys.argv
    if dry:
        sys.argv.remove("--dry-run")
    if len(sys.argv) != 3:
        print(__doc__); return 2
    launch, exp = Path(sys.argv[1]), Path(sys.argv[2])
    man = Path(man) if man else launch / "MANIFEST.jsonl"
    plan = exp / "plan.tsv"
    if plan.exists():
        old = [x for x in plan.read_text(encoding="utf-8").splitlines() if x.strip()]
        cols = old[0].split("\t")
        rows = [dict(zip(cols, x.split("\t"))) for x in old[1:]]
    else:
        cols = [c for c in NEW_COLS if c != "series" or series is not None]; rows = []
    if "series" in cols and series is None:
        print(f"{plan} has a series column: give --series NAME"); return 2
    if "series" not in cols and series is not None:
        print(f"{plan} has no series column: leave out --series"); return 2
    known = {r["run_id"] for r in rows}
    records = manifest(man)
    line_of = {m["tag"]: m.get("plan_line") or 0 for m in records}
    new = []
    for m in records:
        if m.get("status") != "OK":
            continue
        if lines is not None and m.get("plan_line") not in lines:
            continue
        if scen is not None and m["scenario"] not in scen:
            continue
        if m["tag"] in known:
            print(f"in plan.tsv already, skipped: {m['tag']}"); continue
        if not (launch / "runs" / m["tag"]).is_dir():
            print(f"no directory runs/{m['tag']} in {launch}"); return 1
        opts = " ".join(str(m.get("options") or "").split())
        label = m["label"][:-1] if m.get("attempt") == 2 and m["label"].endswith("r") else m["label"]
        sym = symbol(opts)
        new.append({"run_id": m["tag"], "series": series, "scenario": m["scenario"], "label": label, "image": sym,
                    "cell": f"{m['scenario']} {'evaluated' if sym == 'EVAL' else 'control'}",
                    "options": opts, "plan_line": m.get("plan_line"), "start_utc": m.get("start_utc"),
                    "end_utc": m.get("end_utc"), "loadavg_start": m.get("loadavg_start"), "loadavg_end": m.get("loadavg_end")})
        known.add(m["tag"])
    new.sort(key=lambda r: r["plan_line"] if r["plan_line"] is not None else 0)
    for r in new:
        if dry:
            print("would store", r["run_id"]); continue
        n = store_run(launch / "runs" / r["run_id"], exp / "runs" / r["run_id"])
        print(f"stored {r['run_id']} ({n} files)")
    if new and not dry:
        allr = sorted(rows + new, key=lambda r: line_of.get(r["run_id"], 10**9))
        out = ["\t".join(cols)] + ["\t".join(str(r.get(c) if r.get(c) is not None else "") for c in cols) for r in allr]
        plan.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(new)} runs {'to store' if dry else 'stored'}; plan.tsv: {plan}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
