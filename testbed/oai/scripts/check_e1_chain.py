#!/usr/bin/env python3
"""Check one stored run for campaign.sh: every KEY_CONFIRMED (code 0) of UE2's refresh operation must be preceded by
the attributed E1 answer (EBAR_E1X4 lines of UE2 and that operation).

usage: check_e1_chain.py MANIFEST SCENARIO LABEL [OPTIONS]

Reads runs/<tag>/result.json and the target CU-CP's log of the latest manifest entry with this identity. If the last
executor authorized before KEY_CONFIRMED is the outgoing Xn handover (XN_HO_RIDE, not undone by XN_REARMED nor followed
by FALLBACK_AUTHORIZED or ORDINARY_HO_RIDE), the chain is TAKEOVER_RELEASE_WAIT then TAKEOVER_EVIDENCED (the local E1
Bearer Context Release Complete, nr_e1x4_xn_takeover_begin/continue); otherwise UP_EVIDENCED then UP_COMPLETED.
Exit 0: chain holds, no key confirmed or no accepted refresh; 1: a KEY_CONFIRMED without it; 3: files unreadable.
"""
import gzip
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manifest_key as MK  # noqa: E402

T_NS = re.compile(r"\bt_ns=(\d+)")
KV = re.compile(r"(\w+)=([-\w.]+)")


def main():
    man, scen, label = sys.argv[1:4]
    k = MK.key(scen, label, sys.argv[4] if len(sys.argv) > 4 else "")
    hit = [m for m in MK.entries(man) if MK.key(m.get("scenario"), m.get("label"), m.get("options")) == k]
    if not hit:
        print("no manifest entry"); return 3
    # where run_one.sh archives the run (EBAR_RUNS_DIR: only for testing the check on another directory)
    d = Path(os.environ.get("EBAR_RUNS_DIR") or Path(__file__).resolve().parent.parent / "runs") / hit[-1]["tag"]
    try:
        r = json.loads((d / "result.json").read_text(encoding="utf-8"))
    except Exception as ex:                                    # noqa: BLE001
        print("result.json not readable:", str(ex)[:120]); return 3
    ob = r.get("obligation") or {}
    if "operation" not in ob:
        print("no accepted refresh"); return 0
    op = str(ob["operation"]); ue = str((r.get("ue_ids") or {}).get("UE2_target"))
    p = d / "ebarxn-target-cucp.log.gz"
    try:
        lines = gzip.open(p, "rt", encoding="utf-8", errors="replace").read().splitlines() if p.exists() else \
            (d / "ebarxn-target-cucp.log").read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception as ex:                                    # noqa: BLE001
        print("CU-CP log not readable:", str(ex)[:120]); return 3
    evd = upc = wait = tke = ride = last = None; bad = []; n = 0; kinds = set()
    for ln in lines:
        if f" operation={op} " not in ln or f" ue={ue} " not in ln:
            continue
        m = T_NS.search(ln); t = int(m.group(1)) if m else None
        if "EBAR_E1X4 event=UP_EVIDENCED " in ln and evd is None:
            evd = t
        elif "EBAR_E1X4 event=UP_COMPLETED " in ln and upc is None and evd is not None and t is not None and t >= evd:
            upc = t
        elif "EBAR_E1X4 event=TAKEOVER_RELEASE_WAIT " in ln and wait is None:
            wait = t
        elif "EBAR_E1X4 event=TAKEOVER_EVIDENCED " in ln and tke is None and wait is not None and t is not None and t >= wait:
            tke = t
        elif "EBAR_DL event=XN_HO_RIDE " in ln:
            ride = t; last = "xn"                    # the Xn executor authorized
        elif "EBAR_DL event=FALLBACK_AUTHORIZED " in ln or "EBAR_DL event=ORDINARY_HO_RIDE " in ln:
            last = "up"                              # the dedicated refresh or the F1 handover authorized
        elif "EBAR_DL event=XN_REARMED " in ln:
            last = None                              # the Xn preparation ended before its commit point (re-armed)
        elif "EBAR_DL event=KEY_CONFIRMED " in ln and dict(KV.findall(ln)).get("code", "0") == "0":
            n += 1
            if last == "xn":                                             # the executor of the confirmation: the Xn handover
                kinds.add("xn")
                if not (wait is not None and tke is not None and wait <= tke <= t):
                    bad.append(("xn", t))
            else:                                                        # dedicated refresh, F1 handover
                kinds.add("up")
                if not (evd is not None and upc is not None and t is not None and evd <= upc <= t):
                    bad.append(("up", t))
    if bad:
        if bad[0][0] == "xn":
            print(f"KEY_CONFIRMED by the Xn executor without TAKEOVER_RELEASE_WAIT then TAKEOVER_EVIDENCED of operation {op} in {hit[-1]['tag']}")
        else:
            print(f"KEY_CONFIRMED without UP_EVIDENCED then UP_COMPLETED of operation {op} in {hit[-1]['tag']}")
        return 1
    chain = {"xn": "TAKEOVER_RELEASE_WAIT and TAKEOVER_EVIDENCED", "up": "UP_EVIDENCED and UP_COMPLETED"}
    print(f"{n} KEY_CONFIRMED, each after " + " / ".join(chain[k] for k in sorted(kinds)) if n else "no key confirmed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
