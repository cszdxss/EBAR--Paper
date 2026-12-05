#!/usr/bin/env python3
"""Interruption of the refreshed UE per synchronization, from the logs of one run.

The refreshed UE is UE2 (ebarxn-ue2), and the origin o is the run's t_h.  Per synchronization:

  one synchronization   every `Processing reconfigurationWithSync` line of the UE
  t_rx                  the UE's last `V76C_PDCP phase=before ... srb=1` line within 5 ms before it (the PDU that
                        carries the reconfiguration)
  t_ul1                 `(rnti 0x<new>) CFRA procedure succeeded` at the DU that starts random access for the new C-RNTI
  t_cpl                 the CU's last `V76C_UL ue=<UE> ... srb=1` line before `Received RRCReconfigurationComplete`
  I_UL = t_ul1 - t_rx   (primary),   I_CPL = t_cpl - t_rx
  kind                  xn_reference (before o); refresh_intracell (target PCI = serving PCI); handover (otherwise)

All times are the log-line prefixes, which are the host's monotonic clock in every container.

    python -B interruption.py <run directory>        prints the synchronizations of one run as JSON
"""
import bisect, gzip, json, re, sys
from pathlib import Path

MS = 1_000_000
TS = re.compile(r'^(\d+)\.(\d{6}) ')
UE_PATS = [
    ('pdcp_rx', 'V76C_PDCP phase=before', re.compile(r'V76C_PDCP phase=before .*\bsrb=1\b')),
    ('proc', 'Processing reconfigurationWithSync', re.compile(r'RNTI 0x([0-9a-fA-F]{1,4}) Processing reconfigurationWithSync')),
    ('mku', 'Received masterKeyUpdate', re.compile(r'Received masterKeyUpdate \(nextHopChainingCount (\d+)\)')),
    ('keyderiv', 'KEYDERIV', re.compile(r'KEYDERIV .*\bbranch=(\w+)')),
    ('cgen', 'Generating RRCReconfigurationComplete', re.compile(r'RNTI 0x([0-9a-fA-F]{1,4})\s+Logical Channel UL-DCCH \(SRB1\), Generating RRCReconfigurationComplete')),
    ('resync', 'Starting re-sync detection', re.compile(r'Starting re-sync detection for target Nid_cell (\d+)')),
    ('pbch', 'Initial sync successful', re.compile(r'Initial sync successful, PCI: (\d+)')),
    ('synced', 'UE synchronized!', re.compile(r'UE synchronized!')),
    ('cfra_init', 'Initialization of 4-Step CFRA', re.compile(r'Initialization of 4-Step CFRA procedure')),
    ('prach', 'PRACH [UE 0] in frame.slot', re.compile(r'PRACH \[UE 0\] in frame\.slot')),
    ('rar', 'RA procedure succeeded. CFRA', re.compile(r'RA procedure succeeded\. CFRA: RAR successfully received')),
    ('ignored', 'event=IGNORE_HO', re.compile(r'event=IGNORE_HO')),
]
DU_PATS = [
    ('ra_init', 'initiating RA procedure', re.compile(r'TC-RNTI ([0-9a-fA-F]{1,4}): initiating RA procedure')),
    ('cfra_ok', 'CFRA procedure succeeded', re.compile(r'\(rnti 0x([0-9a-fA-F]{1,4})\) CFRA procedure succeeded')),
]
CU_PATS = [
    ('cu_ul', 'V76C_UL ue=', re.compile(r'V76C_UL ue=(\d+) .*\bsrb=(\d+) sn=(\d+) bytes=(\d+)')),
    ('cu_cpl', 'Received RRCReconfigurationComplete', re.compile(r'\(cellID (\w+), UE ID (\d+) RNTI ([0-9a-fA-F]{1,4})\) Received RRCReconfigurationComplete')),
]


class Ev:
    __slots__ = ('t', 'line', 'name', 'g')

    def __init__(self, t, line, name, g):
        self.t, self.line, self.name, self.g = t, line, name, g


class Log:
    def __init__(self, path, pats):
        self.name = path.name; self.ev = []
        op = gzip.open(path, 'rt', encoding='utf-8', errors='replace') if path.suffix == '.gz' else open(path, encoding='utf-8', errors='replace')
        with op as fh:
            for n, raw in enumerate(fh, 1):
                m = TS.match(raw)
                if not m:
                    continue
                t = int(m[1]) * 1_000_000_000 + int(m[2]) * 1000
                for name, pre, rx in pats:
                    if pre in raw:
                        mm = rx.search(raw)
                        if mm:
                            self.ev.append(Ev(t, n, name, mm.groups()))
        self.ev.sort(key=lambda e: (e.t, e.line)); self.ts = [e.t for e in self.ev]

    def all(self, name, lo=None, hi=None, pred=None):
        i = 0 if lo is None else bisect.bisect_left(self.ts, lo); out = []
        for e in self.ev[i:]:
            if hi is not None and e.t > hi:
                break
            if e.name == name and (pred is None or pred(e)):
                out.append(e)
        return out

    def first(self, name, lo=None, hi=None, pred=None):
        i = 0 if lo is None else bisect.bisect_left(self.ts, lo)
        for e in self.ev[i:]:
            if hi is not None and e.t > hi:
                return None
            if e.name == name and (pred is None or pred(e)):
                return e
        return None

    def last(self, name, lo=None, hi=None, pred=None):
        j = len(self.ev) if hi is None else bisect.bisect_right(self.ts, hi)
        for e in reversed(self.ev[:j]):
            if lo is not None and e.t < lo:
                return None
            if e.name == name and (pred is None or pred(e)):
                return e
        return None


def same_rnti(a, b):
    return a is not None and b is not None and int(a, 16) == int(b, 16)


def dur(a, b):
    return None if a is None or b is None else round((b - a) / MS, 3)


def find_syncs(ue, dus, cu, ue_id, o):
    procs = ue.all('proc')
    init = ue.first('pbch', hi=procs[0].t if procs else None)
    serving = int(init.g[0]) if init else None
    out = []
    for k, p in enumerate(procs):
        lo, hi = p.t, (procs[k + 1].t - 1 if k + 1 < len(procs) else None)
        rx = ue.last('pdcp_rx', lo=p.t - 5 * MS, hi=p.t)
        t_rx = rx.t if rx else p.t
        cgen = ue.first('cgen', lo, hi); new = cgen.g[0] if cgen else None
        resync = ue.first('resync', lo, hi); target = int(resync.g[0]) if resync else None
        pbch = ue.first('pbch', resync.t if resync else lo, hi)
        syn = ue.first('synced', (pbch or resync or p).t, hi)
        ci = ue.first('cfra_init', (syn or p).t, hi)
        pr = ue.first('prach', ci.t, hi) if ci else None
        rar = ue.first('rar', pr.t, hi) if pr else None
        endu = cgen.t if cgen else (hi or p.t + 50 * MS)
        mku = ue.first('mku', lo, endu); kd = ue.first('keyderiv', lo, endu)
        du = du_ra = None
        if pr and rar and new:
            cands = [(d, e) for d in dus for e in [d.first('ra_init', pr.t - 5 * MS, rar.t + 50 * MS, pred=lambda e: same_rnti(e.g[0], new))] if e]
            if len(cands) == 1:
                du, du_ra = cands[0]
        ul1 = du.first('cfra_ok', du_ra.t, pred=lambda e: same_rnti(e.g[0], new)) if du_ra else None
        after = (ul1 or rar or p).t
        crrc = cu.first('cu_cpl', after, hi, pred=lambda e: int(e.g[1]) == ue_id and same_rnti(e.g[2], new)) if new else None
        cul = cu.last('cu_ul', after, crrc.t, pred=lambda e: int(e.g[0]) == ue_id and e.g[1] == '1') if crrc else None
        if p.t < o:
            kind = 'xn_reference'
        elif target is not None and target == serving:
            kind = 'refresh_intracell'
        else:
            kind = 'handover'
        out.append(dict(kind=kind, start_ms=dur(o, t_rx), serving_pci=serving, target_pci=target,
                        master_key_update_ncc=int(mku.g[0]) if mku else None, derivation=kd.g[0] if kd else None,
                        target_du=du.name.split('.')[0] if du else None, ignored=bool(ue.first('ignored', lo, hi)),
                        I_UL_ms=dur(t_rx, ul1.t if ul1 else None), I_CPL_ms=dur(t_rx, cul.t if cul else None),
                        I_RA_ms=dur(t_rx, rar.t if rar else None), t_rx_fallback=rx is None,
                        missing=[n for n, v in (('t_ul1', ul1), ('t_cpl', cul), ('t_rar', rar)) if v is None]))
        serving = target if target is not None else serving
    return out


def run_syncs(d, ue_id, o_ns, container='ebarxn-ue2'):
    """Synchronizations of one UE: the refreshed UE (container ebarxn-ue2, the default) or, with
    container='ebarxn-ue' and that UE's CU number, the other UE of the run."""
    d = Path(d)
    p = lambda n: d / (n + '.log.gz') if (d / (n + '.log.gz')).exists() else d / (n + '.log')
    ue = Log(p(container), UE_PATS)
    dus = [Log(p(n), DU_PATS) for n in ('ebarxn-target-du', 'ebarxn-target-du2', 'ebarxn-target-du3', 'ebarxn-source-du') if p(n).exists()]
    cu = Log(p('ebarxn-target-cucp'), CU_PATS)
    return find_syncs(ue, dus, cu, int(ue_id), int(o_ns))


if __name__ == '__main__':
    d = Path(sys.argv[1]); r = json.loads((d / 'result.json').read_text(encoding='utf-8'))
    print(json.dumps(run_syncs(d, r['ue_ids']['UE2_target'], r['obligation']['exposure_ns_t_h']), indent=1))
