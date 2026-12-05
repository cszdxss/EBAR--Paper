#!/usr/bin/env python3
"""results/sweep.json, phaseB.json, random.json -> results/SPREAD_TIMER_TABLES.md.  Standard library only.
  python -B tables.py"""
import collections, json
from pathlib import Path

HERE = Path(__file__).resolve().parent; R_ = HERE / "results"


def three(a, b):
    return "more" if a > b else ("same" if a == b else "fewer")


def main():
    L = ["# The timer with spread starts (TC-ST) beside TC and WC-SB", "",
         "TC-ST is TC whose start is staggered by arrival order: from the planned start downward in 100 ms steps, the "
         "first candidate at which fewer than K timers already set start within L + J = 820 ms of it (`SpreadTimer` in "
         "`../traces/bench/schemes.py`). TC, TC-ST and WC-SB come from the same runs; the account code and the bridges "
         "are those of `../account_code/` and `../synthetic/common/executor/`.", ""]
    r = json.loads((R_ / "sweep.json").read_text())["res"]
    L += ["## Corridor centre cell and the planned-start sweep (N 24, S 5 s, q 1, D 15 s; 2,880 keys, 5,760 requests)", "",
          "| T0 (s) | K | start (s) | TC conf / ded | TC-ST conf / ded | WC-SB conf / ded | accepted not confirmed TC / TC-ST | "
          "requests delayed TC / TC-ST / WC-SB | not authorized TC / TC-ST / WC-SB | mean wait TC / TC-ST / WC-SB (ms) |", "|---|" + "---|" * 9]
    for K in (4, 2):
        for T0 in (11300, 19300):
            for x in (0, 500, 1000, 2000, 3000, 5000, 8000):
                g = lambda f: r[f"N24|S5000|T{T0}|q1.0|K{K}|D15000|{f}|{x}"]
                t, s, w = g("TC"), g("TC-ST"), g("WC-SB")
                L.append(f"| {T0 / 1000:g} | {K} | {(14480 - x) / 1000:.2f} | {t['confirmed']} / {t['dedicated']} | {s['confirmed']} / {s['dedicated']} | "
                         f"{w['confirmed']} / {w['dedicated']} | {t['accepted_not_confirmed']} / {s['accepted_not_confirmed']} | "
                         f"{t['req_delayed']} / {s['req_delayed']} / {w['req_delayed']} | {t['req_never']} / {s['req_never']} / {w['req_never']} | "
                         f"{t['req_delay_mean']} / {s['req_delay_mean']} / {w['req_delay_mean']} |")
    L.append("")
    r = json.loads((R_ / "phaseB.json").read_text())["res"]
    L += ["## Corridor phase B: 13 cells, the start chosen on training traces (and the latest start)", "",
          "| cell | TC start / conf / ded | TC-ST start / conf / ded | WC-SB start / conf / ded | delayed TC / TC-ST / WC-SB | "
          "TC-ST at the latest start: conf / ded / accepted not confirmed |", "|---|---|---|---|---|---|"]
    pb = collections.Counter(); pbt = collections.Counter()
    for ck in sorted({k.rsplit("|", 2)[0] for k in r}):
        t, s, w = (r[f"{ck}|{f}|trained"] for f in ("TC", "TC-ST", "WC-SB"))
        lat = [v for k, v in r.items() if k.startswith(f"{ck}|TC-ST|") and not k.endswith("trained")]
        sl = max(lat, key=lambda v: v["due"])
        pb[three(s["dedicated"], w["dedicated"])] += 1; pbt[three(s["dedicated"], t["dedicated"])] += 1
        L.append(f"| {ck} | {t['due'] / 1000:g} / {t['confirmed']} / {t['dedicated']} | {s['due'] / 1000:g} / {s['confirmed']} / {s['dedicated']} | "
                 f"{w['due'] / 1000:g} / {w['confirmed']} / {w['dedicated']} | {t['req_delayed']} / {s['req_delayed']} / {w['req_delayed']} | "
                 f"{sl['confirmed']} / {sl['dedicated']} / {sl['accepted_not_confirmed']} |")
    L += ["", f"Each scheme at its trained start, TC-ST executes more / as many / fewer dedicated synchronizations than WC-SB in "
          f"{pb['more']} / {pb['same']} / {pb['fewer']} cells, and than TC in {pbt['more']} / {pbt['same']} / {pbt['fewer']}.", ""]
    r = json.loads((R_ / "random.json").read_text())["res"]
    regs = sorted({k.split("|")[0] for k in r}, key=lambda x: ["R0", "R1", "R2_K1", "K4", "R3_load", "P10", "P04", "D2100", "D1600"].index(x))
    L += ["## Random arrivals: each scheme at the start chosen on training traces (R0 is the base regime)", "",
          "| regime | TC start / conf / ded / not conf | TC-ST start / conf / ded / not conf | WC-SB start / conf / ded / not conf | "
          "delayed TC / TC-ST / WC-SB | mean o to confirmation TC / TC-ST / WC-SB (ms) |", "|---|---|---|---|---|---|"]
    for rg in regs:
        t, s, w = (r[f"{rg}|{f}|trained"] for f in ("TC", "TC-ST", "WC-SB"))
        q = lambda a: f"{a['start']} / {a['confirmed']} / {a['dedicated']} / {a['accepted_not_confirmed']}"
        L.append(f"| {rg} | {q(t)} | {q(s)} | {q(w)} | {t['requests_delayed']} / {s['requests_delayed']} / {w['requests_delayed']} | "
                 f"{t['mean_conf_ms']} / {s['mean_conf_ms']} / {w['mean_conf_ms']} |")
    L += ["", "Over the 113 configurations (every start of every regime's grid): configurations with keys accepted and not "
          "confirmed by d, and those keys, bounded regimes (99 configurations) / long-tailed (14):", ""]
    for f in ("TC", "TC-ST", "WC-SB"):
        cfgs = [(k, v) for k, v in r.items() if k.split("|")[1] == f and not k.endswith("trained")]
        b = [(k, v) for k, v in cfgs if not k.startswith("R1|")]; t_ = [(k, v) for k, v in cfgs if k.startswith("R1|")]
        L.append(f"- {f}: bounded {sum(v['accepted_not_confirmed'] > 0 for _, v in b)} of {len(b)} configurations, "
                 f"{sum(v['accepted_not_confirmed'] for _, v in b):,} keys; long-tailed {sum(v['accepted_not_confirmed'] > 0 for _, v in t_)} of {len(t_)}, "
                 f"{sum(v['accepted_not_confirmed'] for _, v in t_):,} keys; dedicated over the bounded configurations {sum(v['dedicated'] for _, v in b):,}")
    L.append("")
    (R_ / "SPREAD_TIMER_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("written", R_ / "SPREAD_TIMER_TABLES.md")


if __name__ == "__main__":
    main()
