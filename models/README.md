# Models

Formal models, two explicit-state searches and a bounded exploration of the CU's own C code. Each directory has the
sources, the script that runs them, the stored results and a README with bounds, properties and results.

| Directory | Tool | What is modelled |
|---|---|---|
| `spin_contract/` | SPIN 6.5.2 | The CU's execution rules for accepted refreshes: two refreshes and an optional ordinary F1 booking sharing an account of capacity K, with the dedicated refresh, the F1 handover and the Xn handover that take the refresh over, and the collection of a refresh that fails before authorization; 62 configurations |
| `spin_certificates_recovery/` | SPIN 6.5.2 | Reclaiming the claim of a failed F1 procedure: which release evidence is sound, which checks are needed; 691 rows |
| `spin_certificates_setup/` | SPIN 6.5.2 | When the CU may settle claims of an older F1 association after F1 Setup; 16 configurations, each for safety and progress |
| `spin_key_track/` | SPIN 6.5.2 | Keys of a failed refresh: retirement against retry and RRC re-establishment; 8 rows, each for safety and liveness |
| `spin_release_attribution/` | SPIN 6.5.2 | Whether an accepted UE Context Release Complete belongs to the context its entry refers to, under four SCTP stream assignments; 314 configurations |
| `id_reuse_search/` | breadth-first search in C | Reuse of the gNB-CU UE F1AP identifier along the CU's receive path; 17 configurations without and 12 with the Release Complete check |
| `timer_scheme_search/` | breadth-first search in Python | A timer-based scheme without reservation or recheck, and the takeover checks of EBAR |
| `code_exploration/` | breadth-first and time-layered search in C over the CU's own code | The account module with re-planning and its collection clause, the user-plane evidence module, the release table and the target-context table of the evaluated build, compiled from the patched tree and driven through every input order up to stated bounds; 433 rows: 76 configurations of the account (58 searched to the end, 12 at the store bound, 6 with a violation), 12 with a re-establishment window, 15 of the Xn takeover, 7 of the collection, 4 self-check runs and 319 controls |
| `proverif/` | ProVerif 2.05 | Key separation, settlement agreement of the dedicated intra-cell exchange, key confirmation (8 models); settlement of the consuming handover with identifier reuse for two UE contexts (`handover_settlement/`, 12 models) |
| `proverif_release_attribution/` | ProVerif 2.05 | Attribution of the UE Context Release Complete with no order between the messages of different UE contexts: the CU's release table, with and without expiry of an outstanding command, three rules on the CU UE identifier, and a DU that removes contexts on its own and matches a Release Command by both F1AP identifiers; 36 models, 28 with a complete result, 8 that end at the memory limit or the time-out before one |
| `cryptoverif/` | CryptoVerif 2.13 | Computational secrecy of the key taken into use after a refresh and of the AS keys derived from it, with the keys of any number of refused Xn preparations given to the adversary, for NH chains with m = 1 to 4, a second refresh in one UE context and other chains under the same K_AMF (20 models and 36 controls, 102 query results) |

Tool versions: SPIN 6.5.2 (Debian/Ubuntu package `spin_6.5.2+dfsg-1`), ProVerif 2.05, CryptoVerif 2.13,
gcc 13.3.0. The Python scripts need Python 3.10 or later and its standard library only.

## Names used in several directories

- *K*: the number of procedures that may execute at once in the CU's resource account.
- *NH*: the next-hop key the CU accepts with a refresh; the key taken into use is derived from it.
- *Reservation*: the interval reserved for an accepted refresh. *Booking*: the interval booked for an intra-CU
  handover. *Holding*: the entry of a procedure that is executing. A *claim* is any of the three. Bookings and
  holdings are removed only on release evidence.
- UE numbers in the models are indices, not the roles of the test bed.
- Rules of the account (the ablations remove them one at a time):
  - R1: at authorization the account rechecks the claims of every other accepted procedure.
  - R2: settlement is keyed on the captured purpose (in the models, the step captured with the command), not on
    the current phase.
  - R3: release evidence settles the holding; key confirmation does not.
  - R4: a task is re-armed only on evidence that no key derived from its NH was sent to the UE (an Xn preparation
    that ended before the handover command was dispatched).
- *Single use of the NH*: at most one key derived from an accepted NH is sent to the UE.
- Row labels (A1, C1, N1, W1, P1 …) are local to each directory, with one exception: A1–A3 in `spin_contract` and
  `code_exploration` remove R1–R3. Removing R4's stage test (a re-arm also after the commit point) is A4 in
  `spin_contract` and XTA1 in `code_exploration`.
