# CryptoVerif models of key secrecy

`../proverif/keysep.pv` shows with perfect cryptography that the key taken into use after the refresh is secret from
the previous source. The models here prove the same property in the computational model, with CryptoVerif 2.13
[Blanchet 2008]. The KDF of TS 33.220 Annex B.2.0 is assumed to be a pseudorandom function (PRF), and CryptoVerif
prints the probability bound.

The adversary also gets the keys that the CU derived from the fresh NH for Xn preparations that ended before the
handover command was dispatched, any number of them. The key that is sent goes toward a (PCI, ARFCN) pair that
differs from the pair of every such preparation. The models cover:

- NH chains in which the previous source's NH is the first to the fourth of the chain (m = 1 to 4);
- the AS keys derived from the key (TS 33.501 Annex A.8), after the key confirmation has been seen;
- a second refresh in the same UE context;
- on the chain with m = 1, values of other chains under the same K_AMF.

    sh run.sh                                         # cryptoverif on PATH
    CRYPTOVERIF=/path/to/cryptoverif sh run.sh
    /path/to/cryptoverif keysec_prf.ocv               # one model

`run.sh` runs the 56 models listed in `EXPECTED.txt` (20 models and 36 must-fail controls). It writes the full
CryptoVerif output of each to `results/<model>.log` and the `RESULT` lines to `results/RESULTS.txt`, then compares
the 102 query results with `EXPECTED.txt`: one line per query, also saved in `results/CHECK.txt`, exit status 0
when all match. The whole run takes under a minute (wall time per model in `results/RESULTS.txt`). The longest is
`ctrl_chain_m1_multi_samecount_distinct` (11 s), then `keysec_rom` and its control (4 s each).

Two scripts write models by string replacement. `gen_as_m34.py` writes the m = 3 and m = 4 versions
of `keysec_as`, `keysec_as_unused`, `ctrl_as_kstar` and `ctrl_as_nodist` from the m = 2 files.
`gen_no_pair_check.py` writes the control `ctrl_<name>_no_pair_check.ocv` of each of the 20 models
`keysec_<name>.ocv`; run it after `gen_as_m34.py`.

    python3 gen_as_m34.py [SRC_DIR [OUT_DIR]]         # both default to this directory
    python3 gen_no_pair_check.py [SRC_DIR [OUT_DIR]]

## Tool

CryptoVerif 2.13, source release `cryptoverif2.13.tar.gz` from
https://bblanche.gitlabpages.inria.fr/CryptoVerif/ (CeCILL-B), built under Ubuntu 24.04 with `./build` (native code,
OCaml 4.14.1) in the unpacked source directory. The binary reads its library `default.ocvl` from that directory.
`results/VERSION.txt` holds the version banner.
The models use the oracle front-end (`.ocv`) and the library macros `PRF`, `PRF_2` and `ROM_hash_2`.

## What is modelled

The derivations of TS 33.501 Annex A.9, A.10, A.11 and A.8:

    K_gNB0   = KDF(K_AMF, 0x6E || NAS COUNT)          initial KgNB (A.9)
    NH_1     = KDF(K_AMF, 0x6F || K_gNB0)             NH chain (A.10)
    NH_j+1   = KDF(K_AMF, 0x6F || NH_j)
    NH_fresh = KDF(K_AMF, 0x6F || NH_prev)            K_AMF secret; NH_prev known to the adversary
    K_ref    = KDF(NH_fresh, 0x70 || PCI_P || ARFCN_P) key of a refused preparation, given to the adversary
    K*       = KDF(NH_fresh, 0x70 || PCI_C || ARFCN_C) vertical derivation (A.11), (PCI_C, ARFCN_C) not a
                                                      pair of any refused preparation
    K_x      = KDF(K*, 0x69 || P0 || P1)              AS keys (A.8): P0 = algorithm type distinguisher
                                                      (0x03 RRC-enc, 0x04 RRC-int, 0x05 UP-enc, 0x06 UP-int),
                                                      P1 = algorithm identity

The adversary is the previous source of the Xn handover. It holds `NH_prev`, the m-th NH of the chain, every
earlier value on the chain, and `K_target`, the key derived from NH_prev for the target. It chooses the NAS COUNT
and the cell parameters, so one model covers both the dedicated intra-cell handover (same cell) and a handover that
takes the refresh over (another cell). N UE contexts run in parallel, each with its own K_AMF.

Next to the refresh oracle `Orefresh`, the oracle `Oprep` may be called up to Np times per UE context, for any Np.
Each call derives K_ref from the same fresh NH toward a pair (PCI_P, ARFCN_P) chosen by the adversary and returns
it. K_ref stands for the key of an Xn preparation that ended before the commit point; the gNB that refused the
preparation knows it. `Oprep` is refused once K* has been derived. `Orefresh` is refused when its pair equals the
pair of an earlier `Oprep` call, as the CU refuses a derivation toward a pair that it keeps with the NH. Only one
key from the fresh NH is taken into use. In the two-refresh models each refresh has its own preparation oracle
(`Oprep1` on NH_2, `Oprep2` on NH_3). With Np = 0 there is no refused preparation.

The queries are real-or-random secrecy over all N contexts: the adversary cannot tell the queried keys from
independent uniformly random keys. `query secret x public_vars y, z` also gives the adversary y and z.

### The case m = 1

Every run of the test bed (`testbed/`) has m = 1 (fresh NH with NCC 2). `keysec_chain_m1` gives the adversary
K_gNB0, NH_1 and KDF(NH_1, PCI_T, ARFCN_T). `keysec_chain_m1_rekey` adds the oracle `Okgnb`, which returns
KDF(K_AMF, 0x6E || c) for any NAS COUNT c, Nk times per context; `keysec_chain_m1_multi_distinct` adds `Oother`,
which for a NAS COUNT c other than the attacked chain's returns K'_gNB0 = KDF(K_AMF, 0x6E || c) and NH'_1, NH'_2,
NH'_3, Nk times per context. The adversary chooses the NAS COUNTs. `keysec_as_m1_rekey` and
`keysec_as_m1_multi_distinct` add the same two oracles to `keysec_as_m1`.

### K* before use

Every model in this table and the next has the oracle `Oprep` and the pair test.

| Model | KDF assumption | Adversary knows | Expected | Result |
|---|---|---|---|---|
| `keysec_prf.ocv` | two PRFs, `kdf_nh` keyed by K_AMF and `kdf_gnb` keyed by NH | NH_prev, K_target (independent random) | proved | proved |
| `keysec_chain_m1.ocv` | as `keysec_chain` | K_gNB0, NH_prev = NH_1, K_target = KDF(NH_1, PCI_T, ARFCN_T) | proved | proved |
| `keysec_chain.ocv` | one PRF family for every derivation, inputs separated by the FC byte (0x6E, 0x6F, 0x70) | K_gNB0, NH_1, NH_prev = NH_2, K_target = KDF(NH_prev, PCI_T, ARFCN_T) | proved | proved |
| `keysec_chain_m3.ocv` | as `keysec_chain` | the chain up to NH_prev = NH_3, K_target | proved | proved |
| `keysec_chain_m4.ocv` | as `keysec_chain` | the chain up to NH_prev = NH_4, K_target | proved | proved |
| `keysec_chain_m1_rekey.ocv` | as `keysec_chain` | as `keysec_chain_m1`, and KDF(K_AMF, 0x6E \|\| c) for Nk NAS COUNTs c of its choice | proved | proved |
| `keysec_chain_m1_multi_distinct.ocv` | as `keysec_chain` | as `keysec_chain_m1`, and K'_gNB0, NH'_1, NH'_2, NH'_3 of another chain for Nk NAS COUNTs c of its choice other than the chain's own | proved | proved |
| `keysec_rom.ocv` | the KDF is a random oracle; the adversary makes qH oracle queries | as `keysec_chain` | proved | proved |

In these models K* is derived and never used.

### AS keys after the key confirmation

In the protocol K* is used at once: the AS keys are derived from it (Annex A.8), and the
RRCReconfigurationComplete that confirms the key carries a MAC-I under K_RRCint, which the adversary sees. With a
test value for K* the adversary can recompute K_RRCint and check that MAC-I, so after the confirmation K* is no
longer indistinguishable from random. The keys that have to stay secret are K_RRCenc, K_UPenc and K_UPint.

| Model | Chain | Adds to the chain model | Queries | Expected | Result |
|---|---|---|---|---|---|
| `keysec_as.ocv` | m = 2, as `keysec_chain` | the four A.8 keys; algorithm identities chosen by the adversary; oracle `Oconfirm` returns the MAC-I under K_RRCint of any message | secrecy of each of K_RRCenc, K_UPenc, K_UPint, with K_RRCint and the other two keys public | proved (3 queries) | proved (3) |
| `keysec_as_unused.ocv` | m = 2, as `keysec_chain` | as `keysec_as` without `Oconfirm` | secrecy of K*, secrecy of K_RRCint | proved (2 queries) | proved (2) |
| `keysec_as_m1.ocv` | m = 1, as `keysec_chain_m1` | as `keysec_as` | as `keysec_as` | proved (3 queries) | proved (3) |
| `keysec_as_unused_m1.ocv` | m = 1, as `keysec_chain_m1` | as `keysec_as_m1` without `Oconfirm` | secrecy of K*, secrecy of K_RRCint | proved (2 queries) | proved (2) |
| `keysec_as_m3.ocv` | m = 3, as `keysec_chain_m3` | as `keysec_as` | as `keysec_as` | proved (3 queries) | proved (3) |
| `keysec_as_unused_m3.ocv` | m = 3, as `keysec_chain_m3` | as `keysec_as_m3` without `Oconfirm` | secrecy of K*, secrecy of K_RRCint | proved (2 queries) | proved (2) |
| `keysec_as_m4.ocv` | m = 4, as `keysec_chain_m4` | as `keysec_as` | as `keysec_as` | proved (3 queries) | proved (3) |
| `keysec_as_unused_m4.ocv` | m = 4, as `keysec_chain_m4` | as `keysec_as_m4` without `Oconfirm` | secrecy of K*, secrecy of K_RRCint | proved (2 queries) | proved (2) |
| `keysec_as_m1_rekey.ocv` | m = 1, as `keysec_chain_m1_rekey` | as `keysec_as`, with `Okgnb` | as `keysec_as` | proved (3 queries) | proved (3) |
| `keysec_as_m1_multi_distinct.ocv` | m = 1, as `keysec_chain_m1_multi_distinct` | as `keysec_as`, with `Oother` | as `keysec_as` | proved (3 queries) | proved (3) |
| `keysec_as_2refresh.ocv` | two refreshes: NH_2, then NH_3 | see below | secrecy of each of K2_RRCenc, K2_UPenc, K2_UPint of refresh 2, with K2_RRCint and the other two keys public | proved (3 queries) | proved (3) |
| `keysec_as_unused_2refresh.ocv` | as `keysec_as_2refresh` | as `keysec_as_2refresh` without `Oconfirm2` | secrecy of K*_2, secrecy of K2_RRCint | proved (2 queries) | proved (2) |

The MAC function `nia` has no security assumption and K_RRCint is public in the queries, so the proofs use no MAC
property. `Oconfirm` makes the confirmation explicit; it is what distinguishes `ctrl_as_kstar` from
`keysec_as_unused`.

`keysec_as_2refresh` has two refreshes in each UE context on the chain K_gNB0 -> NH_1 -> NH_2 -> NH_3:

1. Refresh 1 takes NH_2 into use (K*_1, its four A.8 keys, `Oconfirm1`), after up to Np calls of `Oprep1`.
2. `Ohop2` gives the adversary NH_2, K*_1, the four keys of refresh 1 and KDF(K*_1, PCI_T2, ARFCN_T2).
3. Refresh 2 takes NH_3 into use (K*_2, its four keys, `Oconfirm2`), after up to Np calls of `Oprep2`.

The keys queried are those of refresh 2.

### Must-fail controls

Each control changes one thing in a proved model and CryptoVerif reports `Could not prove`.

The 20 controls `ctrl_<name>_no_pair_check.ocv`, one for each model `keysec_<name>.ocv`, remove the pair test from
the refresh oracle: the key that is sent may go toward the pair of a refused preparation. Expected and result: not
proved, for every query of the model (39 queries).

The other 16 controls have no oracle `Oprep` (the named model with Np = 0) and change one further thing:

| Model | Changes one thing in | Change | Expected | Result |
|---|---|---|---|---|
| `ctrl_kamf_known.ocv` | `keysec_prf` | the adversary also gets K_AMF | not proved | not proved |
| `ctrl_horizontal.ocv` | `keysec_prf` | K_new = KDF(K_target, PCI_C, ARFCN_C) | not proved | not proved |
| `ctrl_stale_nh.ocv` | `keysec_prf` | K_new = KDF(NH_prev, PCI_C, ARFCN_C) | not proved | not proved |
| `ctrl_chain_kamf_known.ocv` | `keysec_chain` | the adversary also gets K_AMF | not proved | not proved |
| `ctrl_chain_m1_horizontal.ocv` | `keysec_chain_m1` | K_new = KDF(K_cur, PCI_C, ARFCN_C) with K_cur = KDF(K_gNB0, PCI_T, ARFCN_T), the target's key after the first Xn handover | not proved | not proved |
| `ctrl_chain_m1_multi_samecount_distinct.ocv` | `keysec_chain_m1_multi_distinct` | `Oother` also answers for the NAS COUNT of the chain under attack | not proved | not proved |
| `ctrl_as_kstar.ocv` | `keysec_as` | queries secrecy of K* and of K_RRCint (with `Oconfirm`) | not proved (2 queries) | not proved (2) |
| `ctrl_as_nodist.ocv` | `keysec_as` | K_RRCenc is derived with the RRC integrity distinguisher 0x04 instead of 0x03 | not proved | not proved |
| `ctrl_as_kstar_m1.ocv` | `keysec_as_m1` | queries secrecy of K* and of K_RRCint (with `Oconfirm`) | not proved (2 queries) | not proved (2) |
| `ctrl_as_nodist_m1.ocv` | `keysec_as_m1` | K_RRCenc is derived with the RRC integrity distinguisher 0x04 instead of 0x03 | not proved | not proved |
| `ctrl_as_kstar_m3.ocv` | `keysec_as_m3` | queries secrecy of K* and of K_RRCint (with `Oconfirm`) | not proved (2 queries) | not proved (2) |
| `ctrl_as_nodist_m3.ocv` | `keysec_as_m3` | K_RRCenc is derived with the RRC integrity distinguisher 0x04 instead of 0x03 | not proved | not proved |
| `ctrl_as_kstar_m4.ocv` | `keysec_as_m4` | queries secrecy of K* and of K_RRCint (with `Oconfirm`) | not proved (2 queries) | not proved (2) |
| `ctrl_as_nodist_m4.ocv` | `keysec_as_m4` | K_RRCenc is derived with the RRC integrity distinguisher 0x04 instead of 0x03 | not proved | not proved |
| `ctrl_as_2refresh_stale.ocv` | `keysec_as_2refresh` | K*_2 = KDF(NH_2, PCI_C2, ARFCN_C2), from the NH of refresh 1 | not proved (3 queries) | not proved (3) |
| `ctrl_as_2refresh_horizontal.ocv` | `keysec_as_2refresh` | K*_2 = KDF(K*_1, PCI_C2, ARFCN_C2), horizontally from the key of refresh 1 | not proved (3 queries) | not proved (3) |

How the adversary computes the queried key, or tests a guess of it, in each control:

- `ctrl_*_no_pair_check`: the adversary asks `Oprep` for the pair of the refresh and receives the key that is sent;
  the final game of `results/ctrl_chain_m1_no_pair_check.log` sets `k_new <- r_5[u]`, the value `Oprep` returned,
  in the branch where (pci_C, arfcn_C) equals the pair of an earlier `Oprep` call.
- `ctrl_kamf_known`, `ctrl_chain_kamf_known`, `ctrl_horizontal`, `ctrl_stale_nh`: the adversary holds the PRF key and
  every input of K_new (K_AMF and NH_prev; K_target; NH_prev), as in the versions of `../proverif/keysep.pv` with a
  horizontal derivation or a stale NH.
- `ctrl_chain_m1_horizontal`: K_new is derived horizontally from the target's current key, which the source of the
  first Xn handover derived from K_gNB0; the final game in `results/ctrl_chain_m1_horizontal.log` computes K_new from
  K_gNB0 and the cell parameters (TS 33.501 clause 6.9.2.3.2 NOTE 1: for Xn handovers, key separation happens only
  after two hops).
- `ctrl_chain_m1_multi_samecount_distinct`: for the NAS COUNT of the chain under attack, `Oother` returns
  NH'_2 = KDF(K_AMF, 0x6F || NH_1) = NH_fresh.
- `ctrl_as_kstar`, `ctrl_as_kstar_m1`, `_m3`, `_m4`: a test value for K* or for K_RRCint can be checked against a
  MAC-I returned by `Oconfirm` (`bad usage(s) of k_rrcint` in the logs); the same models without `Oconfirm`
  (`keysec_as_unused` and its versions) are proved.
- `ctrl_as_nodist`, `ctrl_as_nodist_m1`, `_m3`, `_m4`: without the algorithm type distinguisher K_RRCenc and K_RRCint
  coincide when the two algorithms have the same identity, as 128-NEA2 and 128-NIA2 do (both 0010, TS 33.501 clause
  5.11.1); the final games have the branch `if a_rrcint = a_rrcenc then k_rrcint: key <- ...`.
- `ctrl_as_2refresh_stale`, `ctrl_as_2refresh_horizontal`: `Ohop2` gives the adversary NH_2 and K*_1, from which it
  computes every key of refresh 2 when K*_2 is derived from NH_2 or from K*_1.

## Probability bounds

The bounds are the `RESULT Proved` lines of `results/RESULTS.txt`. `bounds_notes.md` lists those of the
other-chain and second-refresh models and explains the collision term and the factor 2.

### Reading the bounds

`Pprf(t, q, l)` is the advantage of an adversary running in time t against the PRF with one key, q queries and
inputs of length at most l (the `PRF` macro of the CryptoVerif library). The inputs have fixed length, so l is
dropped below. `time` is the running time of the adversary against the secrecy game; `time_1`, `time_2`, ... add the
cost of simulating the rest of the game. `#Oprep` is the number of calls to `Oprep` over all UE contexts, at most
N Np; `#Oother` is the number of calls to `Oother`. The factor N is the hybrid over the N independent keys. The
second argument of Pprf is the number of derivations per key:

- under K_AMF, 1 in `keysec_prf` (NH_fresh only) and m + 2 in the chain models and the A.8 models
  (K_gNB0, NH_1, ..., NH_m, NH_fresh): 3, 4, 5 and 6 for m = 1, 2, 3, 4; Nk + 3 in
  `keysec_chain_m1_rekey` and `keysec_as_m1_rekey` (the Nk further initial K_gNBs); 4 Nk + 3 in
  `keysec_chain_m1_multi_distinct` and `keysec_as_m1_multi_distinct` (four values per answer of
  `Oother`); 4 in the two-refresh models (K_gNB0, NH_1, NH_2, NH_3);
- under NH_fresh, 1 for K* (term with factor N), and 2 + Np in the term with factor #Oprep: the model
  recomputes NH_fresh in each `Oprep` call, and CryptoVerif applies the PRF step to each recomputed value;
- under K*, 4 in the `keysec_as` models (the four A.8 keys), in two terms with factor N, and 1 in the
  `keysec_as_unused` models (the query on K_RRCint), where the three keys that are neither queried nor used
  are removed from the game before the PRF step.

CryptoVerif prints `|key|`; with 256-bit keys, |key| = 2^256 (TS 33.501 Annex A).

The collision term is m(m+1) N^2 / |key| in the four chain models and in the A.8 models (2, 6, 12
and 20 for m = 1, 2, 3, 4), and (6 N^2 + 4 #Oprep1 N) / |key| in the two-refresh models, where #Oprep1
is the number of calls to `Oprep1`.

Growth with m (printed bounds of the chain models):

| m | Model | NH_prev | NH_fresh | Printed bound |
|---|---|---|---|---|
| 1 | `keysec_chain_m1` | NH_1 | NH_2 | `2 * #Oprep * Pprf(time_3, 2 + Np) + 2 * N * Pprf(time_2, 1) + 2 * N^2 / |key| + 2 * N * Pprf(time_1, 3)` |
| 2 | `keysec_chain` | NH_2 | NH_3 | `2 * #Oprep * Pprf(time_3, 2 + Np) + 2 * N * Pprf(time_2, 1) + 6 * N^2 / |key| + 2 * N * Pprf(time_1, 4)` |
| 3 | `keysec_chain_m3` | NH_3 | NH_4 | `2 * #Oprep * Pprf(time_3, 2 + Np) + 2 * N * Pprf(time_2, 1) + 12 * N^2 / |key| + 2 * N * Pprf(time_1, 5)` |
| 4 | `keysec_chain_m4` | NH_4 | NH_5 | `2 * #Oprep * Pprf(time_3, 2 + Np) + 2 * N * Pprf(time_2, 1) + 20 * N^2 / |key| + 2 * N * Pprf(time_1, 6)` |

(the length arguments, `length(in_star)` and `max(length(in_nh), length(in_kgnb))`, are left out). With
n_prep = #Oprep this is 2 N Adv(t1, m + 2) + 2 N Adv(t2, 1) + 2 n_prep Adv(t3, Np + 2) + m(m+1) N^2 / 2^256;
with Np = 0 the term in #Oprep vanishes. Every term carries a factor 2 because CryptoVerif measures the
secrecy advantage as 2 Pr[correct] - 1 (`bounds_notes.md`).

`keysec_prf` prints `2 * #Oprep * Pprf_gnb(time_3, 2 + Np) + 2 * N * Pprf_gnb(time_2, 1) + 2 * N * Pprf_nh(time_1, 1)`:
one query under K_AMF and no collision term, since NH_prev is an independent random value there.

The A.8 layer adds two terms to the bound of the chain model, `2 * N * Pprf(time_3, 4, length(in_alg))` and
`2 * N * Pprf(time_5, 4, length(in_alg))` (the indices of the other time variables shift by one):
`keysec_as_m1`, `keysec_as`, `keysec_as_m3`, `keysec_as_m4`, `keysec_as_m1_rekey` and
`keysec_as_m1_multi_distinct` have the bound of `keysec_chain_m1`, `keysec_chain`, `keysec_chain_m3`,
`keysec_chain_m4`, `keysec_chain_m1_rekey` and `keysec_chain_m1_multi_distinct` plus these two terms. In the
`keysec_as_unused` models the query on K* has the bound of the chain model, and the query on K_RRCint adds
`2 * N * Pprf(time_4, 1, length(in_alg))`.

The ROM bound is purely statistical: `(17 * N^2 + 24 * N * qH + qH^2 + 6 * #Oprep * qH + 12 * #Oprep * N +
2 * #Oprep^2) / |key|`. It covers the adversary querying the oracle at K_AMF or NH_fresh, and collisions; the terms
in #Oprep come from the preparation calls.

## Assumptions

The KDF, HMAC-SHA-256 keyed with a uniformly random 256-bit key, is assumed to be a PRF ([Bellare 2015] reduces the
PRF property of HMAC to a property of the compression function). K_AMF is drawn uniformly at random, and every key on
the derivation path of the queried keys (NH_fresh, K*) is the output of a PRF call that is not revealed.
`keysec_rom` replaces the PRF by a random oracle with qH queries.

The keys of the refused preparations need no further assumption as long as distinct pairs give distinct KDF inputs.
TS 33.501 Annex A.11 encodes the pair with fixed lengths: P0 = PCI with L0 = 0x00 0x02, and P1 = ARFCN-DL (the
absolute frequency of the SSB of the target PCell) with L1 = 0x00 0x03. The models write it as the injective
constructor `in_star(pci, arfcn)`. The result therefore requires that the pair the CU keeps with the NH is the pair
that enters this input, and that the test is made before every derivation from the NH.

## Modelling choices

- The input strings of the KDF are injective constructors (`[data]`) whose FC bytes differ, stated as inequality
  equations. The length fields L0, L1 are left out; they are fixed for each FC value.
- The A.9 input leaves out the access type distinguisher (P1 of Annex A.9), which is the constant 0x01 when KgNB
  is derived.
- An A.8 algorithm key of n bits is the n least significant bits of the 256-bit KDF output. The models keep the
  256-bit output; secrecy of a value implies secrecy of any truncation of it.
- The adversary chooses the algorithm identities. In the network the CU selects them, and the selection is integrity
  protected (TS 33.501 clause 5.11.2).
- The adversary receives the key of every refused preparation; in the network only the target gNB of that
  preparation receives it.
- `Okgnb` in `keysec_chain_m1_rekey` and `keysec_as_m1_rekey` accepts any NAS COUNT, including that of K_gNB0. In
  the network each AS key re-keying uses the uplink NAS COUNT of a new NAS Security Mode Complete (clause 6.9.4.4).
- `Oother` answers each NAS COUNT at most once per UE context; a repeated NAS COUNT would return four values the
  adversary already has.
- In the two-refresh models `Oconfirm1` and `Oconfirm2` share the replication bound Nc, and `Oprep1` and `Oprep2`
  share Np. CryptoVerif prints a warning about each at the top of the logs of these models; Nc does not appear in
  the printed bounds.

## References

[Blanchet 2008] B. Blanchet, "A Computationally Sound Mechanized Prover for Security Protocols,"
IEEE Transactions on Dependable and Secure Computing, vol. 5, no. 4, pp. 193–207, 2008.
doi:10.1109/TDSC.2007.1005.

[Bellare 2015] M. Bellare, "New Proofs for NMAC and HMAC: Security without Collision Resistance,"
Journal of Cryptology, vol. 28, no. 4, pp. 844–878, 2015. doi:10.1007/s00145-014-9185-x.
