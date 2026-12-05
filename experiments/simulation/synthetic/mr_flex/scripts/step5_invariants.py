"""Step 5 (diagnostic; reads the study outputs of a rerun in OUT/study/, changes none of them):
structural invariants of every saved MR-flex run.

For every MRF run with saved details (test / original seeds at the primary and tuned dues,
and every sweep cell) and every relocated task:
  I1  relocation_start + 800 + 2*guard <= due' <= o + 2580            (admission window)
  I2  at most one relocation per task
  I3  the movement's release (z) precedes due' + J, unless it overran its 800 ms envelope
  I4  a due advanced after arrival lies strictly below due' and at least 2*guard after the
      release that triggered requalification
  I5  the fallback, if authorized, starts at its (final) due + jitter, i.e. never while the
      movement was pending
For every run of the study (ALL_RUNS): the per-UE processes never overlap (one physical
process per UE at a time) is checked on the details; the peak ledger occupancy is tabulated
per law and mode (it can exceed K only after an account stop).
"""
import json, gzip, collections
import sys
from common import OUT, write, log

STUDY = OUT / 'study'
if not (STUDY / 'ALL_RUNS.jsonl.gz').exists():
    sys.exit(f'{STUDY} has no ALL_RUNS.jsonl.gz: run step3_run_study.py first')

GUARD, ENV, J = 20, 800, 20
out = dict(purpose=__doc__.strip(), runs_checked=0, relocated_tasks=0, violations=collections.Counter(), examples=[])


def bad(kind, ctx):
    out['violations'][kind] += 1
    if len(out['examples']) < 50:
        out['examples'].append(dict(kind=kind, **ctx))


files = sorted(p for p in (STUDY / 'details').glob('*.json.gz') if '_MRF_' in p.name)
overlap_runs = 0
for pth in files:
    for r in json.load(gzip.open(pth, 'rt')):
        out['runs_checked'] += 1
        ctx0 = dict(file=pth.name, seed=r['seed'])
        procs = r['processes']
        byu = collections.defaultdict(list)
        for p in procs:
            byu[p['u']].append(p)
        for u, ps in byu.items():
            ps.sort(key=lambda p: p['start'])
            if any(b['start'] < a['z'] for a, b in zip(ps, ps[1:])):
                bad('per_ue_process_overlap', dict(ctx0, u=u)); overlap_runs += 1
        reloc = collections.Counter(p['mr_relocation_key'] for p in procs if p.get('mr_relocation_key') is not None)
        mv = {p['mr_relocation_key']: p for p in procs if p.get('mr_relocation_key') is not None}
        for k in r['keys']:
            if not k.get('relocation_used'):
                continue
            out['relocated_tasks'] += 1
            c = dict(ctx0, key=k['id'])
            if not (k['relocation_start'] + ENV + 2 * GUARD <= k['flex_due'] <= k['t'] + 2580):
                bad('I1_window', c)
            if reloc[k['id']] != 1:
                bad('I2_one_relocation', c)
            m = mv[k['id']]
            if m['z'] >= k['flex_due'] + k['jitter'] and m['z'] - m['start'] < ENV:
                bad('I3_release_after_due_prime_without_overrun', c)
            if 'advanced_to' in k:
                if not (k['advanced_to'] < k['flex_due'] and k['advanced_to'] >= k['relocation_released'] + 2 * GUARD):
                    bad('I4_search_bound', c)
            if k.get('authorized') is not None and k.get('carrier') == 'samecell':
                if k['authorized'] != k['due'] + k['jitter'] and k['authorized'] < k['due']:
                    bad('I5_fallback_before_due', c)
                if k['authorized'] < m['z']:
                    bad('I5_fallback_while_movement_pending', c)

peaks = collections.defaultdict(collections.Counter)
with gzip.open(STUDY / 'ALL_RUNS.jsonl.gz', 'rt') as f:
    for line in f:
        rec = json.loads(line)
        s, arm, p, law, seed, mode, due = rec['key']
        peaks[f'{law}/{mode}/broken={rec["summary"]["broken"]}'][rec['summary']['peak']] += 1
out['peak_occupancy_by_law_mode_broken'] = {k: dict(sorted(v.items())) for k, v in sorted(peaks.items())}
out['peak_above_K_in_unbroken_runs'] = sum(n for k, v in peaks.items() if k.endswith('broken=False') for pk, n in v.items() if pk > 2)
out['violations'] = dict(out['violations'])
out['files'] = [p.name for p in files]
write(STUDY / 'INVARIANTS.json', out)
log(f'step5 invariants (post-hoc diagnostic): MRF runs checked={out["runs_checked"]} relocated tasks={out["relocated_tasks"]} '
    f'violations={out["violations"]} peak>K in unbroken runs={out["peak_above_K_in_unbroken_runs"]}')
