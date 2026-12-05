# User-plane outage of the refreshed UE in the 20 ms probe rounds

Rounds of the four modes with the option `--probe-interval-ms 20`: echo request every 20 ms from the UPF to UE2. Times in ms from $o$.

Counted over all requests sent in $[o, o+5\,\mathrm{s}]$ (send time of an unanswered request interpolated between its answered neighbours; before the first answered request, extrapolated with the local send interval). "Time without replies" is the total length, inside the interval, of the stretches longer than 100 ms without an echo reply; a stretch in progress at $o$ is counted from $o$.

| Round | Mode | Requests sent in the interval | Without reply | × 20 ms | First reply after $o$ | Time without replies | Sum of $I_{UL}$ | Lost in the summary's count |
|---|---|---|---|---|---|---|---|---|
| u01 | ED | 224 | 6 | 120.0 | 471.0 | 641.0 | 301.3 | 6 |
| u01 | WD | 217 | 15 | 300.0 | 189.9 | 856.5 | 359.3 | 15 |
| u01 | MR | 218 | 8 | 160.0 | 159.1 | 835.3 | 310.3 | 8 |
| u01 | WC | 218 | 2 | 40.0 | 172.9 | 621.4 | 170.2 | 2 |
| u02 | ED | 217 | 8 | 160.0 | 519.2 | 957.5 | 305.7 | 8 |
| u02 | WD | 216 | 15 | 300.0 | 171.9 | 853.2 | 365.7 | 15 |
| u02 | MR | 219 | 7 | 140.0 | 182.7 | 927.5 | 273.3 | 7 |
| u02 | WC | 218 | 1 | 20.0 | 152.8 | 456.5 | 128.9 | 1 |
| u03 | ED | 215 | 10 | 200.0 | 522.4 | 833.5 | 368.3 | 10 |
| u03 | WD | 218 | 3 | 60.0 | 58.3 | 686.7 | 358.3 | 3 |
| u03 | MR | 215 | 8 | 160.0 | 110.7 | 863.1 | 302.8 | 8 |
| u03 | WC | 219 | 1 | 20.0 | 157.3 | 428.2 | 133.6 | 1 |
| u04 | ED | 219 | 8 | 160.0 | 456.4 | 807.8 | 317.0 | 8 |
| u04 | WD | 219 | 9 | 180.0 | 179.1 | 720.0 | 310.6 | 9 |
| u04 | MR | 216 | 7 | 140.0 | 151.0 | 906.9 | 306.0 | 7 |
| u04 | WC | 222 | 1 | 20.0 | 163.8 | 444.9 | 155.5 | 1 |
| u05 | ED | 218 | 9 | 180.0 | 497.7 | 765.5 | 301.3 | 9 |
| u05 | WD | 216 | 8 | 160.0 | 59.6 | 729.2 | 279.3 | 8 |
| u05 | MR | 219 | 15 | 300.0 | 183.6 | 831.0 | 348.9 | 15 |
| u05 | WC | 220 | 1 | 20.0 | 160.9 | 470.1 | 130.3 | 1 |
| u06 | ED | 222 | 10 | 200.0 | 489.6 | 789.4 | 295.3 | 10 |
| u06 | WD | 218 | 15 | 300.0 | 176.4 | 837.4 | 311.3 | 15 |
| u06 | MR | 213 | 10 | 200.0 | 159.3 | 1013.8 | 353.8 | 10 |
| u06 | WC | 223 | 3 | 60.0 | 178.2 | 489.8 | 132.2 | 3 |
| u07 | ED | 219 | 10 | 200.0 | 496.8 | 854.4 | 377.1 | 10 |
| u07 | WD | 218 | 16 | 320.0 | 159.1 | 844.7 | 370.3 | 16 |
| u07 | MR | 214 | 7 | 140.0 | 163.8 | 893.7 | 262.0 | 7 |
| u07 | WC | 216 | 1 | 20.0 | 159.3 | 519.4 | 176.5 | 1 |
| u08 | ED | 221 | 8 | 160.0 | 450.4 | 769.2 | 310.5 | 8 |
| u08 | WD | 220 | 9 | 180.0 | 175.0 | 761.6 | 298.7 | 9 |
| u08 | MR | 216 | 12 | 240.0 | 157.2 | 981.7 | 315.6 | 12 |
| u08 | WC | 220 | 1 | 20.0 | 153.1 | 456.9 | 173.9 | 1 |

Means per mode over these rounds:

| Mode | Without reply × 20 ms | First reply after $o$ | Time without replies | Sum of $I_{UL}$ |
|---|---|---|---|---|
| ED | 172.5 | 487.9 | 802.3 | 322.1 |
| WD | 225.0 | 146.2 | 786.2 | 331.7 |
| MR | 185.0 | 158.4 | 906.6 | 309.1 |
| WC | 27.5 | 162.3 | 485.9 | 150.1 |

Differences within a round, mean (95% paired $t$ interval):

| Difference | Requests without reply × 20 ms | Time without replies | First reply after $o$ | Sum of $I_{UL}$ |
|---|---|---|---|---|
| WD − WC | 197.5 (124.1 … 270.9); range 40.0 … 300.0; positive in 8 of 8 | 300.3 (255.0 … 345.5); range 235.1 … 396.7; positive in 8 of 8 | -16.1 (-60.1 … 27.8); range -101.3 … 21.9; positive in 4 of 8 | 181.6 (149.8 … 213.3); range 124.8 … 236.8; positive in 8 of 8 |
| ED − WC | 145.0 (118.6 … 171.4); range 80.0 … 180.0; positive in 8 of 8 | 316.4 (201.0 … 431.8); range 19.6 … 501.0; positive in 8 of 8 | 325.6 (300.5 … 350.8); range 292.6 … 366.4; positive in 8 of 8 | 172.0 (143.9 … 200.0); range 131.2 … 234.7; positive in 8 of 8 |
| MR − WC | 157.5 (107.4 … 207.6); range 120.0 … 280.0; positive in 8 of 8 | 420.7 (334.5 … 507.0); range 213.9 … 524.8; positive in 8 of 8 | -3.9 (-24.4 … 16.6); range -46.6 … 29.9; positive in 4 of 8 | 159.0 (121.7 … 196.2); range 85.5 … 221.6; positive in 8 of 8 |
