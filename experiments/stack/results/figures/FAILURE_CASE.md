# Failure case: description and condition table

Written by `analysis/fig_failure_case.py` from `results/lifecycle.jsonl`; every number is in `failure_case_values.json`.

## Description of FAILURE_CASE

*UE1 does not complete its handover; its booking took the only permit ($K=1$) and timed out before UE2 arrived; times are medians over the 10 runs of each condition, in ms relative to UE2's $o$, and $d=o+3.1$ s.* (a) The CU does not transmit the Release Command for the booking's source DU context, the permit is not returned, UE2's reservation is refused for capacity and UE2 is still served on its earlier security context at $o+3.0$ s in all 10 runs. (b) On the evaluated build, at the time-out (-496.2) the CU transmits the Release Command for the target DU context prepared for UE1's handover (-496.0; removed at -493.7) and the Release Command for the booking's source DU context, tied to the booking (-496.0; removed at -493.4); the permit returns after both removals, 3.5 ms after the time-out (-493.1), and UE2's reservation is admitted and its key confirmed at the CU 1118 ms after $o$.

## Medians drawn in panel (b)

Medians over the 10 NONCOMPLETE runs on the evaluated build, ms relative to UE2's $o$, with the range over the 10 runs.

| Event | Median | Range |
|---|---|---|
| UE1 booked | -1298.9 | -1364.1 to -1259.2 |
| Time-out | -496.2 | -559.2 to -455.7 |
| Target DU context: Release Command transmitted | -496.0 | -559.0 to -455.3 |
| Target DU context: removed at the DU | -493.7 | -556.3 to -454.1 |
| Source DU context: Release Command transmitted and tied to the booking | -496.0 | -559.1 to -455.5 |
| Source DU context: removed at the DU | -493.4 | -556.5 to -453.9 |
| Permit returned | -493.1 | -555.0 to -453.1 |
| UE2 reservation admitted | 6.1 | 4.7 to 9.6 |
| Key update at UE2 | 862.4 | 859.5 to 867.2 |
| Key confirmed at the CU | 1118.0 | 1057.7 to 1162.7 |

Durations: target transmit to removal 2.5 ms, source transmit to removal 2.2 ms, permit return after the time-out 3.5 ms. In every run the permit returns after both DU contexts are removed. The target lane starts at the booking (the handover is triggered right after it).

## Condition table

*UE2's refresh when UE1 holds the permit ($K=1$, 10 runs per condition).*

| | Completing | Source release not transmitted | Evaluated build |
|---|---|---|---|
| UE1's handover | completes, 10/10 | does not complete, 10/10 | does not complete, 10/10 |
| Release Command for the booking's context | the handover's own source release, transmitted 10/10 | not transmitted, 10/10 | transmitted and tied to the booking, 10/10 |
| UE1's permit | returned on the Release Complete, 10/10 | not returned, 10/10 | returned 2.1–4.5 ms after the timeout |
| UE2's reservation | admitted, 10/10 | refused (capacity), 10/10 | admitted, 10/10 |
| Confirmation at the CU after o | 1.10–1.16 s | none, 10/10 | 1.06–1.16 s |
| UE2 at o + 3.0 s | refreshed, 10/10 | served without an observed key confirmation or bearer security update, 10/10 | refreshed, 10/10 |

Field of each cell (`lifecycle.jsonl`; `…source_context` = `ue1_booking.source_context`, command = its `commands[0]`):

| | Completing | Source release not transmitted | Evaluated build |
|---|---|---|---|
| UE1's handover | `ue1_booking.verified_completed_released` | `ue1_booking.verified_booked_not_completed_timed_out` | `ue1_booking.verified_booked_not_completed_timed_out` |
| Release Command for the booking's context | `…source_context.commands[0].transmitted` | `…source_context.commands[0].unsent_reason` | `…source_context.commands[0].tied_to_booking` |
| UE1's permit | `ue1_booking.permit_returned` | `ue1_booking.permit_returned` | `ue1_booking.permit_return_after_timeout_ms` |
| UE2's reservation | `refresh.reservation` | `refresh.reservation` | `refresh.reservation` |
| Confirmation at the CU after o | `refresh.key_confirmed.ms` | `refresh.key_confirmed` | `refresh.key_confirmed.ms` |
| UE2 at o + 3.0 s | `refresh.state_3000` | `refresh.state_3000` | `refresh.state_3000` |

In Completing, the Release Command for the booking's source DU context is the handover's own source release.
