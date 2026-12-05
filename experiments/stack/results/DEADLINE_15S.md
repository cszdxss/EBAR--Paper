# The four modes with a deadline of 15 s (LW_ED, LW_WD, LW_MR, LW_WC; K = 2)

Times in ms from o; d = o + 15000.0 ms. Outcome as expected in 16 of 16 runs.

| Mode | Round | Executor | UE2's synchronizations | Planned start | Authorized | Key confirmed | Margin to d | UE2's requests refused while reserved | UE2's handover taken up |
|---|---|---|---|---|---|---|---|---|---|
| ED | r01 | dedicated | intra-cell refresh, handover | 26.4 | 30.6 | 334.5 | 14665.5 | 0 | 11301.0 |
| ED | r02 | dedicated | intra-cell refresh, handover | 28.3 | 32.2 | 228.6 | 14771.4 | 0 | 11301.6 |
| ED | r03 | dedicated | intra-cell refresh, handover | 27.2 | 30.9 | 180.7 | 14819.3 | 0 | 11301.6 |
| ED | r04 | dedicated | intra-cell refresh, handover | 25.2 | 28.2 | 213.3 | 14786.7 | 0 | 11300.9 |
| WD | r01 | dedicated | intra-cell refresh, handover | 14000.0 | 14002.3 | 14329.1 | 670.9 | 28 | 14400.7 |
| WD | r02 | dedicated | intra-cell refresh, handover | 14000.0 | 14002.7 | 14153.4 | 846.6 | 28 | 14201.9 |
| WD | r03 | dedicated | intra-cell refresh, handover | 14000.0 | 14001.8 | 14289.3 | 710.7 | 28 | 14300.9 |
| WD | r04 | dedicated | intra-cell refresh, handover | 14000.0 | 14003.0 | 14316.8 | 683.2 | 28 | 14401.0 |
| MR | r01 | dedicated | handover, intra-cell refresh | 14000.0 | 11563.4 | 11851.0 | 3149.0 | 0 | 11301.8 |
| MR | r02 | dedicated | handover, intra-cell refresh | 14000.0 | 11567.1 | 11748.9 | 3251.1 | 0 | 11302.8 |
| MR | r03 | dedicated | handover, intra-cell refresh | 14000.0 | 11680.7 | 11827.1 | 3172.9 | 0 | 11301.1 |
| MR | r04 | dedicated | handover, intra-cell refresh | 14000.0 | 11580.1 | 11720.2 | 3279.8 | 0 | 11301.0 |
| WC | r01 | handover | handover | 14000.0 | 11302.9 | 11590.1 | 3409.9 | 0 | 11303.1 |
| WC | r02 | handover | handover | 14000.0 | 11300.9 | 11554.4 | 3445.6 | 0 | 11301.0 |
| WC | r03 | handover | handover | 14000.0 | 11300.7 | 11603.8 | 3396.2 | 0 | 11301.0 |
| WC | r04 | handover | handover | 14000.0 | 11301.1 | 11561.2 | 3438.8 | 0 | 11301.3 |
