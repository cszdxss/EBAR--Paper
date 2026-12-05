# EBAR_ROOM lines in every stored run

Lines of the target CU-CP: `REPLANNED` (a reservation moved to admit another UE's handover), `COMMIT_REFUSED` (a plan refused at its commit), `POLICY` (the test switch that turns re-planning off). Per series and scenario in `replanning.jsonl` for the series `replanning`.

| Directory | Runs | Runs with REPLANNED (scenarios) | REPLANNED lines | COMMIT_REFUSED lines | POLICY lines (scenarios) |
|---|---|---|---|---|---|
| stack | 453 | 10 (MK1) | 10 | 0 | 10 (MK0) |
| stack_directed | 14 | 0 | 0 | 0 | 0 |
| stack_variants | 79 | 0 | 0 | 0 | 0 |

Runs: 546. Runs with REPLANNED outside MK1: none.
Series and scenarios with a COMMIT_REFUSED line: none.
