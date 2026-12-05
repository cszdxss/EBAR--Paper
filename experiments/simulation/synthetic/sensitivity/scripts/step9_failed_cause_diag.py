"""Step 9 (diagnostic): for every accepted-then-failed key in the tail cells listed below, was
the procedure's service draw above the 800 ms holding bound, and did the run's first account stop come
before the procedure ended?  Reads the MR-flex study's details/ (a rerun of mr_flex step 3 under the same
EBAR_HELDOUT_OUT) and writes OUT/study_diag/FAILED_CAUSE.txt (stored as study_diag/FAILED_CAUSE.txt)."""
import gzip, json, sys, collections
from common import MRFS, OUT

if not (MRFS / 'details').is_dir():
    sys.exit(f'{MRFS}/details not found: run mr_flex/scripts/step3_run_study.py first (same EBAR_HELDOUT_OUT)')
tuned = json.loads((MRFS / 'TUNING_MRFLEX.json').read_text())['per_mode_tuned_due_ms']   # each mode at its tuned tail due
names = ['test_tail_ED_40', 'test_tail_WD_900', 'test_tail_WC_900'] + [f'test_tail_{m}_{tuned["tail/" + m]}' for m in ('WD', 'MR', 'MRF', 'WC')]
COLS = [('service_gt_800', 'broken_before_q'), ('service_gt_800', 'live'), ('service_le_800', 'broken_before_q'), ('service_le_800', 'live')]
L = ['Keys accepted, started and not confirmed by d in seven tail-law cells of mr_flex (40 test traces each), by whether the',
     'service draw of the procedure exceeded the 800 ms holding bound and whether the first account stop of the run came',
     'before the procedure ended.', '',
     '| Mode | Planned start (ms) | service > 800 ms, stop before the end | service > 800 ms, no stop before the end | '
     'service <= 800 ms, stop before the end | service <= 800 ms, no stop before the end |',
     '|---|---|---|---|---|---|']
for name in names:
    runs = json.load(gzip.open(MRFS / 'details' / f'{name}.json.gz', 'rt'))
    c = collections.Counter()
    for r in runs:
        kp = {p['key']: p for p in r['processes'] if p['key'] is not None}
        for k in r['keys']:
            if k['accepted'] and 'authorized' in k and not (k.get('confirmed', 10**20) <= k['t'] + 3100):
                p = kp[k['id']]
                c[('service_gt_800' if p['q'] - p['start'] > 800 else 'service_le_800',
                   'broken_before_q' if r['summary']['first_broken_ms'] is not None and r['summary']['first_broken_ms'] <= p['q'] else 'live')] += 1
    mode, due = name.split('_')[2], name.split('_')[3]
    L.append(f'| {mode} | {due} | ' + ' | '.join(str(c[k]) for k in COLS) + ' |')
txt = '\n'.join(L) + '\n'
(OUT / 'study_diag').mkdir(parents=True, exist_ok=True)
(OUT / 'study_diag' / 'FAILED_CAUSE.txt').write_text(txt, encoding='utf-8')
print(txt, end='')
