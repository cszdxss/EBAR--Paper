# Runs on builds with one check changed

79 runs on the first stack (the test bed of `testbed/oai`, every control-plane interface inside IPsec): builds that
differ from the evaluated build in one check, and the evaluated build under the same scenarios. Builds and scenarios
are described in `testbed/oai/SCENARIOS.md`; the patches of the builds are in `src/oai/variants/`.

| Series (`series` in `plan.tsv`) | Labels | Build (`image` in `plan.tsv`) | Scenario | Runs |
|---|---|---|---|---|
| `variants` | `S2N_n01`–`S2N_n10` | `NO_REQUEST_CHECK` | `HELD`, observed 65 s | 10 |
| `variants` | `S1T_t01`–`S1T_t10` | `PERMIT_AT_TIMEOUT` | `HELD`, observed 65 s (`t01`–`t03`) or 5 s (`t04`–`t10`) | 10 |
| `variants` | `S1AB_p01`–`S1AB_p03`, `S1AB_b1_01`–`S1AB_b1_10` | `EVAL` | `NONCOMPLETE2_DELAY` (fixture `RFX_LATE`) | 13 |
| `variants` | `S1AB_b0_01`–`S1AB_b0_10` | `BOOKINGS_BY_F1_ID` | `NONCOMPLETE2_DELAY` (fixture `RFX_LATE`) | 10 |
| `variants` | `S2N_i01`, `S2N_i02`, `S1T_i01`, `S1T_i02`, `S1AB_i01`, `S1AB_i02` | `NO_REQUEST_CHECK`, `PERMIT_AT_TIMEOUT`, `BOOKINGS_BY_F1_ID` | `NONCOMPLETE` | 6 |
| `source_complete_only` | `f01`–`f10` | `SOURCE_COMPLETE_ONLY` | `NONCOMPLETE` | 10 |
| `source_complete_only` | `g01`–`g10` | `SOURCE_COMPLETE_ONLY` | `GAP` | 10 |
| `source_complete_only` | `h01`–`h10` | `EVAL` | `GAP` | 10 |

The labels' prefixes name the build of a run: `S2N` the build without the request check, `S1T` the build that returns
the permit at the time-out, `S1AB` the evaluated build (`b1`, `p`) and the build that keys bookings on the F1
identifier (`b0`); `i` marks the `NONCOMPLETE` runs of these builds. The `S1AB_b1` and `S1AB_b0` runs alternate. The
runs of `HELD` on the evaluated build that these series are read against are in `experiments/stack` (labels
`l01`–`l10` observed for 65 s, `s01`–`s10` observed for 5 s); the runs of the build with the CU-UP's original answer are
in `experiments/stack_directed`.

| Path | Content |
|---|---|
| `plan.tsv` | one line per run, in the order of the lines 418-496 of `testbed/oai/plans/plan.tsv`: run id, series, scenario, label, build symbol, options, start and end (UTC), load average |
| `runs/<run id>/` | the stored files of each run, as in `experiments/stack/` |
| `analysis/` | `run_all.py` (entry point), `variants_check.py` (series `variants`), `source_complete_only.py` (series `source_complete_only`); `run_all.py` also runs `../stack/analysis/release_check.py` and `../stack/analysis/ipsec_runs.py` on these runs |
| `results/` | what the scripts write |

## Regenerating the results

```
cd experiments/stack_variants
python -B analysis/run_all.py
```

It reads `plan.tsv` and `runs/` and rewrites every file in `results/` (a few seconds):

| File | Content |
|---|---|
| `results/VARIANTS.md`, `results/variants.jsonl` | the series `variants` per scenario and build and per run: UE2's reservation and key, whether UE2 holds UE1's former CU UE number, UE2's RRC Release, the permit's return, the removal of UE1's source and target DU contexts (ms from o) |
| `results/SOURCE_COMPLETE_ONLY.md`, `results/source_complete_only.jsonl` | per run of the series `source_complete_only`: the permit, both removals, UE2's booking (ms after UE1's booking time-out) |
| `results/RELEASE_CHECK.md`, `results/release_check.jsonl` | every run of `HELD`, `NONCOMPLETE` and `NONCOMPLETE2_DELAY`: the permit's return against the release of both DU contexts (ms after the time-out) |
| `results/IPSEC_RUNS.md`, `results/ipsec_runs.csv` | the IPsec record of every run |

## Results

A permit comes back either at the booking's time-out, without release evidence (only on the build that returns the
permit at the time-out), or on release evidence. The table gives the return on release evidence, per scenario and
build (`results/RELEASE_CHECK.md` of this directory and of `experiments/stack`):

| Scenario | Build | Permit returned on release evidence, after both DU contexts are released and both Completes matched | Runs |
|---|---|---|---|
| NONCOMPLETE | EVAL | yes | 10 |
| HELD | EVAL | no return on release evidence | 20 |
| HELD2 | EVAL | no return on release evidence | 10 |
| NONCOMPLETE | NO_REQUEST_CHECK | yes | 2 |
| HELD | NO_REQUEST_CHECK | no return on release evidence | 10 |
| NONCOMPLETE | PERMIT_AT_TIMEOUT | yes | 2 |
| HELD | PERMIT_AT_TIMEOUT | no return on release evidence; returned at the time-out | 10 |
| NONCOMPLETE2_DELAY | EVAL | yes | 13 |
| NONCOMPLETE | BOOKINGS_BY_F1_ID | yes | 2 |
| NONCOMPLETE2_DELAY | BOOKINGS_BY_F1_ID | yes | 10 |
| NONCOMPLETE | SOURCE_COMPLETE_ONLY | no | 10 |

Outcome against the expected outcome of each scenario (`experiments/stack/results/OUTCOMES.md`):
79 of the 79 runs of this directory.
