# Runs on the second RAN stack (OCUDU)

21 runs of the key change that follows an Xn handover, on a second RAN implementation. The stack: the OCUDU CU (CU-CP
and CU-UP) and DU with two cells (PCI 1 and PCI 2), a second OCUDU gNB with one cell (PCI 3) as the Xn source, the
OpenAirInterface UE and Open5GS; all radio links go over ZMQ through a cell broker. Versions, patches and build:
`src/ocudu/`. Test bed and launcher: `testbed/ocudu/`.

Under its own key rule the CU does not use the fresh {NH, NCC} of the Path Switch Request Acknowledge. With the switch
`EBAR_MC_NH_INTRA_CU=1` the patched CU keeps the pair and derives the key of the next intra-CU handover vertically
from it. CU and UE log a 4-byte identifier of each key (an HMAC of the key), never the key.

Every run starts with the UE's attach at the source gNB (PCI 3) and its Xn handover into PCI 1. One procedure follows:

| Scenario | Switch | Runs | Procedure after the Xn handover |
|---|---|---|---|
| `S2_A` | 0 | 5 | handover to PCI 2 |
| `S2_B` | 1 | 5 | key change in the serving cell (intra-cell handover in PCI 1) |
| `S2_C` | 1 | 5 | handover to PCI 2 |
| `S2_EC` | 1 | 3 | a controller outside the CU arms a key change due 30 s later; the handover to PCI 2 comes first |
| `S2_EB` | 1 | 3 | the same with due time 8 s and no handover; at the due time the controller orders the key change in the serving cell |

The controller (`testbed/ocudu/controller.sh`) reads the CU log every 0.2 s, serves one UE and counts the due time in
whole seconds. The UE sends an echo request to the UPF gateway every 20 ms.

## Files

| Path | Content |
|---|---|
| `plan.tsv` | one line per run: run id, scenario, label, switch, start and end (UTC), driver options |
| `runs/<run id>/` | `result.json` (scenario, tag, status, `stack`: version and patch size of OCUDU, the UE and Open5GS as in `src/ocudu/README.md`, switch, steps with times, outcome with the 4-byte key identifiers of CU and UE), `cu_extract.txt`, `gnbx_extract.txt`, `ue_extract.txt` (key-identifier, handover, F1 and random-access lines of the CU, the source gNB and the UE, each with its line number in the raw log), `ping_replies.txt` (echo replies), `events.txt` (the steps with their times), `run_info.txt` (switch and gains), `driver_console.txt`, and for `S2_EC` and `S2_EB` `controller.log.gz` |
| `analysis/` | `make_s2_summary.py` (entry point), `s2_summary.py` (one run) |
| `results/` | `SECOND_STACK.md` (the summary table, one column per scenario), `runs.jsonl` (one record per run; key identifiers are compared, not copied) |

Two run ids end in `r` after the label (`S2_A_x05r`, `S2_B_x04r`); the suffix means the same as on the first stack
(`testbed/oai/README.md`, Which runs count), and `plan.tsv` gives the plan's label.

## Recompute

```
cd experiments/second_stack
python3 -B analysis/make_s2_summary.py
```

This takes under a second. The script reads `plan.tsv` and `runs/*/result.json` and rewrites `results/`:
`SECOND_STACK.md` has, per scenario, the designed and observed key derivation and NCC change, the key identifiers at
CU and UE, the F1 message times and the controller's decisions; `runs.jsonl` the values per run.

To recompute the outcome of one run from its stored files, from the same directory:
`python3 ../../testbed/ocudu/collect.py --outcome runs/<run id>`.

## Re-run

Needs Linux with Docker. Build the stack as `src/ocudu/README.md` describes, put a locally generated test subscriber
into `$EBAR_S2_ROOT/subscriber.env`, set `testbed/ocudu/scripts/local.env` from `local.env.example` and run
`bash scripts/campaign.sh` in `testbed/ocudu/` (see `testbed/ocudu/README.md`). About 90 s per run, about 35 minutes
for the 21 lines of `plan.tsv`. The new runs and their `MANIFEST.jsonl` go to `$EBAR_S2_OUT`;
`python3 -B analysis/make_s2_summary.py $EBAR_S2_OUT` summarizes them.
