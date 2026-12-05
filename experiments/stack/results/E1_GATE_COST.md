# The E1 completion rule in runs without an injected E1 fault

Runs with a confirmed key outside the `E1F_*` scenarios. Times in ms, median (range), from the target CU-CP's log: request = `UP_PENDING` (the key-changing E1 request is issued), answer = `UP_EVIDENCED`, Complete = `UP_COMPLETED`, confirmation = `KEY_CONFIRMED`.

| Executor | Runs | Answer attributed after the request | Complete verified after the answer | Confirmation after the Complete | Runs in which the Complete waited for the answer |
|---|---|---|---|---|---|
| dedicated | 166 | 6.73 (4.77–10.68) | 267.11 (120.65–367.06) | 0.02 (0.01–0.28) | 0 |
| handover | 92 | 7.02 (5.10–13.84) | 256.56 (187.77–310.98) | 0.02 (0.01–0.47) | 0 |
| all | 258 | 6.87 (4.77–13.84) | 261.37 (120.65–367.06) | 0.02 (0.01–0.47) | 0 |
