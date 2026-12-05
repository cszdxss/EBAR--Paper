# Permit on the source DU's Release Complete alone, and the evaluated build

ms after UE1's booking time-out; t_rm = CLEANUP_COMPLETE of UE1's handover context at ebarxn-target-du2. Outcome as expected (testbed/oai/SCENARIOS.md) in 30 of 30 runs. The matched Release Completes, the deferred release, the RRC container of the target DU's command and UE1's RRC Release of each run: `source_complete_only.jsonl`.

| Arm | Run | Source context removed | Permit returned | Target context removed (t_rm) | Permit − t_rm | UE2 booked (t_book) | t_book − t_rm | UE2's requests refused before the booking |
|---|---|---|---|---|---|---|---|---|
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f01_20261125T113201Z` | 1.2 | 1.6 | 183.0 | -181.4 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f02_20261125T113550Z` | 2.0 | 2.4 | 179.1 | -176.7 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f03_20261125T113939Z` | 1.2 | 1.5 | 170.1 | -168.6 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f04_20261125T114328Z` | 2.3 | 2.8 | 180.2 | -177.4 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f05_20261125T115359Z` | 1.1 | 3.3 | 178.5 | -175.2 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f06_20261125T115752Z` | 1.5 | 2.5 | 184.3 | -181.8 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f07_20261125T120145Z` | 1.2 | 1.5 | 175.2 | -173.7 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f08_20261125T120538Z` | 1.4 | 1.7 | 164.9 | -163.2 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f09_20261125T120921Z` | 2.8 | 3.3 | 171.5 | -168.2 | – | – | – |
| SOURCE_COMPLETE_ONLY NONCOMPLETE | `NONCOMPLETE_f10_20261125T121313Z` | 1.6 | 2.0 | 172.3 | -170.3 | – | – | – |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g01_20261125T113317Z` | 5.1 | 5.4 | 164.2 | -158.8 | 24.4 | -139.8 | 1 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g02_20261125T113706Z` | 1.9 | 2.6 | 156.7 | -154.1 | 5.0 | -151.7 | 0 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g03_20261125T114055Z` | 2.1 | 2.5 | 156.3 | -153.8 | 23.1 | -133.2 | 1 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g04_20261125T114444Z` | 2.5 | 3.6 | 167.8 | -164.2 | 3.7 | -164.1 | 0 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g05_20261125T115517Z` | 2.4 | 2.7 | 155.8 | -153.1 | 3.3 | -152.5 | 0 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g06_20261125T115910Z` | 1.5 | 1.8 | 154.8 | -153.0 | 21.8 | -133.0 | 1 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g07_20261125T120302Z` | 2.4 | 3.8 | 162.9 | -159.1 | 23.1 | -139.8 | 1 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g08r_20261125T133153Z` | 2.1 | 2.4 | 153.4 | -151.0 | 2.7 | -150.7 | 0 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g09_20261125T121038Z` | 2.2 | 2.6 | 151.3 | -148.7 | 22.7 | -128.6 | 1 |
| SOURCE_COMPLETE_ONLY GAP | `GAP_g10_20261125T121430Z` | 1.1 | 1.4 | 156.0 | -154.6 | 1.8 | -154.2 | 0 |
| EVAL GAP | `GAP_h01_20261125T113433Z` | 1.9 | 3.1 | 2.0 | 1.1 | 3.9 | 1.9 | 0 |
| EVAL GAP | `GAP_h02_20261125T113822Z` | 1.5 | 2.5 | 2.0 | 0.5 | 2.7 | 0.7 | 0 |
| EVAL GAP | `GAP_h03_20261125T114212Z` | 3.5 | 3.9 | 1.6 | 2.3 | 4.7 | 3.1 | 0 |
| EVAL GAP | `GAP_h04_20261125T114601Z` | 2.7 | 4.3 | 3.0 | 1.3 | 23.3 | 20.3 | 1 |
| EVAL GAP | `GAP_h05_20261125T115634Z` | 1.7 | 2.1 | 1.6 | 0.5 | 3.5 | 1.9 | 0 |
| EVAL GAP | `GAP_h06_20261125T120027Z` | 1.3 | 2.4 | 1.2 | 1.2 | 5.1 | 3.9 | 0 |
| EVAL GAP | `GAP_h07_20261125T120420Z` | 1.0 | 1.6 | 1.3 | 0.3 | 3.5 | 2.2 | 0 |
| EVAL GAP | `GAP_h08_20261125T120804Z` | 1.2 | 2.3 | 2.1 | 0.2 | 22.6 | 20.5 | 1 |
| EVAL GAP | `GAP_h09_20261125T121156Z` | 1.7 | 2.3 | 2.1 | 0.2 | 3.7 | 1.6 | 0 |
| EVAL GAP | `GAP_h10_20261125T121547Z` | 1.9 | 3.3 | 2.8 | 0.5 | 3.7 | 0.9 | 0 |
