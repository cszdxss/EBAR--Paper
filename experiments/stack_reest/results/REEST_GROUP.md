# Re-establishment while the refresh waits

60 runs, 10 per cell: RE_DED, RE_RIDE and RE_NEAR on the evaluated build (evaluated) and on the build without the requalification after a re-establishment (control). Times in ms after o; median (range) over the runs of a cell. UE2's radio link failure is forced at o + 400 ms (RE_DED, RE_RIDE) or o + 1550 ms (RE_NEAR) while its refresh is ARMED for o + 1700 ms.

## Outcomes

| | RE_DED evaluated | RE_DED control | RE_RIDE evaluated | RE_RIDE control | RE_NEAR evaluated | RE_NEAR control |
|---|---|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 | 10 | 10 |
| Re-establishment | accepted with the UE context kept: 10 | accepted with the UE context kept: 9; not completed by the UE: 1 | accepted with the UE context kept: 10 | accepted with the UE context kept: 10 | not completed by the UE: 3; answered with RRC setup: 1; accepted with the UE context kept: 6 | answered with RRC setup: 8; accepted with the UE context kept: 2 |
| RAN processes | every RAN process running to the end: 10 | every RAN process running to the end: 10 | every RAN process running to the end: 10 | every RAN process running to the end: 10 | every RAN process running to the end: 10 | every RAN process running to the end: 10 |
| Refresh | key confirmed by the dedicated refresh: 10 | failed: armed invalidated: 10 | key confirmed by the handover: 10 | failed: armed invalidated: 10 | failed: invalidated: 10 | failed: invalidated: 7; failed: armed invalidated: 2; failed: occupancy overrun: 1 |
| Failure records per run | 0: 10 | 1: 10 | 0: 10 | 1: 10 | 1: 10 | 1: 10 |
| Later request of UE2 | admitted as an ordinary handover: 10 | admitted as an ordinary handover: 10 | admitted; the handover takes the refresh over: 10 | refused: the request cannot take the refresh over while it is reserved: 10 | admitted as an ordinary handover: 1 | admitted as an ordinary handover: 2; refused: UE2's release was commanded: 1 |

## Times

| | RE_DED evaluated | RE_DED control | RE_RIDE evaluated | RE_RIDE control | RE_NEAR evaluated | RE_NEAR control |
|---|---|---|---|---|---|---|
| Key confirmation | 1961.2 (1861.4–2033.8) | – | 1520.5 (1510.4–1562.0) | – | – | – |
| Key confirmed before d | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| UE's key update seen after the authorization | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| CU-UP reports the bearer modified after the authorization | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 5 of 10 | 8 of 10 |
| Re-establishment request | 535.0 (527.0–573.1) | 569.1 (533.2–598.1) | 572.5 (527.8–595.8) | 550.4 (528.3–598.5) | 1681.8 (1672.9–1728.6) | 1728.2 (1678.7–1749.0) |
| Re-establishment, request to Complete | 101.1 (83.0–255.1) | 181.7 (90.7–222.6) | 105.3 (96.7–228.8) | 104.6 (97.0–215.1) | 90.3 (87.8–91.1) | 148.8 (88.0–209.6) |
| Requalified, after the request | 5.4 (4.2–8.3) | – | 6.2 (5.0–7.2) | – | 6.5 (5.2–7.1) | – |
| Requalified with the same material, deadline and planned start | 10 of 10 | – | 10 of 10 | – | 9 of 10 | – |
| Authorization | 1702.2 (1700.2–1704.7) | – | 1201.3 (1200.8–1202.8) | – | 1702.2 (1700.3–1704.3) | 1703.0 (1702.0–1705.3) |
| Failure record, after the planned start | – | 2.9 (-1064.2–5.1) | – | 2.2 (1.3–4.8) | 3.3 (0.3–216.7) | 215.0 (1.0–802.9) |
| UE2 reaches the target of the later request | 2608.4 (2566.0–2648.9) | 2627.8 (2576.4–2741.9) | 1520.5 (1510.4–1562.1) | – | 2632.0 (2632.0–2632.0) | 2590.8 (2569.3–2612.2) |
| UE2 interruption, sum of I_UL | 336.8 (297.4–381.3) | 194.2 (162.3–224.2) | 184.1 (163.0–226.3) | – | 184.6 (184.6–184.6) | 173.7 (166.9–180.6) |

## Echo replies of UE2 (probe every 200 ms)

| | RE_DED evaluated | RE_DED control | RE_RIDE evaluated | RE_RIDE control | RE_NEAR evaluated | RE_NEAR control |
|---|---|---|---|---|---|---|
| Replies | 39.0 (38.0–41.0) | 41.0 (3.0–42.0) | 41.5 (41.0–42.0) | 42.0 (41.0–43.0) | 9.0 (7.0–43.0) | 8.5 (7.0–42.0) |
| Longest gap between two replies | 753.8 (547.9–841.9) | 746.8 (496.4–764.6) | 755.3 (562.4–775.8) | 746.2 (545.6–767.1) | 453.1 (203.1–2311.9) | 352.2 (204.5–835.3) |
| Replies after the re-establishment's Complete | 37.0 (36.0–39.0) | 39.0 (0.0–40.0) | 39.0 (39.0–40.0) | 39.0 (39.0–40.0) | 0.0 (0.0–34.0) | 0.0 (0.0–33.0) |
| Replies after the end of the refresh | 33.0 (32.0–34.0) | 34.5 (0.0–35.0) | 36.0 (36.0–37.0) | 35.0 (34.0–35.0) | 0.0 (0.0–34.0) | 0.0 (0.0–33.0) |
| Last reply | 8556.0 (8486.4–8585.6) | 8546.7 (299.7–8604.6) | 8541.3 (8515.4–8571.5) | 8551.0 (8499.4–8604.1) | 1529.7 (1364.7–8625.3) | 1516.8 (1358.8–8571.2) |

RE_DED and RE_RIDE (40 runs, failure forced at o + 400 ms): re-establishment request 527.0–598.5 ms after o; request to Complete 105.0 (83.0–255.1) over the 39 runs that kept the UE context; on the evaluated build the refresh is requalified 4.2–8.3 ms after the request, with the same material, deadline and planned start in 20 of 20; on the control the failure records come 19 at the planned start (0.2–5.1 ms after it) and 1 before it (-1064.2 ms).

RE_NEAR (20 runs, failure forced at o + 1550 ms): re-establishment request 1672.9–1749.0 ms after o; on the evaluated build 9 of 10 requests came before the planned start (12.6–27.1 ms before it).

## Steps of the requalification and of the collection

Runs in which the step's log line appears, per build (30 runs each).

| Step | Log event | Evaluated build | Control |
|---|---|---|---|
| requalification started at the re-establishment | `REESTABLISH_REQUALIFY_PENDING` | 29 of 30 | 0 of 30 |
| refresh requalified for the new DU context | `REESTABLISH_REQUALIFIED` | 29 of 30 | 0 of 30 |
| requalification failed | `REESTABLISH_QUALIFICATION_FAILED` | 0 of 30 | 0 of 30 |
| re-establishment of a UE whose refresh is not ARMED | `REESTABLISHED_NOT_REQUALIFIED` | 0 of 30 | 0 of 30 |
| record that failed before authorization removed | `UNAUTHORIZED_FAILURE_COLLECTED` | 0 of 30 | 22 of 30 |
| release toward the previous Xn source held back | `SOURCE_RELEASE_DEFERRED` | 0 of 30 | 0 of 30 |
| held-back release taken over by a new offer | `SOURCE_RELEASE_OWED_CLOSED` | 0 of 30 | 0 of 30 |
| held-back release sent | `SOURCE_RELEASE_OWED_SENT` | 0 of 30 | 0 of 30 |
