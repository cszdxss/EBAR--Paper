#!/usr/bin/env python3
"""Write the table_*holders* models: the CU's release table (nr_ebar_release_state.h) with N successive
holders of each DU UE id d, unbounded associations and DU ids.

Rules: noage (without expiry; holder j sends its Release Command only after the entries of holders
1..j-1 have closed), orphan (an outstanding entry may expire and never match), resend (an outstanding
entry may send its command once more), resend_ord (resend, each UE's Completes in order, see ordered()).
The DU's echo for an unknown DU id is modelled once in each gap between two holders and after the last.
Usage: python3 -I gen_table_holders.py [-o DIR] [NAME | NAME:N:rule ...]
       (default: every model of MODELS, next to this script)
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))

MODELS = {
    'table_holders3':                        (3, 'noage'),
    'table_holders4':                        (4, 'noage'),
    'table_expiry_replaced_holders3':        (3, 'orphan'),
    'table_expiry_resent_holders2':          (2, 'resend'),
    'table_expiry_resent_holders2_ue_order': (2, 'resend_ord'),
    'table_expiry_resent_holders3':          (3, 'resend'),
}

RULE_TEXT = {
    'noage': "without expiry",
    'orphan': "with expiry, an expired entry replaced",
    'resend': "with expiry, an expired command sent again",
}

HEAD = r"""
set preciseActions = true.

type key.
fun mac(bitstring, key): bitstring.

free c: channel.
const relcmd, relcmpl, setupreq, setupresp, ok, nobody, pick_echo, pick_age: bitstring.

event Dispatched(bitstring, bitstring).
event Commanded(bitstring, bitstring, bitstring, bitstring, bitstring).
event DuAlloc(bitstring, bitstring, bitstring, bitstring).
event DuFreed(bitstring, bitstring, bitstring).
event DuReleased(bitstring, bitstring, bitstring, bitstring).
event Settled(bitstring, bitstring).
event SettledOn(bitstring, bitstring, bitstring).
event SettledLast(bitstring).
event CuAccept(bitstring, bitstring).
event DuAccept(bitstring, bitstring).

restriction m, x, y: bitstring; event(CuAccept(m, x)) && event(CuAccept(m, y)) ==> x = y.
restriction m, x, y: bitstring; event(DuAccept(m, x)) && event(DuAccept(m, y)) ==> x = y.

query cc, p: bitstring; event(Settled(cc, p)).
query e, d, x, y, cc, p: bitstring;
  event(DuFreed(e, d, x)) && event(DuAlloc(e, d, y, cc)) && event(Settled(cc, p)) ==> x = y.
query p: bitstring; event(SettledLast(p)).
query cc, p, e, u, d: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, u, d)) && inj-event(DuReleased(e, u, d, cc))).
query cc, p, e, u, d: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, u, d)) && event(DuReleased(e, u, d, cc))).
query cc, p, g: bitstring; event(SettledOn(cc, p, g)) ==> cc = g.
"""


def holder(j, n, rule):
    t = f"""(
  new u{j}: bitstring; out(c, u{j});
  new C{j}: bitstring; new P{j}: bitstring;
  new ma{j}: bitstring;
  out(c, (setupreq, e, u{j}, C{j}, tag, pos{j}, ma{j}, mac((setupreq, e, u{j}, C{j}, tag, pos{j}, ma{j}), k)));
  in(c, (=setupresp, =e, =u{j}, d{j}: bitstring, g{j}: bitstring, na{j}: bitstring, ta{j}: bitstring));
  if ta{j} = mac((setupresp, e, u{j}, d{j}, g{j}, na{j}), k) then
  event CuAccept(na{j}, C{j});
  event Dispatched(C{j}, P{j});
"""
    for i in range(1, j):   # wait until no command for (e, d) is outstanding
        t += f"  in(free{i}, w{j}_{i}: bitstring);\n"
    t += f"""  event Commanded(C{j}, P{j}, e, u{j}, d{j});
  new mb{j}: bitstring;
  out(c, (relcmd, e, u{j}, d{j}, mb{j}, mac((relcmd, e, u{j}, d{j}, mb{j}), k)));
"""
    last = f"\n  event SettledLast(P{j});" if j == n else ""
    wait = f"""  in(c, (=relcmpl, =e, uc{j}: bitstring, =d{j}, h{j}: bitstring, nb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmpl, e, uc{j}, d{j}, h{j}, nb{j}), k) then
  event CuAccept(nb{j}, C{j});
  event Settled(C{j}, P{j});
  event SettledOn(C{j}, P{j}, h{j});{last}
  (! out(free{j}, ok))   (* the signal can be read by every later holder *)"""
    if rule == 'noage':
        t += wait
    elif rule == 'orphan':
        t += f"  in(c, s{j}: bitstring);\n  if s{j} = pick_age then (! out(free{j}, ok))   (* expired: orphaned *)\n  else\n  (\n{wait}\n  )"
    elif rule == 'resend':
        t += (f"  in(c, s{j}: bitstring);\n  if s{j} = pick_age then\n  (\n  new mr{j}: bitstring;\n"
              f"  out(c, (relcmd, e, u{j}, d{j}, mr{j}, mac((relcmd, e, u{j}, d{j}, mr{j}), k)));\n{wait}\n  )\n"
              f"  else\n  (\n{wait}\n  )")
    return t + "\n)"


def gap(j, rest):
    """optional echo for a command naming d while d is unknown at the DU"""
    return f"""  in(c, x{j}: bitstring);
  if x{j} = pick_echo then
  (
  in(c, (=relcmd, =e, ue{j}: bitstring, =d, me{j}: bitstring, te{j}: bitstring));
  if te{j} = mac((relcmd, e, ue{j}, d, me{j}), k) then
  new J{j}: bitstring;
  event DuAccept(me{j}, J{j});
  new ne{j}: bitstring;
  out(c, (relcmpl, e, ue{j}, d, nobody, ne{j}, mac((relcmpl, e, ue{j}, d, nobody, ne{j}), k)));
{rest}
  )
  else
  (
{rest}
  )
"""


def du_inst(j, n):
    tagpat = "tag: bitstring" if j == 1 else "=tag"
    rest = du_inst(j + 1, n) if j < n else "  0\n"
    t = f"""  in(c, (=setupreq, =e, u{j}: bitstring, g{j}: bitstring, {tagpat}, =pos{j}, ma{j}: bitstring, ta{j}: bitstring));
  if ta{j} = mac((setupreq, e, u{j}, g{j}, tag, pos{j}, ma{j}), k) then
  new I{j}: bitstring;
  event DuAccept(ma{j}, I{j});
  event DuAlloc(e, d, I{j}, g{j});
  new na{j}: bitstring;
  out(c, (setupresp, e, u{j}, d, g{j}, na{j}, mac((setupresp, e, u{j}, d, g{j}, na{j}), k)));
  in(c, (=relcmd, =e, uc{j}: bitstring, =d, mb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmd, e, uc{j}, d, mb{j}), k) then
  event DuAccept(mb{j}, I{j});
  event DuReleased(e, u{j}, d, g{j});
  event DuFreed(e, d, I{j});
  new nb{j}: bitstring;
  out(c, (relcmpl, e, u{j}, d, g{j}, nb{j}, mac((relcmpl, e, u{j}, d, g{j}, nb{j}), k)));
"""
    return t + gap(j, rest)


def build(dst, name, n, rule):
    t = (f"(* {name}.  Release table {RULE_TEXT[rule]}, N = {n} successive holders per DU UE id, unbounded "
         "associations and DU ids, per-UE order only.\n   Output of gen_table_holders.py; see its docstring. *)\n")
    t += HEAD
    t += "const " + ", ".join(f"pos{j}" for j in range(1, n + 1)) + ": bitstring.\n"
    frees = " ".join(f"new free{j}: channel;" for j in range(1, n + 1))
    t += f"\nlet CUslot(e: bitstring, k: key) =\n  {frees}\n  new tag: bitstring; out(c, tag);\n"
    t += "\n|\n".join(holder(j, n, rule) for j in range(1, n + 1)) + ".\n"
    t += f"\nlet DUslot(e: bitstring, k: key) =\n  new d: bitstring; out(c, d);\n{du_inst(1, n)}.\n"
    t += ("\nprocess\n  ! ( new e: bitstring; new k: key; out(c, e);\n"
          "      ( (! CUslot(e, k)) | (! DUslot(e, k)) ) )\n")
    with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
        f.write(t)
    print(name, t.count("\n"), "lines")


def ordered(dst, name, n):
    """resend with each UE's Completes in order: a ghost stream id and index (one: the DU context's
    Complete; two: the echo for a second command); index two of stream s is taken only after index one."""
    build(dst, name, n, 'resend')
    p = os.path.join(dst, name + ".pv")
    with open(p, newline="") as f:
        t = f.read()
    for j in range(1, n + 1):
        for m in (f"mb{j}", f"mr{j}"):
            t = t.replace(f"(relcmd, e, u{j}, d{j}, {m}, mac((relcmd, e, u{j}, d{j}, {m}), k))",
                          f"(relcmd, e, u{j}, d{j}, pos{j}, {m}, mac((relcmd, e, u{j}, d{j}, pos{j}, {m}), k))")
        t = t.replace(f"in(c, (=relcmd, =e, uc{j}: bitstring, =d, mb{j}: bitstring, tb{j}: bitstring));\n"
                      f"  if tb{j} = mac((relcmd, e, uc{j}, d, mb{j}), k) then",
                      f"in(c, (=relcmd, =e, uc{j}: bitstring, =d, sc{j}: bitstring, mb{j}: bitstring, tb{j}: bitstring));\n"
                      f"  if tb{j} = mac((relcmd, e, uc{j}, d, sc{j}, mb{j}), k) then")
        t = t.replace(f"out(c, (relcmpl, e, u{j}, d, g{j}, nb{j}, mac((relcmpl, e, u{j}, d, g{j}, nb{j}), k)));",
                      f"out(c, (relcmpl, e, u{j}, d, g{j}, pos{j}, one, nb{j}, mac((relcmpl, e, u{j}, d, g{j}, pos{j}, one, nb{j}), k)));")
        t = t.replace(f"in(c, (=relcmd, =e, ue{j}: bitstring, =d, me{j}: bitstring, te{j}: bitstring));\n"
                      f"  if te{j} = mac((relcmd, e, ue{j}, d, me{j}), k) then",
                      f"in(c, (=relcmd, =e, ue{j}: bitstring, =d, se{j}: bitstring, me{j}: bitstring, te{j}: bitstring));\n"
                      f"  if te{j} = mac((relcmd, e, ue{j}, d, se{j}, me{j}), k) then")
        t = t.replace(f"out(c, (relcmpl, e, ue{j}, d, nobody, ne{j}, mac((relcmpl, e, ue{j}, d, nobody, ne{j}), k)));",
                      f"out(c, (relcmpl, e, ue{j}, d, nobody, se{j}, two, ne{j}, mac((relcmpl, e, ue{j}, d, nobody, se{j}, two, ne{j}), k)));")
        last = f"\n  event SettledLast(P{j});" if j == n else ""
        oldw = (f"  in(c, (=relcmpl, =e, uc{j}: bitstring, =d{j}, h{j}: bitstring, nb{j}: bitstring, tb{j}: bitstring));\n"
                f"  if tb{j} = mac((relcmpl, e, uc{j}, d{j}, h{j}, nb{j}), k) then\n"
                f"  event CuAccept(nb{j}, C{j});\n  event Settled(C{j}, P{j});\n  event SettledOn(C{j}, P{j}, h{j});{last}\n"
                f"  (! out(free{j}, ok))   (* the signal can be read by every later holder *)")
        assert t.count(oldw) == 2, (name, j, t.count(oldw))
        acc = (f"  event CuAccept(nb{j}, C{j});\n  event Settled(C{j}, P{j});\n  event SettledOn(C{j}, P{j}, h{j});{last}\n"
               f"  (! out(free{j}, ok))")
        gate_out = " else ".join(f"if sc{j} = pos{s} then (! out(gate{s}, ok))" for s in range(1, n + 1)) + " else 0"
        gate_in = " else ".join(f"if sc{j} = pos{s} then (in(gate{s}, z{j}: bitstring);\n{acc})" for s in range(1, n + 1)) + " else 0"
        neww = (f"  in(c, (=relcmpl, =e, uc{j}: bitstring, =d{j}, h{j}: bitstring, sc{j}: bitstring, kc{j}: bitstring, nb{j}: bitstring, tb{j}: bitstring));\n"
                f"  if tb{j} = mac((relcmpl, e, uc{j}, d{j}, h{j}, sc{j}, kc{j}, nb{j}), k) then\n"
                f"  if kc{j} = two then\n  (\n  {gate_in}\n  )\n  else\n  (\n{acc[:-len(f'  (! out(free{j}, ok))')]}  ((! out(free{j}, ok)) | ({gate_out}))\n  )")
        t = t.replace(oldw, neww)
    t = t.replace("const relcmd,", "const one, two,\n      relcmd,")
    t = t.replace("new tag: bitstring; out(c, tag);",
                  " ".join(f"new gate{s}: channel;" for s in range(1, n + 1)) + "\n  new tag: bitstring; out(c, tag);")
    t = t.replace("per-UE order only.", "per-UE order of each UE's Completes enforced (ghost stream index, "
                  "see ordered() in the generator).")
    with open(p, "w", newline="\n") as f:
        f.write(t)
    print(name, "ordered")


def make(dst, name, n, rule):
    if rule == 'resend_ord':
        ordered(dst, name, n)
    else:
        build(dst, name, n, rule)


if __name__ == "__main__":
    args = sys.argv[1:]
    dst = HERE
    if len(args) >= 2 and args[0] == '-o':
        dst = args[1]
        os.makedirs(dst, exist_ok=True)
        args = args[2:]
    for a in args or list(MODELS):
        if a in MODELS:
            make(dst, a, *MODELS[a])
        else:
            nm, nn, rl = a.split(':')
            make(dst, nm, int(nn), rl)
