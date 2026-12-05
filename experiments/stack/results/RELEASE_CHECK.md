# Permit of a handover that the UE does not complete, against both DU contexts

ms after the booking's ORDINARY_TIMEOUT; source = ebarxn-target-du (UE1's serving DU), target = ebarxn-target-du2. The last column says whether the permit is returned on release evidence (ORDINARY_RELEASED) after both DUs have removed their context and both Release Completes are matched; "Permit returned at the time-out" is the return of the build that returns the permit at the time-out (EBAR_ABL ORD_TIMEOUT_PERMIT_RETURNED). The time-out after o, the release gate, the RRC container of each command, the deferred and completed release, the CU's release commands and the EBAR_PT lines of each run: `release_check.jsonl`.

| Run | Build | Permit returned at the time-out | Source DU: command received | Source DU: context removed | Source Complete matched | Target DU: command received | Target DU: context removed | Target Complete matched | Permit returned on release evidence (reason) | UE1 received an RRC Release | Permit after both contexts removed |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `NONCOMPLETE_s01_20261125T002659Z` | EVAL | – | 2.0 | 3.8 | 4.5 | 3.0 | 4.2 | 4.5 | 4.5 (release_complete_late) | no | yes |
| `HELD_s01_20261125T002817Z` | EVAL | – | – | – | – | 0.6 | 1.5 | 2.1 | – | no | no return on release evidence |
| `HELD2_s01_20261125T002934Z` | EVAL | – | – | – | – | 0.4 | 1.6 | 2.6 | – | no | no return on release evidence |
| `NONCOMPLETE_s02_20261125T004348Z` | EVAL | – | 0.6 | 2.8 | 3.4 | 1.7 | 3.2 | 3.4 | 3.4 (release_complete_late) | no | yes |
| `HELD_s02_20261125T004505Z` | EVAL | – | – | – | – | 1.3 | 2.4 | 2.8 | – | no | no return on release evidence |
| `HELD2_s02_20261125T005133Z` | EVAL | – | – | – | – | 0.6 | 3.4 | 3.6 | – | no | no return on release evidence |
| `NONCOMPLETE_s03_20261125T014727Z` | EVAL | – | 0.5 | 1.8 | 2.1 | 0.5 | 1.5 | 1.9 | 2.1 (release_complete_late) | no | yes |
| `HELD_s03_20261125T014843Z` | EVAL | – | – | – | – | 2.6 | 3.5 | 4.0 | – | no | no return on release evidence |
| `HELD2_s03_20261125T015000Z` | EVAL | – | – | – | – | 0.4 | 1.5 | 2.0 | – | no | no return on release evidence |
| `HELD_l01_20261125T020916Z` | EVAL | – | – | 54514.4 | – | 2.1 | 4.0 | 4.3 | – | no | no return on release evidence |
| `NONCOMPLETE_s04_20261125T021647Z` | EVAL | – | 0.6 | 2.7 | 4.2 | 1.6 | 2.9 | 3.5 | 4.2 (release_complete_late) | no | yes |
| `HELD_s04_20261125T022810Z` | EVAL | – | – | – | – | 0.6 | 1.3 | 2.1 | – | no | no return on release evidence |
| `HELD2_s04_20261125T022927Z` | EVAL | – | – | – | – | 0.3 | 0.9 | 1.1 | – | no | no return on release evidence |
| `NONCOMPLETE_s05_20261125T024354Z` | EVAL | – | 0.5 | 1.4 | 1.9 | 0.8 | 2.6 | 3.5 | 3.5 (release_complete_late) | no | yes |
| `HELD_s05_20261125T024511Z` | EVAL | – | – | – | – | 0.4 | 1.6 | 2.0 | – | no | no return on release evidence |
| `HELD2_s05_20261125T024629Z` | EVAL | – | – | – | – | 1.6 | 2.8 | 3.5 | – | no | no return on release evidence |
| `NONCOMPLETE_s06_20261125T034752Z` | EVAL | – | 0.9 | 1.8 | 2.6 | 0.6 | 1.6 | 2.0 | 2.6 (release_complete_late) | no | yes |
| `HELD_s06_20261125T034908Z` | EVAL | – | – | – | – | 0.5 | 2.4 | 2.9 | – | no | no return on release evidence |
| `HELD2_s06_20261125T035025Z` | EVAL | – | – | – | – | 0.4 | 2.1 | 2.7 | – | no | no return on release evidence |
| `NONCOMPLETE_s07_20261125T040429Z` | EVAL | – | 2.3 | 3.9 | 4.5 | 1.3 | 2.1 | 3.4 | 4.5 (release_complete_late) | no | yes |
| `HELD_s07_20261125T041733Z` | EVAL | – | – | – | – | 0.4 | 1.2 | 1.4 | – | no | no return on release evidence |
| `HELD2_s07_20261125T041851Z` | EVAL | – | – | – | – | 0.5 | 1.3 | 1.6 | – | no | no return on release evidence |
| `HELD_l02_20261125T043037Z` | EVAL | – | – | 54541.4 | – | 0.9 | 3.4 | 4.1 | – | no | no return on release evidence |
| `NONCOMPLETE_s08_20261125T044038Z` | EVAL | – | 0.3 | 1.7 | 2.7 | 2.0 | 4.0 | 4.3 | 4.3 (release_complete_late) | no | yes |
| `HELD_s08_20261125T044156Z` | EVAL | – | – | – | – | 0.3 | 2.3 | 3.7 | – | no | no return on release evidence |
| `HELD2_s08_20261125T044313Z` | EVAL | – | – | – | – | 2.2 | 2.7 | 3.2 | – | no | no return on release evidence |
| `NONCOMPLETE_s09_20261125T054423Z` | EVAL | – | 1.1 | 2.7 | 3.1 | 0.7 | 2.8 | 3.1 | 3.1 (release_complete_late) | no | yes |
| `HELD_s09_20261125T054540Z` | EVAL | – | – | – | – | 0.3 | 1.2 | 1.4 | – | no | no return on release evidence |
| `HELD2_s09_20261125T054657Z` | EVAL | – | – | – | – | 0.9 | 2.5 | 3.3 | – | no | no return on release evidence |
| `NONCOMPLETE_s10_20261125T060741Z` | EVAL | – | 1.5 | 2.4 | 2.7 | 0.7 | 2.3 | 2.7 | 2.7 (release_complete_late) | no | yes |
| `HELD_s10_20261125T060859Z` | EVAL | – | – | – | – | 0.7 | 2.8 | 4.5 | – | no | no return on release evidence |
| `HELD2_s10_20261125T061528Z` | EVAL | – | – | – | – | 0.5 | 1.5 | 3.7 | – | no | no return on release evidence |
| `HELD_l03_20261125T064655Z` | EVAL | – | – | 55047.5 | – | 2.9 | 3.5 | 3.7 | – | no | no return on release evidence |
| `HELD_l04_20261125T064917Z` | EVAL | – | – | 54290.2 | – | 0.3 | 1.1 | 3.8 | – | no | no return on release evidence |
| `HELD_l05_20261125T065134Z` | EVAL | – | – | 54679.6 | – | 1.1 | 2.4 | 2.8 | – | no | no return on release evidence |
| `HELD_l06_20261125T065350Z` | EVAL | – | – | 54221.5 | – | 0.3 | 1.2 | 1.4 | – | no | no return on release evidence |
| `HELD_l07_20261125T065607Z` | EVAL | – | – | 54376.0 | – | 0.8 | 1.9 | 2.8 | – | no | no return on release evidence |
| `HELD_l08_20261125T065824Z` | EVAL | – | – | 55043.0 | – | 0.4 | 1.5 | 1.8 | – | no | no return on release evidence |
| `HELD_l09_20261125T070041Z` | EVAL | – | – | 54678.0 | – | 1.7 | 2.1 | 2.4 | – | no | no return on release evidence |
| `HELD_l10_20261125T070258Z` | EVAL | – | – | 54375.8 | – | 0.5 | 1.3 | 1.7 | – | no | no return on release evidence |
