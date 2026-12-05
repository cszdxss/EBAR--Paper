"""Step 8 (diagnostic; reads OUT/study/ of a rerun of step 4, changes nothing).

Many settings give run-for-run the same populations as the baseline at the tuned dues.  This
checks that this is because the parameter does not bind in those cells, not because it was not
applied:
  (1) per setting, the number of (set, law, mode, due) cells shared with the baseline grid whose
      run records (summary, extra, qd, td) are identical to the baseline's, and which differ;
  (2) evidence that the parameter reached the run: the latest key confirmation and the latest
      MR-flex due' relative to o, per setting (d and the MR-flex window top move with d, B_svc);
  (3) per setting and law, the largest q - o and the largest due' - o (MR-flex) over all runs.
Output: study_diag/INVARIANCE.json.
"""
import gzip, json, collections
import sys
from common import OUT, write, log

if not (OUT / 'study/ALL_RUNS.jsonl.gz').exists():
    sys.exit('run step4_run_study.py first: OUT/study/ALL_RUNS.jsonl.gz not found')

base, other = {}, collections.defaultdict(dict)
maxq = collections.defaultdict(int)
maxflex = collections.defaultdict(int)
with gzip.open(OUT / 'study/ALL_RUNS.jsonl.gz', 'rt') as f:
    for line in f:
        r = json.loads(line)
        sid = r['setting']
        k = tuple(r['key'])
        sig = json.dumps([r['summary'], r['extra'], r['qd'], r['td']], sort_keys=True)
        if sid == 'd3100_b500':
            base[k] = sig
        else:
            other[sid][k] = sig
        law, mode = k[1], k[3]
        if r['qd']:
            maxq[(sid, law, mode)] = max(maxq[(sid, law, mode)], max(r['qd']))
        for v in r['extra'].get('flex_due_after_accept_ms', []) + r['extra'].get('flex_final_due_after_accept_ms', []):
            maxflex[(sid, law)] = max(maxflex[(sid, law)], v)
out = dict(what=__doc__.split('\n')[0], per_setting={})
for sid, runs in other.items():
    shared = [k for k in runs if k in base]
    cells = collections.defaultdict(lambda: [0, 0])
    for k in shared:
        c = (k[0], k[1], k[3], k[4])
        cells[c][0] += 1
        cells[c][1] += runs[k] == base[k]
    same_cells = sorted([list(c) for c, (n, e) in cells.items() if n == e])
    diff_cells = sorted([list(c) + [n - e] for c, (n, e) in cells.items() if n != e])
    out['per_setting'][sid] = dict(runs_shared_with_baseline=len(shared), runs_identical=sum(runs[k] == base[k] for k in shared),
                                   cells_shared=len(cells), cells_identical=len(same_cells),
                                   cells_differing_with_n_runs_differing=diff_cells,
                                   max_key_delay_ms_by_law_mode={f'{l}/{m}': maxq[(sid, l, m)] for (s, l, m) in maxq if s == sid},
                                   max_flex_due_after_origin_ms_by_law={l: maxflex[(sid, l)] for (s, l) in maxflex if s == sid})
out['baseline'] = dict(max_key_delay_ms_by_law_mode={f'{l}/{m}': maxq[(s, l, m)] for (s, l, m) in maxq if s == 'd3100_b500'},
                       max_flex_due_after_origin_ms_by_law={l: maxflex[(s, l)] for (s, l) in maxflex if s == 'd3100_b500'})
write(OUT / 'study_diag/INVARIANCE.json', out)
log('step8 invariance diagnostic: ' + '; '.join(
    f'{sid}: {v["runs_identical"]}/{v["runs_shared_with_baseline"]} shared runs identical, {v["cells_identical"]}/{v["cells_shared"]} cells'
    for sid, v in out['per_setting'].items()) + f'; study_diag/INVARIANCE.json')
