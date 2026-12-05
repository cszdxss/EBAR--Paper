# Test bed on OpenAirInterface with an emulated radio

Everything that ran the 706 runs of the seven first-stack directories (`experiments/stack`,
`experiments/stack_directed`, `experiments/stack_variants`, `experiments/stack_reest`, `experiments/stack_du_release`,
`experiments/stack_xn`, `experiments/stack_reoffer`): compose fixtures, gNB configuration, the generator of the local
test subscribers, the IPsec guard, the driver and its library, the launcher scripts and the plan. The scenarios,
set-up instants, builds, fixtures, test switches and designed outcomes are in `SCENARIOS.md`.

Needs Linux with Docker and the compose plugin, Python 3.10 or later, and the RAN images built from `src/oai`
(OpenAirInterface tag 2026.w35 with the EBAR patch, and the builds that change one check). The other images come
from their registries: `mongo:7.0`, `gradiant/open5gs-dbctl:0.10.3`, `gradiant/open5gs:2.7.7`,
`oaisoftwarealliance/trf-gen-cn5g:latest` and `nicolaka/netshoot:v0.14` (the helper of the IPsec guard and of the
optional packet captures). The guard needs the kernel's xfrm support and runs its helpers with `NET_ADMIN`. The radio
is emulated by RFsim and all containers run on one host.

## Topology

All containers are on one bridge network, 192.168.75.0/24 (`ebarxn-live`), with the container names `ebarxn-*`.

| Function | Container | Address | Notes |
|---|---|---|---|
| Target gNB, CU-CP | `ebarxn-target-cucp` | .180 | EBAR account, E1 bookkeeping, Xn target and Xn source of the outgoing handover; CI telnet line on 127.0.0.1:9090 inside the container |
| Target gNB, CU-UP | `ebarxn-target-cuup` | .181 | E1 fault switches (`OAI_EBAR_E1X_*`) |
| Target DU | `ebarxn-target-du` | .182 | PCI 1, cell id 1, RFsim port 4046, 3319.68 MHz |
| Target DU2 | `ebarxn-target-du2` | .183 | PCI 2, cell id 11111111 (cell B), port 4044, 3649.44 MHz |
| Target DU3 | `ebarxn-target-du3` | .184 | PCI 3, cell id 22222222 (cell C), port 4045, 3679.68 MHz |
| Source gNB, CU-CP / CU-UP / DU | `ebarxn-source-cucp`, `ebarxn-source-cuup`, `ebarxn-source-du` | .150, .151, .171 | Xn source of UE2's arrival (PCI 0); the DU serves UE2 on 3619.20 MHz |
| UE1 | `ebarxn-ue` | .190 | attaches at the target DU |
| UE2 | `ebarxn-ue2` | .191 | attaches at the source DU and arrives at the target by an Xn handover |
| Core | `ebarxn-amf`, `-smf`, `-upf`, `-nrf`, `-scp`, `-ausf`, `-udm`, `-udr`, `-pcf`, `-nssf`, `-mongo` | .131–.142 | Open5GS 2.7.7; `ebarxn-provision` adds the two test subscribers to the database |
| Data network | `ebarxn-extdn` | .160 | routes 10.45.0.0/16 through the UPF |

Each UE has one DRB and four RFsim frontends, one per DU carrier (`fixture/nrue.uicc.conf.template`). The echo probe
runs from the UPF to UE2. In every run both UEs use the RAN image of the evaluated build (`src/oai/ebar.patch` holds
the UE's changes); the compose files take it from `XN_UE_IMAGE`, set in `scripts/local.env`. The CU-CP's holding
interval L (800 ms, `SCENARIOS.md`) is shorter than the UE's T304 (2 s in OpenAirInterface), so the CU ends a
handover that the UE could still complete.

Nine SCTP pairs run inside IPsec: N2 (both CU-CPs to the AMF), Xn (source CU-CP to target CU-CP), E1 (each CU-CP to
its CU-UP) and F1-C (the target CU-CP to its three DUs, the source CU-CP to its DU). In the compose file each of the
eight RAN endpoints waits before its entrypoint until `/tmp/ebar_ipsec_ready` in the container holds the id of its
own network namespace. The guard writes that file once the endpoint's security associations are installed.

## Files

| Path | Content |
|---|---|
| `fixture/RFX/compose.yaml` | the compose file of the runs; the RAN nodes run `${XN_OAI_IMAGE}`, the image of the plan line, and both UEs `${XN_UE_IMAGE}`, the evaluated build's RAN image |
| `fixture/RFX_*/compose.yaml` | the fixtures derived from `RFX`, each by the lines that `SCENARIOS.md` (Fixtures) names: `RFX_LATE`, `RFX_SETUPHOLD`, `RFX_NORIDE`, `RFX_NORIDE99`, `RFX_NOMKROOM`, `RFX_REEST_UE`, `RFX_DUCI`, `RFX_XNREFUSE`, `RFX_XNNOARRIVAL`, `RFX_HOLDXN`; `RFX_DRB2`, `RFX_HOLDDISPATCH` and `RFX_HOLDXNUE` are written as well and no plan line uses them |
| `fixture/make_fixture.py` | writes `RFX` and the derived fixtures into a work directory; `--check` checks that the stored ones are what it writes |
| `fixture/RFX/amf.yaml`, `smf.yaml`, `nrf.yaml` | Open5GS configuration (PLMN 208/99, TAC 1, slice SST 1) |
| `fixture/RFX/nrue_entrypoint_no_config_echo.sh` | UE entrypoint that starts `nr-uesoftmodem` without printing its configuration |
| `fixture/conf/` | the four gNB configuration files, mounted from `XN_OAI_CONF_DIR` |
| `fixture/configure.py`, `fixture/nrue.uicc.conf.template` | writes two fresh random test subscribers (MCC 208, MNC 99, random MSIN, K and OPc) and the compose variables; no subscriber value is stored in this repository |
| `driver/e2e_driver.py` | one run of one scenario: bring-up, the scenario, the observation, the stored files; its header lists the options, its scenario table every scenario |
| `driver/endpoints.py` | reads the state of UE2 at the deadline and the echo probe from a run's logs; the analysis imports it |
| `lib/bringup.py` | compose command and variables, the UEs' identities and addresses from their logs, teardown |
| `lib/testbed_env.py` | container names, log patterns, docker helpers, the CI telnet transport, the private-file writer |
| `lib/fixture_staging.py` | copies the fixture into the run's scratch directory and compares the copies |
| `lib/ue_config_fixture.py`, `lib/ue_frontends.py` | write a UE configuration from a subscriber record, then give it one RFsim frontend per DU carrier |
| `lib/uicc.py`, `lib/uicc_pair.py`, `lib/ebar_paths.py` | read the private subscriber files, redact their key values from text, locations of the private files and of `fixture/conf` |
| `scripts/ipsec_guard.py` | the IPsec guard of one run: follows the docker events, starts a helper in the namespace of each endpoint, installs the ESP security associations and policies with keys generated for the run, holds each RAN process until its associations exist, captures at the two CU-CPs, writes `ipsec.json` at the end |
| `scripts/run_one.sh` | one run: radio lock, guard, driver, files stored under `runs/<run id>/`, one record appended to `STARTED.jsonl` at the start, and to `MANIFEST.jsonl` and `IPSEC.jsonl` at the end |
| `scripts/campaign.sh` | the lines of a plan in order (`plans/plan.tsv` unless `PLAN_FILE` names another, as a path relative to `testbed/oai`), then once more each line whose first run was not set up (below); stops when a key is confirmed without the evidence of its executor or when the IPsec record of a run shows a plain SCTP packet |
| `scripts/check_e1_chain.py` | after each run: every confirmed key of the refresh follows the evidence of its executor, the attributed E1 answer (`UP_EVIDENCED`, then `UP_COMPLETED`) for the dedicated refresh and an F1 handover, and the other gNB's XnAP UE Context Release with the local CU-UP's release (`TAKEOVER_RELEASE_WAIT`, then `TAKEOVER_EVIDENCED`) for an Xn handover |
| `scripts/run_campaign.sh` | every line of `plans/plan.tsv` with `campaign.sh`, its console kept in `campaign_console_<UTC start>.txt` |
| `scripts/store_runs.py` | copies the counted runs of `runs/` into an experiment directory and adds them to its `plan.tsv`; its header lists the commands that filed the 706 runs into the seven directories |
| `scripts/manifest_key.py`, `scripts/record.py` | identity of a plan line (scenario, label, options) and the run records of the launcher |
| `scripts/local.env.example` | the machine settings and the image of each build symbol |
| `plans/plan.tsv` | the 706 plan lines: scenario, label, options |

The options `--ran-image SYMBOL` and `--fixture NAME` of a plan line are read by `run_one.sh`; the symbols and fixture
names are those of `SCENARIOS.md`. The `plan.tsv` of each experiment directory lists its runs with the plan line's
scenario, label, symbol and options.

The prefixes of switch and log names such as `OAI_EBAR_V728_MEASURE`, `OAI_EBAR_V76_RELEASE_GATE`, `V728` and
`EBAR-H1` are in `src/oai/README.md` (Identifiers in code and logs). In the driver's scenario table, `four_mode=True` marks
the four-mode scenarios `ED_Q`, `WD_Q`, `MR_Q`, `WC_Q`, `LW_*` and the scenarios `MF7` and `MF3` built on `WC_Q`; the
stored `result.json` files carry the same key in `cfg`. The keys `part_b`, `part_b_switches` and `part_b_policy_lines`
of `result.json` hold the records of the Xn takeover and collection switches (`SCENARIOS.md`, Test switches).

Other names in the compose file, the driver, the logs and `result.json`:

- `R6_*`, `RF_*` and `PB_*` are compose variables through which the driver sets the switches of a run (their values are
  in `fixed_env` and `env_changed_by_this_condition` of `result.json`): `R6_CAP_K` → `OAI_EBAR_DEADLINE_CAP_K`,
  `R6_ISOLATE` → `OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN` and `OAI_EBAR_DL_ISOLATE_TASK_FAILURE`, `R6_RESUME` →
  `OAI_EBAR_DL_RESUME_AFTER_RELEASE`, `R6_RETIRE`, `R6_RETIRE_ORD`, `R6_RETIRE_RETURN` → `OAI_EBAR_R_RETIRE`,
  `OAI_EBAR_R_RETIRE_ORDINARY`, `OAI_EBAR_R_RETIRE_ORDINARY_RETURN`, `RF_TRET_MS` → `OAI_EBAR_R_TRET_MS`, `RF_SUPPRESS`
  → `OAI_EBAR_R_SUPPRESS_RELEASE`, `RF_MODE` → `OAI_EBAR_R_MODE`, `RF_DROP_CONFIRM` → `OAI_EBAR_V8_DROP_CONFIRM` (all at
  the target CU-CP), `R6_UE1_IGNORE_HO` → `OAI_EBAR_UE_IGNORE_HO` of UE1, and `PB_XN_TAKEOVER`, `PB_XN_VERTICAL`,
  `PB_ARMED_FREE`, `PB_REFUSE_DELAY_MS` → the switches of `SCENARIOS.md` (Test switches).
- `/opt/ebar-v720/target_ns` is the file of the CU-CP's release-gate test switch (`OAI_EBAR_V76_RELEASE_AT_FILE`):
  with `OAI_EBAR_V76_RELEASE_GATE=late` the target CU-CP holds the first Release Complete of an ordinary handover until
  the monotonic instant written in that file, or for about 0.9 s when the variable is empty (`RFX_LATE`). The switch
  is `off` in `RFX`, so the file is not read.
- `gate_input` is the directory mounted at `/opt/ebar-v720`: the driver creates it empty in the run's session directory,
  and `configure.py` creates `trial/gate_input` for a manual `docker compose` start of the fixture.
- *obligation*, in `result.json` keys (`obligation`, `obligation_events`, `obligation_reserved`), in log tokens
  (`OBLIGATION_FAILED`, `ORDINARY_HO_NO_OBLIGATION`) and in comments of the C code, is the account's record of an
  accepted refresh.

## Starting a run

From `testbed/oai/`:

```
cp scripts/local.env.example scripts/local.env      # set EBAR_STACK_ROOT, EBAR_PRIVATE and the image of each symbol
. scripts/local.env                                 # the scripts read it themselves; the next two lines need it in the shell
python3 fixture/configure.py --runner-private "$EBAR_PRIVATE"   # two test subscribers, mode 0600, outside the repository
python3 fixture/make_fixture.py "$EBAR_STACK_ROOT/fixture"      # RFX and the derived fixtures
bash scripts/run_one.sh WC_Q try01 --query-interval-ms 50 --query-phase-ms 0   # one run outside the plan
bash scripts/run_campaign.sh                        # every line of plans/plan.tsv in order, console kept
bash scripts/campaign.sh                            # the same without the console file
bash scripts/campaign.sh 617 686                    # plan lines 617 to 686 only
```

The driver reads the fixture from `$EBAR_STACK_ROOT/fixture/RFX` (or the one `--fixture` names) and copies it into
`$EBAR_STACK_ROOT/_scratch/execute`. It writes the UE configurations under `$EBAR_STACK_ROOT/_scratch/private` and
its logs under `$EBAR_STACK_ROOT/logs/<run id>`. `run_one.sh` then stores them under `runs/<run id>/` with the
guard's `ipsec.json` and `ipsec_guard.txt`, and gzips the logs. The run id is `<scenario>_<label>_<UTC start>`.

- `EBAR_E1_GATE=1` in `local.env` turns the E1 completion rule on in every run (the driver sets
  `OAI_EBAR_E1X_REQUIRE_UP=1` at the target CU-CP); `campaign.sh` does not start without it.
- The driver refuses to write the UE configurations below `/mnt`; under WSL, `EBAR_STACK_ROOT` must be on the Linux
  file system.
- `campaign.sh` needs the image of every build symbol of the lines it runs; a single run needs only the image of its
  own symbol.
- `campaign.sh` skips a plan line whose scenario, label and options are already in `MANIFEST.jsonl`. A run started
  by hand belongs to no plan line, so give it a label that `plans/plan.tsv` does not use.
- One test bed per host: the container names are fixed, and `run_one.sh` refuses to start while containers named
  `ebarxn-*` are up. `EBAR_COMPOSE_PROJECT` names the compose project (default `ebarxn-abc`). If containers are left
  after a run, `run_one.sh` brings down only that project, and it removes the guard's helpers (`ebarp-*`).

A run takes 75 to 92 s, median 77 s; the runs observed for 65 s take 136 to 141 s. The 706 stored runs took 15.6
hours together. Start and end of every stored run are in the `plan.tsv` of its directory.

At the end of a run `run_one.sh` prints `end of <run id>: exit code 0, status OK, IPsec PROTECTED` and no container
named `ebarxn-*` or `ebarp-*` is left. `runs/<run id>/` then holds `result.json` with `"set_up": true`, `ipsec.json`
with `"verdict": "PROTECTED"`, `ipsec_guard.txt`, `counting.txt`, `staged_fixture.json`, `probe_raw.txt`,
`driver_console.txt` and the gzip logs of the containers.

## Which runs count

The driver writes `set_up: true` into `result.json` at the instant the scenario's tested phase begins (`SCENARIOS.md`,
Set-up instant and result); everything after that instant is the run's result. `run_one.sh` gives a run the status
`OK` when it was set up and the guard shows every pair protected. Such a run counts. These do not:

- a run set up without every pair protected (`SET_UP_NOT_PROTECTED`);
- a run that was not set up (`NOT_SET_UP`, kept under `not_set_up/` with its reason).

For such a run `campaign.sh` runs the plan line once more with the label suffix `r`, so the second run's id ends in
`r` (for example `XNT_TAKEN_x06r_<UTC start>`). The `plan.tsv` files of the experiment directories give the plan
line's label without the suffix. Each of the 706 plan lines has one counted run, and those are the stored runs.

In a counted run, UE2 arrived over Xn and the fresh NH reached the target CU-CP within 50 ms of o (the Path Switch
trigger), the emulated radio advanced on every DU, the driver reported no error, and ESP covered all nine pairs.
Seven plan lines have a second run: in four, a target DU's emulated radio did not start within 90 s; in three, it did
not advance on every DU within 15 s.

`scripts/store_runs.py` copies the counted runs (status OK in the manifest) into an experiment directory in the form
of the stored runs:

- the logs of the AMF, SMF, UPF and source CU-UP are not copied;
- `result.json` loses the image fields (`image`, `image_id`, `target_cucp_image`, `container_images`, `ue_images`,
  and the image reference and image identity of each entry of `containers`);
- `staged_fixture.json` keeps the file names only.

The analysis of the stored runs is in the README of each experiment directory.

The logs identify keys by 8-hex-digit tags, so the CU's and the UE's key, or the key before and after a refresh, can
be compared without printing the key. A tag is the first 4 bytes of OpenAirInterface's key derivation function
`kdf()` applied to the key with a fixed label (`nr_rrc_ebar_h1_key_tag()`, label `EBAR-H1-KEYTAG`, for
K_gNB; `ebar_trigger_key_tag()`, label `EBAR-TRIGGER-TAG`, for the 16-byte user-plane keys). No key bytes and no
subscriber values are written to the logs.
