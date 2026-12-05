# Notes on the bounds printed by CryptoVerif

## The collision term

After the PRF step under K_AMF, the m + 1 values K_gNB0, NH_1, ..., NH_m are uniform, and each is fed back as an
NH input. CryptoVerif compares each NH input with every earlier one (C(m+1, 2) comparisons), charges each
N^2 / |key|, and doubles the sum as it does every term. The result is m(m+1) N^2 / |key|: 2, 6, 12 and 20 for
m = 1, 2, 3, 4, as printed. For m = 1 the single
comparison is NH_1 with K_gNB0 (`Eliminated collisions between r_1 and r Probability: N * N / |key|`
in `results/keysec_chain_m1.log`). The A.8 models for m = 1 to 4 print the same collision terms as the chain models.
The preparation oracle `Oprep` adds no collision term to these models. In the two-refresh models K_gNB0, NH_1 and NH_2
are fed back as NH inputs, as on the m = 2 chain, and the printed term is (6 N^2 + 4 #Oprep1 N) / |key|; the second
summand comes from the calls of `Oprep1`, which recompute NH_2 before refresh 1. In `keysec_chain_m1_rekey` the
further initial K_gNBs are not fed back as NH inputs and their inputs carry the FC byte 0x6E, so they add Nk queries
under K_AMF and no collision term. In the models with `Oother` the values of the other chains are fed back as NH
inputs, and the printed term has further summands in `#Oother`, the number of calls to `Oother`, and Nk.

## Other chains and the second refresh

The bounds as printed in `results/RESULTS.txt` (the same for each of the three AS-key queries of a
`keysec_as` model):

`keysec_chain_m1_rekey`:

    2 * #Oprep * Pprf(time_3, 2 + Np, length(in_star)) + 2 * N * Pprf(time_2, 1, length(in_star)) + 2 * N^2 / |key| + 2 * N * Pprf(time_1, Nk + 3, max(length(in_nh), length(in_kgnb)))

`keysec_chain_m1_multi_distinct`:

    2 * #Oprep * Pprf(time_3, 2 + Np, length(in_star)) + 2 * N * Pprf(time_2, 1, length(in_star)) + (2 * N^2 + 22 * N * #Oother + 16 * #Oother * Nk + 7 * #Oother^2 + 2 * #Oother) / |key| + 2 * N * Pprf(time_1, 4 * Nk + 3, max(length(in_nh), length(in_kgnb)))

`keysec_as_m1_rekey`:

    2 * N * Pprf(time_5, 4, length(in_alg)) + 2 * #Oprep * Pprf(time_4, 2 + Np, length(in_star)) + 2 * N * Pprf(time_3, 4, length(in_alg)) + 2 * N * Pprf(time_2, 1, length(in_star)) + 2 * N^2 / |key| + 2 * N * Pprf(time_1, Nk + 3, max(length(in_nh), length(in_kgnb)))

`keysec_as_m1_multi_distinct`:

    2 * N * Pprf(time_5, 4, length(in_alg)) + 2 * #Oprep * Pprf(time_4, 2 + Np, length(in_star)) + 2 * N * Pprf(time_3, 4, length(in_alg)) + 2 * N * Pprf(time_2, 1, length(in_star)) + (2 * N^2 + 22 * N * #Oother + 16 * #Oother * Nk + 7 * #Oother^2 + 2 * #Oother) / |key| + 2 * N * Pprf(time_1, 4 * Nk + 3, max(length(in_nh), length(in_kgnb)))

`keysec_as_2refresh`:

    2 * N * Pprf(time_8, 4, length(in_alg)) + 2 * N * Pprf(time_7, 4, length(in_alg)) + 2 * #Oprep2 * Pprf(time_6, 2 + Np, length(in_star)) + 2 * N * Pprf(time_5, 4, length(in_alg)) + 2 * N * Pprf(time_4, 1, length(in_star)) + 2 * N * Pprf(time_3, 4, length(in_alg)) + 2 * N * Pprf(time_2, 1, length(in_star)) + (6 * N^2 + 4 * #Oprep1 * N) / |key| + 2 * N * Pprf(time_1, 4, max(length(in_nh), length(in_kgnb)))

`keysec_as_unused_2refresh`:

    secrecy of k_star2:   2 * #Oprep2 * Pprf(time_4, 2 + Np, length(in_star)) + 2 * N * Pprf(time_3, 1, length(in_star)) + 2 * N * Pprf(time_2, 1, length(in_star)) + (6 * N^2 + 4 * #Oprep1 * N) / |key| + 2 * N * Pprf(time_1, 4, max(length(in_nh), length(in_kgnb)))
    secrecy of k2_rrcint: 2 * N * Pprf(time_6, 1, length(in_alg)) + 2 * N * Pprf(time_5, 1, length(in_alg)) + 2 * #Oprep2 * Pprf(time_4, 2 + Np, length(in_star)) + 2 * N * Pprf(time_3, 1, length(in_star)) + 2 * N * Pprf(time_2, 1, length(in_star)) + (6 * N^2 + 4 * #Oprep1 * N) / |key| + 2 * N * Pprf(time_1, 4, max(length(in_nh), length(in_kgnb)))

`#Oprep1` and `#Oprep2` are the numbers of calls to `Oprep1` and `Oprep2` over all UE contexts.

## The factor 2

In `src/compute_state_display_info.ml` of the CryptoVerif 2.13 source, the probability p of a game hop is recorded
as `2 p + Adv_G0` for (one-session) secrecy and `p + Adv_G0` otherwise; `double_if_needed` applies the doubling.
The secrecy advantage is thus the probability that the adversary guesses the test bit minus the probability that it
guesses wrong (2 Pr[correct] - 1), and a hop that moves each probability by at most p moves the difference by at
most 2p. The release manual (docs/manual.pdf) defines the secrecy queries but not this measure; the source code is
the reference here.
