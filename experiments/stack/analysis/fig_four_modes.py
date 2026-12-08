#!/usr/bin/env python3
"""Two figures of the four-mode rounds of the main design (results/four_modes.json, written by e2e_summarize.py).

    python -B fig_four_modes.py [results directory [output directory]]     default: results and <results>/figures

TIMELINE: one lane per mode with the means over the complete rounds at the 50 ms query interval:
  the interval a -> q (authorization of the refresh to the confirmation of the key), a circle at q and a triangle at
  the refreshed UE's arrival in cell C (request time + mean target delay).  The numbers drawn are written to
  timeline_values.json.
STRATIFIED_BLOCKS: WC-minus-reference differences within each round, one marker per round; the black
  bar is the mean over the rounds of that query interval.  The values drawn are written to round_differences.json.

The refreshed UE is UE2 of the runs; the second UE is UE1.
"""
import json
import statistics as st
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import campaign_runs as VV
SUM = HERE.parent / (sys.argv[1] if len(sys.argv) > 1 else VV.SUMMARY)
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else SUM / "figures"
OUT.mkdir(parents=True, exist_ok=True)
SVG_META = {"Creator": None, "Date": None}
MODES = ["ED", "WD", "MR", "WC"]

four = json.loads((SUM / "four_modes.json").read_text(encoding="utf-8"))["main_design"]
rounds = four["per_round"]
assert rounds, "no complete round yet"
by_iv = {iv: [L for L in sorted(rounds) if rounds[L]["WC"]["query_interval_ms"] == iv] for iv in (50, 25)}

# ---------------------------------------------------------------- TIMELINE
REQ, DUE, J, LAST_AUTH, DEADLINE = 850.0, 1700.0, 20.0, 2600.0, 3100.0
BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#d9d8d4", "#ffffff"
L50 = by_iv[50]


def mean50(mode, key):
    return st.mean(rounds[L][mode][key] for L in L50)


labels = {"ED": "ED  earliest dedicated", "WD": "WD  wait, dedicated",
          "MR": "MR  move first, refresh at C", "WC": "WC  handover performs refresh"}
ev = {m: dict(a=mean50(m, "t_authorized_ms"), q=mean50(m, "t_key_confirmed_ms"), arr=REQ + mean50(m, "refreshed_target_delay_ms")) for m in MODES}
(OUT / "timeline_values.json").write_text(json.dumps({"rounds_at_50_ms": len(L50), **{m: {k: round(v, 1) for k, v in d.items()} for m, d in ev.items()}}, indent=2), encoding="utf-8")

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "pdf.fonttype": 42, "svg.fonttype": "none"})
fig, ax = plt.subplots(figsize=(6.6, 3.9), dpi=200)     # placed 6 in wide: text prints at 0.91 of its size
fig.patch.set_facecolor(SURFACE); ax.set_facecolor(SURFACE)
y = {m: 4 - i for i, m in enumerate(MODES)}
# the lines and the band stop below the labels; the names above 2600 and 3100 are moved apart (dx, points),
# the numbers stay centred on their lines; mathtext sets its baseline 0.63 pt higher than plain text, hence the
# correction for "deadline $d$"
LINE_TOP = (4.55 - 0.5) / (4.85 - 0.5)     # axes fraction (ylim below)
for x, name, num, dx in [(REQ, "UE2 requests C", "850", 0), (DUE, "planned start", "1700", 0),
                         (LAST_AUTH, "last auth.", "2600", -3.5), (DEADLINE, "deadline $d$", "3100", 3.5)]:
    ax.axvline(x, ymax=LINE_TOP, color=INK2, lw=0.8, ls=(0, (3, 3)), zorder=1)
    ax.text(x, 4.62, num, ha="center", va="bottom", fontsize=8.4, color=INK2)
    ax.annotate(name, (x, 4.62), textcoords="offset points", xytext=(dx, 10.8 - (0.63 if "$" in name else 0.0)), ha="center", va="baseline", fontsize=8.4, color=INK2)
ax.axvspan(DUE, DUE + J, ymax=LINE_TOP, color=GRID, alpha=0.8, lw=0, zorder=0)
for m in MODES:
    e = ev[m]; yi = y[m]; col = ORANGE if m == "WC" else BLUE
    ax.plot([e["a"], e["q"]], [yi, yi], color=col, lw=9, solid_capstyle="round", zorder=3)
    ax.plot(e["q"], yi, "o", ms=9, color=col, markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=5)
    ax.annotate(f"$q={e['q']:.0f}$", (e["q"], yi), textcoords="offset points", xytext=(0, 11), ha="center", fontsize=8.4, color=INK)
    # no fill, above the dot: in WC arrival and confirmation coincide and the dot hid the triangle
    ax.plot(e["arr"], yi, "^", ms=8, markerfacecolor="none", markeredgecolor=INK, markeredgewidth=1.1, zorder=6)
    ax.text(3230, yi, labels[m], ha="left", va="center", fontsize=8.6, color=INK)
ax.set_ylim(0.5, 4.85); ax.set_xlim(-60, 3260); ax.set_yticks([])
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(INK2)
ax.set_xlabel("time since $o$, when the CU records sending UE2's Path Switch Request (ms)", fontsize=9.2, color=INK2)
ax.tick_params(axis="x", colors=INK2, labelsize=8.6)
ax.xaxis.set_label_coords((0.5 - 0.02) / (0.655 - 0.02), -0.14)     # centred on the figure, not on the axis
legend = [Line2D([0], [0], color=BLUE, lw=9, solid_capstyle="round", label="dedicated intra-cell refresh ($a$→$q$)"),
          Line2D([0], [0], color=ORANGE, lw=9, solid_capstyle="round", label="refresh performed by the handover (WC)"),
          Line2D([0], [0], marker="o", color=INK2, lw=0, markersize=8, label="key confirmation $q$"),
          Line2D([0], [0], marker="^", color=SURFACE, markeredgecolor=INK, lw=0, markersize=8, label="UE2 arrival in target cell")]
fig.legend(handles=legend, loc="upper center", bbox_to_anchor=(0.5, 0.165), ncol=2, frameon=False, fontsize=8.4, handletextpad=1.1, columnspacing=1.2)
fig.subplots_adjust(left=0.02, right=0.655, top=0.84, bottom=0.31)
for ext in ("pdf", "png", "svg"):
    fig.savefig(OUT / f"TIMELINE.{ext}", facecolor=SURFACE, metadata=SVG_META if ext == "svg" else None)
plt.close(fig)
print("TIMELINE:", len(L50), "rounds at 50 ms;", {m: {k: round(v, 1) for k, v in ev[m].items()} for m in MODES})

# ---------------------------------------------------------------- STRATIFIED_BLOCKS
# placed 6 in wide: every text is 10 pt and prints at about 8.6 pt; the row labels, the same in every panel, are
# written once at the left of each row
FS4 = 10
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": FS4, "axes.spines.top": False, "axes.spines.right": False,
                     "xtick.labelsize": FS4, "ytick.labelsize": FS4, "axes.labelsize": FS4})
blue, orange = "#14637b", "#b65327"
panels = [("t_key_confirmed_ms", "(a) Key confirmation", "ms"), ("sum_I_UL_ms", r"(b) UE2 interruption (sum of $I_{\mathrm{UL}}$)", "ms"),
          ("refreshed_context_bytes", "(c) UE2 context-message bytes", "bytes"), ("refreshed_target_delay_ms", "(d) UE2 target arrival", "ms"),
          ("second_target_delay_ms", "(e) UE1 target arrival", "ms"), ("query_median_ms", "(f) Per-run median query delay", "ms")]
drawn = {}
fig, axs = plt.subplots(2, 3, figsize=(7.0, 5.0))
for pi, (ax, (metric, title, unit)) in enumerate(zip(axs.flat, panels)):
    ax.axvline(0, color="#91999e", lw=.9)
    ticks = []; labs = []
    for j, ref in enumerate(["ED", "WD", "MR"]):
        for k, rate in enumerate([50, 25]):
            yy = 2 * j + k; col = blue if rate == 50 else orange; mk = "o" if rate == 50 else "^"
            d = [rounds[L]["WC"][metric] - rounds[L][ref][metric] for L in by_iv[rate]]
            drawn[f"{metric} WC-{ref} {rate}"] = dict(rounds=by_iv[rate], differences=[round(v, 1) for v in d], mean=round(st.mean(d), 1) if d else None)
            if d:
                ax.scatter(d, [yy] * len(d), color=col, marker=mk, s=14, alpha=.9, lw=0)
                ax.plot(st.mean(d), yy, "|", color="black", ms=10, mew=1.6)
            ticks.append(yy); labs.append(f"WC−{ref}, {rate} ms")
    ax.set(yticks=ticks, yticklabels=labs if pi % 3 == 0 else [], xlabel="WC − reference (" + unit + ")", ylim=(5.7, -.7))
    ax.xaxis.set_major_locator(MaxNLocator(nbins=3))
    # the title of panel (b) is wider than its panel: its bracket goes to a second line
    ax.set_title(title.replace(" (sum of", "\n(sum of"), loc="left", fontsize=FS4); ax.grid(axis="x", alpha=.16)
handles = [Line2D([], [], color=blue, marker="o", ls="", label="one round, 50 ms"),
           Line2D([], [], color=orange, marker="^", ls="", label="one round, 25 ms"),
           Line2D([], [], color="black", marker="|", ls="", ms=10, mew=1.6, label="mean")]
fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=FS4, bbox_to_anchor=(.5, -.01))
fig.tight_layout(rect=(0, .05, 1, 1), w_pad=0.6, h_pad=0.8)
for suffix in ["png", "svg", "pdf"]:
    fig.savefig(OUT / ("STRATIFIED_BLOCKS." + suffix), dpi=450, bbox_inches="tight", metadata=SVG_META if suffix == "svg" else None)
plt.close(fig)
(OUT / "round_differences.json").write_text(json.dumps(drawn, indent=1), encoding="utf-8")
print("STRATIFIED_BLOCKS: rounds per query interval", {iv: len(v) for iv, v in by_iv.items()})
