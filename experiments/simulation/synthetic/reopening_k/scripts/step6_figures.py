"""Step 6: at most two figures, from RESULTS.json only (python + matplotlib).
  fig1_tail_reopening_k.png  tail law: (a) timely keys at due 900 per mode vs K, reopening off
                             (dashed) / on (solid), reference arm marked; (b) traces with an account
                             stop at due 900; (c) WC at due 900: every offered key by cause, per arm.
  fig2_savings_vs_k.png      both laws, training-tuned dues: WC−ED and WC−MR-flex physical
                             procedures and dedicated synchronizations (totals, 95% intervals) vs K.
Environment: RK_OUT (default: OUT of this study) receives figures/; RESULTS.json is read from there,
or from the stored reopening_k/ directory if RK_OUT has none.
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
OUTD = Path(os.environ.get('RK_OUT', out_dir('reopening_k')))
R = json.loads(((OUTD if (OUTD / 'RESULTS.json').exists() else ROOT) / 'RESULTS.json').read_text())
FIG = OUTD / 'figures'
FIG.mkdir(parents=True, exist_ok=True)
ARMS = R['meta']['arms']
REF = R['meta']['reference_arm']
KS = sorted({a['K'] for n, a in ARMS.items() if n != REF})
WAIT = ['WD', 'MR', 'MRF', 'WC']
# Colours distinguishable on a light surface for the four mode lines and for adjacent cause
# segments, which also carry white gaps and a legend.
COL = {'WD': '#2a78d6', 'MR': '#eb6834', 'MRF': '#1baf7a', 'WC': '#4a3aa7', 'ED': '#52514e'}
MARK = {'WD': 'o', 'MR': 's', 'MRF': '^', 'WC': 'D', 'ED': 'x'}
LAB = {'WD': 'WD', 'MR': 'MR', 'MRF': 'MR-flex', 'WC': 'WC', 'ED': 'ED (40 ms)'}
INK, INK2, GRID = '#0b0b0b', '#52514e', '#e4e3df'
plt.rcParams.update({'font.size': 9, 'axes.edgecolor': INK2, 'axes.labelcolor': INK, 'xtick.color': INK2, 'ytick.color': INK2,
                     'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID,
                     'grid.linewidth': 0.6, 'axes.axisbelow': True, 'legend.frameon': False})


def arm(reopen, k):
    return f'reopen_{"on" if reopen else "off"}_K{k}'


def have(reopen):
    return [k for k in KS if arm(reopen, k) in ARMS]


def kaxis(ax):
    ax.set_xscale('log', base=2)
    ax.set_xticks(KS)
    ax.set_xticklabels([str(k) for k in KS])
    ax.set_xlim(0.75, 45)
    ax.set_xlabel('K = C_start')


# ---------------------------------------------------------------- figure 1
fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw=dict(width_ratios=[1, 1, 1.35]))
ax = axs[0]
for m in ['ED'] + WAIT:
    for reopen, ls in [(False, '--'), (True, '-')]:
        ks = have(reopen)
        ys = [R['populations'][f'{arm(reopen, k)}/tail/due900'][m]['timely_keys'] for k in ks]
        ax.plot(ks, ys, ls, color=COL[m], lw=2, marker=MARK[m], ms=6, label=f'{LAB[m]}' if reopen else None)
    ax.plot([2], [R['populations'][f'{REF}/tail/due900'][m]['timely_keys']], marker='*', ms=13, color=COL[m], mec='white', ls='none')
kaxis(ax)
ax.set_ylabel('timely keys (of 2400 offered)')
ax.set_title('(a) tail law, due 900 ms: timely keys', loc='left', color=INK)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=3, fontsize=8,
          title='solid: reopening on   dashed: off   ★: stored core (K = 2)', title_fontsize=7.5)
ax = axs[1]
for m in WAIT:
    for reopen, ls in [(False, '--'), (True, '-')]:
        ks = have(reopen)
        ys = [R['populations'][f'{arm(reopen, k)}/tail/due900'][m]['traces_with_account_stop'] for k in ks]
        ax.plot(ks, ys, ls, color=COL[m], lw=2, marker=MARK[m], ms=6, label=LAB[m] if reopen else None)
kaxis(ax)
ax.set_ylim(-1, 41)
ax.set_ylabel('test traces with an account stop (of 40)')
ax.set_title('(b) tail law, due 900 ms: traces with a stop', loc='left', color=INK)
ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=4, fontsize=8, title='solid: reopening on   dashed: off',
          title_fontsize=7.5)
ax = axs[2]
CAUSES = [('timely', None), ('account_stop', '#e34948'), ('ue_blocked_by_failed_record', '#eda100'), ('core_capacity', '#2a78d6'),
          ('per_ue_rule', '#1baf7a'), ('holding_bound_failure', '#4a3aa7'), ('pending_relocation', '#e87ba4'), ('other', '#8a8984')]
CL = {'account_stop': 'account stop', 'ue_blocked_by_failed_record': 'UE blocked by FAILED record', 'core_capacity': 'core capacity',
      'per_ue_rule': 'per-UE rule', 'holding_bound_failure': 'holding-bound failure', 'pending_relocation': 'pending relocation',
      'other': 'other (incl. confirmation after d)'}
rows = [REF] + [arm(r, k) for r in (False, True) for k in KS if arm(r, k) in ARMS]
for i, a in enumerate(rows):
    r = R['populations'][f'{a}/tail/due900']['WC']
    left = 0
    vals = [('timely', r['four_way']['timely'])] + [(c, r['causes'][c] + (r['causes']['confirmation_after_d'] if c == 'other' else 0))
                                                    for c, _ in CAUSES[1:]]
    for c, v in vals:
        col = '#c3c2b7' if c == 'timely' else dict(CAUSES)[c]
        ax.barh(i, v, left=left, color=col, height=0.72, edgecolor='white', linewidth=1.0,
                label=(('timely' if c == 'timely' else CL[c]) if i == 0 else None))
        left += v
ax.set_yticks(range(len(rows)))
ax.set_yticklabels(rows, fontsize=8)
ax.invert_yaxis()
ax.set_xlim(0, 2400)
ax.set_xlabel('offered keys (WC, due 900 ms, 40 test traces)')
ax.set_title('(c) tail law, WC at due 900 ms: every offered key by outcome', loc='left', color=INK)
ax.grid(axis='y', visible=False)
ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.42), ncol=4, fontsize=7.5)
fig.suptitle('Held-out emulation (drawn service times, production resource core; not radio): reopening and K', x=0.01, ha='left',
             color=INK2, fontsize=9)
fig.tight_layout()
fig.savefig(FIG / 'fig1_tail_reopening_k.png', dpi=170, bbox_inches='tight')
plt.close(fig)

# ---------------------------------------------------------------- figure 2
MET = [('WC-ED', 'physical_processes', 'WC − ED procedures'), ('WC-ED', 'samecell_processes', 'WC − ED dedicated syncs'),
       ('WC-MRF', 'physical_processes', 'WC − MR-flex procedures'), ('WC-MRF', 'samecell_processes', 'WC − MR-flex dedicated syncs')]
fig, axs = plt.subplots(2, 4, figsize=(15, 6.4), sharex=True)
for i, law in enumerate(['bounded', 'tail']):
    for j, (c, met, title) in enumerate(MET):
        ax = axs[i][j]
        for reopen, col, off in [(False, '#2a78d6', 0.93), (True, '#eb6834', 1.07)]:
            ks = have(reopen)
            xs, ys, lo, hi = [], [], [], []
            for k in ks:
                x = R['paired_contrasts'][f'{arm(reopen, k)}/{law}/T1'][f'{c}/{met}']
                xs.append(k * off); ys.append(x['total']); lo.append(x['total'] - x['ci95_total'][0]); hi.append(x['ci95_total'][1] - x['total'])
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt='-o', color=col, lw=2, ms=5, capsize=3,
                        label=('reopening on' if reopen else 'reopening off') if (i, j) == (0, 0) else None)
        x = R['paired_contrasts'][f'{REF}/{law}/T1'][f'{c}/{met}']
        ax.errorbar([2], [x['total']], yerr=[[x['total'] - x['ci95_total'][0]], [x['ci95_total'][1] - x['total']]], fmt='*', ms=11,
                    color=INK, capsize=3, label='stored core (K = 2)' if (i, j) == (0, 0) else None)
        ax.axhline(0, color=INK2, lw=0.8)
        kaxis(ax)
        if i == 0:
            ax.set_xlabel('')
        ax.set_title(f'{law}: {title}', loc='left', fontsize=9, color=INK)
        if j == 0:
            ax.set_ylabel('total over 40 test traces (T1 dues)')
axs[0][0].legend(loc='lower left', fontsize=7.5)
fig.suptitle('Paired contrasts at the training-tuned dues (95% bootstrap intervals); below 0 = WC executes fewer', x=0.01, ha='left',
             color=INK2, fontsize=9)
fig.tight_layout()
fig.savefig(FIG / 'fig2_savings_vs_k.png', dpi=170, bbox_inches='tight')
plt.close(fig)
print('figures written:', sorted(p.name for p in FIG.iterdir() if p.suffix == '.png'))
