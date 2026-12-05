# Lifecycle quantities of the campaign

Label prefixes s, l: 150 runs. Per group: COMPLETING 10, DROPCONF_FB 10, DROPCONF_WC 10, FAILSETTLE 10, FALLBACK 10, HELD 10, HELD-65s 10, HELD2 10, NONCOMPLETE 10, R1K2 10, R1REFUSE 10, R1RETRY 10, RESERVED 10, RESERVED2 10, RESET 10.

Times in ms from o (the instant the CU records for sending UE2's Path Switch Request). Cells: median (range), n; counts as 'n of N'. UE2 = the refreshed UE (arrives by Xn), UE1 = the other UE. HELD-65s = HELD observed for 65 s. Every value is in `lifecycle.jsonl` with the file:line it came from.

## 1. UE1's booking before o and UE2's refresh (COMPLETING, NONCOMPLETE, HELD, HELD2)

| | COMPLETING | HELD | NONCOMPLETE | HELD2 | HELD-65s |
|---|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 | 10 |
| UE1 completes its handover (`UE1_pin.verified_completed_released`) | 10 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| UE1 does not complete, booking times out (`verified_booked_not_completed_timed_out`) | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| Booking at (ms from o) | -759.5 (-912.1 to -726.7), n=10 | -1292.9 (-1326.3 to -1245.9), n=10 | -1298.9 (-1364.1 to -1259.2), n=10 | -1303.0 (-1327.5 to -1255.4), n=10 | -1290.9 (-1336.2 to -1247.2), n=10 |
| Timeout − booking (ms) | – | 802.5 (801.1–804.2), n=10 | 803.0 (801.5–804.9), n=10 | 802.7 (800.9–804.4), n=10 | 803.0 (801.4–805.6), n=10 |
| Release Command for the booking's source DU context: recorded at the CU (sender) | S7 ×10 | S4 ×10 | S5 ×10 | S4 ×10 | S4 ×10 |
|   … transmitted on F1 (`F1_REL_CMD_TRANSMITTED`) | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 |
|   … not transmitted (`REL_CMD_UNSENT reason`) | – ×10 | transport_refused ×10 | – ×10 | transport_refused ×10 | transport_refused ×10 |
|   … tied to the booking (`ORDINARY_RELEASE_COMMAND_TRACKED`) | 0 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 |
|   … dropped for the booking (`ORDINARY_RELEASE_COMMAND_DROPPED`) | 0 of 10 | 10 of 10 | 0 of 10 | 10 of 10 | 10 of 10 |
|   … received by the source DU (`REL_CMD_RECEIVED`, same du_ue) | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 |
| DU removal: `REL_CMD_RECEIVED` → `CLEANUP_COMPLETE` (ms) | 1.0 (0.6–1.5), n=10 | – | 1.5 (0.9–2.2), n=10 | – | – |
| DU removal: `REL_CMD_RECEIVED` → `RLC_MAC_REMOVED` (ms) | 0.8 (0.6–1.1), n=10 | – | 1.5 (0.9–1.9), n=10 | – | – |
| CU transmits → DU `CLEANUP_COMPLETE` (ms) | 1.2 (0.8–1.9), n=10 | – | 2.2 (1.2–3.8), n=10 | – | – |
| CU accepts the Complete for that command (`REL_COMPLETE_MATCHED`) | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 0 of 10 |
|   … evidence routed as (`REL_EVIDENCE_ROUTED branch`) | ordinary_release ×10 | – ×10 | ordinary_release ×10 | – ×10 | – ×10 |
| Booking's holding settled (`HOLDING_SETTLED certificate`) | – ×10 | – ×10 | crel ×10 | – ×10 | – ×10 |
| Permit returned (`ORDINARY_RELEASED`, reason) | release_complete ×10 | – ×10 | release_complete_late ×10 | – ×10 | – ×10 |
| Permit return − timeout (ms) | – | – | 3.5 (2.1–4.5), n=10 | – | – |
| Permit return − booking (ms) | 272.2 (263.5–373.4), n=10 | – | 806.4 (805.3–809.1), n=10 | – | – |
| Permit returned at (ms from o) | -484.1 (-538.7 to -436.3), n=10 | – | -493.1 (-555.0 to -453.1), n=10 | – | – |
| UE1's booking in the account snapshot after the observation (`EBAR_V76_ORDINARY`) | released (state=2) ×10 | held (state=4, released=0) ×10 | released (state=2) ×10 | held (state=4, released=0) ×10 | held (state=4, released=0) ×10 |
| UE1's CU context removed before o (`removed UE CU UE ID`) | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| UE1 retired on the timeout (`STOP_DECISION cause`) | – ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 |
| Booking's source DU context: UL failure started at the DU (ms from o) | -717.7 (-869.3 to -683.6), n=10 | -1254.7 (-1290.1 to -1205.0), n=10 | -1260.2 (-1323.8 to -1219.3), n=10 | -1260.0 (-1283.6 to -1215.9), n=10 | -1249.8 (-1299.5 to -1207.8), n=10 |
| Booking's source DU context present at o | 0 of 10 | 10 of 10 | 0 of 10 | 10 of 10 | 10 of 10 |
| Booking's source DU context present at UE2's reservation | 0 of 10 | 10 of 10 | 0 of 10 | 10 of 10 | 10 of 10 |
| Booking's source DU context removed by the end of the window | 10 of 10 | 0 of 10 | 10 of 10 | 0 of 10 | 10 of 10 |
| Source DU's own release request (UL-failure timer) for that context, ms from o | – | – | – | – | 47120.2 (46928.4–47682.3), n=10 |
| Prepared target DU context: Release Command (sender) | – ×10 | S4 ×10 | S4 ×10 | S4 ×10 | S4 ×10 |
| Prepared target DU context removed before o | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| Prepared target DU context: `CLEANUP_COMPLETE` at (ms from o) | – | -487.1 (-521.1 to -440.6), n=10 | -493.7 (-556.3 to -454.1), n=10 | -498.0 (-525.0 to -450.4), n=10 | -485.9 (-530.5 to -444.6), n=10 |
| Prepared target DU context present at UE2's reservation | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| UE2 took UE1's CU UE number | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
| UE2's reservation | ARMED ×10 | INSTALL_REJECTED CAPACITY ×10 | ARMED ×10 | ARMED ×10 | INSTALL_REJECTED CAPACITY ×10 |
|   … at (ms from o) | 6.9 (5.0–12.1), n=10 | 7.7 (6.4–9.4), n=10 | 6.1 (4.7–9.6), n=10 | 7.2 (5.3–12.6), n=10 | 8.0 (5.0–9.1), n=10 |
| Executor | handover ×10 | none ×10 | handover ×10 | handover ×10 | none ×10 |
| Key update at UE2 (`Received masterKeyUpdate`, first after o) | 862.9 (860.6–866.4), n=10 | – | 862.4 (859.5–867.2), n=10 | 863.6 (860.4–872.5), n=10 | – |
|   … NCC | 2 ×10 | – ×10 | 2 ×10 | 2 ×10 | – ×10 |
| Confirmation at the CU (`KEY_CONFIRMED`) | 1133.8 (1098.5–1156.2), n=10 | – | 1118.0 (1057.7–1162.7), n=10 | 1125.8 (1057.0–1153.7), n=10 | – |
| 3000 ms − confirmation | 1866.2 (1843.8–1901.5), n=10 | – | 1882.0 (1837.3–1942.3), n=10 | 1874.2 (1846.3–1943.0), n=10 | – |
| PDCP re-establishment of UE2's bearer at the CU-UP in the window | 10 of 10 | 0 of 10 | 10 of 10 | 10 of 10 | 0 of 10 |
| Service stopped (state STOPPED at 3.0 s) | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| State at o+3.0 s | REFRESHED ×10 | SERVED-OLD ×10 | REFRESHED ×10 | REFRESHED ×10 | SERVED-OLD ×10 |
| State at o+2.5 s | REFRESHED ×10 | SERVED-OLD ×10 | REFRESHED ×10 | REFRESHED ×10 | SERVED-OLD ×10 |
| Echo pairs after 3.0 s (in window to 4.1 s / on the pre-refresh context) | – / – | 5.5 (5–6), n=10 / 5.5 (5–6), n=10 | – / – | – / – | 6.0 (5–6), n=10 / 6.0 (5–6), n=10 |
| Echo pairs after 2.5 s (in window / pre-refresh) | – / – | 8.0 (7–8), n=10 / 8.0 (7–8), n=10 | – / – | – / – | 8.0 (7–8), n=10 / 8.0 (7–8), n=10 |
| Probe requests lost (of transmitted) | 2.0, n=10 of 45 ×10 | 1.5 (1–2), n=10 of 45 ×10 | 2.0, n=10 of 45 ×10 | 2.0 (1–3), n=10 of 45 ×10 | 1.5 (1–2), n=10 of 45 ×10 |
|   … where | Xn handover ×20 | Xn handover ×15 | Xn handover ×17; refresh/handover after o ×3 | Xn handover ×16; refresh/handover after o ×4 | Xn handover ×15 |

In COMPLETING UE1 completes its handover; the Release Command for the booking's source DU context is then the handover's own source release.

## 2. Failure, retirement and settlement (FAILSETTLE, RESET, DROPCONF_WC, DROPCONF_FB)

Where a probe request was lost (rows "… where" here and in section 1): its send time is interpolated between its received neighbours (200 ms spacing), and it is assigned to a synchronization of UE2 when it lies within 400 ms of UE2's `Received masterKeyUpdate` (the Xn handover before o; later key updates after o).

| | FAILSETTLE | RESET | DROPCONF_WC | DROPCONF_FB |
|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 |
| Reservation / executor | ARMED / dedicated ×10 | ARMED / dedicated ×10 | ARMED / handover ×10 | ARMED / dedicated ×10 |
| Authorized a (ms) | 1703.2 (1700.4–1704.8), n=10 | 1702.4 (1700.3–1704.5), n=10 | 851.2 (850.9–851.9), n=10 | 1703.9 (1700.3–1704.7), n=10 |
| UE2's DU paused / unpaused / killed (ms, driver's record) | 1807.4 (1798.8–1812.0), n=10 / 2851.1 (2846.6–2859.0), n=10 / – | 1803.0 (1791.0–1917.0), n=10 / – / 3792.6 (3783.1–3968.5), n=10 | – / – / – | – / – / – |
| Key confirmed | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| Failure records of the refresh (`OBLIGATION_FAILED` with its operation) | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 |
| Failure at (ms) | 2508.1 (2505.2–2509.8), n=10 | 2507.3 (2505.3–2509.3), n=10 | 3102.8 (3100.1–3105.1), n=10 | 3103.8 (3100.6–3104.5), n=10 |
| Failure − (a + L), L = 800 ms | 4.9 (4.4–5.0), n=10 | 5.0 (3.5–5.0), n=10 | 1451.5 (1448.2–1454.2), n=10 | 599.9 (599.6–600.3), n=10 |
| Failure − d | -591.9 (-594.8 to -590.2), n=10 | -592.7 (-594.7 to -590.7), n=10 | 2.8 (0.1–5.1), n=10 | 3.8 (0.6–4.5), n=10 |
| Retirement requested − failure (ms) | 0.0 (0.0–0.1), n=10 | 0.0 (0.0–0.1), n=10 | 0.1 (0.0–1.2), n=10 | 0.1 (0.0–0.4), n=10 |
| Core release requested / NGAP command received − failure (ms) | 0.1, n=10 / 1.6 (1.6–1.8), n=10 | 0.1 (0.0–0.1), n=10 / 1.6 (1.6–1.7), n=10 | 0.1 (0.0–1.3), n=10 / 4.1 (2.6–5.5), n=10 | 0.1 (0.0–0.4), n=10 / 4.0 (3.2–4.7), n=10 |
| UE2's CU context removed (ms) | 2832.2 (2830.2–2835.5), n=10 | 3619.2 (3614.3–3645.2), n=10 | 3247.0 (3240.7–3250.2), n=10 | 3243.8 (3240.4–3249.8), n=10 |
| Release Commands recorded for UE2's DU contexts (senders) | S4 ×10 | S4 ×10 | S7,S6 ×10 | S6 ×10 |
| Commands suppressed (`REL_CMD_SUPPRESSED` sender:reason) | S6:already_commanded ×10 | S6:already_commanded ×10 | S4:already_released ×8; S4:already_released,S6:already_commanded ×2 | – ×7; S6:already_commanded ×3 |
| Largest number of commands for one DU context | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 |
| Release Complete latency, retirement command S4: recorded → matched (ms) | 324.8 (323.0–325.6), n=10 | – | – | – |
| Release Complete latency, core command S6 (ms) | – | – | 139.4 (136.7–142.9), n=10 | 136.4 (134.2–143.1), n=10 |
| Release Complete latency, refresh's source release S7 (ms) | – | – | 2.2 (0.9–3.2), n=10 | – |
| DU: command received → `CLEANUP_COMPLETE` (ms) | 0.5 (0.4–0.7), n=10 | – | 68.7 (0.4–142.1), n=20 | 135.0 (132.9–142.4), n=10 |
| Outstanding command abandoned (`REL_CMD_ORPHANED`) | 0 ×10 | 1 ×10 | 0 ×10 | 0 ×10 |
| Refresh's holding settled by | certificate crel (`HOLDING_SETTLED`) ×10 | certificate reset_ack (`HOLDING_SETTLED`) ×10 | source DU context released (`RESOURCE_RELEASED`) ×10 | intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`) ×10 |
|   … at (ms) | 2832.1 (2830.1–2835.4), n=10 | 10315.4 (10214.5–11921.4), n=10 | 1118.2 (1095.1–1171.3), n=10 | 1972.2 (1847.9–2052.8), n=10 |
| Certificate after the failure (`HOLDING_SETTLED certificate`) | crel ×10 | reset_ack ×10 | crel_recorded ×10 | – ×10 |
|   … at (ms) | 2832.1 (2830.1–2835.4), n=10 | 10315.4 (10214.5–11921.4), n=10 | 3107.9 (3105.4–3110.0), n=10 | – |
| Holding returned before the failure (`RESOURCE_RELEASED` / `SAMECELL_RESOURCES_RETIRED`) at (ms) | – / – | – / – | 1118.2 (1095.1–1171.3), n=10 / – | – / 1972.2 (1847.9–2052.8), n=10 |
| Record collected (`RECORD_COLLECTED`) | 0 ×10 | 1 ×10 | 0 ×10 | 0 ×10 |
| Record at the end (final snapshot: records=) | 1 ×10 | 0 ×10 | 1 ×10 | 1 ×10 |
| Reset: F1 Setup Response → Reset sent (ms) | – | 0.0 (0.0–0.1), n=10 | – | – |
| Reset: admission gate closed → open (`RESET_SENT gate=closed` → `RESET_ACK_SETTLED gate=open`, ms) | – | 0.4 (0.3–0.5), n=10 | – | – |
| Reset: claims certified by the Acknowledge | – ×10 | 1 ×10 | – ×10 | – ×10 |
| Reset: messages added (CU Reset, DU Reset Acknowledge) | – | 2 ×10 | – | – |
| Reset: F1 messages between Setup Response and the Acknowledge (both sides) | – | 4 ×10 | – | – |
| Reset: commands for UE2 on the new association | – | 0 ×10 | – | – |
| Account snapshot after the observation (records / ordinary / broken) | 1/0/0 ×10 | 0/0/0 ×10 | 1/0/0 ×10 | 1/0/0 ×10 |
| State at o+3.0 s / o+2.5 s | STOPPED/ATTACHED-ONLY ×10 | UNKNOWN/UNKNOWN ×10 | UNKNOWN/REFRESH-IN-PROGRESS ×7; ATTACHED-ONLY/REFRESH-IN-PROGRESS ×2; REFRESH-IN-PROGRESS/REFRESH-IN-PROGRESS ×1 | UNKNOWN/REFRESH-IN-PROGRESS ×5; REFRESH-IN-PROGRESS/REFRESH-IN-PROGRESS ×3; ATTACHED-ONLY/REFRESH-IN-PROGRESS ×2 |
| Probe lost (of transmitted) | 35.5 (34–37), n=10 of 45 ×6; 44 ×4 | 36.0 (35–37), n=10 of 45 ×8; 44 ×2 | 3.0 (2–30), n=10 of 45 ×10 | 4.0 (3–31), n=10 of 45 ×10 |
|   … where | after UE2's DU was paused (result.json:du_pause; then failure and retirement) ×342; Xn handover ×14 | after UE2's DU was paused (result.json:du_pause; then failure and retirement) ×345; Xn handover ×18 | at or after the refresh's failure (UE retired) ×63; Xn handover ×17; refresh/handover after o ×3 | at or after the refresh's failure (UE retired) ×91; Xn handover ×16; refresh/handover after o ×10 |

## 3. HELD2 and HELD observed for 65 s

| | HELD2 | HELD-65s |
|---|---|---|
| Runs | 10 | 10 |
| UE2's reservation | ARMED ×10 | INSTALL_REJECTED CAPACITY ×10 |
| Confirmation at the CU (ms) | 1125.8 (1057.0–1153.7), n=10 | – |
| UE1's permit returned | 0 of 10 | 0 of 10 |
| UE1's booking in the snapshot after the observation / at the end (`EBAR_V76_ORDINARY`) | held (state=4, released=0) ×10 / held (state=4, released=0) ×10 | held (state=4, released=0) ×10 / held (state=4, released=0) ×10 |
| Source DU context: UL failure started (ms from o) | -1260.0 (-1283.6 to -1215.9), n=10 | -1249.8 (-1299.5 to -1207.8), n=10 |
| Source DU's release request for the booking's context (ms from o) | – | 47120.2 (46928.4–47682.3), n=10 |
|   … − UL failure start (ms) | – | 48350.6 (48136.2–48973.2), n=10 |
|   … the number it names was held by UE2 | no request | 10 of 10 |
|   … CU reaction within 5 s (events) | – | REL_REQ_IGNORED ×10 |
|   … holder of the number removed at the CU within 5 s | – | 0 ×10 |
|   … UE2 received an RRC Release within 5 s | – | 0 ×10 |
| Source DU context removed by the end of the window | 0 of 10 | 10 of 10 |
| Release Complete for the source context | 0 of 10 | 0 of 10 |
| State at o+3.0 s | REFRESHED ×10 | SERVED-OLD ×10 |
| Window end (ms from o) | 5986.9 (5975.5–6008.0), n=10 | 65993.8 (65952.9–66040.1), n=10 |

## 4. Contention for a permit (FALLBACK, R1REFUSE, R1K2, R1RETRY, RESERVED, RESERVED2)

R1REFUSE/R1K2 and RESERVED/RESERVED2 differ only in K (1 and 2 permits). The per-run order of the refresh's settlement and UE1's booking in RESERVED is checked and listed by `e2e_summarize.py` (`SUMMARY.md` section 2, fields `t_settled_ms`, `other_booked_ms`, `other_booked_minus_settled_ms`).

| | FALLBACK | R1REFUSE | R1K2 | R1RETRY | RESERVED | RESERVED2 |
|---|---|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 | 10 | 10 |
| UE2's reservation | ARMED ×10 | ARMED ×10 | ARMED ×10 | ARMED ×10 | ARMED ×10 | ARMED ×10 |
| UE2's handover request refused for UE1's live holding (`ORDINARY_HO_REFUSED_SOURCE_LOCK`, or `ORDINARY_REFUSED` with local=7) | 0 ×10 | 1 ×10 | 0 ×10 | 1 ×10 | 0 ×10 | 0 ×10 |
| Takeover checks of UE2's request (`EBAR_RIDE_CHECK stage=resource`): refused (code) / passed | – ×10 / 0 ×10 | BUSY ×10 / 0 ×10 | – ×10 / 1 ×10 | BUSY;BUSY;BUSY ×5; BUSY;BUSY ×5 / 1 ×10 | – ×10 / 0 ×10 | – ×10 / 0 ×10 |
| Executor | dedicated ×10 | dedicated ×10 | handover ×10 | handover ×10 | dedicated ×10 | dedicated ×10 |
| Authorized a (ms) | 1703.2 (1700.4–1705.8), n=10 | 1702.3 (1701.0–1704.4), n=10 | 851.2 (851.0–852.6), n=10 | 1101.0 (1050.8–1151.2), n=10 | 1703.2 (1700.9–1704.5), n=10 | 1702.6 (1700.4–1704.7), n=10 |
| Confirmation at the CU (`KEY_CONFIRMED`, ms) | 1981.7 (1890.6–2010.7), n=10 | 1916.8 (1848.1–2024.4), n=10 | 1129.2 (1093.5–1171.9), n=10 | 1364.6 (1302.6–1458.1), n=10 | 1997.7 (1847.7–2027.5), n=10 | 2003.2 (1892.2–2045.1), n=10 |
| Refresh's holding settled by | intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`) ×10 | intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`) ×10 | source DU context released (`RESOURCE_RELEASED`) ×10 | source DU context released (`RESOURCE_RELEASED`) ×10 | intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`) ×10 | intra-cell exchange ended (`SAMECELL_RESOURCES_RETIRED`) ×10 |
|   … at (ms) | 1982.4 (1891.6–2011.8), n=10 | 1918.4 (1848.9–2028.5), n=10 | 1131.4 (1095.5–1175.2), n=10 | 1366.4 (1303.6–1460.8), n=10 | 1998.5 (1849.4–2028.4), n=10 | 2004.0 (1894.6–2046.7), n=10 |
| UE1's requests not admitted in the window (`ORDINARY_DEFERRED` / `ORDINARY_REFUSED`, code) | – ×10 | – ×10 | – ×10 | – ×10 | DEFERRED(CAPACITY);REFUSED(BUSY) ×10 | – ×10 |
|   … number per run | 0.0, n=10 | 0.0, n=10 | 0.0, n=10 | 0.0, n=10 | 8.5 (7–9), n=10 | 0.0, n=10 |
|   … first / last (ms) | – / – | – / – | – / – | – / – | 1201.0 (1200.7–1201.5), n=10 / 1951.0 (1800.8–2001.9), n=10 | – / – |
| UE1 booked (`ORDINARY_BOOKED`, ms) | – | 781.0 (780.8–781.4), n=10 | 781.2 (780.9–782.3), n=10 | 781.0 (780.7–781.8), n=10 | 2052.2 (1900.9–2101.8), n=10 | 1201.2 (1200.7–1202.8), n=10 |
| UE1 booked − refresh's holding settled (ms) | – | -1137.4 (-1247.5 to -1067.8), n=10 | -350.1 (-394.3 to -314.5), n=10 | -585.4 (-679.7 to -522.6), n=10 | 62.4 (5.5–99.6), n=10 | -802.6 (-846.0 to -691.8), n=10 |
| UE1's permit returned (`ORDINARY_RELEASED`, reason) | – ×10 | release_complete ×10 | release_complete ×10 | release_complete ×10 | release_complete ×10 | release_complete ×10 |
|   … booked → returned (ms) | – | 264.5 (247.9–319.3), n=10 | 285.4 (253.5–309.9), n=10 | 269.9 (243.3–355.3), n=10 | 252.9 (247.1–279.1), n=10 | 278.6 (253.5–315.3), n=10 |

## 5. CU UE number reuse and Release Commands per DU context

| | COMPLETING | DROPCONF_FB | DROPCONF_WC | FAILSETTLE | FALLBACK | HELD | HELD-65s | HELD2 | NONCOMPLETE | R1K2 | R1REFUSE | R1RETRY | RESERVED | RESERVED2 | RESET |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Runs | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| UE2 took UE1's CU UE number | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 10 |
| Later UE (RESET) reuses UE2's / UE1's number | – | – | – | – | – | – | – | – | – | – | – | – | – | – | 0 of 10 / 10 of 10 |
| Accepted Completes whose context object differs from their command's | 0 of 30 | 0 of 20 | 0 of 30 | 0 of 20 | 0 of 10 | 0 of 10 | 0 of 10 | 0 of 20 | 0 of 40 | 0 of 30 | 0 of 20 | 0 of 30 | 0 of 20 | 0 of 20 | 0 of 0 |
| Handover requests refused before dispatch (`F1_REQUEST_REFUSED reason`, whole run incl. admission probe) | none | none | none | none | none | none | none | none | none | none | none | none | none | none | cell_missing ×10 |
| Largest number of Release Commands for one DU context | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 0 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 | 1 ×10 |
| `STOP_DECISION` causes | – ×10 | obligation_failure_retire ×10 | obligation_failure_retire ×10 | obligation_failure_retire ×10 | – ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 | ordinary_timeout_retire ×10 | – ×10 | – ×10 | – ×10 | – ×10 | – ×10 | obligation_failure_retire ×10 |

## 6. E1 requests and PDCP re-establishments per procedure of UE2 (o to the end of the window)

| | COMPLETING | DROPCONF_FB | DROPCONF_WC | FAILSETTLE | FALLBACK | HELD | HELD-65s | HELD2 | NONCOMPLETE | R1K2 | R1REFUSE | R1RETRY | RESERVED | RESERVED2 | RESET |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Procedures of UE2 (kind) | handover ×10 | dedicated refresh ×10 | handover ×10 | dedicated refresh ×10 | dedicated refresh ×10 | – ×10 | – ×10 | handover ×10 | handover ×10 | handover ×10 | dedicated refresh ×10 | handover ×10 | dedicated refresh ×10 | dedicated refresh ×10 | dedicated refresh ×10 |
| E1 requests per handover (`EBAR_E1 HO_E1_REQUEST requests=`) | 1 ×10 | – | 1 ×10 | – | – | – | – | 1 ×10 | 1 ×10 | 1 ×10 | – | 1 ×10 | – | – | – |
|   … key_change | 1 ×10 | – | 1 ×10 | – | – | – | – | 1 ×10 | 1 ×10 | 1 ×10 | – | 1 ×10 | – | – | – |
| CU-UP bearer updates / PDCP re-establishments per handover | 1/1 ×10 | – | 1/1 ×10 | – | – | – | – | 1/1 ×10 | 1/1 ×10 | 1/1 ×10 | – | 1/1 ×10 | – | – | – |
| CU-UP bearer updates / PDCP re-establishments per dedicated refresh | – | 1/1 ×10 | – | 1/1 ×10 | 1/1 ×10 | – | – | – | – | – | 1/1 ×10 | – | 1/1 ×10 | 1/1 ×10 | 1/1 ×10 |
| PDCP re-establishments in the window = UE2 procedures | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 | 10 of 10 |
