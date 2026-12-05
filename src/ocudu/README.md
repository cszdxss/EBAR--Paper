# Patches and build of the second RAN stack (OCUDU)

| Component | Upstream | Patch |
|---|---|---|
| CU, DU, source gNB | OCUDU 26.10.0, development branch `dev` of `gitlab.com/ocudu/ocudu`, state of 14 November 2026 | `ocudu-ebar-mc.patch` (22 files, 166 insertions, 40 deletions) |
| UE | OpenAirInterface nrUE, branch `develop` of `github.com/duranta-project/openairinterface5g`, state of 12 November 2026; the run records give its version as `2026.w45-58`, the development branch 58 commits after tag 2026.w45 | `oai-nrue-ebar-mc.patch` (5 files, 63 insertions, 31 deletions) |
| 5GC | Open5GS v2.7.6, built from source (`build/Dockerfile.core`); MongoDB `mongo:7.0` in its own container | none |
| ZMQ cell broker | `testbed/ocudu/configs/zmq_cell_broker.py`; srsRAN 4G (branch `master`, state of 9 November 2026) is cloned as a reference only | none |

`build/UPSTREAM.tsv` lists each repository with its branch, the commit date of the state that was built and the
upstream commit that `build/01_clone.sh` checks out.

## Patches

`mc` in the patch names and the worktrees `ocudu-mc` / `oai-mc`, the switch `EBAR_MC_NH_INTRA_CU` and the log tag
`EBAR-MC` mark the code of the second stack (table of prefixes in `src/oai/README.md`).

- OCUDU: with `EBAR_MC_NH_INTRA_CU=1` the CU keeps the fresh {NH, NCC} of the Path Switch Request Acknowledge and
  uses it for the next intra-CU handover (vertical derivation); unset or `0` keeps the CU's own rule (horizontal
  derivation). Key changes are logged as a 4-byte HMAC tag of the key; key values in debug lines are replaced by
  `<redacted>` (`build/redact_ocudu.sh` shows how; the patch contains the result).
- OpenAirInterface UE: the random-access root sequence is recomputed after a handover to a cell with another root
  sequence, and the UE logs the same key tag. No key is logged.

Both apply with `git apply` to the states named above; `build/01_clone.sh` does it.

## Build

Linux with Docker; all files go to `$EBAR_S2_ROOT` (`src/`, `build/`, `logs/`, `open5gs_ctx/`). `build/build_all.sh`
runs the steps in order and then pulls `mongo:7.0`:

1. `01_clone.sh`: clones OCUDU, the OpenAirInterface UE repository and srsRAN 4G, checks out in each the commit
   listed in `UPSTREAM.tsv`, and makes the worktrees `src/ocudu-mc` and `src/oai-mc` with the two patches applied.
2. `02_build_image.sh`: the build and run image `$EBAR_S2_BUILD_IMAGE` (default `second-stack-build:latest`,
   `Dockerfile.build`, Ubuntu 24.04), which builds and runs CU, DU, gNB and UE.
3. `03_build_src.sh`: OCUDU `ocu`, `odu`, `gnb` and the OpenAirInterface `nr-uesoftmodem` inside that image
   (`-DMARCH=native`: build on the host that runs the test bed).
4. `04_build_open5gs.sh`: the core image `$EBAR_S2_CORE_IMAGE` (default `second-stack-core:latest`, `Dockerfile.core`,
   Ubuntu 22.04, Open5GS v2.7.6 from source, entry point `mc_entrypoint.sh`, which adds the subscriber at container
   start).

`05_build_ocudu_and_5gc.sh` runs steps 3 and 4; the compilation runs six parallel jobs (`ninja -j6`). `testbed/ocudu/README.md` describes how a run is started.
