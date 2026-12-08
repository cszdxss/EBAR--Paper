#!/usr/bin/env python3
"""Figure FAILURE_CASE: UE1 does not complete its handover, and its booking, which took the only permit (K=1), has
timed out when UE2 arrives. Two conditions on one time axis, ms from UE2's o.

    python -B fig_failure_case.py [results directory [output directory]]     default: results and <results>/figures

Reads <results>/lifecycle.jsonl (lifecycle_extract.py): HELD (the Release Command for the booking's source DU context
is not transmitted) and NONCOMPLETE (EBAR: the command is transmitted and tied to the booking) are drawn; COMPLETING
(UE1 completes) only enters the condition table.
Writes <out>/FAILURE_CASE.{png,pdf,svg}, <out>/FAILURE_CASE.md (description and condition table) and
<out>/failure_case_values.json (per condition median, min, max and n of every time drawn, the counts shown, and the
cells of the condition table with their source fields).

Panels (a) and (b), x from -1500 to 3400 ms, medians drawn. Lanes: UE1's permit (booking, time-out, held or
returned); the booking's source DU context (Release Command, removal); in (b) also the target DU context of UE1's
handover; UE2, the refreshed UE that arrives by Xn (reservation, key update at the UE, confirmation at the CU, state at
o + 3.0 s).
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign_runs as VV
SUM = HERE.parent / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else SUM / "figures"
OUT.mkdir(parents=True, exist_ok=True)
SVG_META = {"Creator": None, "Date": None}
DEADLINE, OBS = 3100.0, 3000.0          # d = o + 3.1 s; the state is read at o + 3.0 s

recs = [json.loads(x) for x in (SUM / "lifecycle.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
G = {}
for r in recs:
    if VV.counted(r):
        G.setdefault(r.get("group"), []).append(r)


def g(rec, path):
    cur = rec
    for p in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(p)] if p.isdigit() and int(p) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(p)
        else:
            return None
        if cur is None:
            return None
    return cur


SC = "ue1_booking.source_context"
CMD = SC + ".commands.0"
TIMES = {   # event -> field (ms from o, or a duration in ms where the name says so)
    "booked": "ue1_booking.booked.ms",
    "timeout": "ue1_booking.timeout.ms",
    "timeout_after_booking": "ue1_booking.timeout_after_booking_ms",
    "release_command_recorded": CMD + ".recorded.ms",
    "release_command_not_transmitted": CMD + ".f1_dropped.ms",
    "release_command_dropped_for_booking": CMD + ".booking_command_dropped.ms",
    "release_command_transmitted": CMD + ".transmitted.ms",
    "release_command_tied_to_booking": CMD + ".tied_to_booking.ms",
    "du_received_release_command": SC + ".du_received.ms",
    "du_context_removed": SC + ".du_cleanup_complete.ms",
    "cu_transmit_to_du_removal": SC + ".cu_transmit_to_du_removal_ms",
    "release_complete_accepted": CMD + ".complete_matched.ms",
    "target_release_command_transmitted": "ue1_booking.target_context.commands.0.transmitted.ms",
    "target_du_context_removed": "ue1_booking.target_context.du_cleanup_complete.ms",
    "target_cu_transmit_to_du_removal": "ue1_booking.target_context.cu_transmit_to_du_removal_ms",
    "permit_returned": "ue1_booking.released.ms",
    "permit_return_after_timeout": "ue1_booking.permit_return_after_timeout_ms",
    "ue2_reservation": "refresh.reservation_ms",
    "ue2_key_update_at_ue": "refresh.ue_key_update.ms",
    "ue2_key_confirmed_at_cu": "refresh.key_confirmed.ms",
    "ue2_echo_pairs_after_3000_in_window": "refresh.pairs_3000.in_window",
    "ue2_echo_pairs_after_3000_on_earlier_context": "refresh.pairs_3000.pre_refresh_at_reply",
}
COUNTS = {  # count -> (field, predicate)
    "ue1_completed": ("ue1_booking.verified_completed_released", lambda v: v is True),
    "ue1_booked_not_completed_timed_out": ("ue1_booking.verified_booked_not_completed_timed_out", lambda v: v is True),
    "release_command_transmitted": (CMD + ".transmitted", lambda v: v is not None),
    "release_command_tied_to_booking": (CMD + ".tied_to_booking", lambda v: v is not None),
    "release_command_unsent_transport_refused": (CMD + ".unsent_reason", lambda v: v == "transport_refused"),
    "du_context_present_at_o": (SC + ".present_at_o", lambda v: v is True),
    "du_context_present_at_reservation": (SC + ".present_at_reservation", lambda v: v is True),
    "du_context_removed_by_window_end": (SC + ".removed_by_window_end", lambda v: v is True),
    "target_release_command_transmitted": ("ue1_booking.target_context.commands.0.transmitted", lambda v: v is not None),
    "target_du_context_removed": ("ue1_booking.target_context.du_cleanup_complete", lambda v: v is not None),
    "release_complete_accepted": (CMD + ".complete_matched", lambda v: v is not None),
    "permit_returned": ("ue1_booking.permit_returned", lambda v: v is True),
    "ue2_reservation_admitted": ("refresh.reservation", lambda v: v == "ARMED"),
    "ue2_reservation_refused_capacity": ("refresh.reservation", lambda v: v == "INSTALL_REJECTED CAPACITY"),
    "ue2_key_update_at_ue": ("refresh.ue_key_update", lambda v: v is not None),
    "ue2_key_confirmed_at_cu": ("refresh.key_confirmed", lambda v: v is not None),
    "ue2_refreshed_at_3000": ("refresh.state_3000", lambda v: v == "REFRESHED"),
    "ue2_served_old_at_3000": ("refresh.state_3000", lambda v: v == "SERVED-OLD"),
}
COND = {"HELD": "Source release not transmitted", "NONCOMPLETE": "Prototype", "COMPLETING": "Completing"}


def stats(rs, field):
    v = [x for x in (g(r, field) for r in rs) if isinstance(x, (int, float)) and not isinstance(x, bool)]
    if not v:
        return None
    return {"median": round(st.median(v), 1), "min": round(min(v), 1), "max": round(max(v), 1), "n": len(v), "field": field}


values = {"unit": "ms from UE2's o (durations in ms)", "source": "summary/lifecycle.jsonl",
          "deadline_d_ms": DEADLINE, "state_read_at_ms": OBS, "conditions": {}}
for grp in ("HELD", "NONCOMPLETE", "COMPLETING"):
    rs = G.get(grp, [])
    assert len(rs) == 10, (grp, len(rs))
    values["conditions"][grp] = {
        "name": COND[grp], "drawn": grp != "COMPLETING", "runs": len(rs),
        "times": {k: stats(rs, f) for k, f in TIMES.items()},
        "counts": {k: {"of": len(rs), "n": sum(1 for r in rs if p(g(r, f))), "field": f} for k, (f, p) in COUNTS.items()},
    }
H, N, C = (values["conditions"][k] for k in ("HELD", "NONCOMPLETE", "COMPLETING"))
med = lambda c, k: c["times"][k]["median"]
cnt = lambda c, k: c["counts"][k]["n"]
# what the figure draws must hold in every counted run
assert cnt(H, "release_command_unsent_transport_refused") == 10 and cnt(H, "release_command_transmitted") == 0
assert cnt(H, "permit_returned") == 0 and cnt(H, "ue2_reservation_refused_capacity") == 10 and cnt(H, "ue2_served_old_at_3000") == 10
assert cnt(H, "ue2_key_update_at_ue") == 0 and cnt(H, "du_context_present_at_reservation") == 10
assert cnt(N, "release_command_tied_to_booking") == 10 and cnt(N, "permit_returned") == 10
assert cnt(N, "ue2_reservation_admitted") == 10 and cnt(N, "ue2_refreshed_at_3000") == 10
assert cnt(N, "target_release_command_transmitted") == 10 and cnt(N, "target_du_context_removed") == 10
# the permit returns after both DU contexts are removed, in every run
assert all(g(r, TIMES["permit_returned"]) > max(g(r, TIMES["du_context_removed"]), g(r, TIMES["target_du_context_removed"]))
           for r in G["NONCOMPLETE"])

# ---------------------------------------------------------------- figure
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#d9d8d4", "#ffffff"
SLATE = "#8a8f94"
WB = dict(facecolor=SURFACE, edgecolor="none", pad=0.6)
XL, XR = -1500.0, 3400.0
FS = 8.4     # prints at 7.6 pt when the 6.6 in figure is placed 6 in wide
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": FS, "pdf.fonttype": 42, "svg.fonttype": "none"})
fig, axes = plt.subplots(2, 1, figsize=(6.6, 5.9), dpi=200, sharex=True, gridspec_kw={"height_ratios": [3.75, 4.75]})
fig.patch.set_facecolor(SURFACE)
LW_BAR = 4.0


def lane(ax, x0, x1, y, col, ls="-", lw=LW_BAR):
    ax.plot([x0, x1], [y, y], color=col, lw=lw, ls=ls, solid_capstyle="butt", zorder=2)


def mark(ax, x, y, m, filled=True, ms=6.0, col=INK):
    ax.plot([x], [y], marker=m, ms=ms, color=col if filled else SURFACE, markeredgecolor=INK, markeredgewidth=0.9, lw=0, zorder=6)


def say(ax, x, y, s, ha="left", va="center", col=INK, ls=1.05):
    s = re.sub(r"(?<![\w–])-(?=\d)", "\u2212", s)      # a negative time takes the minus sign, as on the axis
    ax.text(x, y, s, ha=ha, va=va, fontsize=FS, color=col, bbox=WB, zorder=7, linespacing=ls)


for ax, c, tag in ((axes[0], H, "(a) " + COND["HELD"]), (axes[1], N, "(b) " + COND["NONCOMPLETE"])):
    tracked = c is N
    # panel (b) has a fourth lane: the target DU context prepared for UE1's handover
    Y_PERMIT, Y_CTX, Y_TGT, Y_UE2 = (3.0, 2.0, 1.0, 0.0) if tracked else (2.0, 1.0, None, 0.0)
    ytop = Y_PERMIT + 0.62
    ax.set_facecolor(SURFACE)
    ax.set_ylim(-1.0, Y_PERMIT + 0.75); ax.set_xlim(XL, XR)
    yt = [Y_PERMIT, Y_CTX] + ([Y_TGT] if tracked else []) + [Y_UE2]
    yl = ["UE1's permit", "UE1's source\nDU context"] + (["UE1's target\nDU context"] if tracked else []) + ["UE2"]
    ax.set_yticks(yt); ax.set_yticklabels(yl, fontsize=FS, color=INK)
    ax.tick_params(axis="y", length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2)
    ax.tick_params(axis="x", colors=INK2, labelsize=FS)
    t_book, t_out = med(c, "booked"), med(c, "timeout")
    for x, lab in ((0.0, "$o$"), (t_out, "time-out"), (DEADLINE, "$d$")):
        # the lines stop below the panel title (0.07 of a lane under its foot), as the d line stops under "d"
        ax.axvline(x, ymax=(ytop - 0.07 + 1.0) / (Y_PERMIT + 0.75 + 1.0), color=INK2, lw=0.7, ls=(0, (3, 3)), zorder=1)
        top = lab == "$d$"     # the o and time-out labels sit at the bottom, clear of the panel tag
        ax.text(x, ytop if top else -0.97, lab, ha="center", va="bottom", fontsize=FS, color=INK2, bbox=WB, zorder=7)
    ax.text(XL, ytop, tag, ha="left", va="bottom", fontsize=FS + 0.5, color=INK, fontweight="bold")

    # UE1's permit: booking -> time-out, then held to the end of the window or returned
    lane(ax, t_book, t_out, Y_PERMIT, SLATE)
    mark(ax, t_book, Y_PERMIT, "o")
    say(ax, t_book - 30, Y_PERMIT + 0.33, f"UE1 booked ({t_book:.0f})", ha="left", va="bottom")
    if tracked:
        t_ret = med(c, "permit_returned")
        mark(ax, t_ret, Y_PERMIT, "^", ms=6.5, col=BLUE)
        say(ax, t_ret + 70, Y_PERMIT, f"permit returned {med(c, 'permit_return_after_timeout'):.1f} ms after the time-out "
                                      f"({t_ret:.0f}),\nafter both DU contexts are removed, {cnt(c, 'permit_returned')}/10")
    else:
        lane(ax, t_out, XR, Y_PERMIT, ORANGE)
        say(ax, 1500, Y_PERMIT, f"permit held, not returned, {10 - cnt(c, 'permit_returned')}/10", ha="center")

    # the booking's source DU context
    if tracked:
        t_tx, t_rm = med(c, "release_command_transmitted"), med(c, "du_context_removed")
        lane(ax, XL, t_rm, Y_CTX, GRID, lw=LW_BAR)
        mark(ax, t_tx, Y_CTX + 0.36, "v", ms=6.0, col=BLUE)
        mark(ax, t_rm, Y_CTX, "s", ms=5.0, filled=False)
        say(ax, t_rm + 70, Y_CTX + 0.18, f"Release Command transmitted and tied to the booking ({t_tx:.0f}), "
                                         f"{cnt(c, 'release_command_tied_to_booking')}/10;\n"
                                         f"DU removes the context {med(c, 'cu_transmit_to_du_removal'):.1f} ms later ({t_rm:.0f})")
        # the target DU context prepared for UE1's handover: Release Command at the time-out, then removal
        t_ttx, t_trm = med(c, "target_release_command_transmitted"), med(c, "target_du_context_removed")
        lane(ax, t_book, t_trm, Y_TGT, GRID, lw=LW_BAR)     # prepared when UE1's handover is triggered, right after the booking
        mark(ax, t_ttx, Y_TGT + 0.36, "v", ms=6.0, col=BLUE)
        mark(ax, t_trm, Y_TGT, "s", ms=5.0, filled=False)
        say(ax, t_trm + 70, Y_TGT + 0.18, f"Release Command transmitted at the time-out ({t_ttx:.0f}), "
                                          f"{cnt(c, 'target_release_command_transmitted')}/10;\n"
                                          f"DU removes the context {med(c, 'target_cu_transmit_to_du_removal'):.1f} ms later ({t_trm:.0f})")
    else:
        lane(ax, XL, XR, Y_CTX, GRID, lw=LW_BAR)
        t_rc = med(c, "release_command_recorded")
        mark(ax, t_rc, Y_CTX + 0.46, "X", ms=6.0, col=ORANGE)     # clear of the label "context kept" below
        say(ax, t_rc + 70, Y_CTX + 0.46, f"Release Command not transmitted, {cnt(c, 'release_command_unsent_transport_refused')}/10")
        say(ax, 1100, Y_CTX - 0.02, f"context kept: present at $o$ and\nat UE2's reservation, {cnt(c, 'du_context_present_at_reservation')}/10",
            ha="center")

    # UE2
    t_res = med(c, "ue2_reservation")
    if tracked:
        t_ku, t_q = med(c, "ue2_key_update_at_ue"), med(c, "ue2_key_confirmed_at_cu")
        mark(ax, t_res, Y_UE2, "o", filled=False)
        say(ax, t_res + 70, Y_UE2 + 0.33, f"reservation admitted ({t_res:.0f}), {cnt(c, 'ue2_reservation_admitted')}/10", va="bottom")
        lane(ax, t_ku, t_q, Y_UE2, BLUE, lw=1.4)
        mark(ax, t_ku, Y_UE2, "D", ms=4.6, col=BLUE)
        mark(ax, t_q, Y_UE2, "o", col=BLUE)
        say(ax, t_ku, Y_UE2 - 0.33, f"key update at UE2 ({t_ku:.0f})", ha="center", va="top")
        say(ax, t_q + 70, Y_UE2 - 0.02, f"key confirmed at the CU ({t_q:.0f})")
        mark(ax, OBS, Y_UE2, "s", ms=5.0, filled=False)
        say(ax, OBS, Y_UE2 - 0.33, f"refreshed, {cnt(c, 'ue2_refreshed_at_3000')}/10", ha="center", va="top")
    else:
        lane(ax, t_res, OBS, Y_UE2, ORANGE, ls=(0, (4, 2)), lw=1.2)
        mark(ax, t_res, Y_UE2, "X", ms=6.0, col=ORANGE)
        say(ax, t_res + 70, Y_UE2 + 0.33, f"reservation refused for capacity ({t_res:.0f}), {cnt(c, 'ue2_reservation_refused_capacity')}/10",
            va="bottom")
        say(ax, 1000, Y_UE2 - 0.33, "no key update at UE2,\nno confirmation at the CU", ha="center", va="top")
        mark(ax, OBS, Y_UE2, "s", ms=5.0, filled=False)
        say(ax, XR, Y_UE2 - 0.29, f"served on the earlier\nsecurity context, {cnt(c, 'ue2_served_old_at_3000')}/10", ha="right", va="top",
            ls=1.25)     # its second line has no tall letters: the pitch and first line of the label beside it

axes[1].set_xlabel("time relative to UE2's $o$ (ms; medians over 10 runs per condition)", fontsize=FS + 0.5, color=INK2)
axes[1].set_xticks(range(-1500, 3001, 500))
fig.subplots_adjust(left=0.165, right=0.985, top=0.955, bottom=0.10, hspace=0.30)
for ext in ("pdf", "png", "svg"):
    fig.savefig(OUT / f"FAILURE_CASE.{ext}", facecolor=SURFACE, metadata=SVG_META if ext == "svg" else None)
plt.close(fig)

# ---------------------------------------------------------------- condition table and description
def rng_s(c, k):
    t = c["times"][k]
    return f"{t['min'] / 1000:.2f}–{t['max'] / 1000:.2f} s"


def rng_ms(c, k):
    t = c["times"][k]
    return f"{t['min']:.1f}–{t['max']:.1f} ms"


cell = lambda text, field: {"text": text, "field": field}
table6 = {
    "UE1's handover": {
        "COMPLETING": cell(f"completes, {cnt(C, 'ue1_completed')}/10", "ue1_booking.verified_completed_released"),
        "HELD": cell(f"does not complete, {cnt(H, 'ue1_booked_not_completed_timed_out')}/10", "ue1_booking.verified_booked_not_completed_timed_out"),
        "NONCOMPLETE": cell(f"does not complete, {cnt(N, 'ue1_booked_not_completed_timed_out')}/10", "ue1_booking.verified_booked_not_completed_timed_out")},
    "Release Command for the booking's context": {
        "COMPLETING": cell(f"the handover's own source release, transmitted {cnt(C, 'release_command_transmitted')}/10", CMD + ".transmitted"),
        "HELD": cell(f"not transmitted, {cnt(H, 'release_command_unsent_transport_refused')}/10", CMD + ".unsent_reason"),
        "NONCOMPLETE": cell(f"transmitted and tied to the booking, {cnt(N, 'release_command_tied_to_booking')}/10", CMD + ".tied_to_booking")},
    "UE1's permit": {
        "COMPLETING": cell(f"returned on the Release Complete, {cnt(C, 'permit_returned')}/10", "ue1_booking.permit_returned"),
        "HELD": cell(f"not returned, {10 - cnt(H, 'permit_returned')}/10", "ue1_booking.permit_returned"),
        "NONCOMPLETE": cell(f"returned {rng_ms(N, 'permit_return_after_timeout')} after the timeout", "ue1_booking.permit_return_after_timeout_ms")},
    "UE2's reservation": {
        "COMPLETING": cell(f"admitted, {cnt(C, 'ue2_reservation_admitted')}/10", "refresh.reservation"),
        "HELD": cell(f"refused (capacity), {cnt(H, 'ue2_reservation_refused_capacity')}/10", "refresh.reservation"),
        "NONCOMPLETE": cell(f"admitted, {cnt(N, 'ue2_reservation_admitted')}/10", "refresh.reservation")},
    "Confirmation at the CU after o": {
        "COMPLETING": cell(rng_s(C, "ue2_key_confirmed_at_cu"), "refresh.key_confirmed.ms"),
        "HELD": cell(f"none, {10 - cnt(H, 'ue2_key_confirmed_at_cu')}/10", "refresh.key_confirmed"),
        "NONCOMPLETE": cell(rng_s(N, "ue2_key_confirmed_at_cu"), "refresh.key_confirmed.ms")},
    "UE2 at o + 3.0 s": {
        "COMPLETING": cell(f"refreshed, {cnt(C, 'ue2_refreshed_at_3000')}/10", "refresh.state_3000"),
        "HELD": cell(f"served without an observed key confirmation or bearer security update, {cnt(H, 'ue2_served_old_at_3000')}/10", "refresh.state_3000"),
        "NONCOMPLETE": cell(f"refreshed, {cnt(N, 'ue2_refreshed_at_3000')}/10", "refresh.state_3000")},
}
values["condition_table_cells"] = table6
(OUT / "failure_case_values.json").write_text(json.dumps(values, indent=1, ensure_ascii=False), encoding="utf-8")

cap = (f"*UE1 does not complete its handover; its booking took the only permit ($K=1$) and timed out before "
       f"UE2 arrived; "
       f"times are medians over the 10 runs of each condition, in ms relative to UE2's $o$, and $d=o+3.1$ s.* "
       f"(a) The CU does not transmit the Release Command for the booking's source DU context, the permit "
       f"is not returned, UE2's reservation is refused for capacity and UE2 is still served on its earlier security context at "
       f"$o+3.0$ s in all 10 runs. "
       f"(b) On the prototype, at the time-out ({med(N, 'timeout'):.1f}) the CU transmits the Release Command for the target DU context "
       f"prepared for UE1's handover ({med(N, 'target_release_command_transmitted'):.1f}; removed at "
       f"{med(N, 'target_du_context_removed'):.1f}) and the Release Command for the booking's source DU context, tied to the booking "
       f"({med(N, 'release_command_transmitted'):.1f}; removed at {med(N, 'du_context_removed'):.1f}); the permit returns after both "
       f"removals, {med(N, 'permit_return_after_timeout'):.1f} ms after the time-out ({med(N, 'permit_returned'):.1f}), "
       f"and UE2's reservation is admitted and its key confirmed at the CU {med(N, 'ue2_key_confirmed_at_cu'):.0f} ms after $o$.")
cols = ("COMPLETING", "HELD", "NONCOMPLETE")
md = ["# Failure case: description and condition table", "",
      f"Written by `analysis/fig_failure_case.py` from `{VV.SUMMARY}/lifecycle.jsonl`; every number is in `failure_case_values.json`.", "",
      "## Description of FAILURE_CASE", "", cap, "",
      "## Medians drawn in panel (b)", "",
      "Medians over the 10 NONCOMPLETE runs of the prototype, ms relative to UE2's $o$, with the range over the 10 runs.", "",
      "| Event | Median | Range |", "|---|---|---|"] + [
      f"| {lab} | {N['times'][k]['median']:.1f} | {N['times'][k]['min']:.1f} to {N['times'][k]['max']:.1f} |" for lab, k in (
          ("UE1 booked", "booked"), ("Time-out", "timeout"),
          ("Target DU context: Release Command transmitted", "target_release_command_transmitted"),
          ("Target DU context: removed at the DU", "target_du_context_removed"),
          ("Source DU context: Release Command transmitted and tied to the booking", "release_command_transmitted"),
          ("Source DU context: removed at the DU", "du_context_removed"),
          ("Permit returned", "permit_returned"),
          ("UE2 reservation admitted", "ue2_reservation"), ("Key update at UE2", "ue2_key_update_at_ue"),
          ("Key confirmed at the CU", "ue2_key_confirmed_at_cu"))] + [
      "", f"Durations: target transmit to removal {med(N, 'target_cu_transmit_to_du_removal'):.1f} ms, source transmit to removal "
      f"{med(N, 'cu_transmit_to_du_removal'):.1f} ms, permit return after the time-out {med(N, 'permit_return_after_timeout'):.1f} ms. "
      "In every run the permit returns after both DU contexts are removed. The target lane starts at the booking (the handover is "
      "triggered right after it).", "",
      "## Condition table", "",
      "*UE2's refresh when UE1 holds the permit ($K=1$, 10 runs per condition).*", "",
      "| | Completing | Source release not transmitted | Prototype |", "|---|---|---|---|"]
md += [f"| {row} | " + " | ".join(cells[k]["text"] for k in cols) + " |" for row, cells in table6.items()]
md += ["", "Field of each cell (`lifecycle.jsonl`; `…source_context` = `ue1_booking.source_context`, command = its `commands[0]`):", "",
       "| | Completing | Source release not transmitted | Prototype |", "|---|---|---|---|"]
short = lambda f: f.replace(CMD, "…source_context.commands[0]")
md += [f"| {row} | " + " | ".join(f"`{short(cells[k]['field'])}`" for k in cols) + " |" for row, cells in table6.items()]
md += ["", "In Completing, the Release Command for the booking's source DU context is the handover's own source release.", ""]
(OUT / "FAILURE_CASE.md").write_text("\n".join(md), encoding="utf-8")

print("FAILURE_CASE:", {k: {e: med(v, e) for e in ("booked", "timeout", "permit_returned", "ue2_reservation", "ue2_key_confirmed_at_cu")
                                if v["times"][e]} for k, v in (("HELD", H), ("NONCOMPLETE", N))})
