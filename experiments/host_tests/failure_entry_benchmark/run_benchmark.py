"""Failure-entry cost benchmark of the adapter/core (timer and protocol-failure entry paths).

  python3 run_benchmark.py --prepare   copy the core and the adapter from the tree in EBAR_OAI,
                                       copy the adapter test host, and write bench_failure.c
  python3 run_benchmark.py             build a sanitizer build (2 samples) and a timed -O2 build
                                       (2000 samples per cell), run both, write the CSVs,
                                       SUMMARY.json and ENVIRONMENT.json

The program is tests/adapter/test_task_containment.c cut before main(), with the fixture UE array raised from 6 to
40 (to reach the 32-task limit), followed by benchmark_tail.c. The accumulation CSV is deterministic.
Output: $EBAR_HOST_WORK/work/benchmark (default /tmp/ebar_host_tests/work/benchmark).  Both commands are run by
`bash run.sh failure_entry_benchmark`, which sets EBAR_OAI, EBAR_HOST_OVERLAY and EBAR_GLUE_STUB.  Do not run it
next to a radio workload.
"""
from pathlib import Path
import sys, shutil, subprocess, json, hashlib, csv, statistics, datetime, os

sys.path.insert(0, str(Path(__file__).resolve().parent))
from heldout import out_dir, oai_core  # noqa: E402

HERE = Path(__file__).resolve().parent
D = out_dir('benchmark')
T = D / 'source'
EXTRA = ['nr_ebar_deadline_rollback_gate.h', 'nr_ebar_f1_lifecycle.c', 'nr_ebar_f1_lifecycle.h',
         'tests/adapter/production_f1_entry.inc', 'tests/adapter/test_task_containment.c',
         'tests/adapter/stub/common/ran_context.h', 'tests/adapter/stub/common/utils/LOG/log.h',
         'tests/adapter/stub/common/utils/ocp_itti/intertask_interface.h', 'tests/adapter/stub/failure_types.h',
         'tests/adapter/stub/nr_ebar_sc_exchange.h', 'tests/adapter/stub/nr_rrc_defs.h',
         'tests/adapter/stub/openair2/COMMON/rrc_messages_types.h', 'tests/adapter/stub/openair2/F1AP/f1ap_ids.h',
         'tests/adapter/stub/rrc_gNB_UE_context.h', 'tests/adapter/stub/rrc_gNB_XNAP.h', 'tests/adapter/stub/rrc_gNB_mobility.h',
         'nr_ebar_r_claims.c', 'nr_ebar_r_claims.h', 'nr_ebar_release_state.h', 'nr_ebar_e1x4_glue.h', 'nr_ebar_e1_evidence.h']


def write(p, x): p.write_text(json.dumps(x, indent=2) + '\n')


if '--prepare' in sys.argv:
    assert not T.exists(), f'{T} exists'
    oai_core.materialize('core_and_adapter', T, extra=EXTRA, flat=False)   # files of the tree
    shutil.copy2(os.environ['EBAR_HOST_OVERLAY'] + '/nr_rrc_defs.h', T / 'tests/adapter/stub/nr_rrc_defs.h')
    shutil.copy2(os.environ['EBAR_HOST_OVERLAY'] + '/host_glue.c', T / 'host_glue.c')
    shutil.copy2(os.environ['EBAR_GLUE_STUB'], T / 'glue_stub.c')
    src = (T / 'tests/adapter/test_task_containment.c').read_text()
    src = src[:src.index('int main(int argc,char **argv)')]
    assert '#define NUE 6' in src
    src = src.replace('#define NUE 6', '#define NUE 40')
    src += '\n' + (HERE / 'benchmark_tail.c').read_text()
    (T / 'tests/adapter/bench_failure.c').write_text(src)
    print('Prepared benchmark, no timing execution.')
    raise SystemExit()

assert T.exists(), 'run with --prepare first'
B = Path(os.environ.get('EBAR_BENCH_BUILD', str(D / 'native_build'))); B.mkdir(parents=True, exist_ok=True)
containers = None
if shutil.which('docker'):
    q = subprocess.run(['docker', 'ps', '--format', '{{.Names}}'], text=True, capture_output=True)
    assert not q.returncode, 'Docker state unavailable; do not time during an unknown active radio workload'
    containers = q.stdout.strip(); assert not containers, 'Do not benchmark during RFsim'
for name, flags, samples in [('sanity', ['-O1', '-g', '-fsanitize=address,undefined', '-fno-omit-frame-pointer'], 2), ('timed', ['-O2'], 2000)]:
    exe = B / name
    cmd = ['gcc', '-std=gnu11', *flags, '-Wall', '-Wextra', '-Wno-unused-parameter', '-Wno-unused-function', '-Wno-misleading-indentation',
           '-pthread', '-I', str(T / 'tests/adapter/stub'), '-I', str(T), str(T / 'tests/adapter/bench_failure.c'), str(T / 'nr_ebar_deadline.c'), str(T / 'nr_ebar_r_claims.c'),
           str(T / 'host_glue.c'), str(T / 'glue_stub.c'),
           '-o', str(exe)]
    q = subprocess.run(cmd, text=True, capture_output=True); (D / (name + '_build.log')).write_text(q.stdout + q.stderr)
    assert not q.returncode, (q.stdout + q.stderr)[-3000:]
    for mode in ['accumulation', 'timing']:
        out = D / f'{name}_{mode}.csv'; assert not out.exists()
        with out.open('w') as f, (D / f'{name}_{mode}.stderr').open('w') as err:
            q = subprocess.run([str(exe), mode, str(samples)], stdout=f, stderr=err)
        assert not q.returncode, f'{name}/{mode}: {q.returncode}; see retained output'
    if name == 'sanity':
        print('Sanitized preparation, outcome and accumulation checks passed', flush=True)
rows = list(csv.DictReader((D / 'timed_timing.csv').open())); groups = {}
for r in rows:
    groups.setdefault((r['path'], int(r['n']), int(r['flag'])), []).append(r)
stats = []
for (path, n, flag), rs in groups.items():
    item = dict(path=path, n=n, flag=flag, samples=len(rs))
    for key in ['wall_ns', 'thread_cpu_ns']:
        x = sorted(int(r[key]) / 1000 for r in rs)
        item[key.replace('_ns', '_us')] = dict(median=statistics.median(x), p95=x[round(.95 * (len(x) - 1))], p99=x[round(.99 * (len(x) - 1))],
                                              maximum=max(x), minimum=min(x))
    item['log_bytes'] = sorted(set(int(r['log_bytes']) for r in rs)); stats.append(item)
write(D / 'SUMMARY.json', stats)
env = dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), samples=len(rows), cells=len(stats),
           compiler=subprocess.check_output(['gcc', '--version'], text=True).splitlines()[0],
           platform=subprocess.check_output(['uname', '-srm'], text=True).strip(), cpu_affinity=sorted(os.sched_getaffinity(0)),
           containers=containers, source=json.loads((T / 'VARIANT.json').read_text())['files'],
           timing='Real syscall clocks; state setup and result assertions outside timed region.')
write(D / 'ENVIRONMENT.json', env)
pub = Path(__file__).resolve().parents[1] / 'results' / 'failure_entry_benchmark'
same = (D / 'sanity_accumulation.csv').read_bytes() == (pub / 'sanity_accumulation.csv').read_bytes() and \
    (D / 'timed_accumulation.csv').read_bytes() == (pub / 'timed_accumulation.csv').read_bytes()
print('BENCHMARK_COMPLETE', len(rows), len(stats), f'accumulation CSVs identical to the stored ones: {same}', flush=True)
