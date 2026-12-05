#!/usr/bin/env python3
"""Write du_drop_holders3 and its two controls: the release table without expiry with N successive holders of
each DU UE id (gen_table_holders.py, rule 'noage'), and a DU that may drop a context on its own (UL_FAILURE_DROP).
dumatch 'both': a Release Command releases a context only if it names both F1AP ids, otherwise it is echoed;
dumatch 'du_only' (control): lookup by DU id; broken_echo (control): the DU may also echo the context's own
command and keep the context.  Ghost fields are read only by the queries.
Usage: python3 -I gen_du_drop_holders.py [-o DIR]
"""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__))

MODELS = {
    'du_drop_holders3':             dict(n=3, match='both'),
    'ctrl_du_drop_no_cu_id_check_holders3':        dict(n=3, match='du_only'),
    'ctrl_du_drop_no_held_check_holders3':    dict(n=3, match='both', broken=True),
}

HEAD = r"""
set preciseActions = true.

type key.
fun mac(bitstring, key): bitstring.

free c: channel.
const relcmd, relcmpl, setupreq, setupresp, ok, pick_echo, pick_drop, pick_mis, pick_broken: bitstring.

event Dispatched(bitstring, bitstring).
event Commanded(bitstring, bitstring, bitstring, bitstring, bitstring).   (* ctx, proc, epoch, cuId, duId *)
event DuAlloc(bitstring, bitstring, bitstring, bitstring).               (* epoch, duId, instance, owner *)
event DuFreed(bitstring, bitstring, bitstring).                          (* epoch, duId, instance *)
event DuReleased(bitstring, bitstring, bitstring, bitstring).            (* removed on a command: epoch, cuId, duId, owner *)
event DuDropped(bitstring, bitstring, bitstring, bitstring).             (* removed by the DU on its own *)
event DuGone(bitstring, bitstring, bitstring, bitstring).                (* removed, either way *)
event DuRemoved(bitstring, bitstring).                                   (* command's ghost, owner of the removed context *)
event DuEcho(bitstring, bitstring, bitstring, bitstring).                (* "not held": epoch, cuId, duId, command's ghost *)
event Settled(bitstring, bitstring).
event SettledOn(bitstring, bitstring, bitstring).
event SettledLast(bitstring).
event CuAccept(bitstring, bitstring).
event DuAccept(bitstring, bitstring).

restriction m, x, y: bitstring; event(CuAccept(m, x)) && event(CuAccept(m, y)) ==> x = y.
restriction m, x, y: bitstring; event(DuAccept(m, x)) && event(DuAccept(m, y)) ==> x = y.

(* reachability: false = reachable *)
query cc, p: bitstring; event(Settled(cc, p)).
query e, d, x, y, cc, p: bitstring;
  event(DuFreed(e, d, x)) && event(DuAlloc(e, d, y, cc)) && event(Settled(cc, p)) ==> x = y.
query p: bitstring; event(SettledLast(p)).
query e, u, d, cc, p: bitstring; event(DuDropped(e, u, d, cc)) && event(Settled(cc, p)) ==> false.
query e, u, d, g: bitstring; event(DuEcho(e, u, d, g)) ==> false.
(* Q1, Q2 as in the present models: settlement follows the command and a release ON THE COMMAND *)
query cc, p, e, u, d: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, u, d)) && inj-event(DuReleased(e, u, d, cc))).
query cc, p, e, u, d: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, u, d)) && event(DuReleased(e, u, d, cc))).
(* Q1g, Q2g: settlement follows the command and the removal of the commanded context, by the command or by the DU *)
query cc, p, e, u, d: bitstring;
  inj-event(Settled(cc, p)) ==> (inj-event(Commanded(cc, p, e, u, d)) && inj-event(DuGone(e, u, d, cc))).
query cc, p, e, u, d: bitstring;
  event(Settled(cc, p)) ==> (event(Commanded(cc, p, e, u, d)) && event(DuGone(e, u, d, cc))).
(* Q3: the Complete that settles c's holding answers c's own command (for a removed context: was sent for c's context) *)
query cc, p, g: bitstring; event(SettledOn(cc, p, g)) ==> cc = g.
(* QR: a command removes only the context it was sent for *)
query gc, g: bitstring; event(DuRemoved(gc, g)) ==> gc = g.
(* QE: the DU answers "not held" to c's command only after c's context is gone *)
query e, u, d, g: bitstring; event(DuEcho(e, u, d, g)) ==> event(DuGone(e, u, d, g)).
"""


def holder(j, n):
    last = f"\n  event SettledLast(P{j});" if j == n else ""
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
  out(c, (relcmd, e, u{j}, d{j}, C{j}, mb{j}, mac((relcmd, e, u{j}, d{j}, C{j}, mb{j}), k)));
  in(c, (=relcmpl, =e, uc{j}: bitstring, =d{j}, h{j}: bitstring, nb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmpl, e, uc{j}, d{j}, h{j}, nb{j}), k) then
  event CuAccept(nb{j}, C{j});
  event Settled(C{j}, P{j});
  event SettledOn(C{j}, P{j}, h{j});{last}
  (! out(free{j}, ok))
)"""
    return t


def then(tag, first, rest):
    """first; rest, without copying rest into each branch of first: first ends with out(k_tag, ok)"""
    return f"""  new k{tag}: channel;
  (
  (
{first}  )
  |
  (
  in(k{tag}, w{tag}: bitstring);
{rest}  )
  )
"""


def echo(tag, guard=None):
    """one optional answer "not held" for a command naming d; ends by signalling k<tag>.
    guard: the CU id the command must differ from (a command for another context while one is live)"""
    g = f"  if ue{tag} <> {guard} then\n" if guard else ""
    return f"""  in(c, x{tag}: bitstring);
  if x{tag} = pick_{'mis' if guard else 'echo'} then
  (
  in(c, (=relcmd, =e, ue{tag}: bitstring, =d, ge{tag}: bitstring, me{tag}: bitstring, te{tag}: bitstring));
  if te{tag} = mac((relcmd, e, ue{tag}, d, ge{tag}, me{tag}), k) then
{g}  new J{tag}: bitstring;
  event DuAccept(me{tag}, J{tag});
  event DuEcho(e, ue{tag}, d, ge{tag});
  new ne{tag}: bitstring;
  out(c, (relcmpl, e, ue{tag}, d, ge{tag}, ne{tag}, mac((relcmpl, e, ue{tag}, d, ge{tag}, ne{tag}), k)));
  out(k{tag}, ok)
  )
  else out(k{tag}, ok)
"""


def du_inst(j, n, cfg):
    tagpat = "tag: bitstring" if j == 1 else "=tag"
    nxt = du_inst(j + 1, n, cfg) if j < n else "  0\n"
    gap = then(f"g{j}", echo(f"g{j}"), nxt)          # the gap: d unknown at the DU
    cupat = f"=u{j}" if cfg['match'] == 'both' else f"uc{j}: bitstring"
    cuv = f"u{j}" if cfg['match'] == 'both' else f"uc{j}"
    gone = f"""  in(c, y{j}: bitstring);
  if y{j} = pick_drop then
  (
  event DuDropped(e, u{j}, d, g{j});
  event DuGone(e, u{j}, d, g{j});
  event DuFreed(e, d, I{j});
  out(kr{j}, ok)
  )
  else
  (
  in(c, (=relcmd, =e, {cupat}, =d, gc{j}: bitstring, mb{j}: bitstring, tb{j}: bitstring));
  if tb{j} = mac((relcmd, e, {cuv}, d, gc{j}, mb{j}), k) then
  event DuAccept(mb{j}, I{j});
  event DuReleased(e, u{j}, d, g{j});
  event DuGone(e, u{j}, d, g{j});
  event DuRemoved(gc{j}, g{j});
  event DuFreed(e, d, I{j});
  new nb{j}: bitstring;
  out(c, (relcmpl, e, u{j}, d, g{j}, nb{j}, mac((relcmpl, e, u{j}, d, g{j}, nb{j}), k)));
  out(kr{j}, ok)
  )
"""
    live = then(f"r{j}", gone, gap)
    if cfg.get('broken'):
        # control: the DU answers the context's own command "not held" and keeps the context
        broken = f"""  in(c, z{j}: bitstring);
  if z{j} = pick_broken then
  (
  in(c, (=relcmd, =e, =u{j}, =d, gk{j}: bitstring, mk{j}: bitstring, tk{j}: bitstring));
  if tk{j} = mac((relcmd, e, u{j}, d, gk{j}, mk{j}), k) then
  new K{j}: bitstring;
  event DuAccept(mk{j}, K{j});
  event DuEcho(e, u{j}, d, gk{j});
  new nk{j}: bitstring;
  out(c, (relcmpl, e, u{j}, d, gk{j}, nk{j}, mac((relcmpl, e, u{j}, d, gk{j}, nk{j}), k)));
  out(kb{j}, ok)
  )
  else out(kb{j}, ok)
"""
        live = then(f"b{j}", broken, live)
    if cfg['match'] == 'both':
        live = then(f"m{j}", echo(f"m{j}", guard=f"u{j}"), live)   # a command for another CU id while live
    t = f"""  in(c, (=setupreq, =e, u{j}: bitstring, g{j}: bitstring, {tagpat}, =pos{j}, ma{j}: bitstring, ta{j}: bitstring));
  if ta{j} = mac((setupreq, e, u{j}, g{j}, tag, pos{j}, ma{j}), k) then
  new I{j}: bitstring;
  event DuAccept(ma{j}, I{j});
  event DuAlloc(e, d, I{j}, g{j});
  new na{j}: bitstring;
  out(c, (setupresp, e, u{j}, d, g{j}, na{j}, mac((setupresp, e, u{j}, d, g{j}, na{j}), k)));
{live}"""
    return t


def build(dst, name, cfg):
    n = cfg['n']
    desc = {'both': "DU matches a command by both F1AP ids", 'du_only': "control: DU matches by its DU id only"}[cfg['match']]
    if cfg.get('broken'):
        desc = "control: DU may answer a held context's own command 'not held'"
    t = (f"(* {name}.  Release table without expiry, N = {n} successive holders per DU UE id, unbounded "
         f"associations and DU ids, per-UE order only;\n   DU may drop a context on its own and reuse its DU id; {desc}.\n"
         "   Output of gen_du_drop_holders.py; see its docstring. *)\n")
    t += HEAD
    t += "const " + ", ".join(f"pos{j}" for j in range(1, n + 1)) + ": bitstring.\n"
    frees = " ".join(f"new free{j}: channel;" for j in range(1, n + 1))
    t += f"\nlet CUslot(e: bitstring, k: key) =\n  {frees}\n  new tag: bitstring; out(c, tag);\n"
    t += "\n|\n".join(holder(j, n) for j in range(1, n + 1)) + ".\n"
    t += f"\nlet DUslot(e: bitstring, k: key) =\n  new d: bitstring; out(c, d);\n{du_inst(1, n, cfg)}.\n"
    t += ("\nprocess\n  ! ( new e: bitstring; new k: key; out(c, e);\n"
          "      ( (! CUslot(e, k)) | (! DUslot(e, k)) ) )\n")
    with open(os.path.join(dst, name + ".pv"), "w", newline="\n") as f:
        f.write(t)
    print(name, t.count("\n"), "lines")


if __name__ == "__main__":
    args = sys.argv[1:]
    dst = HERE
    if len(args) >= 2 and args[0] == '-o':
        dst = args[1]; os.makedirs(dst, exist_ok=True); args = args[2:]
    for nm, cfg in MODELS.items():
        if not args or nm in args:
            build(dst, nm, cfg)
