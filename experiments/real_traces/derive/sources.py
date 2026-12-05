"""Readers of the data sets in DATA (filled by download.sh). A trace is one log file or one contiguous run of a device,
as rows (t in s, ok = LTE or the LTE anchor of 5G NSA, cell = (operator, cell identity), site = (operator, eNB ID)).

Cleaning, here and in derive.py:
  * Rows in stable time order; rows of one timestamp that name different serving cells are dropped.
  * A row without a cell identity is dropped (the serving cell continues); a repeated cell only extends the dwell.
  * A 2G/3G row, or a gap of more than GAP s between kept rows (10 s unless the reader says otherwise), ends the
    segment; a cell change across it is not a handover.
  * A serving-cell change takes the time of the first row with the new cell.
"""
import collections, csv, datetime, glob, json, os

DEFAULT_GAP_S = 10.0


def clean_rows(rows):
    """Time order; drop timestamps with more than one distinct cell among the rows of the technology family."""
    if any(rows[i][0] < rows[i - 1][0] for i in range(1, len(rows))):
        rows = sorted(rows, key=lambda r: r[0])
    byt = collections.defaultdict(set)
    for (t, ok, cell, site) in rows:
        if ok and cell is not None:
            byt[t].add(cell)
    bad = {t for t, s in byt.items() if len(s) > 1}
    if not bad:
        return rows, 0
    out = [r for r in rows if not (r[0] in bad and r[1] and r[2] is not None)]
    return out, len(rows) - len(out)


def ts_ucc(s):
    return datetime.datetime.strptime(s, '%Y.%m.%d_%H.%M.%S').timestamp()


def ucc5g(data):
    """UCC 5G (MMSys 2020, NSA). Kept rows: NetworkMode 'LTE' or '5G' and NODEHEX == ECI >> 8 (rows labelled LTE whose
    RAWCELLID is a UMTS RNC/CID pair fail this test and count as rows of another technology). Cell = RAWCELLID (the ECI
    of the LTE serving or anchor cell); site = eNB ID = ECI >> 8. Rows whose operator field is '0' or '27203' carry
    network B's own cells (27203 is its MCC-MNC; '0' occurs in the first row of a recording) and are keyed as 'B'."""
    base = os.path.join(data, 'uccmisl_5g', '5G-production-dataset')
    for f in sorted(glob.glob(os.path.join(base, '**', '*.csv'), recursive=True)):
        rel = os.path.relpath(f, base).replace('\\', '/')
        parts = rel.split('/')
        rows = []
        with open(f, newline='', encoding='utf-8', errors='replace') as fh:
            for r in csv.DictReader(fh):
                try:
                    t = ts_ucc(r['Timestamp'])
                except Exception:
                    continue
                ok = r['NetworkMode'] in ('LTE', '5G')
                raw = r.get('RAWCELLID', ''); nh = r.get('NODEHEX', '')
                cell = site = None
                if raw and raw != '-':
                    eci = int(float(raw))
                    if ok and nh and nh != '-' and int(nh, 16) != eci >> 8:
                        ok = False
                    cell = (r['Operatorname'], eci); site = (r['Operatorname'], eci >> 8)
                rows.append((t, ok, cell, site))
        fixed = []
        for (t, ok, cell, site) in rows:
            if cell is not None and cell[0] in ('0', '27203'):
                cell = ('B', cell[1]); site = ('B', site[1])
            fixed.append((t, ok, cell, site))
        yield dict(ds='ucc5g', subset=parts[0], mob=parts[1], tid=rel, rows=fixed, gap=DEFAULT_GAP_S)


def vienna_lte(data):
    """Vienna 4G/5G drive test, handset LTE log (LTE serving cell including the NSA anchor). One handset per operator;
    a trace is a maximal run of one operator's rows with steps of at most 60 s. Rows with an empty operator are dropped.
    Cell = cell_id (ECI); site = enb_id. A trace in which more than 25% of the steps between consecutive rows are
    shorter than 0.3 s holds two interleaved handsets (the handset logs at about 2 Hz and the log has no device field)
    and is excluded."""
    p = os.path.join(data, 'vienna_4g5g', 'Vienna-full-4G-5G-dataset-main', 'phone', 'phone_data_lte.csv')
    per_op = collections.defaultdict(list)
    with open(p, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            op = r['operator']
            if not op:
                continue
            t = datetime.datetime.fromisoformat(r['time']).replace(tzinfo=datetime.timezone.utc).timestamp()
            if r['cell_id'] == '':
                per_op[op].append((t, True, None, None)); continue
            eci = int(r['cell_id']); enb = int(r['enb_id'])
            per_op[op].append((t, True, (op, eci), (op, enb)))

    def interleaved(rows):
        st = [b[0] - a[0] for a, b in zip(rows, rows[1:])]
        return bool(st) and sum(1 for x in st if x < 0.3) / len(st) > 0.25
    for op, rows in per_op.items():
        rows.sort(key=lambda x: x[0])
        chunks = []; cur = [rows[0]]
        for a, b in zip(rows, rows[1:]):
            if b[0] - a[0] > 60:
                chunks.append(cur); cur = []
            cur.append(b)
        chunks.append(cur)
        for k, ch in enumerate(chunks):
            if interleaved(ch):
                continue
            yield dict(ds='vienna_lte', subset='op' + op, mob='car', tid=f'{op}_{k}', rows=ch, gap=DEFAULT_GAP_S)


def vienna_positions(data):
    """Estimated positions of the Vienna LTE cells: (operator, eNB ID) -> [(longitude, latitude), ...]."""
    pos = collections.defaultdict(list)
    p = os.path.join(data, 'vienna_4g5g', 'Vienna-full-4G-5G-dataset-main', 'estimated_cell_info', 'cell_info_final_lte.csv')
    with open(p, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh):
            pos[(r['operator'], int(r['enb_id']))].append((float(r['longitude']), float(r['latitude'])))
    return pos


def _donext_cell(r):
    ci = r['cell_index']
    if ci in ('', '0.0'):
        return None, None
    eci = int(float(ci))
    return (r['MNO'], eci), (r['MNO'], eci >> 8)


def donext_mobile(data):
    """DoNext 'mobile' (Android phones in vehicles, Dortmund). The authors removed the date and the user; the file keeps
    each recording as a contiguous block in reverse time order. A trace is a maximal block of consecutive file rows with
    the same (device, MNO, week_of_year, day_of_week) whose timestamp_day steps backwards by 0 to 60 s; the block is
    reversed. GAP = 30 s (logging steps of 10 to 30 s are frequent). Kept rows: network '4G' or '5G NSA'; 2G/3G rows end
    the segment. Site = eNB ID = ECI >> 8."""
    p = os.path.join(data, 'donext', 'mobile', 'cell_data.csv')
    cur = []; key = None; k = 0; last = None

    def emit(cur, key, k):
        return dict(ds='donext_mobile', subset=key[0].split('_')[0], mob='vehicle',
                    tid=f'{key[0]}|{key[1]}|w{key[2]}|d{key[3]}|{k}', rows=list(reversed(cur)), gap=30.0)
    with open(p, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter=';'):
            kk = (r['device'], r['MNO'], r['week_of_year'], r['day_of_week'])
            t = float(r['timestamp_day'])
            if key is not None and (kk != key or not (-60.0 <= t - last <= 0)):
                yield emit(cur, key, k); cur = []; k += 1
            key = kk; last = t
            ok = r['network'] in ('4G', '5G NSA')
            cell, site = _donext_cell(r)
            cur.append((t, ok, cell, site))
    if cur:
        yield emit(cur, key, k)


def donext_recordings(data):
    """DoNext vehicle: the recording of every trace (a maximal run of file rows with one (device, MNO, week, day type)
    key whose time does not step forward); trace identifier -> recording number."""
    p = os.path.join(data, 'donext', 'mobile', 'cell_data.csv')
    m = {}; key = None; last = None; k = 0; r = 0
    with open(p, newline='', encoding='utf-8') as fh:
        for row in csv.DictReader(fh, delimiter=';'):
            kk = (row['device'], row['MNO'], row['week_of_year'], row['day_of_week'])
            t = float(row['timestamp_day'])
            if key is not None:
                d = t - last
                if kk != key or not (-60.0 <= d <= 0):
                    k += 1
                if kk != key or d > 0:
                    r += 1
            key = kk; last = t
            m[f"donext|{kk[0].split('_')[0]}|{kk[0]}|{kk[1]}|w{kk[2]}|d{kk[3]}|{k}"] = r
    return m


def donext_hbahn(data):
    """DoNext 'hbahn' (modem on the H-Bahn suspension railway, TU Dortmund campus). Unix timestamps. A trace is one
    (device, MNO) run with steps of at most 60 s; GAP = 20 s (sampling about 6 s). The network field is empty in most
    rows, so every row with a non-zero cell_index and network not 2G/3G is kept. Site = ECI >> 8."""
    p = os.path.join(data, 'donext', 'hbahn', 'cell_data.csv')
    per = collections.defaultdict(list)
    with open(p, newline='', encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter=';'):
            if not r['timestamp']:
                continue
            ok = r['network'] not in ('2G', '3G')
            cell, site = _donext_cell(r)
            if not r['MNO']:
                continue
            per[(r['device'], r['MNO'])].append((float(r['timestamp']), ok, cell, site))
    for key, rows in per.items():
        rows.sort(key=lambda x: x[0])
        cur = [rows[0]]; k = 0
        for a, b in zip(rows, rows[1:]):
            if b[0] - a[0] > 60:
                yield dict(ds='donext_hbahn', subset=key[0], mob='suspension_railway', tid=f'{key[0]}|{key[1]}|{k}',
                           rows=cur, gap=20.0)
                cur = []; k += 1
            cur.append(b)
        yield dict(ds='donext_hbahn', subset=key[0], mob='suspension_railway', tid=f'{key[0]}|{key[1]}|{k}',
                   rows=cur, gap=20.0)


def sigcomm22(data):
    """SIGCOMM 2022 labelled files (Minneapolis, one operator): the volumetric-video driving loops, the cloud-gaming
    driving run and the walking loop. Events: LTE PCell handovers labelled by the measurement tool inter-eNB (an arrival
    at a new site), intra-eNB or unknown, at signalling instants. The walking file is split at gaps over 30 s."""
    S22 = os.path.join(data, 'sigcomm22_5gmobility', 'data')
    out = []
    lab6 = {'inter-x2': 'inter', 'intra': 'intra', 'unknown': 'unknown'}

    def fnum(s):
        try:
            return float(s)
        except (TypeError, ValueError):
            return None
    for path, tkey, keyf, clsf in [
        (os.path.join(S22, 'figure6-volumetric_video', 'HANDOFF-VOLUMETRIC_combined.csv'), 'TIME_STAMP',
         lambda r: 'volumetric|cfg%s-%s-run%s' % (r['config'], r['loop'], r['run_number']),
         lambda r: 'static' if r['loop'] == 'STAT' else 'vehicle'),
        (os.path.join(S22, 'figure5-cloud_gaming', 'DLOOP-STDVLG-CLOUD-GAMING.csv'), 'time_since_start',
         lambda r: 'cloudgaming|DLOOP', lambda r: 'vehicle')]:
        tr = {}
        with open(path, newline='', encoding='utf-8', errors='replace') as f:
            for r in csv.DictReader(f):
                t = fnum(r.get(tkey))
                if t is None:
                    continue
                k = keyf(r)
                T = tr.setdefault(k, dict(ds='sigcomm22', op='Verizon', cls=clsf(r), tid=k, t0=t, t1=t, ev=[]))
                T['t0'] = min(T['t0'], t); T['t1'] = max(T['t1'], t)
                e = r.get('lte_ho_enb_type', '')
                if e:
                    T['ev'].append((t, lab6[e]))
        out += list(tr.values())
    hot = {'Inter[X2-Based] eNB HO': 'inter', 'Intra eNB HO': 'intra', 'Unknown eNB HO': 'unknown'}
    p = os.path.join(S22, 'figure12-scg_mod_bwd_impact', 'BNL-WLOOP-IPERF.csv')
    rows = []
    with open(p, newline='', encoding='utf-8', errors='replace') as f:
        for r in csv.DictReader(f):
            ts = r['TIME_STAMP']; t = None
            for fmt in ('%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d %H:%M:%S'):
                try:
                    t = datetime.datetime.strptime(ts, fmt).timestamp(); break
                except ValueError:
                    pass
            if t is None:
                continue
            rows.append((t, hot.get(r.get('HO Statistics Intra-LTE HO HO Type', ''))))
    T = None; last = None; seg = 0
    for t, e in rows:
        if T is None or (t - last) > 30.0:
            seg += 1
            T = dict(ds='sigcomm22', op='Verizon', cls='pedestrian', tid='walkloop|seg%02d' % seg, t0=t, t1=t, ev=[])
            out.append(T)
        T['t0'] = min(T['t0'], t); T['t1'] = max(T['t1'], t); last = t
        if e:
            T['ev'].append((t, e))
    for T in out:
        T['ev'].sort()
    return out


def openireland_events(data):
    """OpenIreland O-RAN deployment (one CU, four cells on four DUs): per event file k = 1..6, the handovers between
    DUs as (instant in ms on the CU clock, UE, target cell), in time order. Events whose source cell equals the target
    cell are not handovers between DUs and are left out."""
    ev = collections.defaultdict(list)
    for i in range(1, 7):
        with open(os.path.join(data, 'openireland_oran', f'handover_events_{i}.txt'), encoding='utf-8') as fh:
            for line in fh.read().splitlines():
                if not line.strip():
                    continue
                r = json.loads(line); h = r['HandoverEventIndicationData']
                src = h['SourceNrCgi']['NrCellId']; tgt = h['TargetCell']['CellInfo']['NrCgi']['NrCellId']
                if src == tgt:
                    continue
                ev[i].append((r['timestamp'] // 1_000_000, r['UE'], tgt))
    return {i: sorted(v) for i, v in ev.items()}
