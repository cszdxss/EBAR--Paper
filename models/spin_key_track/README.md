# SPIN model of the key track of a failed refresh

`keytrack.pml` has one UE, one CU and one accepted refresh with next-hop key NH_x. It asks what happens to the keys
when the refresh fails and the CU then retires the UE context, retries, or accepts an RRC re-establishment.

## What is modelled

- Keys are labels: `K_OLD` (in use before the refresh, derivable by the previous source), `K_NEW` (derived from
  NH_x), `K_HOR` (derived horizontally from `K_OLD` at a re-establishment, still derivable by the previous source),
  `K_FRESH` (key of a new AS context set up through the AMF).
- CU: authorizes, derives once and sends the command. On the confirmation it takes `K_NEW` into use; at the deadline
  it marks the key track SPENT. With `RETIRE=1` it then releases the context. `retire` (`LISTEN=0`) is the rule of
  the implementation; `LISTEN=1` adds a window in which a late confirmation is still accepted. With `RETIRE=0` the
  failure is only recorded.
- UE: applies the command and sends the Complete, or reverts to `K_OLD` at timer expiry and requests
  re-establishment. A released UE returns later on a new context.
- The command, the confirmation and the release may each be lost.
- Three controls: `RETRY` (re-arm a failed execution and send the command again), `REESTH` (accept an RRC
  re-establishment for the failed context with a horizontal derivation), `REESTV` (the same with a vertical
  derivation from NH_x).

## Properties

Safety assertions in the monitor process (lines 121–125 of `keytrack.pml`):

- `K1`: NH_x enters at most one derivation (line 121).
- `K1c`: neither side starts a second execution under `K_NEW` (line 122).
- `K2`: nothing is derived for an execution whose key track is SPENT (line 123).
- `K4`: the CU uses `K_NEW` only if the UE derived it (line 124).
- `K3s`: a released or new context holds no key the previous source can derive (line 125).

Liveness, `ltl k3`: after a failure the CU eventually stops using a key the previous source can derive.

## Running

```
SPIN=/path/to/spin bash run_keytrack.sh [work dir]
```

Safety rows run `pan -E -i` built with `-DSAFETY -DNOCLAIM`; liveness rows run `pan -E -a -f -N k3` (acceptance
cycles under weak fairness). The script writes `RESULTS.txt` and `trails/<row>.<mode>.trail.txt` (counterexample
steps as `process line: statement`) into this directory and replaces the stored files, so run a copy of the
directory to keep them. All 16 rows take a few seconds.

## Results

From `RESULTS.txt`. Trail lengths are steps of the stored counterexample; "line" is the line of the violated
assertion.

| Row | Switches | Safety (K1, K1c, K2, K4, K3s) | Liveness `k3` |
|---|---|---|---|
| `baseline` | `RETIRE=0` | violated, line 123 (K2), 33 steps; 24 states | violated, acceptance cycle, 15 steps; 5 states |
| `retire` | `RETIRE=1 LISTEN=0` | holds; 94 states | holds; 111 states |
| `listen_retire` | `RETIRE=1 LISTEN=1` | holds; 106 states | holds; 133 states |
| `baseline_retry` | `RETIRE=0 RETRY=1` | violated, line 123 (K2), 27 steps; 16 states | violated, line 121 (K1), 24 steps; 5 states |
| `retire_reestH` | `RETIRE=1 LISTEN=0 REESTH=1` | violated, line 123 (K2), 33 steps; 73 states | violated, line 123 (K2), 33 steps; 64 states |
| `retire_reestV` | `RETIRE=1 LISTEN=0 REESTV=1` | violated, line 123 (K2), 35 steps; 72 states | violated, line 121 (K1), 35 steps; 76 states |
| `listen_reestH` | `RETIRE=1 LISTEN=1 REESTH=1` | violated, line 123 (K2), 35 steps; 85 states | violated, line 123 (K2), 35 steps; 77 states |
| `baseline_reestV` | `RETIRE=0 REESTV=1` | violated, line 123 (K2), 35 steps; 22 states | violated, acceptance cycle, 15 steps; 5 states |

The assertions stay active in the liveness runs, so a liveness row can fail on an assertion before a cycle is found.

With the retirement every property holds. In `baseline` the liveness counterexample loses the command, the execution
fails and the CU keeps the old key; the safety counterexample accepts the UE's re-establishment for the failed
context and derives a key from the old one. A retry derives from NH_x a second time. Accepting a re-establishment for
the failed context derives from the old key or from NH_x again.
