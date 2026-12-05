#!/usr/bin/env python3
"""Trade-off figure: what waiting buys and costs for TC and for EBAR's two caller policies WC and WC-SB,
in the base regime and with 11% qualifying requests; ED-S as a single point.  Trace-driven simulation.

  python -B fig_tradeoff.py [OUTDIR]    -> OUTDIR/tradeoff.png, OUTDIR/tradeoff.pdf  (default: this directory)

Needs matplotlib.  The series come from series.py (computed from ../comparison/results/comparison.json).  Colours
and markers: WC orange circle, WC-SB orange open circle, TC grey square, ED-S green pentagon, all named in the
legend.  Scheme keys: S2 = TC, WCSB = WC-SB, S0 = ED-S.
"""
import json, pathlib, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

here = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import series as SR  # noqa: E402
D = SR.series()
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42, "svg.fonttype": "none"})
orange = "#b65327"; green = "#267647"; ink = "#222222"; slate = "#4a5560"
SER = [("S2", "timer without reservation", slate, "s", "-", True),
       ("WC", "EBAR, one planned start", orange, "o", "-", True),
       ("WCSB", "EBAR, further offers", orange, "o", "--", False)]
ROWS = [("R0", "Base regime: a qualifying handover for 59% of the keys"),
        ("P10", "A qualifying handover for 11% of the keys")]
COLS = [("ded_per_key", "dedicated synchronizations\nper confirmed key"),
        ("served", "keys confirmed by the deadline\n(% of offered keys)"),
        ("targets", "mobility targets satisfied\n(% of requests)")]
fig, axes = plt.subplots(2, 3, figsize=(7.6, 5.2), sharex=True)
for i, (rg, rowname) in enumerate(ROWS):
    for j, (key, title) in enumerate(COLS):
        ax = axes[i][j]
        for k, lab, col, mk, ls, filled in SER:
            pts = sorted(D[rg][k], key=lambda r: r["delay"])
            ax.plot([r["delay"] for r in pts], [r[key] for r in pts], color=col, ls=ls, lw=1.3, marker=mk, ms=4.2,
                    mfc=col if filled else "white", mec=col, mew=1.0, zorder=3 if filled else 4)
        s0 = D[rg]["S0"][0]
        ax.plot(s0["delay"], s0[key], marker="p", ms=7.5, color=green, ls="none", zorder=5)
        ax.grid(alpha=0.25)
        ax.tick_params(labelsize=8)
        if i == 0:
            ax.set_title(title, fontsize=8.5, loc="left")
        if key == "served":
            ax.set_ylim(78, 100.8)
        if key == "targets":
            ax.set_ylim(78, 100.8)
    axes[i][0].annotate(rowname, (0, 1), xytext=(-30, 26 if i == 0 else 8), xycoords="axes fraction", textcoords="offset points",
                        fontsize=9, fontweight="bold", ha="left", va="bottom", color=ink)
hs = [plt.Line2D([], [], color=slate, lw=1.3, marker="s", ms=4.5, label="TC, timer without reservation"),
      plt.Line2D([], [], color=orange, lw=1.3, marker="o", ms=4.5, label="WC, EBAR with one planned start"),
      plt.Line2D([], [], color=orange, lw=1.3, ls="--", marker="o", ms=4.5, mfc="white",
                 label="WC-SB, EBAR with further offers (RC coincides)"),
      plt.Line2D([], [], color=green, marker="p", ms=7.5, ls="none", label="ED-S, immediate refresh")]
fig.legend(handles=hs, loc="lower center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.53, -0.03))
# fixed margins: tight_layout would shrink the panels to leave space for the row titles and the left-aligned column titles
fig.subplots_adjust(left=0.07, right=0.99, top=0.86, bottom=0.17, wspace=0.24, hspace=0.36)
fig.text(0.53, 0.095, "mean confirmation delay of the confirmed keys (ms); each marker is one planned start", ha="center", va="center", fontsize=8.5)
out = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else here; out.mkdir(parents=True, exist_ok=True)
fig.savefig(out / "tradeoff.png", dpi=220, bbox_inches="tight")
fig.savefig(out / "tradeoff.pdf", bbox_inches="tight")
print("tradeoff figure written")
