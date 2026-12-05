#!/usr/bin/env python3
"""Prints the Markdown result tables (tables.md) from RESULTS.json (argument)."""
import json, sys
R = json.load(open(sys.argv[1]))['results']
by = {r['name']: r for r in R}


def cell(name):
    r = by.get(name)
    if not r:
        return 'n/a'
    if r['status'] == 'HOLDS':
        return 'holds (%s st)' % format(r['dfs']['states'], ',')
    if r['status'] == 'VIOLATED':
        n = r.get('trail_steps')
        return '**violated** (%s)' % ('%d-step trail' % n if n else 'no trail saved')
    return r['status']


ABL = ['none', 'A_NOTX', 'A_NOEP', 'A_NOEPC', 'A_NOEPT', 'A_NODU', 'A_NOONCE', 'A_NOEXCL']
for tr in ('T1', 'T2b', 'T3'):
    for cb in ('norep', 'rep'):
        print('\n#### %s, CU behaviour `%s`\n' % (tr, cb))
        print('| checks | P1 | P1w | P2 | P3 |')
        print('|---|---|---|---|---|')
        for ab in ABL:
            print('| %s | %s |' % ('all' if ab == 'none' else 'without ' + ab[2:],
                                   ' | '.join(cell('%s_%s_%s_%s' % (tr, cb, ab, p)) for p in ('P1', 'P1w', 'P2', 'P3'))))
print('\n#### Witnesses (all checks on; "violated" = the situation is reachable)\n')
print('| row | W1 correct settlement after 2nd dispatch | W2 foreign RelCompl refused | W3 correct settlement on reused tuple |')
print('|---|---|---|---|')
for tr in ('T1', 'T2b', 'T3'):
    for cb in ('norep', 'rep'):
        print('| %s %s | %s |' % (tr, cb, ' | '.join(cell('%s_%s_none_%s' % (tr, cb, w)) for w in ('W1', 'W2', 'W3'))))
print('\n#### Sensitivity (all checks on)\n')
print('| row | P1 | P1w | P2 | P3 |')
print('|---|---|---|---|---|')
for tr in ('T1', 'T2b'):
    for cb in ('norep', 'rep'):
        for sn in ('DUpair', 'DUsilent', 'DUdelay', 'HOafterREL', 'F3'):
            print('| %s %s %s | %s |' % (tr, cb, sn, ' | '.join(cell('%s_%s_%s_%s' % (tr, cb, sn, p)) for p in ('P1', 'P1w', 'P2', 'P3'))))
print('\n#### Two UEs (NHO=2, MAXF=1, all checks on)\n')
print('| row | P1 | P1w | P2 | P3 |')
print('|---|---|---|---|---|')
for tr in ('T1', 'T2a', 'T2b'):
    for cb in ('norep', 'rep'):
        print('| %s %s | %s |' % (tr, cb, ' | '.join(cell('%s_%s_2UE_%s' % (tr, cb, p)) for p in ('P1', 'P1w', 'P2', 'P3'))))
mx = max((r for r in R if r['status'] == 'HOLDS'), key=lambda r: r['dfs']['states'])
print('\nLargest exhaustive row: %s, %s states, depth %s.' % (mx['name'], format(mx['dfs']['states'], ','), mx['dfs']['depth']))
bad = [r['name'] for r in R if r['status'] not in ('HOLDS', 'VIOLATED')]
print('Rows not completed: %s' % (bad or 'none'))
