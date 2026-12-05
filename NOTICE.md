# Notice

## OpenAirInterface

`src/oai/ebar.patch` and the patches in `src/oai/variants/` change OpenAirInterface 5G RAN at tag 2026.w35
(<https://gitlab.eurecom.fr/oai/openairinterface5g>). Upstream distributes that version under the Collaborative
Standards Software License v1.0 (SPDX `LicenseRef-CSSL-1.0`), with some files under other licenses named in the tree's
`LICENSES/` directory. The patches, and the tree that `src/oai/apply.sh` creates from them, keep those terms; a copy
of the license is in `LICENSES/LicenseRef-CSSL-1.0.txt`. Each patch names in its diff headers the files it changes or
adds; none of them is third-party code credited in the upstream `NOTICE` file. `src/oai/Dockerfile` follows the
upstream build recipe.

The same terms apply to the files elsewhere in this repository that are copied or extracted from that tree:

- the gNB configuration files in `testbed/oai/fixture/conf/`;
- the copy of the account code and of the re-planning module (`nr_ebar_deadline.c`, `nr_ebar_deadline.h`,
  `nr_ebar_room.c`, `nr_ebar_room.h`) in `experiments/simulation/account_code/`, whose comments were removed;
- the function bodies and headers that the host tests in `experiments/host_tests/` take from the tree, and the diffs
  of tree files that they apply or record (`replanning_cost/without_rule.patch`, the `*.diff` files in `results/`);
- `src/ocudu/oai-nrue-ebar-mc.patch`, a patch for the OpenAirInterface UE.

`models/code_exploration/build.sh` and the host tests copy module sources from the tree that `src/oai/apply.sh`
creates at build time; those copies are not stored here.

## OCUDU

`src/ocudu/ocudu-ebar-mc.patch` changes OCUDU (<https://gitlab.com/ocudu/ocudu>) and keeps its license, the
BSD 3-Clause Open MPI variant (SPDX `BSD-3-Clause-Open-MPI`, copy in `LICENSES/BSD-3-Clause-Open-MPI.txt`). The OCUDU
and UE configuration files in `testbed/ocudu/configs/` are derived from the tutorials of the OCUDU documentation
(<https://gitlab.com/ocudu/ocudu_docs>), which is under the same license.

## Open5GS

`amf.yaml`, `smf.yaml` and `nrf.yaml` in `testbed/oai/fixture/RFX/` configure Open5GS
(<https://github.com/open5gs/open5gs>) and follow its sample configuration files. Open5GS is under the GNU Affero
General Public License, version 3 or later (copy in `LICENSES/AGPL-3.0-or-later.txt`).

## Public data sets (`experiments/real_traces/`)

`experiments/real_traces/data/` holds records derived from three public data sets by `derive/derive.py`: the
records of `data/records/` (instants of handovers relative to an arrival, sampling steps, site and unit labels) and
the OpenIreland event list `data/openireland_events.csv` (file, instant, UE, target cell). No file of a data set is
stored. The derived records are shared under the license of their data set, the Creative Commons Attribution 4.0
International License (CC BY 4.0, copy in `LICENSES/CC-BY-4.0.txt`,
<https://creativecommons.org/licenses/by/4.0/legalcode>); they were changed from the originals by the selection,
partition and conversion that `derive/derive.py` performs.

- Vienna 4G/5G Drive-Test Dataset, TU Wien, Institute of Telecommunications, version 1.0.5, Zenodo,
  doi:[10.5281/zenodo.21372657](https://doi.org/10.5281/zenodo.21372657) (all versions:
  doi:[10.5281/zenodo.18322065](https://doi.org/10.5281/zenodo.18322065)); W. Wiedner et al., "The Vienna 4G/5G
  Drive-Test Dataset", arXiv:2603.02638. Used: `phone/phone_data_lte.csv`, `estimated_cell_info/cell_info_final_lte.csv`;
  records `data/records/records_vienna_lte_*`.
- DoNext, H. Schippers, 2026, TUDOdata, doi:[10.17877/TUDODATA-2026-T6MYPO](https://doi.org/10.17877/TUDODATA-2026-T6MYPO);
  H. Schippers, M. Geis, S. Böcker, C. Wietfeld, "DoNext: An Open-Access Measurement Dataset for Machine
  Learning-Driven 5G Mobile Network Analysis", IEEE Transactions on Machine Learning in Communications and
  Networking 3:585-604, 2025, doi:10.1109/TMLCN.2025.3564239. Used: `mobile/cell_data.csv`, `hbahn/cell_data.csv`;
  records `data/records/records_donext_*`.
- M. Dzaferagic, M. Ruffini, "Mobility Dataset from a 7.2 O-RAN deployment", Mendeley Data, V1, 2024,
  doi:[10.17632/khxgr6m8wz.1](https://doi.org/10.17632/khxgr6m8wz.1). Used: `handover_events_1.txt` to
  `handover_events_6.txt`; `data/openireland_events.csv`.

Two further data sets are read by `derive/derive.py` but not redistributed; the repository holds only statistics
computed from them (`results/q1/`), the counts of their units without the units' names in `data/units.csv`, and the
scripts that fetch them (`derive/download.sh`) and rebuild their records:

- D. Raca, D. Leahy, C. J. Sreenan, J. J. Quinlan, "Beyond Throughput, The Next Generation: A 5G Dataset with
  Channel and Context Metrics", ACM MMSys 2020, doi:10.1145/3339825.3394938; data at
  <https://github.com/uccmisl/5Gdataset> (GPL-3.0, the repository's license).
- A. Hassan et al., "Vivisecting Mobility Management in 5G Cellular Networks", ACM SIGCOMM 2022,
  doi:10.1145/3544216.3544217; artifact at <https://github.com/SIGCOMM22-5GMobility/artifact> (no license stated).

## Software that is not redistributed

Open5GS, MongoDB, the OpenAirInterface traffic generator and the base images are pulled from their registries or built
from their public sources by the scripts in `src/` and `testbed/`. Each is used under its own license. No container
image is part of this repository.

## Everything else

Copyright (c) 2026 the EBAR authors, MIT License (`LICENSE`).
