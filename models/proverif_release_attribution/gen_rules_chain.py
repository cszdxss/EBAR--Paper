#!/usr/bin/env python3
"""Write unbounded_chain_cu_id_after_complete and its control unbounded_chain_cu_id_after_retirement.

Successive holders of an identifier are chained by tokens on private channels; each token carries a fresh
nonce and a restriction lets it be taken at most once.  The CU id token comes back on the holder's accepted
Complete (in the control: when its Release Command is sent, with DU ids chained the same way at the DU).
Usage: python3 -I gen_rules_chain.py [-o DIR]     (default: the directory of this script)
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))

AFTER_COMPLETE = 'unbounded_chain_cu_id_after_complete'
AFTER_RETIREMENT = 'unbounded_chain_cu_id_after_retirement'

HEAD = r"""
set preciseActions = true.

type key.
fun mac(bitstring, key): bitstring.

free c: channel.
free cutok, keytok, dutok: channel [private].   (* identifier tokens, see the header *)
const relcmd, relcmpl, setupreq, setupresp: bitstring.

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
event Take(bitstring, bitstring).                 (* token nonce, taker *)
event InitCu(bitstring, bitstring, bitstring).    (* epoch, cuId, first token *)
event InitKey(bitstring, bitstring, bitstring, bitstring).
event InitDu(bitstring, bitstring, bitstring).

restriction n, x, y: bitstring; event(CuAccept(n, x)) && event(CuAccept(n, y)) ==> x = y.
restriction n, x, y: bitstring; event(DuAccept(n, x)) && event(DuAccept(n, y)) ==> x = y.
restriction t, x, y: bitstring; event(Take(t, x)) && event(Take(t, y)) ==> x = y.
restriction e, u, t, t': bitstring; event(InitCu(e, u, t)) && event(InitCu(e, u, t')) ==> t = t'.
restriction e, u, d, t, t': bitstring; event(InitKey(e, u, d, t)) && event(InitKey(e, u, d, t')) ==> t = t'.
restriction e, d, t, t': bitstring; event(InitDu(e, d, t)) && event(InitDu(e, d, t')) ==> t = t'.

query cc, p: bitstring; event(Settled(cc, p)).
query e, d, x, y, cc, p: bitstring;
  event(DuFreed(e, d, x)) && event(DuAlloc(e, d, y, cc)) && event(Settled(cc, p)) ==> x = y.
query e, u, x, y, p: bitstring;
  event(CuAlloc(e, u, x)) && event(CuAlloc(e, u, y)) && event(Settled(y, p)) ==> x = y.
query cc, p, e, u, d: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, u, d)) && inj-event(DuReleased(e, u, d, cc))).
query cc, p, e, u, d: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, u, d)) && event(DuReleased(e, u, d, cc))).
query cc, p, g: bitstring; event(SettledOn(cc, p, g)) ==> cc = g.
"""


def cu(variant):
    ret_at_retire = variant == AFTER_RETIREMENT
    s = r"""
let CUholder(e: bitstring, k: key) =
  in(cutok, (=e, u: bitstring, t: bitstring));
  new C: bitstring; new P: bitstring;
  event Take(t, C);
  event CuAlloc(e, u, C);
  new m1: bitstring;
  out(c, (setupreq, e, u, C, m1, mac((setupreq, e, u, C, m1), k)));
  in(c, (=setupresp, =e, =u, d: bitstring, g: bitstring, n1: bitstring, t1: bitstring));
  if t1 = mac((setupresp, e, u, d, g, n1), k) then
  event CuAccept(n1, C);
  event Dispatched(C, P);
"""
    s += r"""  event Commanded(C, P, e, u, d);
  new m2: bitstring;
  out(c, (relcmd, e, u, d, m2, mac((relcmd, e, u, d, m2), k)));
  event Retired(C);
"""
    if ret_at_retire:
        s += "  ( (new t2: bitstring; out(cutok, (e, u, t2))) |\n  (\n"
    s += r"""  in(c, (=relcmpl, =e, =u, =d, g2: bitstring, n2: bitstring, t3: bitstring));
  if t3 = mac((relcmpl, e, u, d, g2, n2), k) then
  event CuAccept(n2, C);
  event Settled(C, P);
  event SettledOn(C, P, g2)"""
    if ret_at_retire:
        s += "\n  ) )."
    else:
        s += ";\n  new t2: bitstring; out(cutok, (e, u, t2))."
    return s + "\n"


def du(variant):
    chained = variant == AFTER_RETIREMENT
    s = r"""
let DUctx(e: bitstring, k: key) =
  in(c, (=setupreq, =e, u: bitstring, g: bitstring, m1: bitstring, t1: bitstring));
  if t1 = mac((setupreq, e, u, g, m1), k) then
  new I: bitstring;
  event DuAccept(m1, I);
"""
    if chained:
        s += r"""  in(dutok, (=e, d: bitstring, dt: bitstring));
  event Take(dt, I);
"""
    else:
        s += "  in(c, d: bitstring);\n"
    s += r"""  event DuAlloc(e, d, I, g);
  new n1: bitstring;
  out(c, (setupresp, e, u, d, g, n1, mac((setupresp, e, u, d, g, n1), k)));
  in(c, (=relcmd, =e, =u, =d, m2: bitstring, t2: bitstring));
  if t2 = mac((relcmd, e, u, d, m2), k) then
  event DuAccept(m2, I);
  event DuReleased(e, u, d, g);
  event DuFreed(e, d, I);
"""
    if chained:
        s += "  (new dt2: bitstring; out(dutok, (e, d, dt2))) |\n"
    s += "  (new n2: bitstring; out(c, (relcmpl, e, u, d, g, n2, mac((relcmpl, e, u, d, g, n2), k)))).\n"
    return s


def proc(variant):
    chained = variant == AFTER_RETIREMENT
    s = "\nprocess\n  ! ( new e: bitstring; new k: key; out(c, e);\n"
    s += "      (! in(c, u: bitstring); new t: bitstring; event InitCu(e, u, t); out(cutok, (e, u, t)))\n"
    if chained:
        s += "    | (! in(c, d: bitstring); new t: bitstring; event InitDu(e, d, t); out(dutok, (e, d, t)))\n"
    s += "    | (! CUholder(e, k)) | (! DUctx(e, k)) )\n"
    return s


DESC = {
    AFTER_COMPLETE: "A CU UE id goes to the next UE context only after the Release "
                    "Complete of its previous holder has been accepted.  DU ids adversary-chosen.",
    AFTER_RETIREMENT: "Control: the CU UE id goes to the next UE context once the previous "
                      "holder is retired (its Release Command sent); DU ids reused only after the DU released "
                      "the previous holder.",
}

if __name__ == "__main__":
    dst = HERE
    if len(sys.argv) >= 3 and sys.argv[1] == '-o':
        dst = sys.argv[2]
        os.makedirs(dst, exist_ok=True)
    for v in DESC:
        txt = ("(* " + v + ".  " + DESC[v] + "\n   Output of gen_rules_chain.py; see its docstring for the token "
               "encoding.  Otherwise as unbounded_fresh_cu_id.pv: unbounded associations and UE contexts, no order\n"
               "   across UE contexts, integrity and replay protection, same queries. *)\n")
        txt += HEAD + cu(v) + du(v) + proc(v)
        with open(os.path.join(dst, v + ".pv"), "w", newline="\n") as f:
            f.write(txt)
        print(v)
