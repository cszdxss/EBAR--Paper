## Comparison with the timer without reservation (TC) and a second implementation (RC)

### Regimes, schemes and selection

The traces come from the held-out trace generator: 20 training and 40 test traces per regime from fixed seeds. The first table lists the nine regimes. Together with the planned starts 40, 100, 300, …, 2300 and 2580 ms that fit before the latest authorization (14 for $D=3.1$ s, 9 for 2.1 s, 6 for 1.6 s) they give 113 configurations.

*Regimes. The last column is the share of keys whose UE makes a qualifying request before the latest authorization, on the test traces.*

| Regime | Differs from the base regime in | Share of keys with a qualifying request |
|---|---|---|
| Base | – (bounded service times, $K=C_{\mathrm{start}}=2$, $D=3.1$ s, six UEs, a key every 600 ms on average) | 0.594 |
| Long-tailed service times | service times with a long tail | 0.594 |
| $K=C_{\mathrm{start}}=1$ | one execution unit and one start per slot | 0.594 |
| $K=C_{\mathrm{start}}=4$ | four units and four starts per slot | 0.594 |
| A key every 400 ms | nine UEs, 3600 keys and 3575 requests | 0.601 |
| 11% qualifying | the qualification flag of a request kept with probability 0.145 | 0.113 |
| 5% qualifying | the flag kept with probability 0.065 | 0.047 |
| $D=2.1$ s | deadline $o+2.1$ s, latest authorization $o+1.6$ s | 0.407 |
| $D=1.6$ s | deadline $o+1.6$ s, latest authorization $o+1.1$ s | 0.289 |

**TC** (timer without reservation) takes on every key and reserves nothing; it admits a start on the number of procedures executing and the start credit. At $o$ plus the planned start and the key's jitter it starts the dedicated refresh if fewer than $K$ procedures are executing and a start credit is left in the slot; otherwise it retries every 10 ms until the latest authorization and then gives up. A qualifying request of the UE that arrives while the key is open carries the refresh and cancels the timer; a non-qualifying request proceeds as an ordinary handover. A newer key of the same UE replaces an open older one, and TC defers a start on a UE that is executing a procedure. Each of its procedures frees its permit at its true end in the trace. **RC** is a second implementation of the reservation design, written separately from the account code: it reserves the start window and the holding interval of a refresh at $o$, admits every start, also of an ordinary handover, against its reservations, lets a qualifying handover replace the reservation by compare-and-swap with a recheck, releases a holding on its release event, retries a refresh that cannot start at its planned start, plans a key that arrives while its UE executes a procedure after that procedure's envelope, and tries further starts at admission. **WC** is EBAR with one planned start on the account code, the form that ran on the test bed. **WC-S** is WC with further starts at admission, and **WC-SB** is WC-S also for a key that arrives while its UE executes a procedure, which the runner otherwise refuses before it asks the account. WC, WC-S, WC-SB and RC move a UE first and re-plan other UEs' reservations by the two rules of `experiments/simulation/README.md`. The parameter of every scheme is a planned start, counted from $o$. TC and WC use it alone. RC, WC-S and WC-SB try it first and then further starts 100, 200, … ms later and earlier, alternately, between $o+40$ ms and the latest authorization less the jitter; a comparison at the same planned start therefore gives every scheme the same parameter, and a scheme with further starts may reserve at another start. Every scheme takes its setting from the training traces by the rule of the held-out studies: the most keys confirmed by $d$ plus satisfied targets, then fewer procedures, then the smaller setting.

### The same planned start

*Planned start 1100 ms (900 ms for $D=1.6$ s), totals over the 40 test traces: keys confirmed by $d$ / dedicated synchronizations / satisfied targets / requests delayed at least once. Paired differences with 95% intervals (10,000 bootstrap resamples of whole traces).*

| Regime | TC | RC | RC without further starts | WC | WC-SB | WC-SB − TC: confirmed | WC-SB − TC: dedicated | WC-SB − TC: targets |
|---|---|---|---|---|---|---|---|---|
| Base | 2400 / 1930 / 2364 / 418 | 2400 / 1893 / 2363 / 527 | 2346 / 1848 / 2364 / 507 | 2297 / 1811 / 2364 / 499 | 2400 / 1893 / 2363 / 527 | +0 (+0 … +0) | −37 (−49 … −25) | −1 (−3 … +0) |
| Long-tailed service times | 2400 / 1935 / 2364 / 532 | 2398 / 1882 / 2361 / 654 | 2324 / 1827 / 2362 / 618 | 1849 / 1494 / 2187 / 645 | 1882 / 1518 / 2166 / 668 | −518 (−632 … −407) | −417 (−504 … −335) | −198 (−263 … −136) |
| $K=C_{\mathrm{start}}=1$ | 2397 / 2101 / 1947 / 1374 | 1820 / 1163 / 1823 / 1336 | 1122 / 814 / 2306 / 1127 | 1116 / 815 / 2302 / 1130 | 1820 / 1163 / 1823 / 1336 | −577 (−594 … −560) | −938 (−981 … −897) | −124 (−185 … −59) |
| $K=C_{\mathrm{start}}=4$ | 2400 / 1930 / 2364 / 244 | 2400 / 1930 / 2364 / 282 | 2400 / 1930 / 2364 / 282 | 2349 / 1888 / 2364 / 278 | 2400 / 1930 / 2364 / 282 | +0 (+0 … +0) | +0 (+0 … +0) | +0 (+0 … +0) |
| A key every 400 ms | 3600 / 2978 / 3570 / 985 | 3559 / 2401 / 3170 / 1772 | 2347 / 1851 / 3574 / 900 | 2330 / 1837 / 3573 / 893 | 3559 / 2401 / 3170 / 1772 | −41 (−53 … −30) | −577 (−628 … −530) | −400 (−443 … −357) |
| 11% qualifying | 2400 / 2319 / 2364 / 467 | 2400 / 2307 / 2352 / 921 | 2269 / 2187 / 2363 / 852 | 2229 / 2150 / 2363 / 839 | 2400 / 2307 / 2352 / 921 | +0 (+0 … +0) | −12 (−21 … −4) | −12 (−19 … −6) |
| 5% qualifying | 2400 / 2368 / 2364 / 473 | 2400 / 2363 / 2352 / 975 | 2259 / 2225 / 2363 / 898 | 2221 / 2188 / 2363 / 884 | 2400 / 2363 / 2352 / 975 | +0 (+0 … +0) | −5 (−11 … +0) | −12 (−19 … −6) |
| $D=2.1$ s | 2400 / 1930 / 2364 / 418 | 2400 / 1864 / 2358 / 933 | 2400 / 1864 / 2358 / 933 | 2360 / 1838 / 2358 / 923 | 2400 / 1864 / 2358 / 933 | +0 (+0 … +0) | −66 (−84 … −49) | −6 (−11 … −2) |
| $D=1.6$ s | 2376 / 1992 / 2364 / 384 | 2400 / 1960 / 2354 / 962 | 2400 / 1960 / 2354 / 962 | 2337 / 1909 / 2356 / 939 | 2400 / 1960 / 2354 / 962 | +24 (+15 … +34) | −32 (−49 … −16) | −10 (−17 … −4) |

*All 113 configurations, each scheme against TC at the same planned start (totals over the 40 traces).*

| Scheme | Fewer dedicated synchronizations than TC | At least as many keys confirmed | Both | Both, and at least as many targets | Fewer dedicated per confirmed key |
|---|---|---|---|---|---|
| RC | 95 | 82 | 65 | 25 | 97 |
| RC without further starts | 96 | 38 | 21 | 4 | 96 |
| WC-SB | 96 | 71 | 55 | 21 | 89 |
| WC-S | 110 | 2 | 0 | 0 | 90 |
| WC | 110 | 2 | 0 | 0 | 88 |

RC's count in the column Both is 55 in the configurations with bounded service times, where it has WC-SB's totals, and 10 of the 14 with long-tailed service times.

WC-SB executes fewer dedicated synchronizations than TC and confirms at least as many keys in 13 of 14 planned starts of the regime Base, 4 of 14 planned starts of the regime $K=C_{\mathrm{start}}=4$, 12 of 14 planned starts of the regime 11% qualifying, 12 of 14 planned starts of the regime 5% qualifying, 8 of 9 planned starts of the regime $D=2.1$ s, 6 of 6 planned starts of the regime $D=1.6$ s; TC confirms more keys in 42 configurations. RC and WC-SB have the same keys confirmed, satisfied targets, dedicated synchronizations and procedures on every one of the 40 traces in 99 configurations, which are all those with bounded service times. With EBAR's handling choices in place of its own (no retry after the planned start, refusal of a key whose UE is executing a procedure, admission against the complete claim family, failure of a refresh still held at start plus $L$, the record kept after a failure, no further refresh for a UE whose committed task failed), RC has WC's four totals in 100 of the 113 configurations and on every trace of these; the four that differ are in the regime with long-tailed service times.

### Commitments, the bound, own settings, long tails and a burst

*Keys taken on at $o$ and not confirmed by $d$, over the 99 configurations with bounded service times.*

| Scheme | Configurations with such keys | Such keys | When such a key is known |
|---|---|---|---|
| TC | 28 of 99 | 1719 | at the latest authorization or at $d$ |
| RC | 0 of 99 | 0 | – |
| RC without further starts | 0 of 99 | 0 | – |
| WC | 0 of 99 | 0 | – |
| WC-S | 0 of 99 | 0 | – |
| WC-SB | 0 of 99 | 0 | – |

In the 28 configurations in which TC leaves such keys, TC confirms 67881 keys and WC-SB 60155, which refuses 9445 at $o$; 14 of the 28 have one execution unit. In the 14 with $K≥2$, the two latest planned starts of each grid, WC-SB confirms 35,305 keys and refuses 695 at $o$, and TC confirms 35,052 and leaves 948 unconfirmed.

**The bound.** With one planned start every confirmed key of WC is confirmed within $t_{\mathrm{due}}+J+B_{\mathrm{svc}}$ in all 99 configurations with bounded service times. The largest confirmation delay exceeds that bound in 89 configurations for TC, in 61 for RC (53 without further starts), in 57 for WC-S and in 61 for WC-SB. A key that is not confirmed by $d$ has no confirmation time in the simulation and enters no delay statistic.

*Each scheme at its own training-selected setting: planned start (for RC with the flag for further starts) / keys confirmed by $d$ / dedicated synchronizations / satisfied targets / mean confirmation delay of the confirmed keys in ms.*

| Regime | TC | RC | WC | WC-S | WC-SB | WC-SB − TC: dedicated | WC − TC: dedicated | WC − TC: confirmed |
|---|---|---|---|---|---|---|---|---|
| Base | 2100 / 2400 / 1581 / 2364 / 1961 | 2580, no further starts / 2400 / 1425 / 2364 / 2295 | 1500 / 2344 / 1706 / 2361 / 1549 | 1500 / 2344 / 1706 / 2361 / 1549 | 2580 / 2400 / 1425 / 2364 / 2295 | −156 (−186 … −127) | +125 (+95 … +157) | −56 (−70 … −43) |
| Long-tailed service times | 1500 / 2400 / 1780 / 2363 / 1607 | 40, further starts / 2400 / 2331 / 2364 / 427 | 2300 / 1964 / 1253 / 2194 / 2151 | 2300 / 1968 / 1256 / 2194 / 2149 | 2100 / 2000 / 1316 / 2195 / 2005 | −464 (−528 … −402) | −527 (−583 … −472) | −436 (−524 … −349) |
| $K=C_{\mathrm{start}}=1$ | 2100 / 2379 / 1672 / 2186 / 2106 | 100, further starts / 1858 / 1237 / 1837 / 1904 | 40 / 1274 / 1254 / 2350 / 265 | 2580 / 1542 / 931 / 2080 / 2170 | 100 / 1858 / 1237 / 1837 / 1904 | −435 (−477 … −394) | −418 (−469 … −367) | −1105 (−1150 … −1062) |
| $K=C_{\mathrm{start}}=4$ | 2100 / 2400 / 1581 / 2364 / 1953 | 2580, no further starts / 2400 / 1438 / 2364 / 2259 | 2580 / 2346 / 1407 / 2364 / 2259 | 2580 / 2346 / 1407 / 2364 / 2259 | 2580 / 2400 / 1438 / 2364 / 2259 | −143 (−170 … −117) | −174 (−203 … −145) | −54 (−69 … −40) |
| A key every 400 ms | 2100 / 3600 / 2426 / 3575 / 2003 | 40, further starts / 3580 / 2725 / 3298 / 1394 | 40 / 3000 / 2964 / 3575 / 260 | 40 / 3491 / 2721 / 3349 / 1297 | 40 / 3580 / 2725 / 3298 / 1394 | +299 (+241 … +356) | +538 (+487 … +587) | −600 (−651 … −552) |
| 11% qualifying | 2100 / 2400 / 2266 / 2364 / 2262 | 100, further starts / 2400 / 2381 / 2364 / 409 | 1500 / 2341 / 2238 / 2342 / 1714 | 1100 / 2343 / 2255 / 2354 / 1402 | 100 / 2400 / 2381 / 2364 / 409 | +115 (+95 … +137) | −28 (−50 … −5) | −59 (−76 … −43) |
| 5% qualifying | 2100 / 2400 / 2338 / 2364 / 2295 | 100, further starts / 2400 / 2391 / 2364 / 411 | 1500 / 2343 / 2301 / 2337 / 1731 | 700 / 2340 / 2315 / 2358 / 1085 | 100 / 2400 / 2391 / 2364 / 411 | +53 (+41 … +66) | −37 (−57 … −17) | −57 (−74 … −41) |
| $D=2.1$ s | 1100 / 2400 / 1930 / 2364 / 1220 | 500, further starts / 2400 / 2155 / 2363 / 737 | 1100 / 2360 / 1838 / 2358 / 1200 | 1100 / 2360 / 1838 / 2358 / 1200 | 500 / 2400 / 2155 / 2363 / 737 | +225 (+196 … +253) | −92 (−110 … −75) | −40 (−51 … −29) |
| $D=1.6$ s | 700 / 2398 / 2097 / 2364 / 878 | 500, further starts / 2400 / 2156 / 2362 / 729 | 900 / 2337 / 1909 / 2356 / 1032 | 100 / 2332 / 2263 / 2364 / 338 | 500 / 2400 / 2156 / 2362 / 729 | +59 (+43 … +75) | −188 (−215 … −161) | −61 (−75 … −48) |

*Base regime, each scheme at its own training-selected setting: totals over the 40 test traces.*

| Scheme | Planned start (ms) | Keys confirmed by $d$ | Dedicated synchronizations | Handover requests delayed at least once | Mean confirmation delay (ms) |
|---|---|---|---|---|---|
| ED-S | – | 2333 | 2333 | 560 | 284.9 |
| TC | 2100 | 2400 | 1581 | 345 | 1961.3 |
| WC-SB | 2580 | 2400 | 1425 | 738 | 2294.8 |
| WC | 1500 | 2344 | 1706 | 629 | 1549.3 |

The selection rule has no term for waiting. It gives TC the longest wait at which TC still confirms every key and loses no target, and it gives WC, WC-S and WC-SB a shorter wait where their satisfied targets fall as the wait grows, because a UE with a reserved refresh does not start a non-qualifying handover. In the base regime TC then executes 156 more dedicated synchronizations than WC-SB and confirms its keys 334 ms earlier on average.

**Few qualifying requests.** Against ED-S, WC at its own setting executes 95 fewer dedicated synchronizations (70–119; 4.1% of ED-S's 2333) and satisfies 22 fewer targets in the regime 11% qualifying and 32 fewer dedicated synchronizations (11–53; 1.4% of ED-S's 2333) and satisfies 27 fewer targets in the regime 5% qualifying.

In the base regime WC at 2300 ms confirms 2340 keys with 877 fewer dedicated synchronizations than ED-S (37.6%; 835–920).

*Long-tailed service times, planned start 2300 ms, no further starts.*

| Scheme | Taken on | Refused at $o$ | Confirmed by $d$ | Taken on, not confirmed | Dedicated | Satisfied targets | Traces with an account stop (WC) or an over-committed claim family (RC) | UE contexts released |
|---|---|---|---|---|---|---|---|---|
| TC | 2400 | 0 | 2340 | 60 | 1497 | 2364 | 0 of 40 | – |
| RC | 2378 | 22 | 2338 | 40 | 1472 | 2357 | 35 of 40 | – |
| WC | 2028 | 372 | 1964 | 64 | 1253 | 2194 | 33 of 40 | – |
| Emulation of the contract, UE context retired after 2 s | 2261 | 139 | 2193 | 68 | 1395 | 2346 | 34 of 40 | 68 |

In the simulation a UE whose committed refresh failed gets no further refresh and no ordinary handover for the rest of the trace. The last row lifts that restriction 2 s after the failure and counts one released UE context per committed, unconfirmed failure, as the CU's retirement of a failed context does. It runs on RC with EBAR's handling choices, which without the lift gives 1964 keys, 1253 dedicated synchronizations and 2175 targets against the account code's 1964, 1253 and 2194.

*A burst of 12 fresh NHs at one instant, $K=C_{\mathrm{start}}=2$, bounded service times, no later handover of the 12 UEs; 40 test traces, 480 keys; own settings.*

| Scheme | Taken on | Refused at $o$ | Confirmed by $d$ | Taken on, not confirmed | When the unserved keys are known | Satisfied targets |
|---|---|---|---|---|---|---|
| TC | 480 | 0 | 444 | 36 | 2598 ms after $o$ | 186 / 200 |
| RC | 234 | 246 | 234 | 0 | at $o$ | 182 / 200 |
| WC-S | 234 | 246 | 234 | 0 | at $o$ | 182 / 200 |
| WC | 80 | 400 | 80 | 0 | at $o$ | 200 / 200 |

The burst was run with WC-S. No UE of the burst is executing a procedure at $o$, so the rule that WC-SB adds for such a UE does not apply to these keys. With one planned start all reservations of the burst fall on one instant.

**Where a refresh is carried.** A recording layer on the simulation's runner assigns every refresh that WC accepted to one outcome. A handover of the UE counts when it is outstanding at some instant between $o$ and the latest authorization; a request that names the cell its UE is in needs no handover and does not count. The last table gives the base regime at three planned starts.

*Base regime, WC, totals over the 40 test traces: accepted refreshes by outcome. Columns 3 to 9: carried by a handover; the UE has no handover before $d$; a handover comes only after the latest authorization; a handover meets the refresh after it was committed or completed; the request does not qualify; the request has less than its service time of validity left; the account refuses the replacement. Shares are of the accepted refreshes.*

| Planned start | Accepted | Carried | No handover before $d$ | Only after the latest authorization | After the refresh was committed or completed | Request not qualified | Request validity too short | Account refused |
|---|---|---|---|---|---|---|---|---|
| 900 ms | 2245 | 388 (17.3%) | 1104 (49.2%) | 133 (5.9%) | 583 (26.0%) | 37 (1.6%) | 0 (0.0%) | 0 (0.0%) |
| 1100 ms | 2297 | 486 (21.2%) | 1123 (48.9%) | 131 (5.7%) | 507 (22.1%) | 50 (2.2%) | 0 (0.0%) | 0 (0.0%) |
| 2580 ms | 2319 | 941 (40.6%) | 1127 (48.6%) | 132 (5.7%) | 5 (0.2%) | 114 (4.9%) | 0 (0.0%) | 0 (0.0%) |

At 1100 ms a handover carries 486 of the 2297 accepted refreshes. For 1123 the UE has no handover before $d$, and for 507 the handover comes after the dedicated refresh was committed at its planned start; for 0 the account refuses the replacement. At 2580 ms the handover finds the refresh still armed in all but 5 cases and carries 941 of 2319. A later planned start thus lets a handover carry more refreshes, and the keys are confirmed later (see the trade-off figure). Of the 103 keys that WC refuses at $o$ at 1100 ms, 54 carry the runner's code for a UE that is executing a procedure or has an open key and 49 are refused for capacity. The share in the table of regimes counts qualifying requests in the trace, whether or not they need a handover: at 1100 ms, 1543 of the 2364 requests needed one when they were handled. Counted on handovers, 45.4% of the accepted refreshes had one of their UE outstanding between $o$ and the latest authorization.

