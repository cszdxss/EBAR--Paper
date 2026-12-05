#!/usr/bin/env python3
"""Write the two-context models of the CU's release table (nr_ebar_release_state.h), table_*two_ctx*.

Configuration key 'age': 'noage' (without expiry), 'orphan' (expiry_replaced), 'resend' (expiry_resent);
streams 'ue' (per-UE ordering only) or 'assoc' (one ordered stream per association).  C2 receives C1's
CU id; the DU is that of gen_rules_bounded.py (lookup by DU id only, echo for an unknown id).
Usage: python3 -I gen_table_bounded.py [-o DIR] [model ...]   (default: every model, next to this script)
"""
import os
import sys
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('gen_rules_bounded', os.path.join(HERE, 'gen_rules_bounded.py'))
G2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G2)
G = G2.G


class Gen3(G2.Gen2):
    def c1_open(self, st):
        return any(e[0] == 'C1' for e in st['entries'])

    def cu_cap(self, s):
        c1s, c2s = self.stream('C1', 'A'), self.stream('C2', 'A')
        rs = 1 if self.cfg['age'] == 'resend' else 0
        cap = 0
        if s == c1s:
            cap += 1 + rs          # Complete (+ answer to the re-sent command)
        if s == c2s:
            cap += 2 + rs          # Setup Response, Complete (+ echo for C2's command)
        return cap

    def du_in_cap(self, s):
        c1s, c2s = self.stream('C1', 'A'), self.stream('C2', 'A')
        cap = 0
        if s == c1s:
            cap += 1 + (1 if self.cfg['age'] == 'resend' else 0)
        if s == c2s:
            cap += 2
        return cap

    def cu(self, st):
        opts = []
        age = self.cfg['age']
        step = st['step']
        steps = ['K1', 'X1', 'D2', 'K2']
        # the re-send is offered right after a CU step (after K1, X1, D2 or K2); deliveries stay
        # adversary-scheduled, so this only fixes where it sits among the CU's own sends
        if age == 'resend' and not st.get('resent') and st.get('stepped') and self.c1_open(st):
            st2 = dict(st); st2['resent'] = True; st2['stepped'] = False
            st2, t = self.cu_send(st2, 'C1', 'A', 'relcmd', 'du1')   # same entry, same ids
            opts.append(('resend', t + self.cu(st2)))
        if step < len(steps):
            name = steps[step]
            nxt = dict(st); nxt['step'] = step + 1; nxt['stepped'] = True
            if name == 'K1':
                st2, t = self.cmd_text(nxt, 'C1')
                opts.append(('step', t + self.cu(st2)))
            elif name == 'X1':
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
                    if age == 'orphan':
                        nx2 = dict(nxt)
                        nx2['entries'] = tuple(e for e in nxt['entries'] if e[0] != 'C1')
                        st3, t3 = self.cmd_text(nx2, 'C2')
                        body = (f"if dX = du1 then\n(\n{t3 + self.cu(st3)}\n)\nelse\n(\n{body}\n)")
                    else:   # noage, resend: the key is busy, wait for C1's Complete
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

    def h_cmpl(self, st, a, u, d, g):
        # ebar_rs_complete(): association + DU id only; at most one outstanding entry per key
        cands = [ent + (ent[3],) for ent in st['entries'] if ent[2] == a]

        def on(ms):
            if not ms:
                return self.cu(st)
            ms = [x[:5] for x in ms]
            return self.choice([(f"{e[0]}", self.settle(st, e[0], e[1], g, e)) for e in ms])
        return self.eq_tree(d, cands, on)


PREFIX = {'noage': 'table', 'orphan': 'table_expiry_replaced', 'resend': 'table_expiry_resent'}
VARIANTS = {}
for age in ('noage', 'orphan', 'resend'):
    for sm in ('ue', 'assoc'):
        VARIANTS[f"{PREFIX[age]}_two_ctx_{'per_ue_stream' if sm == 'ue' else 'one_stream'}"] = dict(
            c2du='A', streams=sm, replay=True, match='entry', req=None, age=age)

DESC = {
    'noage': "Release table without expiry: key (assoc, epoch, DU id), wait while the key is outstanding, "
             "Complete matched by DU id only.",
    'orphan': "Release table with expiry: C1's outstanding entry may expire, it then never matches, and C2's "
              "command for the same key is sent.",
    'resend': "Release table with expiry: C1's command may be sent once more under the same entry; the DU "
              "answers both.",
}


def main():
    dst, sel = G2.out_dir(sys.argv)
    for name, cfg in VARIANTS.items():
        if sel and name not in sel:
            continue
        g = Gen3(cfg)
        cu = "event Dispatched(C1, P1);\n" + g.cu(g.cu_init())
        du = g.du(g.du_init('A'))
        mode = "per-UE ordering only" if cfg['streams'] == 'ue' else "one ordered stream per association"
        hdr = (f"(* {name}.  {DESC[cfg['age']]}  F1-C: {mode}.\n   Output of gen_table_bounded.py; scenario, "
               "adversary and queries as in ../proverif/handover_settlement/gen.py. *)\n")
        hdr += G.COMMON + "free cuid2: bitstring.\n"
        hdr += "\n".join(f"const {k}: bitstring." for k in sorted(g.consts)) + "\n\n"
        hdr += G.QUERIES_BASE
        hdr += "query event(DuAlloc(du1)) && event(Settled(C2, P2)) ==> false.\n"
        txt = hdr + "\nprocess\n(\n" + cu + "\n)\n|\n(\n" + du + "\n)\n"
        with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
            f.write(txt)
        print(f"{name}.pv  {txt.count(chr(10))} lines")


if __name__ == "__main__":
    main()
