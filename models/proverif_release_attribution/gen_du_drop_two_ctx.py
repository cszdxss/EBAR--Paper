#!/usr/bin/env python3
"""Write the two-context models du_drop_two_ctx_* and their control: the release table without expiry
(gen_table_bounded.py, age 'noage') and a DU that may drop a context on its own (UL_FAILURE_DROP) and
reuse its DU id.  dumatch 'both': a Release Command releases a context only if it names both F1AP ids,
otherwise it is echoed; dumatch 'du_only' (control): lookup by DU id.  Ghost fields are read only by queries.
Usage: python3 -I gen_du_drop_two_ctx.py [-o DIR]
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = HERE
_spec = importlib.util.spec_from_file_location('gen_table_bounded', os.path.join(BASE, 'gen_table_bounded.py'))
G3 = importlib.util.module_from_spec(_spec)
sys.argv_saved = sys.argv
_spec.loader.exec_module(G3)
G = G3.G


class Gen4(G3.Gen3):
    # ------------------------------------------------ CU -> DU messages carry the ghost ctx
    def cu_send(self, st, ctx, assoc, mt, did):
        s = self.stream(ctx, assoc)
        st = dict(st)
        st['spos'] = dict(st['spos'])
        j = st['spos'].get(s, 0) + 1
        st['spos'][s] = j
        st['sentOn'] = st['sentOn'] | {s}
        pos = self.const(f"m_{s}_{j}")
        return st, f"out(c, {self.msg(mt, assoc, did, ctx, pos, self.cu_of(ctx))});\n"

    # ------------------------------------------------ CU: optional rule cu_id_after_complete (rbq)
    def cu(self, st):
        """Gen3.cu (age 'noage'), with the rule cu_id_after_complete (rbq): the step X1, which hands C1's
        CU id to C2, is not offered while C1's entry is open; receptions stay offered."""
        opts = []
        step = st['step']
        steps = ['K1', 'X1', 'D2', 'K2']
        if step < len(steps):
            name = steps[step]
            nxt = dict(st); nxt['step'] = step + 1; nxt['stepped'] = True
            if name == 'K1':
                st2, t = self.cmd_text(nxt, 'C1')
                opts.append(('step', t + self.cu(st2)))
            elif name == 'X1':
                if not (self.cfg.get('rbq') and self.c1_open(st)):
                    nxt['holder'] = 'C2'
                    st2, t = self.cu_send(nxt, 'C2', 'A', 'setupreq', 'nodu')
                    opts.append(('step', "event Retired(C1);\n" + t + self.cu(st2)))
            elif name == 'D2':
                if st['dX']:
                    nxt['holdings'] = st['holdings'] + (('C2', 'P2', 'A', 'dX'),)
                    nxt['d2'] = True
                    opts.append(('step', "event Dispatched(C2, P2);\n" + self.cu(nxt)))
            elif name == 'K2':
                st2, t = self.cmd_text(nxt, 'C2')
                body = t + self.cu(st2)
                if self.c1_open(st):
                    body = f"if dX = du1 then 0 else\n(\n{body}\n)"
                opts.append(('step', body))
        for s in self.cu_streams():
            if s not in st['sentOn']:
                continue
            i = st['rpos'].get(s, 0) + 1
            if i > self.cu_cap(s):
                continue
            opts.append((f"rx{s}", self.cu_rx(dict(st, stepped=False), s)))
        return self.choice(opts)

    # ------------------------------------------------ DU
    def du(self, st):
        a = st['assoc']
        opts = []
        for s in self.du_in_streams(a):
            j = st['inpos'].get(s, 0) + 1
            if j > self.du_in_cap(s):
                continue
            opts.append((f"in{s}", self.du_rx(st, s)))
        for inst in st['inst']:                    # the DU drops a live context on its own
            (iid, owner, did, si, cu) = inst
            st2 = dict(st)
            st2['inst'] = tuple(i for i in st['inst'] if i[0] != iid)
            opts.append((f"drop{iid}", f"event DuDropped(e{a}, {cu}, {did}, {owner});\n"
                                       f"event DuGone(e{a}, {cu}, {did}, {owner});\n" + self.du(st2)))
        return self.choice(opts)

    def du_rx(self, st, s):
        a = st['assoc']
        mt, u, d, gc, t = (self.fresh(x) for x in ("umt", "uu", "ud", "ugc", "ut"))
        st = dict(st)
        st['inpos'] = dict(st['inpos'])
        j = st['inpos'].get(s, 0) + 1
        st['inpos'][s] = j
        pos = self.const(f"m_{s}_{j}")
        pat = f"({mt}: bitstring, =e{a}, {u}: bitstring, {d}: bitstring, {gc}: bitstring, ={pos}, {t}: bitstring)"
        body = f"{mt}, e{a}, {u}, {d}, {gc}, {pos}"
        out = f"in(c, {pat});\nif {t} = mac(({body}), k{a}) then\n"
        out += f"if {mt} = relcmd then\n(\n{self.du_release2(st, s, u, d, gc)}\n)\n"
        out += f"else if {mt} = setupreq then\n(\n{self.du_setup(st, s, u)}\n)\n"
        out += "else 0"
        return out

    def du_release2(self, st, s, u, d, gc):
        a = st['assoc']
        live = list(st['inst'])

        def on(ms):
            if ms:
                (iid, owner, did, si, cu) = ms[0]
                st2 = dict(st)
                st2['inst'] = tuple(i for i in st['inst'] if i[0] != iid)
                st2, t = self.du_out(st2, si, 'relcmpl', did, owner, cu)
                return (f"event DuReleased(e{a}, {cu}, {did}, {owner});\nevent DuGone(e{a}, {cu}, {did}, {owner});\n"
                        f"event DuRemoved({gc}, {owner});\n" + t + self.du(st2))
            st2, t = self.du_out(st, s, 'relcmpl', d, gc, u)   # not held: repeat the ids, remove nothing
            return f"event DuEcho(e{a}, {u}, {d}, {gc});\n" + t + self.du(st2)
        if self.cfg['dumatch'] == 'both':
            return self.eq_tree(f"({u}, {d})", [i + (f"({i[4]}, {i[2]})",) for i in live],
                                lambda ms: on([m[:5] for m in ms]))
        return self.eq_tree(d, [i + (i[2],) for i in live], lambda ms: on([m[:5] for m in ms]))


VARIANTS = {
    'du_drop_two_ctx_per_ue_stream':          dict(c2du='A', streams='ue', replay=True, match='entry', req=None, age='noage', dumatch='both'),
    'du_drop_two_ctx_one_stream':             dict(c2du='A', streams='assoc', replay=True, match='entry', req=None, age='noage', dumatch='both'),
    'du_drop_two_ctx_fresh_cu_id_per_ue_stream': dict(c2du='A', streams='ue', replay=True, match='entry', req=None, age='noage', dumatch='both', ra=True),
    'du_drop_two_ctx_cu_id_after_complete_per_ue_stream': dict(c2du='A', streams='ue', replay=True, match='entry', req=None, age='noage', dumatch='both', rbq=True),
    'ctrl_du_drop_no_cu_id_check_two_ctx_fresh_cu_id_per_ue_stream': dict(c2du='A', streams='ue', replay=True, match='entry', req=None, age='noage', dumatch='du_only', ra=True),
}

EXTRA_EVENTS = r"""event DuDropped(bitstring, bitstring, bitstring, bitstring).   (* removed by the DU on its own: epoch, cuId, duId, owner *)
event DuGone(bitstring, bitstring, bitstring, bitstring).      (* removed, by a command or by the DU *)
event DuRemoved(bitstring, bitstring).                         (* command's ghost, owner of the context it removed *)
event DuEcho(bitstring, bitstring, bitstring, bitstring).      (* "not held": epoch, cuId, duId, command's ghost *)
"""

EXTRA_QUERIES = r"""
(* reachability (false = reachable): a dropped context's claim settles; an echo is sent *)
query e, u, d, cc, p: bitstring; event(DuDropped(e, u, d, cc)) && event(Settled(cc, p)) ==> false.
query e, u, d, g: bitstring; event(DuEcho(e, u, d, g)) ==> false.
(* Q1g, Q2g: settlement follows the command and the removal of the commanded context, by the command or by the DU *)
query cc, p, e, cu, du: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, cu, du)) && inj-event(DuGone(e, cu, du, cc))).
query cc, p, e, cu, du: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, cu, du)) && event(DuGone(e, cu, du, cc))).
(* QR: a command removes only the context it was sent for *)
query gc, g: bitstring; event(DuRemoved(gc, g)) ==> gc = g.
(* QE: the DU answers "not held" to c's command only after c's context is gone *)
query e, u, d, g: bitstring; event(DuEcho(e, u, d, g)) ==> event(DuGone(e, u, d, g)).
"""

DESC = {
    'du_drop_two_ctx_per_ue_stream': "C2 receives C1's CU id; per-UE ordering only; DU matches by both ids.",
    'du_drop_two_ctx_one_stream': "C2 receives C1's CU id; one ordered stream per association; DU matches by both ids.",
    'du_drop_two_ctx_fresh_cu_id_per_ue_stream': "C2 receives a CU id different from C1's (cuid2); per-UE ordering only; DU matches by both ids.",
    'du_drop_two_ctx_cu_id_after_complete_per_ue_stream': "C2 receives C1's CU id only after C1's entry has closed (cu_id_after_complete); per-UE ordering only; DU matches by both ids.",
    'ctrl_du_drop_no_cu_id_check_two_ctx_fresh_cu_id_per_ue_stream': "Control: as the previous model, DU matches by its DU id only.",
}


def main():
    argv = sys.argv
    dst = HERE
    if len(argv) >= 3 and argv[1] == '-o':
        dst = argv[2]; os.makedirs(dst, exist_ok=True)
    for name, cfg in VARIANTS.items():
        g = Gen4(cfg)
        cu = "event Dispatched(C1, P1);\n" + g.cu(g.cu_init())
        du = g.du(g.du_init('A'))
        hdr = (f"(* {name}.  Release table without expiry; the DU may drop a context on its own and reuse its DU id.  "
               f"{DESC[name]}\n   Output of gen_du_drop_two_ctx.py; scenario, adversary and queries Q0-Q3, Q5 as in "
               "../proverif/handover_settlement/gen.py. *)\n")
        hdr += G.COMMON + "free cuid2: bitstring.\n" + EXTRA_EVENTS
        hdr += "\n".join(f"const {k}: bitstring." for k in sorted(g.consts)) + "\n\n"
        hdr += G.QUERIES_BASE
        hdr += "query event(DuAlloc(du1)) && event(Settled(C2, P2)) ==> false.\n"
        hdr += EXTRA_QUERIES
        txt = hdr + "\nprocess\n(\n" + cu + "\n)\n|\n(\n" + du + "\n)\n"
        with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
            f.write(txt)
        print(f"{name}.pv  {txt.count(chr(10))} lines")


if __name__ == "__main__":
    main()
