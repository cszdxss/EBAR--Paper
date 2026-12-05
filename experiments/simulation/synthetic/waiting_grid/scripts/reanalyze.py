"""Build the waiting grid (WAITING_GRID.json/.csv and the two trade-off figures) from
the saved three-seed exploration, or from a rerun of it.

  python reanalyze.py               read saved_exploration/ (SUMMARY.json + runs.tar.gz)
  python reanalyze.py --runs DIR    read keys.json / summary.json of a rerun (rerun_exploration.py)

Every cell of the exploration is kept (2 profiles x 5 dues x 2 modes, 3 seeds each); counts
are cross-checked against saved_exploration/AGGREGATES.json (with EBAR_MF=0, for runs made
without the move of a UE before its refresh, differences are printed instead).  Output goes to
$EBAR_HELDOUT_OUT/waiting_grid (default waiting_grid/rerun/) and the JSON/CSV are compared
with the stored files.  The figures need matplotlib and are skipped without it.
"""
from pathlib import Path
import sys, json, csv, statistics, tarfile, os
MF = os.environ.get('EBAR_MF', '1') == '1'

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'common'))
from heldout import HELDOUT, out_dir  # noqa: E402

S = HELDOUT / 'waiting_grid'
SAVED = S / 'saved_exploration'
O = out_dir('waiting_grid')
plan = json.loads((S / 'plan.json').read_text())


def emit(p, x): p.write_text(json.dumps(x, ensure_ascii=False, indent=2), encoding='utf-8')


if '--runs' in sys.argv:
    R = Path(sys.argv[sys.argv.index('--runs') + 1])
    def run_file(name, part): return json.loads((R / name / f'{part}.json').read_text(encoding='utf-8'))
    summaries = [run_file(p.name, 'summary') for p in sorted(R.iterdir()) if p.name.startswith('isolation_')]
else:
    T = tarfile.open(SAVED / 'runs.tar.gz')
    def run_file(name, part): return json.loads(T.extractfile(f'{name}/{part}.json').read())
    summaries = json.loads((SAVED / 'SUMMARY.json').read_text(encoding='utf-8'))

grid = []
for profile in plan['profiles']:
    for due in plan['due_ms']:
        for mode in plan['modes']:
            group = [r for r in summaries if r['implementation'] == 'isolation' and r['profile'] == profile and r['due'] == due and r['mode'] == mode]
            assert len(group) == 3
            keys = []
            for r in group:
                keys += run_file(f"isolation_{profile}_due{due}_{mode}_{r['seed']}", 'keys')
            delays = [r['confirmed'] - r['t'] for r in keys if r.get('confirmed') is not None]
            admitted = sum(r['accepted_keys'] for r in group)
            rides = sum(r['consumed_processes'] for r in group)
            grid.append(dict(profile=profile, due_ms=due, mode=mode, n_seeds=3,
                             offered_keys=sum(r['offered_keys'] for r in group), offered_movements=sum(r['offered_movements'] for r in group),
                             admitted=admitted, timely=sum(r['key_on_time'] for r in group), targets=sum(r['valid_target_arrivals'] for r in group),
                             processes=sum(r['physical_processes'] for r in group), rides=rides,
                             consumed_pct=100 * rides / admitted if admitted else None,
                             stopped=sum(bool(r['broken']) for r in group), q_median_ms=statistics.median(delays) if delays else None,
                             statistic='pooled accepted confirmation facts; not all offers'))
original = json.loads((SAVED / 'AGGREGATES.json').read_text(encoding='utf-8'))
for r in grid:
    old = next(x for x in original if x['implementation'] == 'isolation' and x['profile'] == r['profile'] and x['due'] == r['due_ms'] and x['mode'] == r['mode'])
    for a, b in [('admitted', 'admitted'), ('timely', 'timely'), ('targets', 'satisfied'), ('processes', 'processes'), ('rides', 'rides'),
                 ('stopped', 'stops'), ('q_median_ms', 'q_median')]:
        if MF:
            assert r[a] == old[b], (r, old, a)
        elif r[a] != old[b]:
            print('differs from stored AGGREGATES:', r['profile'], r['due_ms'], r['mode'], a, old[b], '->', r[a])
emit(O / 'WAITING_GRID.json', grid)
with (O / 'WAITING_GRID.csv').open('w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(grid[0])); w.writeheader(); w.writerows(grid)
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                         'svg.fonttype': 'none', 'pdf.fonttype': 42})
    for profile, title in [('uniform', 'Bounded service'), ('near_boundary_tail', 'Tail service')]:
        fig, axs = plt.subplots(2, 2, figsize=(9.4, 6.8), layout='constrained')
        metrics = [('timely', 'Timely keys / 180'), ('targets', 'Satisfied target requests / 181'), ('processes', 'Physical procedures'),
                   ('q_median_ms', 'Median confirmation delay (ms)')]
        for ax, (metric, label) in zip(axs.flat, metrics):
            for mode, color, marker in [('WD', '#4c607a', 's'), ('WC', '#147c72', 'o')]:
                rows = [r for r in grid if r['profile'] == profile and r['mode'] == mode]
                ax.plot([r['due_ms'] for r in rows], [r[metric] for r in rows], color=color, marker=marker, linestyle='--', linewidth=1.4, label=mode)
            ax.set(xlabel='Planned due offset (ms)', ylabel=label, xticks=[40, 500, 900, 1700, 2580], ylim=(0, None))
            ax.grid(axis='y', alpha=.2)
            if metric in ('timely', 'targets'):
                ax.set_ylim(0, 190)
        axs[0, 0].legend(frameon=False, ncol=2)
        fig.suptitle(title + ' — three-seed exploration', fontsize=14)
        for ext in ('png', 'pdf'):
            fig.savefig(O / f'waiting_tradeoff_{profile}.{ext}', dpi=180)
        plt.close(fig)
except ImportError:
    print('matplotlib not available: figures skipped')
# The stored JSON has CRLF line ends; compare its content, and the CSV exactly.
same = {'WAITING_GRID.json': json.loads((O / 'WAITING_GRID.json').read_text(encoding='utf-8'))
        == json.loads((S / 'WAITING_GRID.json').read_text(encoding='utf-8')),
        'WAITING_GRID.csv': (O / 'WAITING_GRID.csv').read_bytes() == (S / 'WAITING_GRID.csv').read_bytes()}
print(f'grid rows={len(grid)}; identical to stored: {same}')
raise SystemExit(0 if all(same.values()) else 1)
