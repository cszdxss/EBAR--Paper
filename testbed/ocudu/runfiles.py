"""Read one log of a second-stack run: the packaged extract `<name>_extract.txt` ('<raw line number>\t<line>')
or, in a working directory of a run (raw logs, not stored in this repository), the raw log `<name>.log` / `<name>.log.gz`.
UE stdout is never read raw by these scripts: its extract drops the subscriber configuration line."""
import gzip, os

RAW = {'cu': 'cu.log', 'gnbx': 'gnbx.log', 'ue': 'ue_stdout.log'}


def numbered(run_dir, name):
    ext = os.path.join(run_dir, name + '_extract.txt')
    if os.path.exists(ext):
        out = []
        for row in open(ext, encoding='utf-8', errors='replace').read().splitlines():
            if row:
                n, _, t = row.partition('\t')
                out.append((int(n), t))
        return out
    for p, op in ((os.path.join(run_dir, RAW[name]), open), (os.path.join(run_dir, RAW[name] + '.gz'), gzip.open)):
        if os.path.exists(p):
            with op(p, 'rt', encoding='utf-8', errors='replace') as fh:
                return [(i + 1, l.rstrip('\n')) for i, l in enumerate(fh)]
    return []


def plain(run_dir, fn):
    """events.txt, run_info.txt, ping_replies.txt (or ping.log), controller.log"""
    for cand in (fn, fn + '.gz') if fn != 'ping_replies.txt' else ('ping_replies.txt', 'ping.log', 'ping.log.gz'):
        p = os.path.join(run_dir, cand)
        if os.path.exists(p):
            op = gzip.open if p.endswith('.gz') else open
            with op(p, 'rt', encoding='utf-8', errors='replace') as fh:
                return fh.read().splitlines()
    return []
