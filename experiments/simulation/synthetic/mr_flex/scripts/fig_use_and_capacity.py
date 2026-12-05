"""Figure of the descriptive due sweep on the test traces: timely keys, satisfied targets, physical procedures and
dedicated synchronizations of WD, MR, MR-flex and WC against the accepted due, for the bounded and the long-tailed law,
with ED (due 40 ms) as a reference line.  Reads ../RESULTS.json (descriptive_due_sweep) and checks that the ED, WD, MR
and WC points equal those of ../../mr_holdout/RESULTS.json.  Needs matplotlib; any OS.

  python -B fig_use_and_capacity.py [OUTDIR]    -> OUTDIR/use_and_capacity.png
Default OUTDIR: $EBAR_HELDOUT_OUT/mr_flex/figures, or mr_flex/rerun/figures/ without EBAR_HELDOUT_OUT; the stored
figure is mr_flex/figures/use_and_capacity.png.
"""
from pathlib import Path
import json, os, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
SYN = HERE.parents[1]
_RERUN = Path(os.environ['EBAR_HELDOUT_OUT']) / 'mr_flex' if os.environ.get('EBAR_HELDOUT_OUT') else SYN / 'mr_flex' / 'rerun'
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else _RERUN / 'figures'
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})
blue = '#14637b'; orange = '#b65327'; green = '#267647'; purple = '#725194'; grey = '#6b7278'
flex = json.loads((SYN / 'mr_flex' / 'RESULTS.json').read_text(encoding='utf8'))['descriptive_due_sweep']
mr = json.loads((SYN / 'mr_holdout' / 'RESULTS.json').read_text(encoding='utf8'))['descriptive_due_sweep']
KEYS = ['timely_keys', 'satisfied_targets', 'physical_processes', 'dedicated_synchronizations']
for law in ['bounded', 'tail']:
    old = {(r['mode'], r['due_ms']): r for r in mr['test/' + law]}
    for r in flex['test/' + law]:
        if r['mode'] == 'MRF':
            continue
        o = old[(r['mode'], r['due_ms'])]
        assert all(o[k] == r[k] for k in KEYS), (law, r['mode'], r['due_ms'])

cols = {'WD': blue, 'MR': purple, 'MRF': grey, 'WC': orange}
labels = {'WD': 'WD', 'MR': 'MR', 'MRF': 'MR-flex (emulated)', 'WC': 'WC'}
styles = {'MRF': '--'}
panels = [('timely_keys', 'timely keys (of 2400)', (0, 2500)), ('satisfied_targets', 'satisfied targets (of 2364)', (0, 2500)),
          ('physical_processes', 'physical procedures', (0, 4000)), ('dedicated_synchronizations', 'dedicated synchronizations', (0, 2500))]
fig, axs = plt.subplots(2, 4, figsize=(16.5, 6.4), sharex=True)
for r, law in enumerate(['bounded', 'tail']):
    rows = flex['test/' + law]
    ed = next(x for x in rows if x['mode'] == 'ED')
    for c, (key, title, ylim) in enumerate(panels):
        ax = axs[r, c]
        ax.axhline(ed[key], color=green, ls='--', lw=1.2, label='ED (due 40 ms)')
        for mode in ['WD', 'MR', 'MRF', 'WC']:
            rr = sorted((x for x in rows if x['mode'] == mode), key=lambda x: x['due_ms'])
            ax.plot([x['due_ms'] for x in rr], [x[key] for x in rr], styles.get(mode, '-'), marker='o', ms=3.0,
                    color=cols[mode], label=labels[mode], lw=1.3)
        ax.set(ylim=ylim)
        ax.grid(alpha=.2)
        ax.set_title(f'({"abcdefgh"[4 * r + c]}) {law} law: {title}', loc='left', fontsize=9.5)
        if r == 1:
            ax.set_xlabel('Accepted dedicated due after the key (ms)')
axs[0, 0].legend(frameon=False, fontsize=8.5, loc='lower left')
fig.tight_layout()
OUT.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT / 'use_and_capacity.png', dpi=220, bbox_inches='tight')
print('wrote', OUT / 'use_and_capacity.png')
