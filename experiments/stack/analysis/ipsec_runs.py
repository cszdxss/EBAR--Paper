#!/usr/bin/env python3
"""The IPsec record (runs/<run id>/ipsec.json) of every run of one directory; with --dir stack also the totals.

    python -B ipsec_runs.py [--dir stack|stack_directed|stack_variants] [--out results]

Writes <dir>/<out>/IPSEC_RUNS.md and ipsec_runs.csv, and for --dir stack <out>/IPSEC_ALL_RUNS.md (all seven
directories). Per run: the guard's result (`verdict` in ipsec.json: PROTECTED, LEAK or UNVERIFIED) and its reasons,
pairs with both ends up, ESP packets received per pair and direction (smallest over the pairs, and the sum), plain
SCTP packets seen at the CU-CPs, capture drops, replay windows, rekeys, time from the first endpoint start to the last
release, the longest wait of an endpoint for its security associations, and the run's wall-clock duration (plan.tsv).
"""
import collections
import csv
import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import runs as RUNS                                                   # noqa: E402


def t(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))


def record(m):
    rec = {"tag": m["tag"], "scenario": m["scenario"], "label": m["label"], "options": m["options"], "status": m["status"],
           "wall_s": round((t(m["end_utc"]) - t(m["start_utc"])).total_seconds())}
    try:
        x = json.loads((m["run_dir"] / "ipsec.json").read_text(encoding="utf-8"))
    except Exception:                                         # noqa: BLE001
        rec["ipsec_result"] = "NO_RECORD"; return rec, None
    esp = [v for pr in x["esp_packets"].values() for v in pr.values() if v is not None]
    rw = sorted({w for pr in x["pairs"] for g in pr["generations"][-1:] for k, v in g.items() if k != "gen" for w in v["replay_window"]})
    starts = [n["start_ms"] for n in x["namespaces"]]
    rel = [n["released_ms"] for n in x["namespaces"] if n.get("released_ms") is not None]
    cap = x.get("capture") or {}
    rec.update(ipsec_result=x["verdict"], reasons="; ".join(x["verdict_reasons"]),
               pairs=f"{x['pairs_both_ends_up']}/{x['pairs_total']}", esp_min=min(esp) if esp else None,
               esp_sum=sum(esp) if esp else 0, plain_sctp=cap.get("plain_sctp_total"), capture_dropped=cap.get("dropped_by_kernel"),
               replay_windows=",".join(map(str, rw)), rekeys=sum(1 for e in x["events"] if e["event"] == "peer_rekeyed"),
               ipsec_setup_s=round((max(rel) - min(starts)) / 1000, 1) if rel and starts else None,
               gate_wait_max_ms=max([n["released_ms"] - n["start_ms"] for n in x["namespaces"] if n.get("released_ms")], default=None))
    return rec, x


def main():
    dn = RUNS.arg("--dir", "stack")
    out = RUNS.EXP / dn / RUNS.arg("--out", "results"); out.mkdir(parents=True, exist_ok=True)
    runs = [record(m)[0] for m in RUNS.records(dirs=(dn,))]
    cols = ["tag", "status", "ipsec_result", "pairs", "esp_min", "esp_sum", "plain_sctp", "capture_dropped", "replay_windows",
            "rekeys", "ipsec_setup_s", "gate_wait_max_ms", "wall_s", "reasons"]
    with (out / "ipsec_runs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(runs)
    vc = collections.Counter(r.get("ipsec_result") for r in runs)
    L = ["# IPsec record of the runs", "",
         f"Runs: {len(runs)}; result of the IPsec guard: " + ", ".join(f"{k} in {n}" for k, n in vc.most_common()) + ".",
         f"Plain SCTP packets seen at the CU-CPs, all runs: {sum(r.get('plain_sctp') or 0 for r in runs)}; "
         f"capture drops: {sum(r.get('capture_dropped') or 0 for r in runs)}.",
         f"Wall-clock per run: mean {round(sum(r['wall_s'] for r in runs) / len(runs), 1) if runs else '-'} s.",
         "Per run (pairs, ESP packets, set-up and wall-clock time): `ipsec_runs.csv`."]
    (out / "IPSEC_RUNS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:5]))
    if dn != "stack":
        return
    # totals over the seven directories
    verd = collections.Counter(); pairs = collections.Counter(); plain = drops = esp_tot = missing = 0; esp_min = None
    allruns = RUNS.records(dirs=RUNS.ALL_DIRS)
    for m in allruns:
        rec, x = record(m)
        if x is None:
            missing += 1; continue
        verd[x["verdict"]] += 1; pairs[f"{x['pairs_both_ends_up']}/{x['pairs_total']}"] += 1
        cap = x.get("capture") or {}
        plain += cap.get("plain_sctp_total") or 0; drops += cap.get("dropped_by_kernel") or 0
        esp = [q for pr in x["esp_packets"].values() for q in pr.values() if q is not None]
        if esp:
            esp_min = min(esp) if esp_min is None else min(esp_min, min(esp)); esp_tot += sum(esp)
    line = (f"Runs: {len(allruns)}; result of the IPsec guard: " + ", ".join(f"{k} in {n}" for k, n in verd.most_common())
            + "; pairs with both ends up per run: " + ", ".join(f"{k} in {n}" for k, n in pairs.most_common()) + "; ESP "
            f"packets received, all runs, pairs and directions: {esp_tot} (smallest per pair and direction in a run: {esp_min}); "
            f"plain SCTP packets seen at the CU-CPs: {plain}; capture drops: {drops}; runs without ipsec.json: {missing}.")
    (out / "IPSEC_ALL_RUNS.md").write_text("# IPsec record of the runs of the seven directories\n\n" + line + "\n", encoding="utf-8")
    print(line)


if __name__ == "__main__":
    main()
