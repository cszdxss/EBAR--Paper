#!/usr/bin/env python3
"""Check of the burst table against data/burst.json.gz.

  python -B check.py            (standard library only; a few seconds)

Selects each scheme's setting on the 20 training traces of the burst cell (N = 12, scenario A: no later handover of
the 12 UEs, spread 0) with the rule of the study (most keys confirmed by d plus satisfied targets, then fewer
procedures, then the smaller setting), recomputes the rows of the burst table on the 40 test traces with agg() of
../comparison/scripts/acceptance_table.py, compares them with ../comparison/results/acceptance.json and every number
with table_values.json.  Prints `OK <item>` / `DIFF <item> expected ... got ...`; exit code 0 only if all match.
"""
import gzip, json, re, sys
sys.stdout.reconfigure(encoding="utf-8")      # minus signs and ellipses print on any console
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "comparison" / "scripts"))
import acceptance_table as AT    # noqa: E402

B = json.load(gzip.open(HERE / "data" / "burst.json.gz", "rt", encoding="utf-8"))
ACC = json.loads((HERE.parent / "comparison" / "results" / "acceptance.json").read_text(encoding="utf-8"))["burst_N12_A"]
CELL = "A|12|0"
FAIL = []


def say(ok, item, exp=None, got=None):
    if ok:
        print(f"OK {item}")
    else:
        FAIL.append(item)
        print(f"DIFF {item} expected {exp} got {got}")


def tokens(s):
    return [float(t) if "." in t else int(t) for t in (m.replace("−", "-").replace(",", "") for m in re.findall(r"[−+-]?\d[\d,]*(?:\.\d+)?", str(s)))]


def tune(nm):
    best = None
    for k, rs in B.items():
        sc_, n, sp, st, name, par = k.split("|", 5)
        if f"{sc_}|{n}|{sp}" != CELL or st != "train" or name != nm:
            continue
        pv = json.loads(par)
        if pv is None:
            continue
        sc = (sum(r["timely_keys"] + r["satisfied_targets"] for r in rs.values()), -sum(r["procedures"] for r in rs.values()))
        kk = tuple(pv) if isinstance(pv, list) else (pv,)
        if best is None or sc > best[0] or (sc == best[0] and kk < best[2]):
            best = (sc, pv, kk)
    return best[1]


G = {}
ROWS = {"TC": "S2", "RC": "S3", "WC-S": "S4S", "WC": "S4"}
SET = {lab: tune(nm) for lab, nm in ROWS.items()}
say(SET == {"TC": 300, "RC": [100, 1], "WC-S": 100, "WC": 1700}, "burst|own settings selected on the training traces (TC 300, RC 100 with candidate due times, WC-S 100, WC 1700)", None, SET)
AG = {}
for lab, nm in ROWS.items():
    key = f"{nm}|{json.dumps(SET[lab])}"
    rs = B[f"{CELL}|test|{key}"]
    a = AT.agg(rs); AG[lab] = (a, rs)
    say(json.loads(json.dumps(a)) == ACC[key], f"store|acceptance.json burst row {lab} = recomputation from burst.json.gz")
    G[f"burst|{lab}|Taken on"] = a["accepted"]; G[f"burst|{lab}|Refused at $o$"] = a["refused_at_o"]; G[f"burst|{lab}|Confirmed by $d$"] = a["confirmed"]
    G[f"burst|{lab}|Taken on, not confirmed"] = a["accepted_not_confirmed"]
    G[f"burst|{lab}|When the unserved keys are known"] = f"{a['late_known_mean_ms']} ms after $o$" if a["accepted_not_confirmed"] else "at $o$"
    G[f"burst|{lab}|Satisfied targets"] = f"{a['targets']} / {a['requests']}"
tc, wcs = AG["TC"][0], AG["WC-S"][0]
busy = sum(1 for lab in ("WC-S", "WC") for r in AG[lab][1].values() for k in r["keys_detail"] if k[2] == 8)
G.update({"summary|burst_keys": tc["offered"], "summary|burst_tc_confirmed": tc["confirmed"], "summary|burst_tc_known_ms": tc["late_known_mean_ms"],
          "summary|burst_tc_no_start": tc["late"].get("no_start_by_latest_start", (0,))[0], "summary|burst_wcs_confirmed": wcs["confirmed"],
          "summary|burst_wcs_refused": wcs["refused_at_o"], "summary|burst_earlier_s": round(tc["late_known_mean_ms"] / 1000, 1),
          "further_counts|burst_busy_at_o": busy})

EXP = json.loads((HERE / "table_values.json").read_text(encoding="utf-8"))
for e in EXP:
    if e["id"] not in G:
        say(False, e["id"], e["expected"], "no value computed"); continue
    got, exp = G[e["id"]], e["expected"]
    gt = tokens(got) if isinstance(got, str) else got
    ok = ((gt if isinstance(gt, list) else [gt]) == exp) if isinstance(exp, list) else (((gt == [exp]) if isinstance(gt, list) else gt == exp))
    say(ok, e["id"], exp, gt)
print(f"{len(EXP)} expected values, {len(FAIL)} differences")
sys.exit(1 if FAIL else 0)
