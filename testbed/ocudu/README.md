# Test bed of the second RAN stack (OCUDU)

The test bed of the runs in `experiments/second_stack/`. Each part runs in its own container on one host:

- the OCUDU CU (CU-CP and CU-UP) and DU with two cells, PCI 1 and PCI 2;
- a second OCUDU gNB with one cell (PCI 3) as the Xn source;
- the OpenAirInterface UE;
- the Open5GS 5GC with MongoDB. This is Open5GS v2.7.6 built from source (`src/ocudu/build/Dockerfile.core`), not the
  Open5GS 2.7.7 container images of `testbed/oai`.

All radio links run over ZMQ through a cell broker (`configs/zmq_cell_broker.py`) that sums the cells' downlink
signals with adjustable gains. A handover is ordered by changing the gains and sending a handover command; nothing
depends on measurement reports. `mc` in the names of containers (`mc-cu`, `mc-du`, ...), worktrees and switches
(`EBAR_MC_*`) marks the second stack (`src/oai/README.md`, Identifiers in code and logs).

The OCUDU patch adds the switch `EBAR_MC_NH_INTRA_CU` (`src/ocudu/README.md`). Off: the CU follows its own key rule,
does not use the fresh {NH, NCC} of the Path Switch Request Acknowledge, and the next intra-CU handover derives the
key horizontally. On: the CU keeps the pair and the next intra-CU handover derives the key vertically from it. CU and
UE both log a 4-byte identifier of the key (an HMAC of the key), so the two ends can be compared without logging the
key.

| File | Content |
|---|---|
| `testbed.sh` | `up`, `attach`, `cu`, `gnbx`, `gain`, `down` (see its header) |
| `run_s2.sh` | one scenario: bring-up, attach, the scenario's steps, down, then `collect.py` |
| `controller.sh` | the controller of `S2_EC` and `S2_EB` |
| `collect.py`, `runfiles.py` | the stored files of a run and its outcome |
| `configs/` | CU (`cu.yml`, `cu_xn.yml` with the Xn source), DU, source gNB, the broker, and the templates of the UE configuration and the Open5GS environment |
| `scripts/` | the launcher: `campaign.sh` (the lines of `experiments/second_stack/plan.tsv` in order), `run_one.sh` (one run: radio lock, `run_s2.sh`, archive), `record.py` and `manifest_key.py` (the run records), `local.env.example` |

## Scenarios

Every run starts the same way: the UE attaches on the source gNB (PCI 3), is handed over to cell PCI 1 over Xn,
and the CU then holds a fresh {NH, NCC} (NCC 2). Then:

| Scenario | Switch | Steps after the Xn handover | Designed outcome |
|---|---|---|---|
| `S2_A` | 0 | handover to PCI 2 | horizontal derivation, NCC 0 to 0 |
| `S2_B` | 1 | intra-cell handover in PCI 1 (key change in the serving cell) | vertical, PCI 1, NCC 0 to 2 |
| `S2_C` | 1 | handover to PCI 2 | vertical, PCI 2, NCC 0 to 2 |
| `S2_EC` | 1 | controller with due time 30 s; handover to PCI 2 before it | the controller cancels its own key change, the handover carries it (as `S2_C`) |
| `S2_EB` | 1 | controller with due time 8 s; no handover | at the due time the controller orders the key change in the serving cell (as `S2_B`) |

The steps and their timing are in `run_s2.sh`.

## Set-up

Linux with Docker. Build the binaries and images as `src/ocudu/README.md` describes. The test subscriber is not part
of this directory: put a test SIM profile into `$EBAR_S2_ROOT/subscriber.env` (mode 600):

```
UE_IMSI=...
UE_K=...
UE_OPC=...
```

`testbed.sh up` fills `configs/ue.conf.template` and `configs/open5gs.env.template` from it into the run's working
directory. Copy `scripts/local.env.example` to `scripts/local.env` and set the directories and image names:
`EBAR_STACK_ROOT` is the work directory (working files and logs of the run in progress), `EBAR_S2_ROOT` holds the
sources, binaries and `subscriber.env`, and `EBAR_S2_OUT` receives the archived runs with `MANIFEST.jsonl` and
`STARTED.jsonl`.

`run_s2.sh` sets `CS1=24,24`, which `testbed.sh up` writes into `du.yml` and `gnbx.yml` as the start resource block
and the length in CRBs of CORESET#1 (`coreset1_rb_start`, `coreset1_l_crb`).

## Run

```
bash scripts/run_one.sh S2_C <label>      # one run
bash scripts/campaign.sh                  # the 21 lines of experiments/second_stack/plan.tsv
```

A run takes about 90 seconds (about 45 s of bring-up and attach, 35 to 40 s of steps, then down and collection). The
launcher archives each run under `$EBAR_S2_OUT/runs/<tag>/` and records it in `$EBAR_S2_OUT/MANIFEST.jsonl`;
`experiments/second_stack/analysis/make_s2_summary.py $EBAR_S2_OUT` makes the tables.

## What a run stores

The working files of run `<tag>` (configurations with the subscriber values, raw logs, packet captures) stay in
`$EBAR_STACK_ROOT/s2_work/<tag>/` and are not archived. `collect.py` writes into `$EBAR_STACK_ROOT/logs/<tag>/`:

| File | Content |
|---|---|
| `result.json` | scenario, tag, status (`OK` when the test bed came up, the UE attached, every step was executed and the test bed went down; otherwise `FAILED` with `error`), `stack` (version and patch size of OCUDU, the UE and Open5GS), switch, steps with times, outcome |
| `cu_extract.txt`, `gnbx_extract.txt`, `ue_extract.txt` | key-identifier, handover, F1 and random-access lines of CU, source gNB and UE, as `<line number in the raw log>\t<line>` |
| `ping_replies.txt` | echo replies from the UE to the UPF gateway (every 20 ms) |
| `events.txt` | the steps with their times (seconds since the epoch) |
| `controller.log` | the controller's log (`S2_EC`, `S2_EB`) |
| `run_info.txt` | switch and gains |

Lines naming the subscriber or carrying key material are dropped from the extracts, and `collect.py` refuses to
store any file that contains one of the subscriber's values. The UE's standard output is not stored (it prints the
subscriber configuration), nor are packet captures (NGAP carries key material).

The outcome in `result.json` describes the intra-CU handover that follows the Xn handover:

- key derivation at CU and UE, target PCI, NCC before and after;
- the key identifiers at CU and UE before and after, and whether they agree;
- the UE's random accesses for the handover, whether the target routine succeeded and after how long;
- the times of the target's UE Context Modification Response and of the source's UE Context Release Complete,
  counted from the handover trigger at the CU;
- the largest gap between echo replies around the handover;
- for `S2_EC`/`S2_EB`, the branch the controller took, with the times of arming, decision and due time.

A run whose outcome differs from the design keeps status `OK`. `python3 collect.py --outcome <run dir>` recomputes
the outcome from the stored files.
