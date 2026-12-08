#!/usr/bin/env python3
"""Figure of the deadline-by-share grid: dedicated synchronizations WC saves against ED-S, by deadline (1.6 to 30 s),
at the four share settings.  Needs matplotlib.

  python -B fig_sensitivity.py [grid.csv [OUTDIR]]   # default results/grid.csv -> results/sensitivity.png, .pdf

Saving = (ED-S dedicated - WC dedicated) / ED-S dedicated on the same 40 test traces.  Solid: latest planned start
(D - 0.5 s - J); dashed: planned start chosen on the training traces.  Shares are named by their value at D = 3.1 s.
"""
import csv, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, NullLocator

here = pathlib.Path(__file__).resolve().parent
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here / "results" / "grid.csv"
out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else here / "results"
rows = list(csv.DictReader(open(src, encoding="utf-8")))
G = {(r["wait_s"], r["share_setting"], r["due_choice"], r["policy"]): r for r in rows}
WAITS = sorted({float(r["wait_s"]) for r in rows})
# share settings of grid.py, named by their share at D = 3.1 s; one hue, darker = larger share
LEVELS = [("base", "59%", "#6b2a10"), ("S30", "30%", "#a8471f"), ("P10", "11%", "#cf6d33"), ("P04", "5%", "#e0995f")]


def saving(w, sn, ch):
    k = f"{w:.1f}"
    e = int(G[(k, sn, ch, "ED-S")]["dedicated"]); wc = int(G[(k, sn, ch, "WC")]["dedicated"])
    return 100.0 * (e - wc) / e


plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})
ink = "#222222"; slate = "#4a5560"
fig, ax = plt.subplots(figsize=(6.3, 3.6))     # 6.3 in: the saved figure keeps its former width with the end labels clear of the axis
ends = []
for sn, lab, col in LEVELS:
    for ch, ls, mfc in (("latest", "-", None), ("tuned", "--", "white")):
        ys = [saving(w, sn, ch) for w in WAITS]
        ax.plot(WAITS, ys, color=col, ls=ls, lw=1.6 if ch == "latest" else 1.3, marker="o", ms=4.2,
                mfc=mfc or col, mec=col, mew=1.0, zorder=3)
    ends.append((saving(WAITS[-1], sn, "latest"), lab, col))
ax.set_xscale("log")
ax.xaxis.set_major_locator(FixedLocator(WAITS))
ax.xaxis.set_minor_locator(NullLocator())
ax.set_xticklabels([f"{w:g}" for w in WAITS])
ax.set_xlim(1.45, 31.5)
ax.set_ylim(-2, 64)
ax.set_xlabel("deadline $D$ (s)", fontsize=8.5)
ax.set_ylabel("dedicated synchronizations saved\nagainst an immediate refresh (%)", fontsize=8.5)
ax.grid(alpha=0.25)
ax.tick_params(labelsize=8)
# direct labels at the right end of the solid lines (share at D = 3.1 s)
for y, lab, col in ends:
    ax.annotate(lab, (WAITS[-1], y), xytext=(8, 0), textcoords="offset points", va="center", ha="left", fontsize=8, color=ink)
ax.annotate("share at\n$D$ = 3.1 s", (WAITS[-1], 64), xytext=(8, 2), textcoords="offset points", va="bottom", ha="left",
            fontsize=7.5, color=slate, annotation_clip=False)
hs = [plt.Line2D([], [], color=slate, lw=1.6, marker="o", ms=4.2, label="planned start as late as the deadline allows"),
      plt.Line2D([], [], color=slate, lw=1.3, ls="--", marker="o", ms=4.2, mfc="white", label="planned start chosen on training traces")]
ax.legend(handles=hs, loc="upper left", frameon=True, facecolor="white", edgecolor="none", framealpha=1.0, fontsize=8)   # on a white ground: grid lines ran through its text
out.mkdir(parents=True, exist_ok=True)
fig.savefig(out / "sensitivity.png", dpi=220, bbox_inches="tight")
fig.savefig(out / "sensitivity.pdf", bbox_inches="tight")
print("sensitivity.png and sensitivity.pdf written to", out)
