#!/usr/bin/env python3
"""Write the two-context models two_ctx_* of the CU rules on the CU UE identifier (one ordered stream per UE context).

Loads ../proverif/handover_settlement/gen.py and overrides the parts a rule changes.  Configuration keys:
ra fresh_cu_id, rb wait_on_key, rbq cu_id_after_complete; entry_only has none of them (the control).
C2's CU UE id is cuid2 under fresh_cu_id.  Scenario and queries as in gen.py.
Usage: python3 -I gen_rules_bounded.py [-o DIR]     (default: the directory of this script)
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, '..', 'proverif', 'handover_settlement', 'gen.py'))
_spec = importlib.util.spec_from_file_location('gen_base', SRC)
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)


def out_dir(argv):
    """-o DIR from the command line, else the directory of this script"""
    if len(argv) >= 3 and argv[1] == '-o':
        os.makedirs(argv[2], exist_ok=True)
        return argv[2], argv[3:]
    return HERE, argv[1:]


class Gen2(G.Gen):
    def cu_of(self, ctx):
        return 'cuid2' if (self.cfg.get('ra') and ctx == 'C2') else 'cuid'

    def msg(self, mt, assoc, did, g, pos, cu='cuid'):
        e, k = f"e{assoc}", f"k{assoc}"
        if g is None:
            body = f"{mt}, {e}, {cu}, {did}" + (f", {pos}" if pos else "")
        else:
            body = f"{mt}, {e}, {cu}, {did}, {g}" + (f", {pos}" if pos else "")
        return f"({body}, mac(({body}), {k}))"

    # ------------------------------------------------------------ CU
    def cu_send(self, st, ctx, assoc, mt, did):
        s = self.stream(ctx, assoc)
        st = dict(st)
        st['spos'] = dict(st['spos'])
        j = st['spos'].get(s, 0) + 1
        st['spos'][s] = j
        st['sentOn'] = st['sentOn'] | {s}
        pos = self.const(f"m_{s}_{j}")
        return st, f"out(c, {self.msg(mt, assoc, did, None, pos, self.cu_of(ctx))});\n"

    def cmd_text(self, st, ctx):
        if ctx == 'C1':
            assoc, did, proc = 'A', 'du1', 'P1'
        else:
            assoc, did, proc = self.cfg['c2du'], 'dX', 'P2'
        cu = self.cu_of(ctx)
        st, t = self.cu_send(st, ctx, assoc, 'relcmd', did)
        st = dict(st)
        st['k1' if ctx == 'C1' else 'k2'] = True
        if any(h[0] == ctx for h in st['holdings']):
            st['entries'] = st['entries'] + ((ctx, proc, assoc, did, cu),)
            t = f"event Commanded({ctx}, {proc}, e{assoc}, {cu}, {did});\n" + t
        return st, t

    def cu(self, st):
        opts = []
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
            elif name == 'X1':
                blocked = (self.cfg.get('rbq') and self.cu_of('C2') == 'cuid'
                           and any(e[0] == 'C1' for e in st['entries']))
                if not blocked:   # cu_id_after_complete: C1's id is not handed out while C1's entry is open
                    nxt['holder'] = 'C2'
                    st2, t = self.cu_send(nxt, 'C2', self.cfg['c2du'], 'setupreq', 'nodu')
                    opts.append(('step', "event Retired(C1);\n" + t + self.cu(st2)))
            elif name == 'D2':
                if st['k2']:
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
                    body = t + self.cu(st2)
                    if self.cfg.get('rb'):
                        # wait_on_key: wait while an open entry has the same association and
                        # identifiers.  Taking this branch while blocked ends the CU (the adversary
                        # loses that run); the other branches of this choice, e.g. receiving C1's
                        # Complete first, remain open to it.
                        for e in st['entries']:
                            if e[2] == self.cfg['c2du'] and e[4] == self.cu_of('C2'):
                                body = f"if dX = {e[3]} then 0 else\n(\n{body}\n)"
                    opts.append(('step', body))
        for s in self.cu_streams():
            if s not in st['sentOn']:
                continue
            i = st['rpos'].get(s, 0) + 1
            if i > self.cu_cap(s):
                continue
            opts.append((f"rx{s}", self.cu_rx(st, s)))
        return self.choice(opts)

    def cu_rx(self, st, s):
        a = self.assoc_of(s)
        mt, u, d, g, t = (self.fresh(x) for x in ("mt", "u", "d", "g", "t"))
        st = dict(st)
        st['rpos'] = dict(st['rpos'])
        i = st['rpos'].get(s, 0) + 1
        st['rpos'][s] = i
        pos = self.const(f"n_{s}_{i}")
        pat = (f"({mt}: bitstring, =e{a}, {u}: bitstring, {d}: bitstring, {g}: bitstring, "
               f"={pos}, {t}: bitstring)")
        body = f"{mt}, e{a}, {u}, {d}, {g}, {pos}"
        out = f"in(c, {pat});\nif {t} = mac(({body}), k{a}) then\n"
        out += f"if {mt} = relcmpl then\n(\n{self.h_cmpl(st, a, u, d, g)}\n)\n"
        out += f"else if {mt} = setupresp then\n(\n{self.h_setup(st, a, u, d)}\n)\n"
        out += "else 0"
        return out

    def h_cmpl(self, st, a, u, d, g):
        m = self.cfg['match']
        assert m in ('entry', 'entry_fifo')
        cands = [ent + (f"({ent[4]}, {ent[3]})",) for ent in st['entries'] if ent[2] == a]

        def on(ms):
            if not ms:
                return self.cu(st)
            ms = [x[:5] for x in ms]
            if m == 'entry_fifo':
                ms = ms[:1]
            return self.choice([(f"{e[0]}", self.settle(st, e[0], e[1], g, e)) for e in ms])
        return self.eq_tree(f"({u}, {d})", cands, on)

    def h_setup(self, st, a, u, d):
        if st['holder'] == 'C2' and not st['dX'] and a == self.cfg['c2du']:
            st2 = dict(st); st2['dX'] = True
            return (f"if {u} = {self.cu_of('C2')} then\n(\nlet dX: bitstring = {d} in\n"
                    + self.cu(st2) + "\n)\nelse\n(\n" + self.cu(st) + "\n)")
        return self.cu(st)

    # ------------------------------------------------------------ DU
    def du_init(self, assoc):
        inst = (('I1', 'C1', 'du1', self.stream('C1', 'A'), 'cuid'),) if assoc == 'A' else ()
        return dict(assoc=assoc, inst=inst, used=frozenset(i[2] for i in inst),
                    inpos={}, outpos={}, setup=False, req=frozenset(), inleft=0)

    def du_out(self, st, s, mt, did, g, cu='cuid'):
        st = dict(st)
        st['outpos'] = dict(st['outpos'])
        j = st['outpos'].get(s, 0) + 1
        st['outpos'][s] = j
        pos = self.const(f"n_{s}_{j}")
        return st, f"out(c, {self.msg(mt, st['assoc'], did, g, pos, cu)});\n"

    def du(self, st):
        a = st['assoc']
        opts = []
        for s in self.du_in_streams(a):
            j = st['inpos'].get(s, 0) + 1
            if j > self.du_in_cap(s):
                continue
            opts.append((f"in{s}", self.du_rx(st, s)))
        return self.choice(opts)

    def du_rx(self, st, s):
        a = st['assoc']
        mt, u, d, t = (self.fresh(x) for x in ("umt", "uu", "ud", "ut"))
        st = dict(st)
        st['inpos'] = dict(st['inpos'])
        j = st['inpos'].get(s, 0) + 1
        st['inpos'][s] = j
        pos = self.const(f"m_{s}_{j}")
        pat = f"({mt}: bitstring, =e{a}, {u}: bitstring, {d}: bitstring, ={pos}, {t}: bitstring)"
        body = f"{mt}, e{a}, {u}, {d}, {pos}"
        out = f"in(c, {pat});\nif {t} = mac(({body}), k{a}) then\n"
        out += f"if {mt} = relcmd then\n(\n{self.du_release(st, s, u, d)}\n)\n"
        out += f"else if {mt} = setupreq then\n(\n{self.du_setup(st, s, u)}\n)\n"
        out += "else 0"
        return out

    def du_release(self, st, s, u, d):
        a = st['assoc']
        live = list(st['inst'])

        def on(ms):
            if ms:
                (iid, owner, did, si, cu) = ms[0]
                st2 = dict(st)
                st2['inst'] = tuple(i for i in st['inst'] if i[0] != iid)
                st2, t = self.du_out(st2, si, 'relcmpl', did, owner, cu)
                return f"event DuReleased(e{a}, {cu}, {did}, {owner});\n" + t + self.du(st2)
            st2, t = self.du_out(st, s, 'relcmpl', d, 'nobody', u)   # echo for an unknown id
            return t + self.du(st2)
        return self.eq_tree(d, [i + (i[2],) for i in live], lambda ms: on([m[:5] for m in ms]))

    def du_setup(self, st, s, u):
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
            st2['inst'] = st['inst'] + (('I2', 'C2', did, self.stream('C2', a), u),)
            st2, t = self.du_out(st2, self.stream('C2', a), 'setupresp', did, 'C2', u)
            choices.append((did, f"event DuAlloc({did});\n" + t + self.du(st2)))
        return self.choice(choices)


VARIANTS = {
    'two_ctx_entry_only':           dict(c2du='A', streams='ue', replay=True, match='entry', req=None),
    'two_ctx_fresh_cu_id':          dict(c2du='A', streams='ue', replay=True, match='entry', req=None, ra=True),
    'two_ctx_fresh_cu_id_two_du':   dict(c2du='B', streams='ue', replay=True, match='entry', req=None, ra=True),
    'two_ctx_wait_on_key':          dict(c2du='A', streams='ue', replay=True, match='entry', req=None, rb=True),
    'two_ctx_cu_id_after_complete': dict(c2du='A', streams='ue', replay=True, match='entry', req=None, rbq=True),
}

DESC = {
    'two_ctx_entry_only': "Control of the three rules: entry per command, per-UE ordering only, "
                          "C2 receives C1's CU UE id, DU A may give C2 du1 after releasing C1's context.",
    'two_ctx_fresh_cu_id': "Fresh CU UE id: C2 receives cuid2; per-UE ordering only; DU A may give C2 du1.",
    'two_ctx_fresh_cu_id_two_du': "Fresh CU UE id: C2 receives cuid2 and is set up on DU B, which may use du1; "
                                  "per-UE ordering only.",
    'two_ctx_wait_on_key': "Wait on the key: C2 receives C1's CU UE id; the CU withholds C2's Release Command while "
                           "an open entry has the same association and identifiers; per-UE ordering only.",
    'two_ctx_cu_id_after_complete': "CU UE id reused after the Complete: C2 receives C1's CU UE id only after C1's "
                                    "entry has closed; per-UE ordering only.",
}


def main():
    dst, _ = out_dir(sys.argv)
    for name, cfg in VARIANTS.items():
        g = Gen2(cfg)
        cu = "event Dispatched(C1, P1);\n" + g.cu(g.cu_init())
        dus = [g.du(g.du_init('A'))]
        if cfg['c2du'] == 'B':
            dus.append(g.du(g.du_init('B')))
        hdr = ("(* " + name + ".  " + DESC[name] + "\n   Output of gen_rules_bounded.py, which extends "
               "../proverif/handover_settlement/gen.py; scenario, adversary and queries as there. *)\n")
        hdr += G.COMMON + "free cuid2: bitstring.                 (* fresh_cu_id: the CU UE id of C2 *)\n"
        hdr += "\n".join(f"const {k}: bitstring." for k in sorted(g.consts)) + "\n\n"
        hdr += G.QUERIES_BASE
        hdr += "(* Q5 the reuse case is exercised: C2's source context took du1 and C2's holding settled *)\n"
        hdr += "query event(DuAlloc(du1)) && event(Settled(C2, P2)) ==> false.\n"
        body = "process\n(\n" + cu + "\n)\n"
        for dd in dus:
            body += "|\n(\n" + dd + "\n)\n"
        txt = hdr + "\n" + body
        with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
            f.write(txt)
        print(f"{name}.pv  {txt.count(chr(10))} lines")


if __name__ == "__main__":
    main()
