#!/usr/bin/env python3
"""Write the ProVerif models of release attribution for the consuming handover next to this script.

The CU owner thread and each DU are unrolled into process trees; wherever more than one thing can
happen next, the adversary chooses (an input on the public channel followed by a test).

Usage: python3 gen.py
"""
import os
import itertools

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- variants
VARIANTS = {
    # name: scenario, stream mode, replay protection, CU matching rule, release-request rule
    'entry_two_du':        dict(c2du='B', streams='assoc', replay=True,  match='entry',  req=None),
    'entry_same_du':       dict(c2du='A', streams='assoc', replay=True,  match='entry',  req=None),
    'entry_same_du_per_ue_stream': dict(c2du='A', streams='ue', replay=True, match='entry', req=None),
    'entry_oldest_first_same_du_per_ue_stream': dict(c2du='A', streams='ue', replay=True, match='entry_fifo', req=None),
    'ids_only_two_du':          dict(c2du='B', streams='assoc', replay=True,  match='ids',    req=None),
    'number_only_two_du':       dict(c2du='B', streams='assoc', replay=True,  match='number', req=None),
    'ids_only_same_du':         dict(c2du='A', streams='assoc', replay=True,  match='ids',    req=None),
    'entry_same_du_no_replay_protection': dict(c2du='A', streams='assoc', replay=False, match='entry', req=None),
    'entry_same_du_release_request':   dict(c2du='A', streams='assoc', replay=True, match='entry', req='checked'),
    'entry_same_du_release_request_assoc_only': dict(c2du='A', streams='assoc', replay=True, match='entry', req='naive'),
}

NOREPLAY_RX = 4      # bound on CU receptions per association without replay protection
NOREPLAY_DU_IN = 3   # bound on DU inputs per association without replay protection
REQ_FOR = ('I1',)    # release-request variants: DU contexts for which the DU may send a UE Context
                     # Release Request (C1's source context: the late request the DU of the stack sends)


class Gen:
    def __init__(self, cfg):
        self.cfg = cfg
        self.n = 0
        self.consts = set()

    def fresh(self, base):
        self.n += 1
        return f"{base}_{self.n}"

    def const(self, name):
        self.consts.add(name)
        return name

    # ---------------------------------------------------------- streams
    def stream(self, ctx, assoc):
        return assoc if self.cfg['streams'] == 'assoc' else f"{assoc}{ctx[-1]}"

    # ---------------------------------------------------------- choice helper
    def choice(self, options):
        """options: list of (label, text).  Adversary picks one."""
        options = [o for o in options if o is not None]
        if not options:
            return "0"
        if len(options) == 1:
            return options[0][1]
        s = self.fresh("sel")
        out = f"in(c, {s}: bitstring);\n"
        for i, (lab, txt) in enumerate(options[:-1]):
            k = self.const(f"pick_{lab}")
            out += f"if {s} = {k} then\n(\n{txt}\n)\nelse\n"
        out += f"(\n{options[-1][1]}\n)"
        return out

    # ---------------------------------------------------------- message helpers
    def msg(self, mt, assoc, did, g, pos):
        e, k = f"e{assoc}", f"k{assoc}"
        if g is None:   # CU -> DU
            body = f"{mt}, {e}, cuid, {did}" + (f", {pos}" if pos else "")
        else:
            body = f"{mt}, {e}, cuid, {did}, {g}" + (f", {pos}" if pos else "")
        return f"({body}, mac(({body}), {k}))"

    # ================================================================== CU
    def cu_init(self):
        st = dict(step=0, holder='C1', dX=False, k1=False, k2=False, d2=False,
                  entries=(), holdings=(('C1', 'P1', 'A', 'du1'),),
                  rpos={}, spos={}, rxleft={}, sentOn=frozenset())
        if self.cfg['req']:
            st['sentOn'] = frozenset([self.stream('C1', 'A')])   # DU may send a request unsolicited
        return st

    def cu_streams(self):
        s = {self.stream('C1', 'A'), self.stream('C2', self.cfg['c2du'])}
        return sorted(s)

    def cu_cap(self, s):
        # maximum number of DU messages on stream s: one Complete per command, one Setup
        # Response, one Release Request per instance (release-request variants)
        c2s = self.stream('C2', self.cfg['c2du'])
        c1s = self.stream('C1', 'A')
        cap = 0
        if s == c1s:
            cap += 1 + (1 if self.cfg['req'] else 0)
        if s == c2s:
            cap += 2 + (1 if (self.cfg['req'] and 'I2' in REQ_FOR) else 0)
        return cap

    def assoc_of(self, s):
        return s[0]

    def cu_send(self, st, ctx, assoc, mt, did):
        s = self.stream(ctx, assoc)
        st = dict(st)
        st['spos'] = dict(st['spos'])
        j = st['spos'].get(s, 0) + 1
        st['spos'][s] = j
        st['sentOn'] = st['sentOn'] | {s}
        pos = self.const(f"m_{s}_{j}") if self.cfg['replay'] else None
        return st, f"out(c, {self.msg(mt, assoc, did, None, pos)});\n"

    def open_entry(self, st, obj, proc, assoc, did):
        st = dict(st)
        st['entries'] = st['entries'] + ((obj, proc, assoc, did),)
        return st

    def cmd_text(self, st, ctx):
        """Release Command for ctx's source DU context; opens the entry (match='entry')."""
        if ctx == 'C1':
            assoc, did, proc = 'A', 'du1', 'P1'
        else:
            assoc, did, proc = self.cfg['c2du'], 'dX', 'P2'
        st, t = self.cu_send(st, ctx, assoc, 'relcmd', did)
        st = dict(st)
        if ctx == 'C1':
            st['k1'] = True
        else:
            st['k2'] = True
        has_holding = any(h[0] == ctx for h in st['holdings'])
        if has_holding:
            if self.cfg['match'] in ('entry', 'entry_fifo'):
                st = self.open_entry(st, ctx, proc, assoc, did)
            t = f"event Commanded({ctx}, {proc}, e{assoc}, cuid, {did});\n" + t
        return st, t

    def cu(self, st):
        opts = []
        # ---- next CU step
        step = st['step']
        steps = ['K1', 'X1', 'D2', 'K2']
        if step < len(steps):
            name = steps[step]
            nxt = dict(st); nxt['step'] = step + 1
            if name == 'K1':
                if st['k1']:
                    opts.append(('step', self.cu(nxt)))
                else:
                    st2, t = self.cmd_text(nxt, 'C1')
                    opts.append(('step', t + self.cu(st2)))
                    if self.cfg['req']:   # held permit: the command is not transmitted
                        opts.append(('hold', self.cu(nxt)))
            elif name == 'X1':
                nxt['holder'] = 'C2'
                st2, t = self.cu_send(nxt, 'C2', self.cfg['c2du'], 'setupreq', 'nodu')
                opts.append(('step', "event Retired(C1);\n" + t + self.cu(st2)))
            elif name == 'D2':
                if st['k2']:          # no handover for a UE whose release is commanded
                    nxt['step'] = len(steps)
                    opts.append(('step', self.cu(nxt)))
                elif st['dX']:
                    nxt['holdings'] = st['holdings'] + (('C2', 'P2', self.cfg['c2du'], 'dX'),)
                    nxt['d2'] = True
                    opts.append(('step', "event Dispatched(C2, P2);\n" + self.cu(nxt)))
            elif name == 'K2':
                if st['k2']:
                    opts.append(('step', self.cu(nxt)))
                else:
                    st2, t = self.cmd_text(nxt, 'C2')
                    opts.append(('step', t + self.cu(st2)))
        # ---- receptions
        for s in self.cu_streams():
            if s not in st['sentOn']:
                continue
            if self.cfg['replay']:
                i = st['rpos'].get(s, 0) + 1
                if i > self.cu_cap(s):
                    continue
            else:
                left = st['rxleft'].get(self.assoc_of(s), NOREPLAY_RX)
                if left <= 0:
                    continue
            opts.append((f"rx{s}", self.cu_rx(st, s)))
        return self.choice(opts)

    def cu_rx(self, st, s):
        a = self.assoc_of(s)
        mt, d, g, t = (self.fresh(x) for x in ("mt", "d", "g", "t"))
        st = dict(st)
        if self.cfg['replay']:
            st['rpos'] = dict(st['rpos'])
            i = st['rpos'].get(s, 0) + 1
            st['rpos'][s] = i
            pos = self.const(f"n_{s}_{i}")
            pat = f"({mt}: bitstring, =e{a}, =cuid, {d}: bitstring, {g}: bitstring, ={pos}, {t}: bitstring)"
            body = f"{mt}, e{a}, cuid, {d}, {g}, {pos}"
        else:
            st['rxleft'] = dict(st['rxleft'])
            st['rxleft'][a] = st['rxleft'].get(a, NOREPLAY_RX) - 1
            pat = f"({mt}: bitstring, =e{a}, =cuid, {d}: bitstring, {g}: bitstring, {t}: bitstring)"
            body = f"{mt}, e{a}, cuid, {d}, {g}"
        out = f"in(c, {pat});\nif {t} = mac(({body}), k{a}) then\n"
        out += f"if {mt} = relcmpl then\n(\n{self.h_cmpl(st, a, d, g)}\n)\n"
        out += f"else if {mt} = setupresp then\n(\n{self.h_setup(st, a, d)}\n)\n"
        if self.cfg['req']:
            out += f"else if {mt} = relreq then\n(\n{self.h_req(st, a, d)}\n)\n"
        out += "else 0"
        return out

    # equality tree over candidate DU-identifier expressions
    def eq_tree(self, d, cands, on_matches):
        exprs = []
        for cnd in cands:
            if cnd[-1] not in exprs:
                exprs.append(cnd[-1])

        def rec(i, matched):
            if i == len(exprs):
                ms = [cnd for cnd in cands if cnd[-1] in matched]
                return on_matches(ms)
            e = exprs[i]
            return (f"if {d} = {e} then\n(\n{rec(i + 1, matched + [e])}\n)\n"
                    f"else\n(\n{rec(i + 1, matched)}\n)")
        return rec(0, [])

    def settle(self, st, obj, proc, g, entry=None):
        st = dict(st)
        st['holdings'] = tuple(h for h in st['holdings'] if not (h[0] == obj and h[1] == proc))
        if entry is not None:
            st['entries'] = tuple(e for e in st['entries'] if e != entry)
        return (f"event Settled({obj}, {proc});\nevent SettledOn({obj}, {proc}, {g});\n"
                + self.cu(st))

    def h_cmpl(self, st, a, d, g):
        m = self.cfg['match']
        if m in ('entry', 'entry_fifo'):
            cands = [e for e in st['entries'] if e[2] == a]
            def on(ms):
                if not ms:
                    return self.cu(st)
                if m == 'entry_fifo':      # collision: the oldest open entry
                    ms = ms[:1]
                return self.choice([(f"{e[0]}", self.settle(st, e[0], e[1], g, e)) for e in ms])
            return self.eq_tree(d, cands, on)
        if m == 'ids':      # holdings keyed by (CU id, DU id) of the source context; no association
            cands = list(st['holdings'])
            def on(ms):
                if not ms:
                    return self.cu(st)
                return self.choice([(f"{h[0]}", self.settle(st, h[0], h[1], g)) for h in ms])
            return self.eq_tree(d, cands, on)
        if m == 'number':   # the UE that holds the CU UE F1AP identifier now
            hs = [h for h in st['holdings'] if h[0] == st['holder']]
            if not hs:
                return self.cu(st)
            return self.choice([(f"{h[0]}", self.settle(st, h[0], h[1], g)) for h in hs])
        raise ValueError(m)

    def h_setup(self, st, a, d):
        if st['holder'] == 'C2' and not st['dX'] and a == self.cfg['c2du']:
            st2 = dict(st); st2['dX'] = True
            return f"let dX: bitstring = {d} in\n" + self.cu(st2)
        return self.cu(st)

    def h_req(self, st, a, d):
        h = st['holder']
        if h == 'C1':
            ids = ['du1'] if a == 'A' else []
            cur_assoc = 'A'
        else:
            ids = ['dX'] if (a == self.cfg['c2du'] and st['dX']) else []
            cur_assoc = self.cfg['c2du']

        def accept(st):
            t = f"event CuReleaseOnRequest({h});\n"
            done = st['k1'] if h == 'C1' else st['k2']
            known = True if h == 'C1' else st['dX']
            if not done and known:
                st2, tc = self.cmd_text(st, h)
                return t + tc + self.cu(st2)
            return t + self.cu(st)

        if self.cfg['req'] == 'checked':
            if not ids:
                return self.cu(st)
            return self.eq_tree(d, [(i,) for i in ids],
                                lambda ms: accept(st) if ms else self.cu(st))
        # naive: find the UE by its number, check only that the request came from its DU
        if a == cur_assoc:
            return accept(st)
        return self.cu(st)

    # ================================================================== DU
    def du_init(self, assoc):
        inst = (('I1', 'C1', 'du1', self.stream('C1', 'A')),) if assoc == 'A' else ()
        return dict(assoc=assoc, inst=inst, used=frozenset(i[2] for i in inst),
                    inpos={}, outpos={}, setup=False, req=frozenset(), inleft=NOREPLAY_DU_IN)

    def du_in_streams(self, assoc):
        s = set()
        if assoc == 'A':
            s.add(self.stream('C1', 'A'))
        if assoc == self.cfg['c2du']:
            s.add(self.stream('C2', assoc))
        return sorted(s)

    def du_in_cap(self, s):
        # CU -> DU messages per stream: one Release Command per context, one Setup Request
        c1s, c2s = self.stream('C1', 'A'), self.stream('C2', self.cfg['c2du'])
        cap = 0
        if s == c1s:
            cap += 1
        if s == c2s:
            cap += 2
        return cap

    def du_out(self, st, s, mt, did, g):
        st = dict(st)
        st['outpos'] = dict(st['outpos'])
        j = st['outpos'].get(s, 0) + 1
        st['outpos'][s] = j
        pos = self.const(f"n_{s}_{j}") if self.cfg['replay'] else None
        return st, f"out(c, {self.msg(mt, st['assoc'], did, g, pos)});\n"

    def du(self, st):
        a = st['assoc']
        opts = []
        for s in self.du_in_streams(a):
            if self.cfg['replay']:
                j = st['inpos'].get(s, 0) + 1
                if j > self.du_in_cap(s):
                    continue
            else:
                if st['inleft'] <= 0:
                    continue
            opts.append((f"in{s}", self.du_rx(st, s)))
        if self.cfg['req']:
            for (iid, owner, did, s) in st['inst']:
                if iid in st['req'] or iid not in REQ_FOR:
                    continue
                st2 = dict(st); st2['req'] = st['req'] | {iid}
                st2, t = self.du_out(st2, s, 'relreq', did, owner)
                opts.append((f"req{iid}",
                             f"event DuRequested(e{a}, cuid, {did}, {owner});\n" + t + self.du(st2)))
        return self.choice(opts)

    def du_rx(self, st, s):
        a = st['assoc']
        mt, d, t = (self.fresh(x) for x in ("umt", "ud", "ut"))
        st = dict(st)
        if self.cfg['replay']:
            st['inpos'] = dict(st['inpos'])
            j = st['inpos'].get(s, 0) + 1
            st['inpos'][s] = j
            pos = self.const(f"m_{s}_{j}")
            pat = f"({mt}: bitstring, =e{a}, =cuid, {d}: bitstring, ={pos}, {t}: bitstring)"
            body = f"{mt}, e{a}, cuid, {d}, {pos}"
        else:
            st['inleft'] -= 1
            pat = f"({mt}: bitstring, =e{a}, =cuid, {d}: bitstring, {t}: bitstring)"
            body = f"{mt}, e{a}, cuid, {d}"
        out = f"in(c, {pat});\nif {t} = mac(({body}), k{a}) then\n"
        out += f"if {mt} = relcmd then\n(\n{self.du_release(st, s, d)}\n)\n"
        out += f"else if {mt} = setupreq then\n(\n{self.du_setup(st, s)}\n)\n"
        out += "else 0"
        return out

    def du_release(self, st, s, d):
        a = st['assoc']
        live = list(st['inst'])

        def on(ms):
            if ms:
                (iid, owner, did, si) = ms[0]
                st2 = dict(st)
                st2['inst'] = tuple(i for i in st['inst'] if i[0] != iid)
                st2, t = self.du_out(st2, si, 'relcmpl', did, owner)
                return f"event DuReleased(e{a}, cuid, {did}, {owner});\n" + t + self.du(st2)
            # unknown DU UE identifier: the DU of the prototype echoes a Complete
            st2, t = self.du_out(st, s, 'relcmpl', d, 'nobody')
            return t + self.du(st2)
        return self.eq_tree(d, [(i[0], i[1], i[2], i[3], i[2]) for i in live],
                            lambda ms: on([m[:4] for m in ms]))

    def du_setup(self, st, s):
        a = st['assoc']
        if st['setup']:
            return self.du(st)
        live_ids = {i[2] for i in st['inst']}
        choices = []
        for did in ('du1', 'du2'):
            if did in live_ids:
                continue
            st2 = dict(st)
            st2['setup'] = True
            st2['inst'] = st['inst'] + (('I2', 'C2', did, self.stream('C2', a)),)
            st2, t = self.du_out(st2, self.stream('C2', a), 'setupresp', did, 'C2')
            choices.append((did, f"event DuAlloc({did});\n" + t + self.du(st2)))
        return self.choice(choices)

    # ================================================================== file
    def build(self, name):
        cu = "event Dispatched(C1, P1);\n" + self.cu(self.cu_init())
        dus = [self.du(self.du_init('A'))]
        if self.cfg['c2du'] == 'B':
            dus.append(self.du(self.du_init('B')))
        consts = sorted(self.consts)
        hdr = HEADER[name].strip() + "\n\n" + COMMON
        hdr += "\n".join(f"const {k}: bitstring." for k in consts) + "\n\n"
        hdr += QUERIES_BASE
        if self.cfg['c2du'] == 'A':
            hdr += "(* Q5 the reuse case is exercised: C2's source context took C1's former DU UE identifier *)\n"
            hdr += "query event(DuAlloc(du1)) && event(Settled(C2, P2)) ==> false.\n"
        else:
            hdr += "(* Q5 the reuse case is exercised: DU B gave C2 the DU UE identifier C1 had on DU A *)\n"
            hdr += "query event(DuAlloc(du1)) && event(Settled(C2, P2)) ==> false.\n"
        if self.cfg['req']:
            hdr += QUERY_REQ
        body = "process\n(\n" + cu + "\n)\n"
        for dd in dus:
            body += "|\n(\n" + dd + "\n)\n"
        return hdr + "\n" + body


COMMON = r"""
set preciseActions = true.

type key.
fun mac(bitstring, key): bitstring.

free c: channel.                       (* F1-C of both associations, adversary-scheduled *)
free kA, kB: key [private].            (* protection key of association A (source DU of C1) and B *)
free eA, eB: bitstring.                (* association epochs *)
free cuid: bitstring.                  (* the gNB-CU UE F1AP ID: C2 receives C1's former number *)
free du1, du2, nodu: bitstring.        (* gNB-DU UE F1AP IDs; a DU may give du1 to a new context *)
(* Model-only names.  C1, C2 stand for the CU's local UE-context nonces, P1, P2 for the
   procedures.  The CU never sends them and never compares them with anything it receives.
   The DUs carry the owner of each DU context as a ghost field g, protected like the rest
   of the message, so that the queries can name the true origin of a message; no
   participant branches on it. *)
free C1, C2, P1, P2, nobody: bitstring.
const relcmd, relcmpl, setupreq, setupresp, relreq: bitstring.   (* F1AP message types *)

event Dispatched(bitstring, bitstring).                          (* context, procedure *)
event Commanded(bitstring, bitstring, bitstring, bitstring, bitstring).  (* ctx, proc, epoch, cuId, duId *)
event Retired(bitstring).
event DuAlloc(bitstring).
event DuReleased(bitstring, bitstring, bitstring, bitstring).    (* epoch, cuId, duId, owner *)
event Settled(bitstring, bitstring).
event SettledOn(bitstring, bitstring, bitstring).                (* ctx, proc, owner of the accepted Complete *)
event DuRequested(bitstring, bitstring, bitstring, bitstring).
event CuReleaseOnRequest(bitstring).

"""

QUERIES_BASE = r"""
(* Q0 sanity: settlement of each holding is reachable *)
query event(Settled(C1, P1)).
query event(Settled(C2, P2)).
(* Q1 main: every settlement of (c,p) follows P's Release Command for (e,cu,du) and a distinct
   DU release of the context (e,cu,du) owned by c (injective agreement) *)
query cc, p, e, cu, du: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, cu, du)) && inj-event(DuReleased(e, cu, du, cc))).
(* Q2 the same, non-injective *)
query cc, p, e, cu, du: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, cu, du)) && event(DuReleased(e, cu, du, cc))).
(* Q3 secondary: the Complete that settles c's holding was sent for a DU context owned by c *)
query cc, p, g: bitstring; event(SettledOn(cc, p, g)) ==> cc = g.
"""

QUERY_REQ = r"""
(* Q4 sanity: a Release Request is accepted in some run (so Q4 is not vacuous) *)
query cc: bitstring; event(CuReleaseOnRequest(cc)).
(* Q4 a UE context released on a UE Context Release Request is the one whose DU context sent it *)
query cc, e, cu, du: bitstring; event(CuReleaseOnRequest(cc)) ==> event(DuRequested(e, cu, du, cc)).
"""

HEADER = {}
_common_desc = """
   Scenario (bounded).  UE context C1 has its source DU context on association A (DU UE id
   du1) and an open holding for its consuming handover P1.  The CU sends the UE Context
   Release Command for that source context, retires C1, and creates C2, which receives C1's
   CU UE F1AP id.  C2's DU context is set up {c2where}; the DU chooses its DU UE id ({reuse}).
   C2 is dispatched on a consuming handover P2 and the CU sends the Release Command for C2's
   source context.  The adversary schedules every step: CU steps, DU steps and each delivery.
   The target DU, the RRC exchange with the UE and the booking timer are not modelled: they
   only decide when the CU sends a Release Command, and the adversary chooses that time.
"""
def _h(name, title, lines, c2where, reuse):
    HEADER[name] = ("(* " + title + "\n" + _common_desc.format(c2where=c2where, reuse=reuse)
                    + "\n" + lines + " *)")

_h('entry_two_du', "Entry per command, two DUs.",
   """   CU rule.  For each Release Command it sends for a holding, the CU opens a local entry
   (context object, procedure, association, CU UE id, DU UE id).  A Release Complete settles
   the holding of an open entry with the same association and identifiers and closes it; an
   unmatched Complete changes nothing.  F1-C: integrity, replay protection and in-order
   delivery on one ordered stream per association (sequence number under the association MAC;
   the CU and DU accept only the next number).
   Expected: Q1, Q2, Q3 true.""",
   "on a second DU, association B", "DU B may give it du1, the number C1 had on DU A")
_h('entry_same_du', "Entry per command, same DU, DU UE id reused.",
   """   CU rule as in entry_two_du.  F1-C: integrity, replay protection, one ordered stream per
   association in each direction.  Expected: Q1, Q2, Q3 true.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('entry_same_du_per_ue_stream', "Entry per command, one ordered stream per UE context instead of per association.",
   """   As entry_same_du, but the messages of C1 and of C2 are ordered only within their own
   stream (SCTP orders per stream), so a message of C1 may overtake or be overtaken by one of
   C2.  Integrity and replay protection are kept.  If two open entries have the same
   association and identifiers, the Complete does not say which it answers, and the model
   lets the adversary pick.  Expected: Q1 fails if the DU reuses du1 while C1's Complete is
   still in flight.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('entry_oldest_first_same_du_per_ue_stream', "Entry per command, one stream per UE context, collisions settle the oldest open entry.",
   """   As entry_same_du_per_ue_stream, but when two open entries have the same association and
   identifiers the CU settles the one opened first (a deterministic rule that is not part of
   the mechanism).  Checks whether such a rule restores Q1 and Q3.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('ids_only_two_du',"Matching by the CU and DU UE identifiers alone, two DUs.",
   """   CU rule.  No entry per command, no binding to the context object and no association
   check: a Release Complete settles the open holding whose source context has the
   Complete's CU and DU UE identifiers.  F1-C protected as in entry_two_du.  Expected: Q1 fails.""",
   "on a second DU, association B", "DU B may give it du1, the number C1 had on DU A")
_h('number_only_two_du', "Matching by the CU UE F1AP identifier (the number) alone, two DUs.",
   """   CU rule.  A Release Complete settles the open holding of the UE context that holds the
   Complete's CU UE id now.  F1-C protected as in entry_two_du.  Expected: Q1 fails.""",
   "on a second DU, association B", "DU B may give it du1, the number C1 had on DU A")
_h('ids_only_same_du', "Matching by the CU and DU UE identifiers alone, same DU, one ordered stream.",
   """   CU rule as in ids_only_two_du; C2 on the same DU and association as C1.  F1-C protected as
   in entry_two_du.  Checks whether in-order delivery alone rescues identifier matching.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('entry_same_du_no_replay_protection', "Entry per command, F1-C without replay protection.",
   """   CU rule as in entry_two_du.  F1-C: integrity only.  Messages carry no sequence number; the CU accepts
   any authentic message at any reception (at most %d per association) and the DU any
   authentic command (at most %d), so the adversary may replay and reorder.  The DU accepts
   one Setup Request (a restriction of the adversary, which only makes a found attack
   stronger).  Expected: Q1 fails.""" % (NOREPLAY_RX, NOREPLAY_DU_IN),
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('entry_same_du_release_request', "Entry per command, same DU, with a late, unsolicited UE Context Release Request from the DU.",
   """   As entry_same_du, and in addition: the CU may hold C1's Release Command back (held
   permit), and the DU may send one UE Context Release Request for C1's source DU context
   (under C1's former CU UE id) at any time while it holds that context, as the stack's DU
   does about 47 s after a handover the UE did not complete.  A request for C2's own context
   is not modelled.  CU rule for a request (the release-request check): find the UE context that
   holds the request's CU UE id; accept only if the request's DU UE id is one that context
   holds on the sending association; then release that context (event CuReleaseOnRequest)
   and send its Release Command unless one was already sent; no handover is dispatched for a
   context whose release is commanded.  Expected: Q1, Q2, Q3, Q4 true.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")
_h('entry_same_du_release_request_assoc_only', "Control: a Release Request handler that checks only the association.",
   """   As entry_same_du_release_request, but the CU accepts a request for the UE that holds its CU UE id
   if it arrived on that UE's current DU association, without checking the DU UE id.  Expected: Q4 fails.""",
   "on DU A, the same DU and association", "DU A may give it du1 once C1's context is released")


def main():
    for name, cfg in VARIANTS.items():
        g = Gen(cfg)
        txt = g.build(name)
        path = os.path.join(HERE, name + ".pv")
        with open(path, "w", newline="\n") as f:
            f.write(txt)
        print(f"{name}.pv  {txt.count(chr(10))} lines")


if __name__ == "__main__":
    main()
