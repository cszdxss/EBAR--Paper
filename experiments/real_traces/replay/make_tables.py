#!/usr/bin/env python3
"""../results/data/replay_<config>_<stage>.json -> ../results/REPLAY_TABLES.md.  Standard library only; nothing is run.
  python3 -B make_tables.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent; RES = HERE.parent / "results"; DATA = RES / "data"
DSN = {"vienna_lte": "Vienna LTE", "donext": "DoNext", "ucc5g": "UCC 5G", "sigcomm22": "SIGCOMM 2022"}
ORDER = [("vienna_lte", "vehicle"), ("donext", "vehicle"), ("donext", "railway"), ("ucc5g", "vehicle"), ("sigcomm22", "vehicle"), ("sigcomm22", "pedestrian")]
SCH = ["ED-S", "TC|latest", "TC|trained", "TC-ST|latest", "TC-ST|trained", "WC|latest", "WC|trained", "WC-SB|latest", "WC-SB|trained"]
CORE = ("ED-S", "WC", "WC-SB")
TITLES = {"on": "The evaluated configuration: the outgoing handover takes a waiting refresh over (`replay_on_*.json`)",
          "first": "The takeover by an outgoing handover switched off, EBAR schemes: the outgoing handover waits until "
                   "the refresh has run (`replay_first_*.json`)",
          "off": "The takeover by an outgoing handover switched off, timer schemes: the outgoing handover leaves without "
                 "the refresh (`replay_off_*.json`)"}
INTRO = [
    "# Replay of recorded handover sequences on the account simulation", "",
    "Account code, re-planning module and schemes of `../../simulation`; records of `../data/records/` (README.md). "
    "N is the number of sites per CU. Per cell: 40 test traces, 2,400 keys, records drawn with replacement from the "
    "evaluation half; the planned start is the latest (D - 520 ms) or the one chosen on the training half. A cell whose "
    "training or evaluation half has fewer than 200 drawable records is marked in its status.", "",
    "Key classes at the key's deadline t + D: refused on arrival; confirmed by d (dedicated, carried by a handover "
    "inside the CU, carried by the outgoing handover); left by d without refresh (the outgoing handover was admitted "
    "before the refresh ran); not confirmed because the UE's outgoing request expired unadmitted before the key's task "
    "had started (the task ends at the expiry); not confirmed at d while the UE is still in the CU (in brackets: of "
    "which the UE left after d). The classes add up to the 2,400 keys of every row. A key confirmed by its deadline is "
    "confirmed whatever happened to the UE's outgoing request; outgoing requests not admitted in their validity are "
    "counted per request, and the next column gives, of the confirmed keys, those whose UE's outgoing request expired "
    "unadmitted.", "",
    "Further columns: handover requests (inside and outgoing) delayed at least once and not authorized within their "
    "validity; the same for the outgoing requests alone, and how these were admitted; requests completed within their "
    "validity; tasks that failed before and after their authorization; time from o to confirmation, mean and 95th "
    "percentile (ms). The account checks (time above K, slots over C, overlapping procedures of a UE, account stops) "
    "follow each block.", ""]


def fm(x):
    return "-" if x is None else (f"{x:,}" if isinstance(x, int) else str(x))


def load():
    data = {}
    for cfg in TITLES:
        cells = []
        for st in ("A", "B"):
            cells += json.loads((DATA / f"replay_{cfg}_{st}.json").read_text())["cells"]
        data[cfg] = cells
    return data


def main():
    data = load(); L = list(INTRO)
    for cfg, title in TITLES.items():
        L += [f"## {title}", ""]
        for ds, cls in ORDER:
            for N in (1, 3, 7, 19):
                for v in ("logged", "noreturns"):
                    blk = sorted([c for c in data[cfg] if (c["ds"], c["cls"], c["N"], c["variant"]) == (ds, cls, N, v)], key=lambda c: (c["D"], c["K"]))
                    if not blk:
                        continue
                    L += [f"### {DSN[ds]}, {cls}, N = {N}, {'changes as logged' if v == 'logged' else 'returns removed'}", ""]
                    for c in blk:
                        L.append(f"**D = {c['D'] / 1000:g} s, K = {c['K']}.** Units: training {c.get('units_train', '-')}, evaluation {c.get('units_eval', '-')}. "
                                 f"Drawable records: training {c['drawable_train']:,} of {c['n_train_records']:,}, evaluation {c['drawable_eval']:,} of "
                                 f"{c['n_eval_records']:,} (excluded {c['excluded_train']:,} / {c['excluded_eval']:,}). Status: {c['status']}.")
                        if not c["schemes"]:
                            L.append(""); continue
                        L += ["", "| scheme | start (s) | confirmed | dedicated | carried inside | carried out | left by d without refresh | not confirmed: the UE's outgoing request expired | refused at o | "
                              "not confirmed at d (of which the UE left after d) | outgoing requests not admitted in their validity | of the confirmed keys, those whose UE's outgoing request expired unadmitted | delayed | not authorized | outgoing: delayed / not authorized | outgoing admitted: at once / "
                              "later, as takeover / ordinary | inside completed of all | outgoing completed of all | tasks failed before / after authorization (UE handed over afterwards) | o to confirmation: mean / p95 |",
                              "|---|" + "---|" * 19]
                        chk = {"ms_above_K": 0, "slots_over_C": 0, "overlap": 0, "stop": 0}
                        for s in SCH:
                            a = c["schemes"].get(s)
                            if a is None:
                                continue
                            for k in chk:
                                chk[k] += a.get(k, 0)
                            st_ = "-" if a.get("start") is None else f"{a['start'] / 1000:g}"
                            fail = (f"{fm(a['tasks_failed_before_auth'])} ({fm(a['failed_then_ho_before'])}) / {fm(a['tasks_failed_after_auth'])} ({fm(a['failed_then_ho_after'])})"
                                    if s.split("|")[0] in CORE else "-")
                            L.append(f"| {s.replace('|', ', ')} | {st_} | {fm(a['confirmed'])} | {fm(a['dedicated'])} | {fm(a['carried'])} | "
                                     f"{fm(a['carried_out']) if cfg == 'on' else '-'} | {fm(a['ended_by_leaving'])} | {fm(a['not_confirmed_out_expired'])} | {fm(a['refused_at_o'])} | "
                                     f"{fm(a['accepted_not_confirmed'])} ({fm(a['left_after_d'])}) | {fm(a['out_not_admitted'])} | {fm(a['conf_after_out'])} | {fm(a['delayed'])} | {fm(a['never'])} | {fm(a['out_delayed'])} / {fm(a['out_never'])} | "
                                     f"{fm(a['out_at_once'])} / {fm(a['out_after_delay'])}, {fm(a['out_as_takeover'])} / {fm(a['out_as_ordinary'])} | "
                                     f"{fm(a['in_completed'])} of {fm(a['in_all'])} | {fm(a['out_completed'])} of {fm(a['out_all'])} | {fail} | "
                                     f"{fm(a['mean_conf_ms'])} / {fm(a['p95_conf_ms'])} |")
                        L += ["", "Account checks summed over the schemes of the cell: " + ", ".join(f"{k} {v}" for k, v in chk.items()), ""]
    (RES / "REPLAY_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print("written", RES / "REPLAY_TABLES.md")


if __name__ == "__main__":
    main()
