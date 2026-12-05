#!/usr/bin/env python3
"""ZMQ channel broker: N gNB cells <-> 1 UE, REQ/REP sample protocol (srsRAN/OCUDU/OAI ZMQ radio).

DL: UE rx (REQ) connects to --ue-rx-bind; broker pulls each cell's TX (REP) and returns the gain-weighted sum.
UL: UE tx (REP) is pulled by the broker; each cell's RX (REQ) connects to its --cell-rx-bind and receives a
    gain-weighted copy.
Samples are complex64 (cf32). A cell whose TX never answered yet contributes zeros (lets gNBs start later).
Control: REP socket on --ctrl, JSON {"dl_gain_db":[...], "ul_gain_db":[...]} -> sets gains; {"get":1} -> status.
"""
import argparse, json, sys, threading, time
import numpy as np
import zmq

p = argparse.ArgumentParser()
p.add_argument('--cell-tx', required=True, help='comma list: tcp://host:port of each cell TX (REP)')
p.add_argument('--cell-rx-bind', required=True, help='comma list: bind addr for each cell RX (REQ)')
p.add_argument('--ue-rx-bind', required=True)
p.add_argument('--ue-tx', required=True)
p.add_argument('--ctrl', default='tcp://*:5600')
p.add_argument('--dl-gain-db', default=None)
p.add_argument('--ul-gain-db', default=None)
p.add_argument('--start-active', default='', help='comma list of cell indices that must be served (block) from start')
a = p.parse_args()

cell_tx = a.cell_tx.split(',')
cell_rx = a.cell_rx_bind.split(',')
N = len(cell_tx)
assert len(cell_rx) == N
dl_g = np.zeros(N); ul_g = np.zeros(N)
if a.dl_gain_db: dl_g[:] = [float(x) for x in a.dl_gain_db.split(',')]
if a.ul_gain_db: ul_g[:] = [float(x) for x in a.ul_gain_db.split(',')]
lin = lambda db: np.float32(10 ** (db / 20.0))
state = {'dl': [lin(x) for x in dl_g], 'ul': [lin(x) for x in ul_g], 'dl_db': list(dl_g), 'ul_db': list(ul_g)}
stats = {'dl_out': 0, 'ul_in': 0, 'dl_cell': [0] * N, 'ul_cell': [0] * N, 'start': time.time()}
dl_start = [None] * N  # UE RX sample index at which each cell's DL entered the sum
ctx = zmq.Context()
DUMMY = b'\x00'


def log(*x):
    print(time.strftime('%H:%M:%S'), *x, flush=True)


def dl_thread():
    ue = ctx.socket(zmq.REP); ue.bind(a.ue_rx_bind)
    socks = []
    for addr in cell_tx:
        s = ctx.socket(zmq.REQ); s.setsockopt(zmq.LINGER, 0); s.connect(addr); socks.append(s)
    pending = [False] * N
    active = [False] * N
    for i in a.start_active.split(','):
        if i != '':
            active[int(i)] = True
            dl_start[int(i)] = 0
    bufs = [np.zeros(0, np.complex64) for _ in range(N)]
    poller = zmq.Poller()
    for s in socks:
        poller.register(s, zmq.POLLIN)
    while True:
        ue.recv()
        # make sure every active cell has data; inactive cells are polled without blocking
        while True:
            for c in range(N):
                if not pending[c] and len(bufs[c]) == 0:
                    socks[c].send(DUMMY); pending[c] = True
            need = [c for c in range(N) if active[c] and len(bufs[c]) == 0]
            ev = dict(poller.poll(2000 if need else 0))
            for c in range(N):
                if socks[c] in ev:
                    d = socks[c].recv(); pending[c] = False
                    if not active[c]:
                        active[c] = True; dl_start[c] = stats['dl_out']
                        log(f'DL cell {c} active from UE sample {dl_start[c]}')
                    bufs[c] = np.concatenate((bufs[c], np.frombuffer(d, np.complex64)))
                    stats['dl_cell'][c] += len(d) // 8
            need = [c for c in range(N) if active[c] and len(bufs[c]) == 0]
            if not need and any(active):
                break
            if not any(active):
                time.sleep(0.01)
        n = min(len(bufs[c]) for c in range(N) if active[c])
        out = np.zeros(n, np.complex64)
        g = state['dl']
        for c in range(N):
            if active[c]:
                out += bufs[c][:n] * g[c]
                bufs[c] = bufs[c][n:]
        ue.send(out.tobytes())
        stats['dl_out'] += n


def ul_thread():
    ue = ctx.socket(zmq.REQ); ue.setsockopt(zmq.LINGER, 0); ue.connect(a.ue_tx)
    socks = []
    for addr in cell_rx:
        s = ctx.socket(zmq.REP); s.bind(addr); socks.append(s)
    # Time alignment: cell c's TX sample j reaches the UE as UE RX sample j + dl_start[c]; the UE transmits on the
    # same sample grid, so UE TX sample n must reach cell c's RX as sample n - dl_start[c]. UE TX samples before
    # dl_start[c] are dropped for that cell; cells whose DL is not active yet receive nothing.
    seen = [False] * N
    bufs = [[] for _ in range(N)]
    ue_tx_idx = 0
    poller = zmq.Poller()
    for s in socks:
        poller.register(s, zmq.POLLIN)
    while True:
        ev = dict(poller.poll(1000))
        for c in range(N):
            if socks[c] not in ev:
                continue
            socks[c].recv()
            if not seen[c]:
                seen[c] = True; log(f'UL cell {c} requesting')
            while not bufs[c]:
                ue.send(DUMMY)
                d = np.frombuffer(ue.recv(), np.complex64)
                s0 = ue_tx_idx; ue_tx_idx += len(d)
                stats['ul_in'] += len(d)
                g = state['ul']
                for k in range(N):
                    if dl_start[k] is None or ue_tx_idx <= dl_start[k]:
                        continue
                    part = d[max(0, dl_start[k] - s0):]
                    bufs[k].append((part * g[k]).astype(np.complex64))
                if dl_start[c] is None:
                    break
            if not bufs[c]:
                socks[c].send(np.zeros(1024, np.complex64).tobytes())
                continue
            data = np.concatenate(bufs[c]); bufs[c] = []
            socks[c].send(data.tobytes())
            stats['ul_cell'][c] += len(data)


def ctrl_thread():
    s = ctx.socket(zmq.REP); s.bind(a.ctrl)
    while True:
        try:
            m = json.loads(s.recv())
            if 'dl_gain_db' in m:
                state['dl_db'] = [float(x) for x in m['dl_gain_db']]
                state['dl'] = [lin(x) for x in state['dl_db']]
            if 'ul_gain_db' in m:
                state['ul_db'] = [float(x) for x in m['ul_gain_db']]
                state['ul'] = [lin(x) for x in state['ul_db']]
            if 'dl_gain_db' in m or 'ul_gain_db' in m:
                log('gains set dl', state['dl_db'], 'ul', state['ul_db'])
            s.send_string(json.dumps({'dl_db': state['dl_db'], 'ul_db': state['ul_db'], **{k: v for k, v in stats.items()}}))
        except Exception as e:  # keep running
            s.send_string(json.dumps({'error': str(e)}))


def stat_thread():
    last = 0
    while True:
        time.sleep(10)
        t = time.time() - stats['start']
        log(f"t={t:.0f}s dl_out={stats['dl_out']} rate={(stats['dl_out']-last)/10/1e6:.2f}Msps cells_dl={stats['dl_cell']} ul_in={stats['ul_in']}")
        last = stats['dl_out']


for f in (dl_thread, ul_thread, ctrl_thread, stat_thread):
    threading.Thread(target=f, daemon=True).start()
log('broker up', N, 'cells; dl gains', state['dl_db'], 'ul gains', state['ul_db'])
while True:
    time.sleep(3600)
