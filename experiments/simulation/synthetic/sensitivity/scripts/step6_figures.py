"""Step 6: PNG figures from RESULTS.json.  Needs python with matplotlib.
Reads SENS_OUT/RESULTS.json if SENS_OUT is set, else OUT/RESULTS.json of a rerun, else the
stored RESULTS.json; writes the figures to <that directory or OUT>/figures/.
One colour per waiting mode, each with its own marker shape and a legend entry; ED in ink with a star.
"""
import json, os, sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT.parent / 'common'))
from heldout import out_dir  # noqa: E402
OUTD = Path(os.environ.get('SENS_OUT', out_dir('sensitivity')))
R = json.loads(((OUTD if (OUTD / 'RESULTS.json').exists() else ROOT) / 'RESULTS.json').read_text())
FIG = OUTD / 'figures'
FIG.mkdir(parents=True, exist_ok=True)

SURF, INK, INK2, MUTED, GRID, AXIS = '#fcfcfb', '#0b0b0b', '#52514e', '#898781', '#e1e0d9', '#c3c2b7'
STYLE = {'ED': dict(color=INK, marker='*', ms=11, ls='--'), 'WD': dict(color='#4a3aa7', marker='s', ms=6, ls='-'),
         'MR': dict(color='#1baf7a', marker='^', ms=7, ls='-'), 'MRF': dict(color='#eb6834', marker='D', ms=6, ls='-'),
         'WC': dict(color='#2a78d6', marker='o', ms=6, ls='-')}
MODES = ['ED', 'WD', 'MR', 'MRF', 'WC']
LAWS = ['bounded', 'tail']
plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Segoe UI', 'DejaVu Sans'], 'font.size': 9,
                     'axes.facecolor': SURF, 'figure.facecolor': SURF, 'axes.edgecolor': AXIS, 'axes.labelcolor': INK2,
                     'xtick.color': MUTED, 'ytick.color': MUTED, 'text.color': INK, 'axes.grid': True, 'grid.color': GRID,
                     'grid.linewidth': 0.6, 'axes.spines.top': False, 'axes.spines.right': False, 'legend.frameon': False,
                     'axes.titlesize': 10, 'axes.titleweight': 'bold', 'axes.axisbelow': True})


def save(fig, name):
    fig.savefig(FIG / name, dpi=150, bbox_inches='tight')
    plt.close(fig)
    print('wrote', FIG / name)


def mode_legend(fig, extra=None):
    hs = [plt.Line2D([], [], color=STYLE[m]['color'], marker=STYLE[m]['marker'], ls=STYLE[m]['ls'], ms=STYLE[m]['ms'] * 0.8,
                     lw=1.6, label=m if m != 'MRF' else 'MR-flex') for m in MODES]
    fig.legend(handles=hs + (extra or []), loc='upper center', ncol=len(hs) + len(extra or []), bbox_to_anchor=(0.5, 1.02))


# ---------------------------------------------------------------- F1 Part 1
CAT = [('install_executor', 'Install refused: per-UE rule', '#2a78d6'), ('install_core', 'Install refused: core', '#eb6834'),
       ('refused_at_authorization_or_other', 'Refused at authorization / other', '#1baf7a'),
       ('accepted_then_failed', 'Accepted, then failed', '#eda100')]
fig, axes = plt.subplots(2, 2, figsize=(11, 6.2))
for i, law in enumerate(LAWS):
    for j, scheme in enumerate(['due900', 'T1']):
        ax = axes[i][j]
        cells = [R['part1'][f'test/{law}/{scheme}/{m}'] for m in MODES]
        left = [0] * len(MODES)
        for key, label, col in CAT:
            vals = []
            for c in cells:
                t = c['counts']; sub = t['sub']
                ex = sum(v for k, v in sub.items() if k.startswith('refused_at_installation/executor'))
                vals.append({'install_executor': ex, 'install_core': t['refused_at_installation'] - ex}.get(key, t.get(key, 0)))
            ax.barh(range(len(MODES)), vals, left=left, color=col, height=0.62, label=label, edgecolor=SURF, linewidth=1)
            left = [a + b for a, b in zip(left, vals)]
        xmax = max(left) * 1.32 + 1
        for k, c in enumerate(cells):
            ax.text(left[k] + xmax * 0.01, k, f'timely {c["counts"]["timely"]} (due {c["due_ms"]})', va='center', fontsize=8, color=INK2)
        ax.set_xlim(0, xmax)
        ax.set_yticks(range(len(MODES)), [m if m != 'MRF' else 'MR-flex' for m in MODES])
        ax.invert_yaxis()
        ax.grid(axis='y', visible=False)
        ax.set_title(f'{law.capitalize()} law, {"due 900 ms" if scheme == "due900" else "training-tuned dues (T1)"}', loc='left')
        if i == 1:
            ax.set_xlabel('non-timely keys per 2400 offered')
h, l = axes[0][0].get_legend_handles_labels()
fig.legend(h, l, loc='upper center', ncol=4, bbox_to_anchor=(0.5, 1.03))
fig.suptitle('Part 1 · where the non-timely keys go (existing MR-flex runs, d = 3100 ms, test seeds)', y=1.08, fontsize=11,
             fontweight='bold')
fig.tight_layout()
save(fig, 'fig1_part1_deadline_miss_breakdown.png')

# ---------------------------------------------------------------- F2/F3 sensitivity lines
MET = [('timely_keys', 'Timely keys'), ('deadline_misses_after_acceptance', 'Deadline misses after acceptance'),
       ('satisfied_targets', 'Satisfied targets'), ('physical_processes', 'Physical procedures'),
       ('dedicated_synchronizations', 'Dedicated synchronizations'), ('key_delay_mean_ms', 'Mean key delay q−o (ms)')]
S = R['meta']['settings']


def sens_fig(sids, xs, xlabel, fname, title, xlog=False, coupled=None):
    fig, axes = plt.subplots(2, len(MET), figsize=(3.1 * len(MET), 6.4))
    for i, law in enumerate(LAWS):
        for j, (mk, ml) in enumerate(MET):
            ax = axes[i][j]
            for m in MODES:
                st = STYLE[m]
                ys = [R['populations'][f'{sid}/{law}/T1'][m][mk] for sid in sids]
                ax.plot(xs, ys, color=st['color'], marker=st['marker'], ms=st['ms'] * 0.8, ls=st['ls'], lw=1.8)
                if coupled:
                    cs, cx = coupled
                    ys2 = [R['populations'][f'{sid}/{law}/T1'][m][mk] for sid in cs]
                    ax.plot(cx, ys2, color=st['color'], marker=st['marker'], ms=st['ms'] * 0.8, ls=':', lw=1.4, mfc=SURF)
            if xlog:
                ax.set_xscale('log')
            ax.set_xticks(xs, [str(x) for x in xs], rotation=0)
            ax.minorticks_off()
            if i == 0:
                ax.set_title(ml, loc='left', fontsize=9)
            if i == 1:
                ax.set_xlabel(xlabel)
            if j == 0:
                ax.set_ylabel(f'{law} law\n(test seeds, T1 dues)')
    extra = [plt.Line2D([], [], color=INK2, ls=':', marker='o', mfc=SURF, label='coupled arm (B_req = B_svc)')] if coupled else None
    mode_legend(fig, extra)
    fig.suptitle(title, y=1.07, fontsize=11, fontweight='bold')
    fig.tight_layout()
    save(fig, fname)


dsids = ['d1600_b500', 'd2100_b500', 'd3100_b500', 'd5100_b500', 'd10100_b500']
bsids = ['d3100_b300', 'd3100_b500', 'd3100_b800']
FULL = all(s in S for s in dsids + bsids)   # False only in the dry run (baseline setting only)
if FULL:
  sens_fig(dsids, [S[s]['d'] for s in dsids], 'deadline d after the key origin (ms, log scale)', 'fig2_sensitivity_deadline.png',
         'Deadline sweep (B_svc = 500 ms): each mode at its own training-tuned due', xlog=True)
  sens_fig(bsids, [S[s]['b'] for s in bsids], 'B_svc (ms)', 'fig3_sensitivity_bsvc.png',
         'B_svc sweep (d = 3100 ms): task arm solid; coupled arm dotted, hollow markers',
         coupled=(['d3100_b300_coupled', 'd3100_b500', 'd3100_b800_coupled'], [300, 500, 800]))

# ---------------------------------------------------------------- F4.. cost view
PANELS = [('procedures_per_offered_key', 'key_delay_mean_ms', 'procedures_vs_mean_delay', 'Physical procedures per offered key',
           'Mean key delay (ms)'),
          ('procedures_per_offered_key', 'key_delay_p95_ms', 'procedures_vs_p95_delay', 'Physical procedures per offered key',
           'p95 key delay (ms)'),
          ('dedicated_per_offered_key', 'key_delay_mean_ms', 'dedicated_vs_mean_delay', 'Dedicated synchronizations per offered key',
           'Mean key delay (ms)'),
          ('dedicated_per_offered_key', 'key_delay_p95_ms', 'dedicated_vs_p95_delay', 'Dedicated synchronizations per offered key',
           'p95 key delay (ms)')]


def cost_panel(ax, cv, xk, yk, fk, label_frontier=True):
    pts = cv['points']
    for m in MODES:
        st = STYLE[m]
        ps = sorted((p for p in pts if p['mode'] == m and p[yk] is not None), key=lambda p: p['due_ms'])
        if m == 'ED':
            ax.plot([p[xk] for p in ps], [p[yk] for p in ps], ls='none', marker='*', ms=15, color=INK, zorder=6)
            continue
        ax.plot([p[xk] for p in ps], [p[yk] for p in ps], color=st['color'], lw=1.0, alpha=0.55, zorder=2)
        ok = [p for p in ps if not p['broken_traces']]
        br = [p for p in ps if p['broken_traces']]
        ax.plot([p[xk] for p in ok], [p[yk] for p in ok], ls='none', marker=st['marker'], ms=st['ms'] * 0.75, color=st['color'],
                mec=SURF, mew=0.8, zorder=3)
        ax.plot([p[xk] for p in br], [p[yk] for p in br], ls='none', marker=st['marker'], ms=st['ms'] * 0.75, mfc=SURF,
                mec=st['color'], mew=1.0, zorder=3)
        t1 = [p for p in ps if p['is_T1']]
        ax.plot([p[xk] for p in t1], [p[yk] for p in t1], ls='none', marker=st['marker'], ms=st['ms'] * 1.35, mfc='none',
                mec=INK, mew=1.2, zorder=5)
    fr = cv['frontiers'][fk]
    fx, fy = [p['x'] for p in fr], [p['y'] for p in fr]
    ax.step(fx, fy, where='post', color=INK2, ls='--', lw=1.1, zorder=4)
    # the secondary frontier over the points with at
    # least ED's timely keys, drawn as a solid ink step line.
    fc = cv['frontiers_timely_at_least_ED'][fk]
    ax.step([p['x'] for p in fc], [p['y'] for p in fc], where='post', color=INK, ls='-', lw=1.3, alpha=0.8, zorder=4)
    ax.plot(fx, fy, ls='none', marker='o', ms=11, mfc='none', mec=INK2, mew=0.9, zorder=4)
    if label_frontier:
        # Label frontier points, skipping any label whose anchor lies within 26 px of one already placed
        # (ED first, then the rest in frontier order), so clusters of coincident points carry one label.
        ax.get_xlim(); ax.get_ylim()
        placed = []
        for p in sorted(fr, key=lambda p: p['mode'] != 'ED'):
            px, py = ax.transData.transform((p['x'], p['y']))
            if any((px - qx) ** 2 + (py - qy) ** 2 < 26 ** 2 for qx, qy in placed):
                continue
            placed.append((px, py))
            ax.annotate(f'{"MR-flex" if p["mode"] == "MRF" else p["mode"]} {p["due_ms"]}', (p['x'], p['y']), xytext=(6, 4),
                        textcoords='offset points', fontsize=7, color=INK2)


def cost_fig(sid, fname):
    fig, axes = plt.subplots(2, 4, figsize=(18, 8.2))
    for i, law in enumerate(LAWS):
        cv = R['cost_view'][f'{sid}/{law}']
        for j, (xk, yk, fk, xl, yl) in enumerate(PANELS):
            ax = axes[i][j]
            cost_panel(ax, cv, xk, yk, fk)
            ax.set_xlabel(xl)
            ax.set_ylabel(f'{law} law · {yl}' if j == 0 else yl)
    st = S[sid]
    extra = [plt.Line2D([], [], color=INK2, ls='--', lw=1.1, marker='o', mfc='none', ms=8, label='Pareto frontier (labels: mode, due)'),
             plt.Line2D([], [], color=INK, ls='-', lw=1.3, label='frontier among points with >= ED timely keys'),
             plt.Line2D([], [], ls='none', marker='o', mfc='none', mec=INK, ms=9, label='training-tuned due (T1)'),
             plt.Line2D([], [], ls='none', marker='s', mfc=SURF, mec=INK2, ms=6, label='hollow: >= 1 trace with an account stop')]
    mode_legend(fig, extra)
    fig.legends[-1].set_ncols(5)
    fig.suptitle(f'Cost view, d = {st["d"]} ms, B_svc = {st["b"]} ms: exposure proxy vs signalling, every mode at every grid due '
                 f'(test seeds; lower-left is better on both axes; no weights)', y=1.06, fontsize=11, fontweight='bold')
    fig.tight_layout()
    save(fig, fname)


cost_fig('d3100_b500', 'fig4_cost_view_d3100.png')
if FULL:
  cost_fig('d5100_b500', 'fig5_cost_view_d5100.png')

for law in LAWS:
    for xk, yk, fk, xl, yl, tag in [PANELS[0] + ('procedures',), PANELS[2] + ('dedicated',)]:
        sids = list(S)
        fig, axes = plt.subplots(3, 3, figsize=(15, 12))
        for k, sid in enumerate(sids):
            ax = axes[k // 3][k % 3]
            cost_panel(ax, R['cost_view'][f'{sid}/{law}'], xk, yk, fk, label_frontier=False)
            st = S[sid]
            ax.set_title(f'{sid}  (d {st["d"]}, B_svc {st["b"]}, B_req {st["breq"]})', loc='left', fontsize=9)
            ax.set_xlabel(xl, fontsize=8)
            ax.set_ylabel(yl, fontsize=8)
        extra = [plt.Line2D([], [], color=INK2, ls='--', lw=1.1, marker='o', mfc='none', ms=8, label='Pareto frontier'),
                 plt.Line2D([], [], color=INK, ls='-', lw=1.3, label='frontier, >= ED timely keys'),
                 plt.Line2D([], [], ls='none', marker='o', mfc='none', mec=INK, ms=9, label='T1 due')]
        mode_legend(fig, extra)
        fig.suptitle(f'Supplementary cost view, {law} law: mean key delay vs {tag} per offered key, all settings (test seeds)',
                     y=1.04, fontsize=11, fontweight='bold')
        fig.tight_layout()
        save(fig, f'figS_cost_all_settings_{law}_{tag}.png')
