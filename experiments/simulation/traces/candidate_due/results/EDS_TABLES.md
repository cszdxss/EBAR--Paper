*Bounded service times, totals over the 40 test traces.*

| Mode | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Refreshes carried by a handover | Mean key delay $q-o$ (ms) |
|---|---|---|---|---|---|---|
| ED | 2217 | 2364 | 3738 | 2217 | 0 | 244.2 |
| ED-S | 2333 | 2364 | 3853 | 2333 | 0 | 284.9 |
| WD | 2338 | 2264 | 3717 | 2338 | 0 | 1103.6 |
| MR | 2342 | 2290 | 3757 | 2342 | 0 | 1089.2 |
| MR-flex | 2323 | 2348 | 3808 | 2323 | 0 | 1083.2 |
| WC, 900 ms | 2245 | 2364 | 3377 | 1857 | 388 | 1122.6 |
| WC, 1500 ms | 2344 | 2361 | 3220 | 1706 | 638 | 1549.3 |

*Bounded service times: paired differences over the 40 traces, totals with 95% intervals.*

| Difference | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Mean key delay (ms) |
|---|---|---|---|---|---|
| ED-S − ED | +116 (94 to 139) | 0 | +115 (93 to 137) | +116 (94 to 139) | +40.7 (31.7 to 50.6) |
| WC, 1500 ms − ED-S | +11 (0 to 22) | −3 (−7 to 0) | −633 (−668 to −601) | −627 (−659 to −598) | +1264.5 (1246.7 to 1281.7) |
| WC, 900 ms − ED-S | −88 (−108 to −68) | 0 | −476 (−510 to −442) | −476 (−509 to −444) | +838.4 (824.2 to 852.7) |
| MR-flex − ED-S | −10 (−28 to 8) | −16 (−25 to −8) | −45 (−70 to −22) | −10 (−28 to 8) | +798.4 (786.7 to 809.6) |

WC at 1500 ms against ED-S: 16.4% fewer physical procedures (15.7 to 17.2) and 26.9% fewer dedicated synchronizations (25.6 to 28.2); fewer dedicated synchronizations in 40 of 40 traces, fewer satisfied targets in 3, a longer mean key delay in 40.

*ED against ED-S key by key, bounded service times, the 2400 keys of the 40 test traces. Offset: ED-S's planned start minus $o$.*

| Keys | Number | Detail |
|---|---|---|
| refused by ED for capacity | 122 | 122 of them admitted by ED-S |
| refused by ED because the UE executes a handover | 61 | 3 of them admitted by ED-S |
| admitted by ED, refused by ED-S because the UE executes a handover | 9 | |
| started by ED-S later than $o+40$ ms | 172 | offset median 640 ms, largest 840 ms |
| of these, refused by ED | 122 | 121 for capacity, 1 for a busy UE |
| of these, started by ED at $o+40$ ms | 50 | confirmed after 812 ms on average under ED-S, 240 ms under ED |
| refused by ED for capacity, started by ED-S at $o+40$ ms | 1 | |

*Long-tailed service times, totals over the 40 test traces.*

| Mode | Timely keys | Satisfied targets | Physical procedures | Dedicated synchronizations | Traces with an account stop | Traces stopped at the end | FAILED tasks |
|---|---|---|---|---|---|---|---|
| ED | 1870 | 2176 | 3259 | 1920 | 0 | 0 | 50 |
| ED-S | 1938 | 2170 | 3319 | 1989 | 12 | 0 | 51 |
| WD | 1862 | 2074 | 3115 | 1916 | 34 | 0 | 56 |
| MR | 1844 | 2102 | 3129 | 1898 | 34 | 0 | 56 |
| MR-flex | 1780 | 2155 | 3137 | 1834 | 33 | 0 | 57 |
| WC | 1761 | 2172 | 2828 | 1498 | 31 | 0 | 55 |
| WC, 2300 ms | 1964 | 2194 | 2593 | 1253 | 33 | 0 | 57 |
