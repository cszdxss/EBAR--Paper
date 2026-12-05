#!/usr/bin/env python3
"""Write the holders<N>_* models: unbounded UE contexts and associations, each CU UE id u held by up to N
successive UE contexts of one CU id slot.

  rule 'rb'   wait_on_key: holder j+1 gets u once holder j is retired; holder j sends its Release Command
              for (e, u, d_j) only after the entry of every earlier holder with the same DU id has closed.
  rule 'rbq'  cu_id_after_complete: holder j+1 gets u only after holder j's Complete is accepted.
  rule 'none' control: holder j+1 gets u once holder j is retired, no wait.
The DU UE ids are chosen by the adversary; the DU reuses an id only after releasing its earlier holder.
Queries as in unbounded_fresh_cu_id.pv, plus the settlement of the last holder.  A name ending in
_no_precise_actions turns preciseActions off.
Usage: python3 -I gen_rules_holders.py [-o DIR] [NAME | NAME:N:rule ...]
       (default: every model of VAR, next to this script)
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))


def holder(j, n, rule):
    """Text of holder j (1-based) and everything after it in the CU slot."""
    t = f"""  new C{j}: bitstring; new P{j}: bitstring;
  event CuAlloc(e, u, C{j});
  new ma{j}: bitstring;
  out(c, (setupreq, e, u, C{j}, pos{j}, ma{j}, mac((setupreq, e, u, C{j}, pos{j}, ma{j}), k)));
  in(c, (=setupresp, =e, =u, d{j}: bitstring, g{j}: bitstring, na{j}: bitstring, ta{j}: bitstring));
  if ta{j} = mac((setupresp, e, u, d{j}, g{j}, na{j}), k) then
  event CuAccept(na{j}, C{j});
  event Dispatched(C{j}, P{j});
"""
    rest = f"""  event Commanded(C{j}, P{j}, e, u, d{j});
  new mb{j}: bitstring;
  out(c, (relcmd, e, u, d{j}, mb{j}, mac((relcmd, e, u, d{j}, mb{j}), k)));
  event Retired(C{j});
"""
    entry = f"""  in(c, (=relcmpl, =e, =u, =d{j}, h{j}: bitstring, nb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmpl, e, u, d{j}, h{j}, nb{j}), k) then
  event CuAccept(nb{j}, C{j});
  event Settled(C{j}, P{j});
  event SettledOn(C{j}, P{j}, h{j});
  out(closed{j}, ok)"""
    nxt = holder(j + 1, n, rule) if j < n else "  0\n"
    if rule == 'rbq':
        rest += entry + ";\n" + nxt
    else:
        rest += "  (\n(\n" + entry + "\n)\n|\n(\n" + nxt + ")\n)\n"
    if rule == 'rb':
        # wait for the entries of earlier holders with the same DU UE id
        for i in range(j - 1, 0, -1):
            rest = (f"  if d{j} = d{i} then\n  (\n  in(closed{i}, x{j}_{i}: bitstring);\n{rest}  )\n"
                    f"  else\n  (\n{rest}  )\n")
    return t + rest


def du_inst(j, n):
    first = (f"  in(c, (=setupreq, =e, u: bitstring, g1: bitstring, =pos1, ma1: bitstring, ta1: bitstring));\n"
             f"  if ta1 = mac((setupreq, e, u, g1, pos1, ma1), k) then\n") if j == 1 else (
             f"  in(c, (=setupreq, =e, =u, g{j}: bitstring, =pos{j}, ma{j}: bitstring, ta{j}: bitstring));\n"
             f"  if ta{j} = mac((setupreq, e, u, g{j}, pos{j}, ma{j}), k) then\n")
    t = first + f"""  new I{j}: bitstring;
  event DuAccept(ma{j}, I{j});
  in(c, d{j}: bitstring);
"""
    rest = f"""  event DuAlloc(e, d{j}, I{j}, g{j});
  (
  (
  new na{j}: bitstring;
  out(c, (setupresp, e, u, d{j}, g{j}, na{j}, mac((setupresp, e, u, d{j}, g{j}, na{j}), k)));
  in(c, (=relcmd, =e, =u, =d{j}, mb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmd, e, u, d{j}, mb{j}), k) then
  event DuAccept(mb{j}, I{j});
  event DuReleased(e, u, d{j}, g{j});
  event DuFreed(e, d{j}, I{j});
  ( out(freed{j}, ok) |
    (new nb{j}: bitstring; out(c, (relcmpl, e, u, d{j}, g{j}, nb{j}, mac((relcmpl, e, u, d{j}, g{j}, nb{j}), k)))) )
  )
  |
  (
{du_inst(j + 1, n) if j < n else '  0'}
  )
  )
"""
    for i in range(j - 1, 0, -1):
        rest = (f"  if d{j} = d{i} then\n  (\n  in(freed{i}, y{j}_{i}: bitstring);\n{rest}  )\n"
                f"  else\n  (\n{rest}  )\n")
    return t + rest


HEAD = r"""
set preciseActions = true.

type key.
fun mac(bitstring, key): bitstring.

free c: channel.
const relcmd, relcmpl, setupreq, setupresp, ok: bitstring.
"""

EVQ = r"""
event CuAlloc(bitstring, bitstring, bitstring).
event Retired(bitstring).
event Dispatched(bitstring, bitstring).
event Commanded(bitstring, bitstring, bitstring, bitstring, bitstring).
event DuAlloc(bitstring, bitstring, bitstring, bitstring).
event DuFreed(bitstring, bitstring, bitstring).
event DuReleased(bitstring, bitstring, bitstring, bitstring).
event Settled(bitstring, bitstring).
event SettledOn(bitstring, bitstring, bitstring).
event CuAccept(bitstring, bitstring).
event DuAccept(bitstring, bitstring).

restriction m, x, y: bitstring; event(CuAccept(m, x)) && event(CuAccept(m, y)) ==> x = y.
restriction m, x, y: bitstring; event(DuAccept(m, x)) && event(DuAccept(m, y)) ==> x = y.

query cc, p: bitstring; event(Settled(cc, p)).
(* reuse reached: a DU id freed by one DU context, taken by another whose holding settled *)
query e, d, x, y, cc, p: bitstring;
  event(DuFreed(e, d, x)) && event(DuAlloc(e, d, y, cc)) && event(Settled(cc, p)) ==> x = y.
(* the last holder of a CU id settles (the id was really reused N-1 times) *)
query p: bitstring; event(Settled(LASTC, p)).
query cc, p, e, u, d: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, u, d)) && inj-event(DuReleased(e, u, d, cc))).
query cc, p, e, u, d: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, u, d)) && event(DuReleased(e, u, d, cc))).
query cc, p, g: bitstring; event(SettledOn(cc, p, g)) ==> cc = g.
"""


def build(dst, name, n, rule, desc):
    t = f"(* {name}.  {desc}\n   Output of gen_rules_holders.py (N = {n} successive holders per CU UE id); see its docstring. *)\n"
    t += HEAD
    t += "const " + ", ".join(f"pos{j}" for j in range(1, n + 1)) + ": bitstring.\n"
    # the reachability query for the last holder needs a name for it: use a ghost free name
    # that the last holder carries in its Settled event instead of the fresh one
    t += EVQ.replace("event(Settled(LASTC, p))", f"event(SettledLast(p))")
    t = t.replace("event SettledOn(bitstring, bitstring, bitstring).",
                  "event SettledOn(bitstring, bitstring, bitstring).\nevent SettledLast(bitstring).")
    chans = " ".join(f"new closed{j}: channel;" for j in range(1, n + 1))
    dchans = " ".join(f"new freed{j}: channel;" for j in range(1, n + 1))
    cu = holder(1, n, rule).replace(f"  event SettledOn(C{n}, P{n}, h{n});",
                                    f"  event SettledOn(C{n}, P{n}, h{n});\n  event SettledLast(P{n});")
    t += f"\nlet CUslot(e: bitstring, k: key) =\n  {chans}\n  new u: bitstring; out(c, u);\n{cu}.\n"
    t += f"\nlet DUslot(e: bitstring, k: key) =\n  {dchans}\n{du_inst(1, n)}.\n"
    t += ("\nprocess\n  ! ( new e: bitstring; new k: key; out(c, e);\n"
          "      ( (! CUslot(e, k)) | (! DUslot(e, k)) ) )\n")
    if name.endswith('_no_precise_actions'):
        t = t.replace("set preciseActions = true.", "(* preciseActions off *)")
    with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
        f.write(t)
    print(name, t.count("\n"), "lines")


VAR = {
    'holders3_wait_on_key': (3, 'rb', "Wait on the key (association, CU id, DU id) before a Release Command; "
                                      "CU id reused after retirement."),
    'holders3_cu_id_after_retirement': (3, 'none', "Control: CU id reused after retirement, no wait."),
    'holders3_cu_id_after_retirement_no_precise_actions': (3, 'none', "Control: CU id reused after retirement, "
                                                                      "no wait; preciseActions off."),
    'holders2_cu_id_after_complete': (2, 'rbq', "A CU id is reused only after its previous holder's Complete "
                                                "was accepted."),
    'holders3_cu_id_after_complete': (3, 'rbq', "A CU id is reused only after its previous holder's Complete "
                                                "was accepted."),
    'holders3_cu_id_after_complete_no_precise_actions': (3, 'rbq', "A CU id is reused only after its previous "
                                                                   "holder's Complete was accepted; preciseActions off."),
}

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    dst = HERE
    if len(args) >= 2 and args[0] == '-o':
        dst = args[1]
        os.makedirs(dst, exist_ok=True)
        args = args[2:]
    for k in args or list(VAR):
        if k in VAR:
            build(dst, k, *VAR[k])
        else:   # NAME:N:rule
            nm, nn, rl = k.split(':')
            build(dst, nm, int(nn), rl, f"rule {rl}, N = {nn}.")
