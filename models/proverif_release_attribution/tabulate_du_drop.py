#!/usr/bin/env python3
"""Prints the result table of the models with a DU that removes contexts on its own (du_drop_*,
ctrl_du_drop_*) from results/RESULTS.txt: one column per query, "true" = proved, "false" = reachable for
the R-* queries and attack trace reconstructed for the others, "cannot be proved" as ProVerif prints it,
"-" = the model has no such query or printed no result for it.
Usage: python3 -I tabulate_du_drop.py [RESULTS_TXT]"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "RESULTS.txt")

MODELS = [
    ("du_drop_two_ctx_one_stream", "2 contexts, C2 gets C1's CU id, one ordered stream per association", "both"),
    ("du_drop_two_ctx_per_ue_stream", "2 contexts, C2 gets C1's CU id, per-UE streams", "both"),
    ("du_drop_two_ctx_fresh_cu_id_per_ue_stream", "2 contexts, C2 gets another CU id, per-UE streams", "both"),
    ("du_drop_two_ctx_cu_id_after_complete_per_ue_stream", "2 contexts, C2 gets C1's CU id only after C1's Complete, per-UE streams", "both"),
    ("du_drop_holders3", "3 holders per DU UE id, own CU ids, unbounded, no order", "both"),
    ("ctrl_du_drop_no_cu_id_check_two_ctx_fresh_cu_id_per_ue_stream", "as `du_drop_two_ctx_fresh_cu_id_per_ue_stream`", "DU id only"),
    ("ctrl_du_drop_no_cu_id_check_holders3", "as `du_drop_holders3`", "DU id only"),
    ("ctrl_du_drop_no_held_check_holders3", "as `du_drop_holders3`; the DU may answer a held context's own command \"not held\"", "both"),
]

COLS = [
    ("R-settle", r"^not event\(Settled\(cc,p\)\)|^not event\(Settled\(C1"),
    ("R-settle C2", r"^not event\(Settled\(C2"),
    ("R-reuse", r"DuFreed|DuAlloc\(du1"),
    ("R-last", r"SettledLast"),
    ("R-drop", r"DuDropped"),
    ("R-echo", r"^not event\(DuEcho"),
    ("Q1", r"^inj-event.*DuReleased"),
    ("Q2", r"^event\(Settled.*DuReleased"),
    ("Q1g", r"^inj-event.*DuGone"),
    ("Q2g", r"^event\(Settled.*DuGone"),
    ("Q3", r"SettledOn"),
    ("QR", r"DuRemoved"),
    ("QE", r"^event\(DuEcho"),
]


def main():
    times, res = {}, {}
    for line in open(SRC, encoding="utf-8"):
        line = line.rstrip("\n")
        m = re.match(r"^(\S+) exit=(\d+) wall=(\S+)$", line)
        if m:
            times[m.group(1)] = (m.group(2), m.group(3))
            continue
        m = re.match(r"^(\S+): RESULT (.*)$", line)
        if m:
            res.setdefault(m.group(1), []).append(m.group(2))
    print("| Model | Scenario | DU matching | " + " | ".join(c for c, _ in COLS) + " | Wall time |")
    print("|" + "---|" * (len(COLS) + 4))
    for name, desc, match in MODELS:
        if name not in times:
            print(f"| `{name}` | {desc} | {match} |" + " not run |" * (len(COLS) + 1))
            continue
        rs = res.get(name, [])
        cells = []
        for _, pat in COLS:
            v = [r for r in rs if re.search(pat, r) and not r.startswith("(even")]
            cells.append(re.search(r"(true|false|cannot be proved)\.?$", v[0]).group(1) if v else "-")
        ex, wall = times[name]
        print(f"| `{name}` | {desc} | {match} | " + " | ".join(cells) + f" | {wall}"
              + ("" if ex == "0" else f" (exit {ex})") + " |")


if __name__ == "__main__":
    main()
