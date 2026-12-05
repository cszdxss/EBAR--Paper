#!/usr/bin/env python3
"""Run one scenario on the test bed, from bring-up to the archived logs. Scenarios, the common configuration and the
expected outcomes are in ../SCENARIOS.md.

usage: e2e_driver.py --scenario NAME --image IMAGE --tag TAG [--query-interval-ms 50|25] [--query-phase-ms N] [--obs-ms N]

Further options (absent: the run is the same as without them):
    --e1-gate               E1 completion switch on at the target CU-CP, for any scenario
    --e1-t-ms N             response timer of the E1 bookkeeping (OAI_EBAR_E1X_T_E1_MS; absent: the image's default)
    --e1-delay-ms N         delay of the CU-UP fault modes T2A and T2B (OAI_EBAR_E1X_DELAY_MS; absent: 1500)
    --probe-interval-ms N   interval of the echo probe from the UPF to UE2 (default 200)
    --rlf-ms N              RE_* only: when UE2's radio link failure is forced, ms after o (absent: 400; RE_NEAR 1550)
    --reoffer-after-failure after a failure of UE2's refresh before authorization, prepare a new offer and offer the
                            refresh again, as ARMFAIL_REOFFER does (without waiting for the answer to a handover request)
    --du-drop-ms N          DUREL only: the DU removes UE1's context this long after UE1's booking (absent: 300 ms)
The plans use none of the last three; the scenarios set these values themselves.

Environment: EBAR_STACK_ROOT (work directory with the fixture copy; logs go below it), EBAR_PRIVATE (subscriber
records, read only), EBAR_RADIO_LIB (test-bed library, default ../lib), EBAR_E1_GATE=1 (as --e1-gate; scripts/local.env
sets it for every run).
"""
from pathlib import Path
import sys, os, json, time, secrets, re, traceback, argparse, datetime, subprocess, threading, signal

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import endpoints
LIB = Path(os.environ.get('EBAR_RADIO_LIB') or HERE.parent / 'lib')
sys.path.insert(0, str(LIB))
import ebar_paths                        # EBAR_PRIVATE must point at the read-only subscriber material
import testbed_env as env
import ue_frontends as frontends
import fixture_staging as core
import bringup
import uicc_pair as d

ROOT = Path(os.environ['EBAR_STACK_ROOT'])
TARGET_CUCP = env.TARGET_CUCP; TARGET_CUUP = env.TARGET_CUUP
SOURCE_CUCP = env.SOURCE_CUCP; SOURCE_DU = env.SOURCE_DU
TARGET_DU = env.TARGET_DU; TARGET_DU2 = env.TARGET_DU2; TARGET_DU3 = bringup.TARGET_DU3
UE1_CONTAINER = env.UE; UE2_CONTAINER = 'ebarxn-ue2'
CELL_B = 11111111; CELL_C = 22222222
UE1_PLAN = ((4046, 3319680000), (4044, 3649440000), (4045, 3679680000))
UE2_PLAN = ((4043, 3619200000), (4044, 3649440000), (4045, 3679680000), (4046, 3319680000))

MS = 1_000_000
DUE_OFFSET_MS = 1700                 # due = o + 1.7 s for every scenario (ED: the CU's "at once")
MOVE_OFFSET_MS = 850                 # first movement request of UE2
MOVE_RETRY_MS = 100
MOVE_LAST_MS = 4350
CONTEND_UE1_MS = 780                 # R1REFUSE / R1RETRY: UE1's ordinary handover request
OBS_MS = 5000
LATE_INSTALL_MS = 700                # a run whose reservation is installed later than this is marked, not dropped
FIXED_ENV = {'R6_CAP_K': '1', 'R6_ISOLATE': '1', 'R6_RESUME': '1', 'R6_RETIRE': '1', 'R6_RETIRE_ORD': '1',
             'R6_RETIRE_RETURN': '1', 'RF_DROP_CONFIRM': '0', 'RF_TRET_MS': '2000', 'RF_SUPPRESS': '0', 'RF_MODE': 'L3'}
# E1 knobs of the fixture (its compose file has the same values as defaults): E1 fault switch of the target
# CU-UP off, the test UE (UE2) is CU-UP UE 2, per-PDU lines on UE2's bearer, completion switch off, image's T_e1
E1X_ENV = {'E1X_MODE': '', 'E1X_UE': '2', 'E1X_NTH': '1', 'E1X_DELAY_MS': '1500', 'E1X_UE_PDU_LOG': '1',
           'E1X_REQUIRE_UP': '', 'E1X_T_E1_MS': ''}
# images built without the E1 completion rule (comma-separated names), refused for a run with the rule on
E1X_NO_GATE_IMAGES = tuple(x for x in os.environ.get('EBAR_NO_GATE_IMAGES', '').split(',') if x)
E1X_UE_EXPECTED = 2
E1X_FAULTS = (('T0', ''), ('T1', 'T1'), ('T2A', 'T2A'), ('T2B', 'T2B'), ('T3', 'T3'), ('T4', 'T4'),
              ('T5', 'T5'), ('T6', 'T6'), ('T7', 'T7'))
# variables read back from the running containers into result.json (e1_readback)
READBACK_CUCP = ('OAI_EBAR_E1X_REQUIRE_UP', 'OAI_EBAR_E1X_T_E1_MS', 'OAI_EBAR_R_RETIRE', 'OAI_EBAR_DEADLINE_ENABLE',
                 'OAI_EBAR_DL_ISOLATE_TASK_FAILURE')
# the RAN processes of the fixture whose state is read at the end of the observation; the run counts only when all run
RESET_EXEMPT = ('ebarxn-target-du2', 'ebarxn-target-du3')   # RESET: they lose their radio client when UE1 is restarted
RAN_CONTAINERS = ('ebarxn-source-cucp', 'ebarxn-source-cuup', 'ebarxn-target-cucp', 'ebarxn-target-cuup', 'ebarxn-source-du',
                  'ebarxn-target-du', 'ebarxn-target-du2', 'ebarxn-target-du3', 'ebarxn-ue', 'ebarxn-ue2')
READBACK_CUUP = ('OAI_EBAR_E1X_MODE', 'OAI_EBAR_E1X_UE', 'OAI_EBAR_E1X_NTH', 'OAI_EBAR_E1X_DELAY_MS')
SCEN = {
    'ED':          dict(local=1, eager=True,  move='retry'),
    'WD':          dict(local=1, move='retry'),
    'MR':          dict(local=5, move='retry'),
    'WC':          dict(local=7, move='retry'),
    'FALLBACK':    dict(local=7, move=None),
    'R1REFUSE':    dict(local=7, move='once',  contend=True),
    'R1RETRY':     dict(local=7, move='retry', contend=True),
    'COMPLETING':  dict(local=7, move='retry', pre='pin'),
    'NONCOMPLETE': dict(local=7, move='retry', pre='pin', ignore=1),
    # NONCOMPLETE with two permits; the delayed Release Complete is set in the fixture (OAI_EBAR_V76_RELEASE_GATE "late",
    # fixture/RFX_LATE)
    'NONCOMPLETE2_DELAY': dict(local=7, move='retry', pre='pin', ignore=1, env={'R6_CAP_K': '2'}),
    'HELD':        dict(local=7, move='retry', pre='pin', ignore=1, env={'R6_RETIRE_RETURN': '0'}),
    'FAILSETTLE':  dict(local=7, move=None, fault='pause'),
    'RESET':       dict(local=7, move=None, fault='kill'),
    # ---- four-mode scenarios: K = C_start = 2 and a fixed schedule. UE1 asks for cell B at o + 800 ms and gets a
    # configuration query every 50 or 25 ms; UE2 asks for cell C at o + 850 ms; both repeat every 100 ms until
    # o + 4350 ms whatever the CU answers; the refresh state is queried at o + 750, 1680, 3200 and 5000 ms
    'ED_Q':        dict(local=1, eager=True, four_mode=True, env={'R6_CAP_K': '2'}),
    'WD_Q':        dict(local=1, four_mode=True, env={'R6_CAP_K': '2'}),
    'MR_Q':        dict(local=5, four_mode=True, env={'R6_CAP_K': '2'}),
    'WC_Q':        dict(local=7, four_mode=True, env={'R6_CAP_K': '2'}),
    # ---- HELD with two permits: the same held permit does not block the refresh
    'HELD2':       dict(local=7, move='retry', pre='pin', ignore=1, env={'R6_RETIRE_RETURN': '0', 'R6_CAP_K': '2'}),
    # ---- a CU test switch withholds UE2's key confirmation: the refresh is FAILED right after the deadline, by
    # either executor
    'DROPCONF_WC': dict(local=7, move='retry', drop=True, env={'RF_DROP_CONFIRM': '2'}),
    'DROPCONF_FB': dict(local=7, move=None, drop=True, env={'RF_DROP_CONFIRM': '2'}),
    # ---- R1REFUSE with two permits: the handover may carry the refresh while UE1's handover holds the other permit
    'R1K2':        dict(local=7, move='once', contend=True, env={'R6_CAP_K': '2'}),
    # ---- UE1 asks for an ordinary handover inside the interval that UE2's reservation needs (o + 1200 ms, repeated
    # every 100 ms until it is booked); UE2 sends no handover request, so its refresh is executed at the due time
    'RESERVED':    dict(local=7, move=None, contend=True, contend_ms=1200, contend_retry=True),
    'RESERVED2':   dict(local=7, move=None, contend=True, contend_ms=1200, contend_retry=True, env={'R6_CAP_K': '2'}),
    # ---- E1 faults with the completion switch on: FALLBACK (dedicated path) and WC (handover-carried path)
    **{'E1F_' + t: dict(local=7, move=None, e1x=True, fix=True, env={'E1X_MODE': m, 'E1X_DELAY_MS': '1500', 'E1X_REQUIRE_UP': '1'})
       for t, m in E1X_FAULTS},
    **{'E1F_WC_' + t: dict(local=7, move='retry', e1x=True, fix=True, env={'E1X_MODE': m, 'E1X_DELAY_MS': '1500', 'E1X_REQUIRE_UP': '1'})
       for t, m in E1X_FAULTS},
}
# ---- further scenarios; the keys below are read only by them.
RESUBMIT_PREF_MS = 200               # RESUBMIT: preferred due of the first offer
RESUBMIT_STEP_MS = 100               # later candidates in 100 ms steps ...
RESUBMIT_LAST_MS = 2580              # ... up to o + LA - J = o + 2600 - 20 ms
RESUBMIT_WAIT_REASONS = ('ue_not_ready', 'ordinary_still_held', 'samecell_still_active', 'activation_backend_busy')
GAP_RETRY_MS = 20                    # GAP: UE2's request repeated every 20 ms ...
GAP_LAST_MS = 3000                   # ... for at most 3 s after UE1's time-out
GAP_FIRST_LATE_MS = 50               # GAP: the first request must leave within 50 ms of the time-out line
# LW_*: the 15 s deadline build, d = o + 15 s; due o + 14.0 s (t_due + J = o + 14.02 s <= d - B_svc = o + 14.5 s);
# UE2's requests from o + 11.3 s every 100 ms until d + 1.25 s; observation until d + 2 s; state queries at
# o + 0.75 s, t_due - 20 ms, d + 100 ms and the end
LW = dict(four_mode=True, due_ms=14000, move_first_ms=11300, move_last_ms=16250, obs_ms=17000, deadline_ms=15000,
          state_queries=(750, 13980, 15100, 17000), probe_secs=21)
SCEN.update({
    'RESUBMIT':          dict(local=1, move=None, resubmit=True),
    'GAP':               dict(local=1, eager=True, move=None, gap=True, ignore=1),
    # NONCOMPLETE's timings; the target CU-CP holds the first handover Setup Response for 1000 ms (--fixture
    # setuphold), so UE1 gets no handover command and its booking times out
    'SETUPLATE':         dict(local=7, move='retry', pre='pin', ignore=1, setuplate=True),
    'LW_ED':             dict(local=1, eager=True, **LW, env={'R6_CAP_K': '2'}),
    'LW_WD':             dict(local=1, **LW, env={'R6_CAP_K': '2'}),
    'LW_MR':             dict(local=5, **LW, env={'R6_CAP_K': '2'}),
    'LW_WC':             dict(local=7, **LW, env={'R6_CAP_K': '2'}),
})
# ---- no takeover. OAI_EBAR_T_NO_RIDE_UE=2 at the target CU-CP (fixture RFX_NORIDE) keeps UE2's first request that
# could take the refresh over from doing so; with OAI_EBAR_T_NO_RIDE_N=99 (fixture RFX_NORIDE99) no such request can.
#   MF7   WC_Q with local=7: the request moves UE2 first; the refresh keeps its planned start
#   MF3   local=3, no request can take the refresh over: each is refused until the dedicated refresh has run, then served
SCEN.update({
    'MF7':   dict(local=7, four_mode=True, noride=1, env={'R6_CAP_K': '2'}),
    'MF3':   dict(local=3, four_mode=True, noride=99, env={'R6_CAP_K': '2'}),   # fixture noride99
})
# ---- re-planning of a reservation. K = 1, C_start = 2, J = 20 ms, L = 800 ms, d = o + 3.1 s. UE2's refresh has its
# planned start at o + 900 ms (local=7; no request from UE2, so the dedicated procedure runs it). UE1 asks for cell B
# at o + 350 ms and every 100 ms until booked (as RESERVED). Its booking [350, 1150) overlaps UE2's reservation
# [900, 1720), so with one permit the account refuses it for capacity (code 5).
#   MK1   the image's default: the reservation is re-planned to o + 1200 ms (the first candidate of 900 +100, -100,
#         +200, ... that does not begin before the booking's end and not later than max(2580 - 800, 900) = 1780 ms); UE1
#         is booked at its first request; the refresh starts at o + 1200 ms
#   MK0   the same with OAI_EBAR_T_NO_MAKE_ROOM=1 at the target CU-CP (fixture nomkroom): UE1 is refused until the
#         refresh's holding has settled, then booked
MK_DUE_MS = 900
MK_UE1_MS = 350
SCEN.update({
    'MK1': dict(local=7, move=None, contend=True, contend_ms=MK_UE1_MS, contend_retry=True, due_ms=MK_DUE_MS, mk=1),
    'MK0': dict(local=7, move=None, contend=True, contend_ms=MK_UE1_MS, contend_retry=True, due_ms=MK_DUE_MS, mk=0),
})
# ---- re-establishment while the refresh waits (fixture reestue: UE2's nrUE with its CI telnet line on 127.0.0.1:9090,
# both UEs on the evaluated build). K = 1, due o + 1700 ms, d = o + 3.1 s. At o + RLF_MS, `ciUE force_rlf` makes UE2
# declare a radio link failure and re-establish in its current cell (the target DU's cell 1).
#   RE_DED   local=1 (dedicated only); UE2's F1 handover request to cell B at o + 2300 ms
#   RE_RIDE  local=3 (dedicated, or a handover may carry it); UE2's F1 handover request to cell C at o + 1200 ms
RLF_MS = 400
RLF_NEAR_MS = 1550
SCEN.update({
    'RE_DED':  dict(local=1, move=None, rlf_ms=RLF_MS, ue2_requests=((2300, CELL_B),)),
    'RE_RIDE': dict(local=3, move=None, rlf_ms=RLF_MS, ue2_requests=((1200, CELL_C),)),
    # RE_DED with the link failure forced at o + 1550 ms: the request (127-191 ms after the forced failure in the
    # stored runs) falls 23 ms before to 41 ms after the planned start o + 1700 ms
    'RE_NEAR': dict(local=1, move=None, rlf_ms=RLF_NEAR_MS, ue2_requests=((2300, CELL_B),)),
})
# ---- two data radio bearers (fixture drb2: UE2's nrUE with its CI telnet line; the source DU without the same-cell
# switch). While UE2 is still at the source gNB, `ciUE add_pdu_session 2` sets up a second PDU session (DNN internet,
# SST 1); the Xn handover carries both, and the target CU-UP sets up both DRBs at the arrival. The session has to come
# before the arrival: the target DU, which runs the same-cell sync, refuses a UE Context Modification that adds a DRB
# (mac_rrc_dl_handler.c, EBAR_SC event=DU_PREPARE_REJECTED).
#   DRB2_WD_Q, DRB2_WC_Q        as WD_Q, WC_Q (dedicated refresh at the due time; the handover takes the refresh over)
#   DRB2_E1F_T5, DRB2_E1F_WC_T5 as E1F_T5, E1F_WC_T5: the CU-UP switch T5 leaves the first re-established DRB of the
#                               key-changing request out and reports it failed to modify; the second DRB is modified
DRB2_SESSION = 2
DRB2_WAIT_S = 30
SCEN.update({
    'DRB2_WD_Q':      dict(local=1, four_mode=True, drb2=True, env={'R6_CAP_K': '2'}),
    'DRB2_WC_Q':      dict(local=7, four_mode=True, drb2=True, env={'R6_CAP_K': '2'}),
    'DRB2_E1F_T5':    dict(local=7, move=None, e1x=True, fix=True, drb2=True,
                           env={'E1X_MODE': 'T5', 'E1X_DELAY_MS': '1500', 'E1X_REQUIRE_UP': '1'}),
    'DRB2_E1F_WC_T5': dict(local=7, move='retry', e1x=True, fix=True, drb2=True,
                           env={'E1X_MODE': 'T5', 'E1X_DELAY_MS': '1500', 'E1X_REQUIRE_UP': '1'}),
})
# ---- DUREL: the DU removes a context on its own (fixture duci: the three target DUs with their CI telnet line).
# As NONCOMPLETE, and DU_DROP_MS after UE1's booking `ci force_ue_release <RNTI>` makes UE1's DU (the target DU, cell 1)
# drop UE1's RLC and MAC context without telling the CU (UL-failure timer set to its end, no release request). At the
# booking's time-out the CU retires UE1; the DU answers the Release Command for a context it does not hold.
DU_DROP_MS = 300
SCEN.update({
    'DUREL': dict(local=7, move='retry', pre='pin', ignore=1, du_drop=True),
})
# ---- outgoing Xn handover (../SCENARIOS.md).  UE2, arrived by Xn with a waiting refresh (local=3), is handed back to the
# other gNB (PCI 0) by `trigger_xn_ho 0,<UE2>` on our CU at o + XN_OUT_MS.
#   XNT_TAKEN          the takeover
#   XNT_REFUSED_EARLY  the other gNB refuses its first request at once (before the planned start)
#   XNT_REFUSED_LATE   trigger at o + 1600 ms, the refusal 400 ms later (after the planned start)
#   XNT_NO_ARRIVAL     UE2 ignores the command (its second handover command)
#   XNT_SAME_CELL      as XNT_REFUSED_EARLY, then a second trigger toward the same cell at o + 1100 ms
# Arms, read back from the containers: no suffix = OAI_EBAR_XN_TAKEOVER=1 and OAI_EBAR_XN_VERTICAL_NH=1 at our CU (the
# evaluated configuration, as in every other scenario); _C1 = takeover 0, vertical 1; _C0 = both 0.
# OAI_EBAR_XN_VERTICAL_NH acts only on our CU's outgoing Handover Request (fill_xnap_request in rrc_gNB_XNAP.c) and on
# the check that authorizes a task for an Xn handover.
XN_OUT_MS = 850
PB_ENV = {'PB_XN_TAKEOVER': '1', 'PB_XN_VERTICAL': '1', 'PB_ARMED_FREE': '1', 'PB_REFUSE_DELAY_MS': '0'}   # the takeover, vertical-derivation and collection switches
XNT = {
    'XNT_TAKEN':         (dict(local=3, move=None, xn_out=True), 'RFX'),
    'XNT_REFUSED_EARLY': (dict(local=3, move=None, xn_out=True), 'RFX_XNREFUSE'),
    'XNT_REFUSED_LATE':  (dict(local=3, move=None, xn_out=True, xn_out_ms=1600, env={'PB_REFUSE_DELAY_MS': '400'}), 'RFX_XNREFUSE'),
    # the refusal inside [planned start, planned start + J]: the re-arm with a reinstalled start (trigger o + 1600, refusal ~o + 1702)
    'XNT_REFUSED_AT_START': (dict(local=3, move=None, xn_out=True, xn_out_ms=1600, env={'PB_REFUSE_DELAY_MS': '100'}), 'RFX_XNREFUSE'),
    'XNT_NO_ARRIVAL':    (dict(local=3, move=None, xn_out=True), 'RFX_XNNOARRIVAL'),
    'XNT_SAME_CELL':     (dict(local=3, move=None, xn_out=True, xn_again_ms=1100), 'RFX_XNREFUSE'),
}
for name, (c, fxn) in XNT.items():
    for suffix, takeover, vertical in (('', '1', '1'), ('_C0', '0', '0'), ('_C1', '0', '1')):
        SCEN[name + suffix] = dict(c, fx=(fxn,), env=dict(c.get('env', {}), PB_XN_TAKEOVER=takeover, PB_XN_VERTICAL=vertical))
# ---- an ARMED refresh that fails without a re-establishment (OAI_EBAR_T_HOLD_DISPATCH_UE=2: the first task of CU
# UE 2 is not ready at the dedicated dispatch; it fails at planned start + J); local=1, planned start o + 900 ms;
# fixtures holdxn, holdxnue (OAI_EBAR_XN_VERTICAL_NH set with the takeover, as in every fixture)
#   ARMFAIL_REOFFER   UE2's F1 request to cell B at o + 1000 ms; after its release the refresh is offered again
#   ARMFAIL_NO_OFFER  nothing more after the failure
#   ARMFAIL_UE_GONE   `ciUE deregistration` to UE2 at o + 1300 ms: UE2's context goes away
#   *_CTRL            the same with OAI_EBAR_ARMED_FAILURE_FREE=0 (collection off)
AF = dict(local=1, move=None, armfail=True, due_ms=900)
SCEN.update({
    'ARMFAIL_REOFFER':  dict(AF, reoffer=True, reoffer_after_release=True, ue2_requests=((1000, CELL_B),), fx=('RFX_HOLDXN',)),
    'ARMFAIL_NO_OFFER': dict(AF, fx=('RFX_HOLDXN',)),
    'ARMFAIL_UE_GONE':  dict(AF, ue_gone_ms=1300, fx=('RFX_HOLDXNUE',)),
})
SCEN.update({k + '_CTRL': dict(SCEN[k], env={'PB_ARMED_FREE': '0'}) for k in ('ARMFAIL_REOFFER', 'ARMFAIL_NO_OFFER', 'ARMFAIL_UE_GONE')})
REOFFER_STEP_MS = 100                # a second offer: the first 100 ms grid point at least 50 ms ahead ...
REOFFER_LAST_MS = 2580               # ... and not later than o + LA - J (as RESUBMIT)
REOFFER_WAIT_S = 6                   # the failure must be recorded within this time after the planned start


class UeCI(env.XnTelnet):
    """CI telnet line of UE2's nrUE (module ciUE), through `docker exec`; the command is sent as given."""

    def send(self, command):
        if self.proc is None or self.proc.poll() is not None or self.proc.stdin is None:
            raise env.TrialError(f"{self.container} telnet transport is not open")
        self.proc.stdin.write((command + "\n").encode("utf-8"))
        self.proc.stdin.flush()
QUERY_FIRST_MS = 100
QUERY_LAST_MS = 4400
STATE_QUERY_MS = (750, 1680, 3200, 5000)
SECOND_UE_MOVE_MS = 800
PROBE_INTERVAL_S = 0.2
PROBE_SECS = 9                       # o comes 0.4-1.3 s after the probe starts; the probe covers o + 4.1 s and the procedure's end
WAIT = {"mongo": 90, "provision": 120, "core": 180, "cucp": 120, "ngap": 150, "xnap": 150,
        "ue": 90, "f1": 150, "attach": 220, "du_ids": 90, "rf": 90}
RADIO_WAIT_S = 15                    # bring-up: a new Frame.Slot line on every DU within this time
RADIO_WINDOW_S = 4.0                 # set-up instant: each DU the scenario needs logged Frame.Slot within this time before it
#   (Frame.Slot every 128 frames = 1.28 s emulated; at the slowest pace of the stored runs, about 0.6, every 2.1 s)
EVENT_PREFIXES = ("EBAR_DL event=", "EBAR_R event=", "EBAR_R5_CU event=", "EBAR_R5_DU event=", "EBAR_R5_CUUP event=",
                  "EBAR_R_DU event=", "EBAR_UE event=", "EBAR_A0_META event=", "EBAR_SC event=", "EBAR_E1 event=",
                  "EBAR_RIDE_CHECK", "EBAR_V8 ", "ci_f1_ho", "ci_trigger")
T_NS = re.compile(r"t_ns=(\d+)")


def dlogs(c):
    return env.docker_logs(c)


def nlines(c):
    return len(dlogs(c).splitlines())


def t_ns_of(line):
    m = T_NS.search(line or '')
    return int(m.group(1)) if m else None


def kv(line):
    return {m.group(1): m.group(2) for m in re.finditer(r'(\w+)=([-\w.]+)', line or '')}


def find_ev(lines, name, ue=None):
    hit = None
    for ln in lines:
        if f"event={name} " not in ln and not ln.rstrip().endswith(f"event={name}"):
            continue
        if ue is not None and f" ue={ue} " not in ln:
            continue
        hit = ln
    return hit


class Follower:
    """Follows a container's log as a stream, so that an event is seen within milliseconds of being logged."""

    def __init__(self, container):
        self.lines = []; self.lock = threading.Lock()
        self.p = subprocess.Popen(['docker', 'logs', '-f', '--since', '2s', container], stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, errors='replace', bufsize=1)
        self.t = threading.Thread(target=self._run, daemon=True); self.t.start()

    def _run(self):
        for ln in self.p.stdout:
            if 'EBAR_' in ln or 'RRCReconfigurationComplete' in ln or 'RRCSetupComplete' in ln or 'removed UE' in ln:
                with self.lock:
                    self.lines.append(ln)

    def n(self):
        with self.lock:
            return len(self.lines)

    def since(self, n0):
        with self.lock:
            return self.lines[n0:]

    def wait(self, n0, pred, timeout, interval=0.002):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            r = pred(self.since(n0))
            if r:
                return r
            time.sleep(interval)
        return pred(self.since(n0))

    def close(self):
        try:
            self.p.terminate()
        except Exception:
            pass


def parse_material(lines):
    last = None
    for ln in lines:
        if 'EBAR_A0_META event=pending' in ln and 'ACKED_PENDING_XN' in ln:
            f = kv(ln); f['_line'] = ln.strip(); last = f
    return last


def sleep_until(t_ns):
    while True:
        r = t_ns - time.monotonic_ns()
        if r <= 0:
            return
        time.sleep(min(r / 1e9, 0.001) if r < 5 * MS else min(r / 1e9 - 0.003, 0.05))


def bringup_mixed(staged, payload, log):
    """Bring-up of the test bed: UE2 attaches at the source gNB, UE1 at the target CU-CP."""
    rec = {"segments": [], "started_utc": time.time()}

    def seg(idx, desc, services, waits):
        t0 = time.monotonic(); log(f"[bringup {idx:02d}] {desc}")
        if services:
            bringup.up(staged, payload, *services)
        for w in waits:
            w()
        rec["segments"].append({"index": idx, "desc": desc, "seconds": round(time.monotonic() - t0, 2)})

    bringup.compose_config(staged, payload)
    seg(1, "mongo", ["mongo"], [
        lambda: env.wait_until("mongo", lambda: env.all_running([env.MONGO]), WAIT["mongo"]),
        lambda: env.wait_log(env.MONGO, r"Waiting for connections|Listening on", WAIT["mongo"])])

    def provisioned():
        s, c = env.container_state(env.PROVISION)
        return s == "exited" and c == 0
    seg(2, "provision", ["provision"], [
        lambda: env.wait_until("provision", provisioned, WAIT["provision"]),
        lambda: env.wait_log(env.PROVISION, r"OPEN5GS_PROVISIONED count=2", 20)])
    seg(3, "core", list(env.CORE_SERVICES), [
        lambda: env.wait_until("core", lambda: env.all_running(list(env.CORE_CONTAINERS)), WAIT["core"]),
        lambda: env.wait_log("ebarxn-nrf", r"NF registered\s+\[Heartbeat:", WAIT["core"])])
    seg(4, "target CU-CP", ["target-cucp"], [
        lambda: env.wait_until("target CU-CP", lambda: env.all_running([TARGET_CUCP]), WAIT["cucp"])])
    seg(5, "source CU-CP", ["source-cucp"], [
        lambda: env.wait_until("source CU-CP", lambda: env.all_running([SOURCE_CUCP]), WAIT["cucp"])])
    seg(6, "CU-UPs, NG + Xn", ["target-cuup", "source-cuup"], [
        lambda: env.wait_log(TARGET_CUCP, r"NGSetupResponse|Received NG SETUP RESPONSE", WAIT["ngap"]),
        lambda: env.wait_log(SOURCE_CUCP, r"NGSetupResponse|Received NG SETUP RESPONSE", WAIT["ngap"]),
        lambda: env.wait_log(SOURCE_CUCP, r'XNAP_EVENT .*"setup-response-rx".*"state":"ready"', WAIT["xnap"]),
        lambda: env.wait_log(TARGET_CUCP, r'XNAP_EVENT .*"setup-request-rx"', WAIT["xnap"])])
    seg(7, "UEs", ["ue", "ue2"], [
        lambda: env.wait_until("UEs", lambda: env.all_running([UE1_CONTAINER, UE2_CONTAINER]), WAIT["ue"])])
    seg(8, "source-du + UE2 attach", ["source-du"], [
        lambda: env.wait_log(SOURCE_DU, r"F1 Setup Response|F1AP.*Setup.*Response", WAIT["f1"]),
        lambda: env.wait_log(SOURCE_CUCP, r"Received RRCSetupComplete", WAIT["attach"]),
        lambda: env.wait_log(UE2_CONTAINER, r"TUN Interface .*IPv4 10\.", WAIT["attach"])])

    def du_ids():
        return sorted(set(bringup.TARGET_DU_IDS.findall(dlogs(TARGET_CUCP))))
    seg(9, "target-du + UE1 attach", ["target-du"], [
        lambda: env.wait_log(TARGET_DU, r"F1 Setup Response|F1AP.*Setup.*Response", WAIT["f1"]),
        lambda: env.wait_log(TARGET_CUCP, r"Received RRCSetupComplete", WAIT["attach"]),
        lambda: env.wait_log(UE1_CONTAINER, r"TUN Interface .*IPv4 10\.", WAIT["attach"])])
    seg(10, "target-du2", ["target-du2"], [
        lambda: env.wait_log(TARGET_DU2, r"F1 Setup Response|F1AP.*Setup.*Response", WAIT["f1"]),
        lambda: env.wait_until(">=2 DUs", lambda: len(du_ids()) >= 2, WAIT["du_ids"])])
    seg(11, "target-du3", ["target-du3"], [
        lambda: env.wait_log(TARGET_DU3, r"F1 Setup Response|F1AP.*Setup.*Response", WAIT["f1"]),
        lambda: env.wait_until(">=3 DUs", lambda: len(du_ids()) >= 3, WAIT["du_ids"])])
    for c in (TARGET_DU, TARGET_DU2, TARGET_DU3, SOURCE_DU):
        env.wait_log(c, r"RU 0 RF started", WAIT["rf"])
    # the emulated radio advances after the last DU joined: every DU logs a new Frame.Slot line (a precondition of every
    # run, checked here)
    n0 = {c: dlogs(c).count('Frame.Slot') for c in (TARGET_DU, TARGET_DU2, TARGET_DU3, SOURCE_DU)}
    env.wait_until('the emulated radio advancing on every DU', lambda: all(dlogs(c).count('Frame.Slot') > n0[c] for c in n0),
                   RADIO_WAIT_S, interval=0.5)
    rec["radio_advancing_after_bringup"] = True
    rec["finished_utc"] = time.time()
    return rec


class DriverTimeout(Exception):
    """run_one.sh's time-out (SIGTERM): the run ends through the normal path, so that its record is written."""


def _on_sigterm(signum, frame):
    raise DriverTimeout('driver ended by time-out (SIGTERM)')


def main():
    signal.signal(signal.SIGTERM, _on_sigterm)
    ap = argparse.ArgumentParser()
    ap.add_argument('--scenario', required=True, choices=list(SCEN))
    ap.add_argument('--image', required=True)
    ap.add_argument('--tag', required=True)
    ap.add_argument('--query-interval-ms', type=int, default=50, choices=(50, 25), help='four-mode scenarios: query interval')
    ap.add_argument('--query-phase-ms', type=int, default=0, help='four-mode scenarios: phase of the query grid')
    ap.add_argument('--obs-ms', type=int, default=None, help='end of the observation after o (default 5000; LW_*: 17000)')
    ap.add_argument('--e1-gate', action='store_true', help='E1 completion switch on at the target CU-CP, for any scenario')
    ap.add_argument('--e1-t-ms', type=int, default=None, help='response timer of the E1 bookkeeping in ms (image default when absent)')
    ap.add_argument('--e1-delay-ms', type=int, default=None, help='delay of the CU-UP fault modes T2A and T2B in ms (scenario default 1500)')
    ap.add_argument('--probe-interval-ms', type=int, default=int(PROBE_INTERVAL_S * 1000),
                    help='interval of the echo probe from the UPF to UE2 (default 200)')
    ap.add_argument('--rlf-ms', type=int, default=None,
                    help='RE_*: instant of the forced radio link failure after o (default %d)' % RLF_MS)
    ap.add_argument('--reoffer-after-failure', action='store_true',
                    help='after a recorded failure of UE2\'s refresh before authorization, offer it again (as ARMFAIL_REOFFER)')
    ap.add_argument('--du-drop-ms', type=int, default=None,
                    help='DUREL: the DU removes UE1\'s context this long after UE1\'s booking (default %d)' % DU_DROP_MS)
    a = ap.parse_args()
    cfg = dict(SCEN[a.scenario])
    if a.rlf_ms is not None:
        assert cfg.get('rlf_ms') is not None, '--rlf-ms is an option of the RE_* scenarios'
        cfg['rlf_ms'] = a.rlf_ms
    if a.reoffer_after_failure:
        cfg['reoffer'] = True
    if a.du_drop_ms is not None:
        assert cfg.get('du_drop'), '--du-drop-ms is an option of DUREL'
        cfg['du_drop_ms'] = a.du_drop_ms
    fixture_name = Path(os.environ.get('EBAR_FIXTURE_DIR') or 'RFX').name
    need = {'drb2': 'RFX_DRB2', 'du_drop': 'RFX_DUCI'}
    for key, fx in need.items():
        if cfg.get(key):
            assert fixture_name == fx, '%s needs the fixture %s (run_one.sh --fixture)' % (a.scenario, fx)
    if cfg.get('fx'):
        assert fixture_name in cfg['fx'], '%s needs the fixture %s (run_one.sh --fixture)' % (a.scenario, ' or '.join(cfg['fx']))
    if cfg.get('rlf_ms') is not None:
        assert fixture_name in ('RFX_REEST_UE', 'RFX_REEST_XNOUT'), 'RE_* needs UE2\'s CI line (--fixture reestue|reestxnout)'
    if a.obs_ms is None:
        a.obs_ms = cfg.get('obs_ms', OBS_MS)
    due_ms = cfg.get('due_ms', DUE_OFFSET_MS)                    # these five equal the constants except in LW_*
    move_first_ms = cfg.get('move_first_ms', MOVE_OFFSET_MS)
    move_last_ms = cfg.get('move_last_ms', MOVE_LAST_MS)
    state_queries = tuple(cfg.get('state_queries', STATE_QUERY_MS))
    probe_secs = cfg.get('probe_secs', PROBE_SECS)
    gate_campaign = os.environ.get('EBAR_E1_GATE') == '1'      # switch for every run (scripts/local.env)
    if a.e1_gate or gate_campaign:
        cfg['env'] = dict(cfg.get('env', {}), E1X_REQUIRE_UP='1'); cfg['fix'] = True
    if a.e1_t_ms is not None:
        cfg['env'] = dict(cfg.get('env', {}), E1X_T_E1_MS=str(a.e1_t_ms))
    if a.e1_delay_ms is not None:
        cfg['env'] = dict(cfg.get('env', {}), E1X_DELAY_MS=str(a.e1_delay_ms))
    e1run = bool(cfg.get('e1x') or a.e1_gate or gate_campaign or a.e1_t_ms is not None)
    ignore = cfg.get('ignore', 0); local = cfg['local']

    subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', a.image],
                   text=True, capture_output=True, check=True)             # the image exists
    for k, v in FIXED_ENV.items():
        os.environ[k] = v
    for k, v in E1X_ENV.items():
        os.environ[k] = v
    for k, v in PB_ENV.items():                   # takeover, vertical-derivation and collection switches (on unless the scenario says)
        os.environ[k] = v
    for k, v in cfg.get('env', {}).items():       # a control condition names every knob it changes
        os.environ[k] = v
    os.environ['R6_UE1_IGNORE_HO'] = str(ignore)

    fixture = Path(os.environ['EBAR_FIXTURE_DIR']) if os.environ.get('EBAR_FIXTURE_DIR') else ROOT / 'fixture' / 'RFX'
    private = ROOT / '_scratch' / 'private'
    execution = ROOT / '_scratch' / 'execute'
    outdir = ROOT / 'logs' / a.tag
    outdir.mkdir(parents=True, exist_ok=False)
    session = execution / f"session_{a.tag}"; session.mkdir(parents=True, exist_ok=True)
    (session / 'gate_input').mkdir(exist_ok=True)
    private.mkdir(parents=True, exist_ok=True); private.chmod(0o700)

    rec = {'probe_secs': probe_secs, 'scenario': a.scenario, 'cfg': cfg, 'tag': a.tag,
           'fixed_env': dict(FIXED_ENV), 'env_changed_by_this_condition': dict(cfg.get('env', {})),
           'ue1_ignore_ho': ignore, 'status': 'INCOMPLETE', 'e1_gate_campaign': gate_campaign,
           'timing_ms': {'due_offset': due_ms, 'move_offset': move_first_ms, 'move_retry': MOVE_RETRY_MS,
                         'move_last': move_last_ms, 'contend_ue1': cfg.get('contend_ms', CONTEND_UE1_MS), 'observation': a.obs_ms,
                         **({'second_ue_move': SECOND_UE_MOVE_MS, 'query_interval': a.query_interval_ms,
                             'query_phase': a.query_phase_ms, 'query_first': QUERY_FIRST_MS + a.query_phase_ms,
                             'query_last': QUERY_LAST_MS + a.query_phase_ms, 'state_queries': list(state_queries)}
                            if cfg.get('four_mode') else {})},
           'obligation_local': local,
           'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'steps': []}
    token = secrets.token_hex(16); records = []; staged = None; payload = None; telnet = None; probe = None; fol = None
    timeline = []

    def step(name, **kw):
        kw.update(name=name, mono_ns=time.monotonic_ns()); rec['steps'].append(kw)
        print(json.dumps({'step': name, **{k: v for k, v in kw.items() if k != 'name'}}, default=str)[:500], flush=True)

    def mark_set_up(where, mono_ns=None, radio=(TARGET_DU, TARGET_DU2, TARGET_DU3)):
        """The instant the scenario's tested phase begins (plans/README.md, Counting rule).  Every check before it is a
        precondition (a failed one ends the run before its set-up instant);
        everything after it is the run's result and is counted.  One precondition is checked at the end from the logs:
        each DU of `radio` logged Frame.Slot within RADIO_WINDOW_S before the instant (the emulated radio is
        advancing).  result.json is written at once, so that a driver ended later by its time-out leaves the record."""
        if rec.get('set_up') is None:
            rec['set_up'] = True
            rec['set_up_at'] = {'where': where, 'mono_ns': mono_ns or time.monotonic_ns(), 'radio_required': list(radio)}
            step('set_up', where=where)
            try:
                save('result.json', rec)
            except Exception:
                pass

    def ran_state(label, exempt=(), hard=True):
        """State of the RAN containers at this instant.  hard: ends the run (AssertionError) when one is not running (a
        precondition), except a container of `exempt` whose log ends with 'Lost socket' (last five lines; RESET: the
        restart of UE1); not hard: recorded only (a result)."""
        st_ = {}
        for c in RAN_CONTAINERS:
            try:
                s = json.loads(env.run(['docker', 'inspect', '--format', '{{json .State}}', c], timeout=20).stdout)
                st_[c] = {'status': s.get('Status'), 'running': bool(s.get('Running')) and not s.get('Paused'),
                          'exit_code': s.get('ExitCode'), 'finished_at': s.get('FinishedAt'), 'started_at': s.get('StartedAt'),
                          'oom_killed': s.get('OOMKilled')}
            except Exception as ex:
                st_[c] = {'status': 'inspect failed: ' + str(ex)[:80], 'running': False}
            if not st_[c]['running'] and c in exempt:
                tail_ = [x for x in dlogs(c).strip().splitlines() if x.strip()][-5:]     # the exit message may follow it
                st_[c]['exempt_lost_socket'] = any('Lost socket' in x for x in tail_)
        bad = {c: v for c, v in st_.items() if not v['running'] and not v.get('exempt_lost_socket')}
        out = {'checked_at_ms': rel_ms(), 'all_running': not bad, 'containers': st_,
               'not_running': {c: {'status': v.get('status'), 'exit_code': v.get('exit_code')} for c, v in bad.items()},
               'exempt_by_scenario': sorted(c for c, v in st_.items() if v.get('exempt_lost_socket'))}
        step('ran_processes_' + label, all_running=not bad, not_running=out['not_running'], exempt=out['exempt_by_scenario'])
        assert not hard or not bad, 'RAN process not running (%s): ' % label + ', '.join(
            f"{c} ({v.get('status')}, exit code {v.get('exit_code')})" for c, v in bad.items())
        return out

    def save(name, obj):
        (outdir / name).write_text(json.dumps(obj, indent=2, default=str) + '\n')

    def snap(phase, lines):
        for ln in lines:
            if any(p in ln for p in EVENT_PREFIXES):
                timeline.append({'phase': phase, 't_ns': t_ns_of(ln), 'line': ln.strip()})

    def snapshot(label, ue):
        """Account snapshot.  Not sent while a refresh is ARMED."""
        n0 = fol.n()
        telnet.send(f"deadline 2,{ue},0,0,0,0,0")
        fol.wait(n0, lambda L: [x for x in L if 'EBAR_V76_SNAPSHOT' in x], 4)
        time.sleep(0.3)
        rec.setdefault('snapshots', {})[label] = [x.strip() for x in fol.since(n0) if 'EBAR_V76_' in x][:20]

    def docker(*args, timeout=60):
        q = subprocess.run(['docker', *args], text=True, capture_output=True, timeout=timeout)
        return {'argv': ['docker', *args], 'rc': q.returncode, 'out': (q.stdout + q.stderr).strip()[-300:],
                'mono_ns': time.monotonic_ns()}

    def ping(ip):
        q = env.run(['docker', 'exec', env.UPF, 'ping', '-c', '5', '-W', '1', ip], check=False, timeout=25)
        return {'returncode': q.returncode}

    def admission(label, ue, cell):
        """Ordinary F1 handover of `ue` to `cell`: does the shared account admit it (K=1)?"""
        nb = fol.n()
        telnet.send(f"trigger_f1_ho_to {cell},{ue}")
        r = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_BOOKED', ue) or find_ev(L, 'ORDINARY_REFUSED', ue)
                     or find_ev(L, 'ORDINARY_DEFERRED', ue) or find_ev(L, 'F1_REQUEST_REFUSED', ue)
                     or find_ev(L, 'ORDINARY_HO_REFUSED_SOURCE_LOCK', ue), 8)
        rel = None
        if r and 'ORDINARY_BOOKED' in r:
            rel = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_RELEASED', ue), 8)
        L = fol.since(nb)
        rec.setdefault('admission', {})[label] = {
            'ue': ue, 'cell': cell, 'first': r.strip() if r else None, 'released': rel.strip() if rel else None,
            'event_lines': [x.strip()[:420] for x in L if 'event=ORDINARY_' in x or 'event=F1_REQUEST_REFUSED' in x][:14],
            'reconf_complete': any(f"UE ID {ue} " in x and 'RRCReconfigurationComplete' in x for x in L)}
        step('admission', label=label, ue=ue, cell=cell, first=(r or '').strip()[:220])

    try:
        manifest = ebar_paths.SUBSCRIBER_MANIFEST
        records = env.subscriber_records(manifest)
        other = d.private_records(ebar_paths.UICC_PAIR_PLAN, 2)
        b_records = [x for x in other if x['imsi'] != records[0]['imsi']]
        assert b_records
        records.append({k: b_records[-1][k] for k in ('imsi', 'key', 'opc')})
        mb = private / f"{a.tag}_B.json"
        env.write_private(mb, json.dumps({'subscribers': [records[1]]}))
        ua, _ = frontends.materialize_ue_config(core.SUPPORT_SCRIPT, manifest, private, f"{a.tag}_A",
                                                plan=UE1_PLAN, expected=(3, 3, 3))
        ub, _ = frontends.materialize_ue_config(core.SUPPORT_SCRIPT, mb, private, f"{a.tag}_B",
                                                plan=UE2_PLAN, expected=(4, 4, 4))
        if cfg.get('drb2'):
            # `ciUE add_pdu_session` requests the UICC's own DNN (uicc0.dnn, default "oai"), not the DNN of
            # pdu_sessions; UE2's configuration names DNN internet there too (configuration only, never printed)
            text = Path(ub).read_text(encoding='utf-8')
            one = 'pdu_sessions = ({ dnn = "internet"; nssai_sst = 1; });'
            if text.count(one) != 1:
                raise env.TrialError("UE2's configuration: expected one single-session pdu_sessions line")
            env.write_private(Path(ub), text.replace(one, 'dnn = "internet";\n  ' + one))
        staged, staged_names = core.stage_fixture(fixture / 'compose.yaml', execution)
        save('staged_fixture.json', {name: {} for name in staged_names})
        payload = {'image': a.image, 'conf_dir': str(ebar_paths.CONF_DIR), 'uicc_config': str(ua),
                   'uicc2_config': str(ub), 'trial_dir': str(session), 'run_id': token, 'release_gate': 'off'}
        env.run(bringup.compose_argv(staged, 'down', '--volumes', '--remove-orphans', '--timeout', '5'),
                check=False, timeout=180, env=bringup.compose_env(payload))
        rec['bringup'] = bringup_mixed(staged, payload, log=lambda x: print(x, flush=True))
        step('bringup_done')

        # ---- the configuration that is actually running (switches, knobs) --------------------------
        item = json.loads(env.run(['docker', 'inspect', TARGET_CUCP], timeout=20).stdout)[0]
        cenv = dict(x.split('=', 1) for x in item['Config']['Env'] if '=' in x)
        rec['target_cucp_env'] = {k: cenv.get(k) for k in sorted(cenv) if k.startswith('OAI_EBAR_')}
        assert item['Config']['Image'] == a.image, 'target CU-CP does not run the requested image'
        # every container of the run bound to what ran: image reference, image identity as the
        # engine reports it, and the OAI_EBAR_* variables, read back from each running container (recorded in
        # result.json under containers)
        want_id = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', a.image], text=True,
                                 capture_output=True, check=True).stdout.strip()
        assert item['Image'] == want_id, 'target CU-CP does not run the identity of the requested image'
        rec['containers'] = {}
        for c in [x for x in env.run(['docker', 'ps', '--format', '{{.Names}}'], timeout=20).stdout.split() if x]:
            try:
                ci = json.loads(env.run(['docker', 'inspect', c], timeout=20).stdout)[0]
                ce = dict(x.split('=', 1) for x in ci['Config']['Env'] if '=' in x)
                rec['containers'][c] = {'image_ref': ci['Config']['Image'], 'image_id': ci['Image'],
                                        'oai_ebar_env': {k: ce[k] for k in sorted(ce) if k.startswith('OAI_EBAR_')}}
            except Exception as ex:
                rec['containers'][c] = {'error': 'inspect failed: ' + str(ex)[:80]}
        sitem = json.loads(env.run(['docker', 'inspect', SOURCE_CUCP], timeout=20).stdout)[0]
        senv = dict(x.split('=', 1) for x in sitem['Config']['Env'] if '=' in x)
        rec['source_cucp_env'] = {k: senv.get(k) for k in sorted(senv) if k.startswith('OAI_EBAR_')}
        rec['part_b_switches'] = {'target': {k: cenv.get(k) for k in ('OAI_EBAR_XN_TAKEOVER', 'OAI_EBAR_ARMED_FAILURE_FREE',
                                                                     'OAI_EBAR_T_HOLD_DISPATCH_UE', 'OAI_EBAR_XN_VERTICAL_NH')},
                                  'source': {k: senv.get(k) for k in ('OAI_EBAR_XN_TAKEOVER', 'OAI_EBAR_ARMED_FAILURE_FREE',
                                                                     'OAI_EBAR_T_XN_REFUSE_HO_N', 'OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS')}}
        # precondition: the takeover, vertical-derivation and collection switches as the scenario names them (read back from the running containers)
        for k, var in (('PB_XN_TAKEOVER', 'OAI_EBAR_XN_TAKEOVER'), ('PB_XN_VERTICAL', 'OAI_EBAR_XN_VERTICAL_NH'),
                       ('PB_ARMED_FREE', 'OAI_EBAR_ARMED_FAILURE_FREE')):
            assert cenv.get(var) == os.environ[k], '%s at the target CU-CP is %r, the scenario needs %r' % (var, cenv.get(var), os.environ[k])
        rec['part_b_policy_lines'] = [x.strip()[:220] for x in dlogs(TARGET_CUCP).splitlines()
                                      if 'XN_TAKEOVER_POLICY' in x or 'ARMED_FAILURE_POLICY' in x or 'TEST_HOLD_DISPATCH_POLICY' in x][:4]
        if any(f.startswith('RFX_XNREFUSE') for f in (cfg.get('fx') or ())):
            assert senv.get('OAI_EBAR_T_XN_REFUSE_HO_N') == '1' and senv.get('OAI_EBAR_T_XN_REFUSE_HO_DELAY_MS') == os.environ['PB_REFUSE_DELAY_MS'], \
                'the refusal switch of the other gNB is not as the scenario names it'
        uitem = json.loads(env.run(['docker', 'inspect', UE1_CONTAINER], timeout=20).stdout)[0]
        uenv = dict(x.split('=', 1) for x in uitem['Config']['Env'] if '=' in x)
        rec['ue1_env_ignore_ho'] = uenv.get('OAI_EBAR_UE_IGNORE_HO')
        # the fixture and the image the two UEs run (the evaluated build in every run, XN_UE_IMAGE)
        rec['fixture'] = fixture_name
        u2item = json.loads(env.run(['docker', 'inspect', UE2_CONTAINER], timeout=20).stdout)[0]
        rec['ue_images'] = {'ue1': uitem['Config']['Image'], 'ue2': u2item['Config']['Image'],
                            'requested': os.environ.get('XN_UE_IMAGE')}
        assert rec['ue_images']['ue1'] == rec['ue_images']['ue2'] == os.environ.get('XN_UE_IMAGE'), \
            'the UEs do not run the UE image XN_UE_IMAGE'
        # both UEs on the evaluated build in every run, by identity, whatever the run's RAN image
        ue_id = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', os.environ['XN_UE_IMAGE']], text=True,
                               capture_output=True, check=True).stdout.strip()
        assert uitem['Image'] == ue_id and u2item['Image'] == ue_id, 'a UE does not run the identity of the UE image XN_UE_IMAGE'
        rec['ue_image_identity_checked'] = True
        if any(f.startswith('RFX_XNNOARRIVAL') for f in (cfg.get('fx') or ())):
            u2env = dict(x.split('=', 1) for x in u2item['Config']['Env'] if '=' in x)
            assert u2env.get('OAI_EBAR_UE_IGNORE_HO_NTH') == '2', "UE2 does not run with OAI_EBAR_UE_IGNORE_HO_NTH=2"
        # the E1 switches the target CU-UP and CU-CP actually run with: read back from the running containers
        qitem = json.loads(env.run(['docker', 'inspect', TARGET_CUUP], timeout=20).stdout)[0]
        qenv = dict(x.split('=', 1) for x in qitem['Config']['Env'] if '=' in x)
        rec['target_cuup_env'] = {k: qenv.get(k) for k in sorted(qenv) if k.startswith('OAI_EBAR_')}
        rec['e1_readback'] = {'source': 'docker inspect Config.Env of the running containers, after bring-up',
                              'target_cucp': {k: cenv.get(k) for k in READBACK_CUCP},
                              'target_cuup': {k: qenv.get(k) for k in READBACK_CUUP},
                              'requested': {k: cfg.get('env', {}).get(k, os.environ.get(k)) for k in ('E1X_REQUIRE_UP', 'E1X_T_E1_MS', 'E1X_MODE', 'E1X_DELAY_MS')}}
        if e1run:
            rec['e1x_env'] = {k: os.environ.get(k) for k in E1X_ENV}
            rec['e1_gate_option'] = bool(a.e1_gate); rec['e1_t_ms_option'] = a.e1_t_ms
            assert (rec['target_cuup_env'].get('OAI_EBAR_E1X_MODE') or '') == cfg.get('env', {}).get('E1X_MODE', ''), \
                'CU-UP does not run the requested E1 switch'
            if cfg.get('e1x'):
                assert (rec['target_cuup_env'].get('OAI_EBAR_E1X_DELAY_MS') or '') == cfg.get('env', {}).get('E1X_DELAY_MS', ''), \
                    'CU-UP does not run the requested E1 fault delay'
            assert (rec['target_cucp_env'].get('OAI_EBAR_E1X_REQUIRE_UP') or '') == cfg.get('env', {}).get('E1X_REQUIRE_UP', ''), \
                'CU-CP does not run the requested completion-gate switch'
            assert (rec['target_cucp_env'].get('OAI_EBAR_E1X_T_E1_MS') or '') == cfg.get('env', {}).get('E1X_T_E1_MS', ''), \
                'CU-CP does not run the requested E1 response timer'
            if cfg.get('fix'):
                assert a.image not in E1X_NO_GATE_IMAGES, 'the completion gate does not exist in %s' % a.image

        tcl = dlogs(TARGET_CUCP); scl = dlogs(SOURCE_CUCP)
        ue1_log = dlogs(UE1_CONTAINER); ue2_log = dlogs(UE2_CONTAINER)
        ue1_tid = bringup.source_ue_id(tcl, ue1_log)
        ue2_sid = bringup.source_ue_id(scl, ue2_log)
        rec['ue_ids'] = {'UE1_target': ue1_tid, 'UE2_source': ue2_sid}
        ip1 = bringup.ue_tun_ip(ue1_log); ip2 = bringup.ue_tun_ip(ue2_log)
        assert ip1 != ip2
        rec['ping_before'] = {'UE1': ping(ip1), 'UE2': ping(ip2)}
        rec['policy'] = {n: next((ln.strip() for ln in tcl.splitlines() if f"event={n} " in ln or ln.rstrip().endswith(f"event={n}")), None)
                         for n in ('RETIRE_POLICY', 'RETIRE_MODE', 'RETIRE_ORDINARY_POLICY', 'RETIRE_ORDINARY_RETURN_POLICY',
                                   'T7_FIX_POLICY', 'SC_INSTANCE_POLICY', 'RS_AGE_FLOOR_POLICY', 'RELEASE_STATE_POLICY',
                                   'TASK_ISOLATION_POLICY', 'RELEASE_RESUME_POLICY', 'ORDINARY_ISOLATION_POLICY', 'ENABLED')}
        rec['e1x4_policy'] = {n: next((ln.strip() for ln in tcl.splitlines() if pat in ln), None)
                              for n, pat in (('POLICY', 'EBAR_E1X4 event=POLICY '), ('REQUIRE_UP_POLICY', 'EBAR_E1X event=REQUIRE_UP_POLICY '))}
        telnet = env.XnTelnet(TARGET_CUCP).open()
        ue_ci = UeCI(UE2_CONTAINER).open() if (cfg.get('rlf_ms') is not None or cfg.get('drb2') or cfg.get('ue_gone_ms')) else None
        du_ci = env.XnTelnet(TARGET_DU).open() if cfg.get('du_drop') else None                               # DUREL
        if cfg.get('drb2'):
            # ---- DRB2_*: UE2's second PDU session, set up at the source gNB before anything else happens ----------
            dr = {'session_id': DRB2_SESSION}; rec['drb2'] = dr
            n_src = nlines(SOURCE_CUCP); n_sdu = nlines(SOURCE_DU)
            ue_ci.send(f"ciUE add_pdu_session {DRB2_SESSION}")
            dr['command_mono_ns'] = time.monotonic_ns()

            def two_ips():
                return sorted({m.group('ip') for m in env.UE_TUN_IPV4.finditer(dlogs(UE2_CONTAINER))})
            try:
                env.wait_until('UE2 second PDU session', lambda: len(two_ips()) >= 2, DRB2_WAIT_S, interval=0.5)
            except env.TrialError:
                pass
            ips2 = two_ips(); dr['ue2_tun_addresses'] = len(ips2)
            dr['ue2_first_address_is_probe_target'] = bool(ips2) and ip2 in ips2
            SL = dlogs(SOURCE_CUCP).splitlines()[n_src:]
            DL = dlogs(SOURCE_DU).splitlines()[n_sdu:]
            dr['source_cu_lines'] = [x.strip()[:200] for x in SL if re.search(
                r'PDU Session 2|PDU session ID 2|DRBs to setup|created new DRB|UE Context Modification (Response|Failure)|'
                r'ongoing transaction', x)][:12]
            dr['source_du_rejected'] = any('DU_PREPARE_REJECTED' in x for x in DL)
            dr['source_cu_drbs'] = sorted(set(re.findall(r'created new DRB (\d+)', '\n'.join(SL))))
            step('drb2_second_session', **{k: v for k, v in dr.items() if k != 'source_cu_lines'})
            assert len(ips2) == 2 and not dr['source_du_rejected'], 'UE2 must hold two PDU sessions before the Xn handover'
        cur0 = {c: nlines(c) for c in (TARGET_CUCP, TARGET_DU, TARGET_DU2, TARGET_DU3, TARGET_CUUP, UE1_CONTAINER, UE2_CONTAINER)}
        rec['log_cursor_before_procedure'] = cur0
        fol = Follower(TARGET_CUCP)
        time.sleep(0.5)

        # ---- user-plane probe UPF -> UE2, started before anything else happens ---------------------
        off0 = time.monotonic_ns() - time.time_ns()
        probe = subprocess.Popen(['docker', 'exec', env.UPF, 'ping', '-D', '-n', '-i', str(a.probe_interval_ms / 1000),
                                  '-w', str(probe_secs), ip2], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        rec['probe'] = {'target_ip_is_ue2': True, 'interval_s': a.probe_interval_ms / 1000, 'secs': probe_secs,
                        'start_monotonic_ns': time.monotonic_ns(), 'mono_minus_wall_ns_start': off0}

        # ---- COMPLETING, NONCOMPLETE, HELD, HELD2: UE1 is given a handover before UE2 arrives ----
        if cfg.get('pre') == 'pin':
            nb = fol.n()
            telnet.send(f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
            booked = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_BOOKED', ue1_tid), 8)
            if cfg.get('du_drop') and booked:
                # ---- DUREL: UE1's DU removes UE1's context on its own while the CU holds it --------------------------
                rnti1 = next((m.group('rnti') for m in env.SETUP_COMPLETE.finditer(tcl) if int(m.group('uid')) == ue1_tid), None)
                dd = {'ue1_rnti': rnti1, 'drop_after_booking_ms': cfg.get('du_drop_ms', DU_DROP_MS), 'du': TARGET_DU,
                      'ue1_cu_id': ue1_tid, 'booked_t_ns': t_ns_of(booked)}
                rec['du_drop'] = dd
                assert rnti1, "UE1's RNTI at its DU is not in the CU's RRCSetupComplete line"
                sleep_until(t_ns_of(booked) + dd['drop_after_booking_ms'] * MS)
                du_ci.send(f"force_ue_release {rnti1}")
                dd['sent_mono_ns'] = time.monotonic_ns()
                dd['sent_ms_after_booking'] = round((dd['sent_mono_ns'] - t_ns_of(booked)) / 1e6, 1)
                step('du_drop', **dd)
                # precondition: UE1 booked and the removal command sent within 20 ms of its instant, inside the booking
                assert dd['drop_after_booking_ms'] <= dd['sent_ms_after_booking'] <= dd['drop_after_booking_ms'] + 20, \
                    'force_ue_release did not leave at booking + %d ms' % dd['drop_after_booking_ms']
                mark_set_up('du_drop_sent', dd['sent_mono_ns'])
            if ignore:
                to = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_TIMEOUT', ue1_tid), 8); rel = None
            else:
                rel = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_RELEASED', ue1_tid), 8); to = None
            ign = next((x.strip() for x in dlogs(UE1_CONTAINER).splitlines() if 'event=IGNORE_HO' in x), None)
            completed = any(f"UE ID {ue1_tid} " in x and 'RRCReconfigurationComplete' in x for x in fol.since(nb))
            rec['UE1_pin'] = {'booked_line': booked.strip() if booked else None, 'timeout_line': to.strip() if to else None,
                              'released_line': rel.strip() if rel else None, 'ignore_ho_line': ign, 'ue1_completed_at_cu': completed,
                              'verified_booked_not_completed_timed_out': bool(booked) and bool(to) and ign is not None and not completed,
                              'verified_completed_released': bool(booked) and bool(rel) and ign is None}
            step('ue1_pin', **{k: (v[:160] if isinstance(v, str) else v) for k, v in rec['UE1_pin'].items()})
            if cfg.get('du_drop'):           # DUREL: set up at the removal command; what follows is the result
                pass
            elif cfg.get('setuplate'):       # SETUPLATE: no handover command reaches UE1, so there is no ignore line
                assert booked and to and not completed, 'UE1 must be booked, not complete a handover and time out'
            elif ignore:
                assert rec['UE1_pin']['verified_booked_not_completed_timed_out'], 'UE1 must be booked, ignore the handover and time out'
            else:
                assert rec['UE1_pin']['verified_completed_released'], 'UE1 must be booked, complete the handover and be released'

        # ---- UE2: real Xn into the target -> Path Switch material (the trigger o = t_h) -------------
        n_t0 = fol.n()
        xn = {}

        def xn_trigger():      # the CI call returns about 0.7 s after the handover; the installation must not wait for it
            try:
                xreply = env.one_shot_ci(SOURCE_CUCP, f"ci trigger_xn_ho {env.TARGET_PCI},{ue2_sid}")
                xn.update(reply_tail=xreply[-200:], accepted=any(x in xreply for x in env.XN_TRIGGER_ACCEPTED), mono_ns=time.monotonic_ns())
            except Exception as ex:
                xn.update(error=str(ex)[:200], mono_ns=time.monotonic_ns())
        xn_thread = threading.Thread(target=xn_trigger, daemon=True); xn_thread.start()
        rec['xn_trigger'] = xn
        mat = fol.wait(n_t0, parse_material, 30)
        assert mat, 'no ACKED_PENDING_XN material on the target CU-CP'
        tue2 = int(mat['ran_ue_id'])
        if cfg.get('e1x'):
            rec['e1x_test_ue_matches'] = (tue2 == E1X_UE_EXPECTED)
            assert tue2 == E1X_UE_EXPECTED, 'UE2 is not CU UE %d: the E1 switch would select another UE' % E1X_UE_EXPECTED
        prep_line = fol.wait(n_t0, lambda L: find_ev(L, 'PREPARED', tue2), 15)
        assert prep_line, 'no automatic PREPARED for UE2'
        prep = kv(prep_line)
        exposure = int(prep['exposure_ns']); endpoint = int(prep['endpoint_deadline_ns'])
        session_id = prep['session']; operation = prep['operation']; version = prep.get('version', '0')
        due = exposure + due_ms * MS
        req_due = 0 if cfg.get('eager') else due
        if cfg.get('deadline_ms'):            # LW_*: the run is on an image whose deadline is o + 15 s
            rec['deadline_check'] = {'expected_ms': cfg['deadline_ms'], 'cu_ms': (endpoint - exposure) / 1e6}
            assert endpoint - exposure == cfg['deadline_ms'] * MS, 'the CU deadline is not o + %d ms' % cfg['deadline_ms']

        def at(ms):
            return exposure + int(ms * MS)

        def rel_ms(t=None):
            return round(((t or time.monotonic_ns()) - exposure) / 1e6, 1)

        # ---- install the reservation at once --------------------------------------------------------
        def cur_version():
            vs = re.findall(r'session=%s\b[^\n]*?\bversion=(\d+)' % re.escape(session_id), ''.join(fol.since(n_t0)))
            return vs[-1] if vs else version
        res1 = None; v = version
        for attempt in range(0 if cfg.get('resubmit') else 4):
            nn = fol.n()
            telnet.send(f"deadline 1,{tue2},{session_id},{operation},{req_due},{v},{local}")
            if attempt == 0:
                rec['install_command_ms'] = rel_ms()
            res1 = fol.wait(nn, lambda L: find_ev(L, 'ARMED', tue2) or find_ev(L, 'INSTALL_REJECTED', tue2)
                            or find_ev(L, 'ADMISSION_REFUSED', tue2) or find_ev(L, 'ADMISSION_DEFERRED', tue2), 10)
            if res1 and 'INSTALL_REJECTED' in res1 and kv(res1).get('code') == '4' and attempt < 3:
                v = cur_version()
                continue
            break
        if cfg.get('resubmit'):
            # ---- RESUBMIT: UE1's ordinary handover takes the only permit, then UE2's refresh is offered -------------
            rs = {'offers': []}; rec['resubmit'] = rs
            nb = fol.n()
            telnet.send(f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
            rs['ue1_request_ms'] = rel_ms()
            b1 = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_BOOKED', ue1_tid) or find_ev(L, 'ORDINARY_REFUSED', ue1_tid)
                          or find_ev(L, 'ORDINARY_DEFERRED', ue1_tid) or find_ev(L, 'F1_REQUEST_REFUSED', ue1_tid), 3)
            rs['ue1_booking_line'] = b1.strip() if b1 else None
            rs['ue1_booked_ms'] = rel_ms(t_ns_of(b1)) if b1 and 'ORDINARY_BOOKED' in b1 else None
            assert b1 and 'ORDINARY_BOOKED' in b1, "UE1's ordinary handover must be booked before UE2's first offer"

            def offer(due_abs, why):
                """One offer of UE2's refresh (re-sent with the current version on code 4).  Returns (line, code, reason)."""
                for attempt in range(4):
                    nn = fol.n(); vv = cur_version()
                    telnet.send(f"deadline 1,{tue2},{session_id},{operation},{due_abs},{vv},{local}")
                    sent = rel_ms()
                    if 'install_command_ms' not in rec:
                        rec['install_command_ms'] = sent
                    r = fol.wait(nn, lambda L: find_ev(L, 'ARMED', tue2) or find_ev(L, 'INSTALL_REJECTED', tue2)
                                 or find_ev(L, 'ADMISSION_REFUSED', tue2) or find_ev(L, 'ADMISSION_DEFERRED', tue2), 10)
                    q = next((x for x in fol.since(nn) if 'event=QUALIFICATION_REJECTED' in x and f' ue={tue2} ' in x), None)
                    code = kv(r).get('code') if r else None
                    ev = kv(r).get('event') if r else None
                    rs['offers'].append({'why': why, 'due_ms': round((due_abs - exposure) / 1e6, 1) if due_abs else 0,
                                         'sent_ms': sent, 'answer': ev, 'code': code, 'answer_ms': rel_ms(t_ns_of(r)) if r else None,
                                         'qualification_reason': kv(q).get('reason') if q else None, 'version': vv})
                    if r and ev == 'INSTALL_REJECTED' and code == '4' and attempt < 3:
                        continue
                    return r, code, (kv(q).get('reason') if q else None)
                return None, None, None

            pref = exposure + RESUBMIT_PREF_MS * MS
            # precondition: UE1's booking is in flight when the first offer leaves
            assert not find_ev(fol.since(nb), 'ORDINARY_RELEASED', ue1_tid), "UE1's booking ended before UE2's first offer"
            mark_set_up('ue2_first_offer')
            res1, code, reason = offer(pref, 'preferred')
            k = 1; path = 'preferred'; waited_release = False
            while res1 is not None and 'event=ARMED' not in res1:
                if code in ('5', '7') and not waited_release:          # capacity / guard zone: the next later due time
                    nxt = pref + k * RESUBMIT_STEP_MS * MS; k += 1
                    if nxt <= exposure + RESUBMIT_LAST_MS * MS:
                        if nxt <= time.monotonic_ns() + 30 * MS:        # already inside the guard zone: skip it
                            continue
                        res1, code, reason = offer(nxt, 'candidate'); path = 'candidate'
                        continue
                if (code in ('5', '7') or (code == '6' and reason in RESUBMIT_WAIT_REASONS)) and not waited_release:
                    # no later due time fits (or the UE is busy): once more after UE1's release is reported
                    waited_release = True
                    rel = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_RELEASED', ue1_tid),
                                   max(0.1, (exposure + (RESUBMIT_LAST_MS - 100) * MS - time.monotonic_ns()) / 1e9))
                    rs['ue1_release_line'] = rel.strip() if rel else None
                    if not rel:
                        rs['stopped'] = 'no release of UE1 reported before o + %d ms' % (RESUBMIT_LAST_MS - 100)
                        break
                    nxt = exposure + RESUBMIT_STEP_MS * MS * -(-(time.monotonic_ns() + 50 * MS - exposure) // (RESUBMIT_STEP_MS * MS))
                    if nxt > exposure + RESUBMIT_LAST_MS * MS:
                        rs['stopped'] = 'no candidate left after the release'
                        break
                    res1, code, reason = offer(nxt, 'after_release'); path = 'after_release'
                    continue
                # a refusal that says a key is open or failed (8, 10), or any other: no further offer
                rs['stopped'] = f'refusal code {code} reason {reason}: not offered again'
                break
            rs['accepted'] = bool(res1 and 'event=ARMED' in res1)
            rs['path'] = path if rs['accepted'] else 'none'
            rs['n_offers'] = len(rs['offers'])
            rs['first_offer_code'] = rs['offers'][0]['code'] if rs['offers'] else None
            step('resubmit', **{k2: v2 for k2, v2 in rs.items() if k2 != 'offers'})
        f1 = kv(res1) if res1 else {}
        armed = bool(res1 and 'event=ARMED' in res1)
        ack_t_req = int(mat['t_req_ns']); ack_t_pending = int(mat['t_pending_ns'])
        rec['ue_ids']['UE2_target'] = tue2
        if 'mk' in cfg:                  # MK1, MK0, preconditions (not outcomes): the switch as the scenario says, the
            # reservation ARMED with its planned start at o + MK_DUE_MS
            sw = rec['target_cucp_env'].get('OAI_EBAR_T_NO_MAKE_ROOM') or ''
            rec['mk'] = {'arm': cfg['mk'], 'no_make_room_env': sw, 'planned_start_ms': MK_DUE_MS, 'ue1_request_ms': MK_UE1_MS}
            assert (sw == '1') == (cfg['mk'] == 0), 'OAI_EBAR_T_NO_MAKE_ROOM is %r, arm MK%d' % (sw, cfg['mk'])
            assert armed, "UE2's reservation must be ARMED"
            assert f1.get('due_ns') == str(exposure + MK_DUE_MS * MS), "UE2's planned start is not o + %d ms" % MK_DUE_MS
        if cfg.get('noride'):            # the test switch must name UE2 at the target CU-CP
            rec['no_ride_switch'] = {'env': rec['target_cucp_env'].get('OAI_EBAR_T_NO_RIDE_UE'),
                                     'n': rec['target_cucp_env'].get('OAI_EBAR_T_NO_RIDE_N'), 'ue2_target': tue2}
            assert rec['no_ride_switch']['env'] == str(tue2), 'OAI_EBAR_T_NO_RIDE_UE does not name UE2'
            assert (rec['no_ride_switch']['n'] or '1') == str(cfg['noride']), 'OAI_EBAR_T_NO_RIDE_N is not %s' % cfg['noride']
        rec['material'] = {'target_ue2': tue2, 'generation': mat.get('generation'), 'ncc': mat.get('ncc'),
                           'nonce_match': mat.get('nonce_match'), 't_ns': t_ns_of(mat['_line'])}
        rec['obligation'] = {'session': session_id, 'operation': operation, 'version_at_prepared': version,
                             'carrier': prep.get('carrier'), 'key_generation': prep.get('generation'), 'ncc': prep.get('ncc'),
                             'exposure_ns_t_h': exposure, 'prepared_t_ns': t_ns_of(prep_line), 'due_ns': due,
                             'requested_due_ns': req_due, 'endpoint_deadline_ns': endpoint,
                             'trigger_to_ack_ms': round((ack_t_pending - ack_t_req) / 1e6, 3)}
        rec['prepared_line'] = prep_line.strip()
        mfp = fol.wait(n_t0, lambda L: find_ev(L, 'MOVE_FIRST_POLICY', tue2), 0.3) if armed else None
        t_armed = t_ns_of(res1) if res1 else None
        if armed and f1.get('due_ns'):
            due = int(f1['due_ns'])                 # the due time the CU installed (ED: its "at once")
            rec['obligation']['due_ns'] = due
        rec['reservation'] = {'line': res1.strip() if res1 else None, 'event': f1.get('event'), 'code': f1.get('code'),
                              'armed': armed, 'armed_due_ns': f1.get('due_ns'), 'local_echo': f1.get('local'), 'ride_echo': f1.get('ride'),
                              'move_first_echo': kv(mfp).get('code') if mfp else None,
                              'mode_echo_matches': bool(armed and f1.get('local') == str(local & 1) and f1.get('ride') == str((local >> 1) & 1)
                                                        and mfp and kv(mfp).get('code') == str((local >> 2) & 1)),
                              'due_not_reset_by_install': bool(armed and (cfg.get('eager') or f1.get('due_ns') == str(exposure + due_ms * MS))),
                              'ms_from_t_h': rel_ms(t_armed) if t_armed else None,
                              'late_install': bool(t_armed and (t_armed - exposure) > LATE_INSTALL_MS * MS)}
        step('reservation', armed=armed, event=f1.get('event'), code=f1.get('code'), ms=rec['reservation']['ms_from_t_h'])
        assert exposure == ack_t_req, 'exposure_ns is not the trigger t_req_ns'
        assert 0 <= ack_t_pending - ack_t_req <= 50_000_000, 'ACKED_PENDING_XN not within 50 ms of the trigger'
        if cfg.get('drop'):
            rec['drop_confirm_names_refreshed_ue'] = (int(os.environ['RF_DROP_CONFIRM']) == tue2)
            assert rec['drop_confirm_names_refreshed_ue'], 'the withheld-confirmation switch does not name the refreshed UE'
        # ---- set-up instant of the families with UE2's Xn arrival: the arrival with the fresh NH inside the 50 ms
        # bound (checked above) and the family's own precondition (checked above: UE1's pinned handover, the second
        # PDU session, the switches the scenario names).  The families whose precondition comes later mark it there.
        if cfg.get('armfail'):           # ARMFAIL_*: the hold switch names UE2 (precondition)
            assert rec['target_cucp_env'].get('OAI_EBAR_T_HOLD_DISPATCH_UE') == str(tue2), \
                'OAI_EBAR_T_HOLD_DISPATCH_UE does not name UE2 (%s)' % tue2
        late_setup = (cfg.get('rlf_ms') is not None or cfg.get('gap') or cfg.get('fault') or cfg.get('resubmit')
                      or 'mk' in cfg or cfg.get('xn_out'))
        if not late_setup:
            mark_set_up('arrival')
        rec['outcome_checks'] = {'mode_echo_matches': bool(rec['reservation']['mode_echo_matches']) if armed else None,
                                 'armed': armed}
        # ---- the fixed schedule ------------------------------------------------------------------
        sched = []; rec['schedule'] = sched
        nu = None

        def send_at(ms, what, cmd):
            sleep_until(at(ms)); telnet.send(cmd)
            sched.append({'what': what, 'scheduled_ms': ms, 'sent_ms': rel_ms()})

        def taken_up():
            L = fol.since(n_t0)
            return (find_ev(L, 'ORDINARY_HO_RIDE', tue2) or find_ev(L, 'ORDINARY_BOOKED', tue2)
                    or find_ev(L, 'RELOCATION_ADMITTED', tue2))

        if armed and cfg.get('four_mode'):
            # the four-mode schedule: fixed, independent of what the CU answers
            acts = [(state_queries[0], 'state_query', f"deadline 2,{tue2},0,0,0,0,0")]
            acts += [(ms, 'ue1_ordinary_request', f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
                     for ms in range(SECOND_UE_MOVE_MS, MOVE_LAST_MS + 1, MOVE_RETRY_MS)]
            acts += [(ms, 'ue2_movement_request', f"trigger_f1_ho_to {CELL_C},{tue2}")
                     for ms in range(move_first_ms, move_last_ms + 1, MOVE_RETRY_MS)]
            acts += [(ms, 'query', f"measure_query {seq + 1},{ue1_tid}") for seq, ms in enumerate(
                range(QUERY_FIRST_MS + a.query_phase_ms, QUERY_LAST_MS + 1 + a.query_phase_ms, a.query_interval_ms))]
            acts += [(ms, 'state_query', f"deadline 2,{tue2},0,0,0,0,0") for ms in state_queries[1:]]
            acts += [(state_queries[-1], 'state_query_second_ue', f"deadline 2,{ue1_tid},0,0,0,0,0")]
            acts.sort(key=lambda x: x[0])
            for ms, what, cmd in acts:
                send_at(ms, what, cmd)
            up = taken_up()
            rec['movement'] = {'requests_sent': sum(s['what'] == 'ue2_movement_request' for s in sched),
                               'taken_up_line': up.strip()[:300] if up else None,
                               'taken_up_ms': rel_ms(t_ns_of(up)) if up else None,
                               'queries_sent': sum(s['what'] == 'query' for s in sched),
                               'second_ue_requests_sent': sum(s['what'] == 'ue1_ordinary_request' for s in sched)}
            step('schedule_done', **{k: (v[:160] if isinstance(v, str) else v) for k, v in rec['movement'].items()})
        if armed and cfg.get('contend'):
            cms = cfg.get('contend_ms', CONTEND_UE1_MS)
            send_at(cms, 'ue1_ordinary_request', f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
            if 'mk' in cfg:              # MK1, MK0, precondition: UE1's first request left at o + 350 ms (+20)
                first = sched[-1]
                assert MK_UE1_MS <= first['sent_ms'] <= MK_UE1_MS + 20, "UE1's first request did not leave at o + %d ms" % MK_UE1_MS
                mark_set_up('ue1_first_request')
            if cfg.get('contend_retry'):
                cms += MOVE_RETRY_MS
                while cms <= MOVE_LAST_MS:
                    sleep_until(at(cms) - 2 * MS)
                    if find_ev(fol.since(n_t0), 'ORDINARY_BOOKED', ue1_tid):
                        break
                    send_at(cms, 'ue1_ordinary_request', f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
                    cms += MOVE_RETRY_MS
            if 'mk' in cfg:
                first = next((s_ for s_ in sched if s_['what'] == 'ue1_ordinary_request'), None)
                rec['mk']['ue1_first_request_sent_ms'] = first['sent_ms'] if first else None
                rec['mk']['ue1_requests_sent'] = sum(1 for s_ in sched if s_['what'] == 'ue1_ordinary_request')
        if armed and cfg.get('rlf_ms') is not None:   # RE_DED, RE_RIDE: forced radio link failure of UE2, then its request
            rq = {'rlf_scheduled_ms': cfg['rlf_ms']}; rec['reest'] = rq
            sleep_until(at(cfg['rlf_ms']))
            ue_ci.send("ciUE force_rlf")
            rq['rlf_sent_ms'] = rel_ms()
            sched.append({'what': 'ue2_force_rlf', 'scheduled_ms': cfg['rlf_ms'], 'sent_ms': rq['rlf_sent_ms']})
            assert cfg['rlf_ms'] <= rq['rlf_sent_ms'] <= cfg['rlf_ms'] + 20, 'force_rlf did not leave at o + %d ms' % cfg['rlf_ms']
            mark_set_up('forced_link_failure')   # everything after this instant is an outcome
            for ms, cell in cfg.get('ue2_requests', ()):
                send_at(ms, 'ue2_request', f"trigger_f1_ho_to {cell},{tue2}")
            lt = lambda x: int(float(x.split()[0]) * 1e9) if x[:1].isdigit() else None
            t_rlf = at(rq['rlf_sent_ms'])
            try:                             # the request comes 127-191 ms after the forced failure (stored runs)
                env.wait_until('re-establishment request', lambda: any('Reestablishment RNTI' in x and (lt(x) or 0) >= t_rlf
                                                                       for x in dlogs(TARGET_CUCP).splitlines()), 1.5, interval=0.1)
            except env.TrialError:
                pass
            CL = dlogs(TARGET_CUCP).splitlines()
            rqs = next((x for x in CL if 'Reestablishment RNTI' in x and (lt(x) or 0) >= t_rlf), None)
            new = re.search(r'Reestablishment RNTI (\w+)', rqs).group(1) if rqs else None
            snt = next((x for x in CL if new and 'Send RRCReestablishment' in x and f'to RNTI {new}' in x), None)
            cmp_ = next((x for x in CL if f'UE ID {tue2} ' in x and 'Received RRCReestablishmentComplete' in x and (lt(x) or 0) >= t_rlf), None)
            fbk = any('fallback to RRC setup' in x and (lt(x) or 0) >= t_rlf for x in CL)
            fail = next((x for x in CL if 'event=OBLIGATION_FAILED ' in x and f' ue={tue2} ' in x), None)
            due_ns = int(f1.get('due_ns') or 0)
            rq.update(reest_request_ms=rel_ms(lt(rqs)) if rqs else None, reest_sent_ms=rel_ms(lt(snt)) if snt else None,
                      reest_complete_ms=rel_ms(lt(cmp_)) if cmp_ else None, fallback_to_setup=fbk)
            rq['accepted_with_context_while_armed'] = bool(rqs and snt and cmp_ and not fbk and lt(rqs) < due_ns
                                                           and (fail is None or lt(rqs) < t_ns_of(fail)))
            rq['request_after_failure_ms'] = round((lt(rqs) - t_rlf) / 1e6, 1) if rqs else None
            rq['request_minus_planned_start_ms'] = round((lt(rqs) - due_ns) / 1e6, 1) if rqs and due_ns else None
            step('reest', **{k: (v[:160] if isinstance(v, str) else v) for k, v in rq.items()})
        if armed and cfg.get('move'):
            ms = move_first_ms; up = None
            while ms <= move_last_ms:
                send_at(ms, 'ue2_movement_request', f"trigger_f1_ho_to {CELL_C},{tue2}")
                if cfg['move'] == 'once':
                    break
                sleep_until(at(ms + MOVE_RETRY_MS) - 2 * MS)
                up = taken_up()
                if up:
                    break
                ms += MOVE_RETRY_MS
            rec['movement'] = {'requests_sent': sum(s['what'] == 'ue2_movement_request' for s in sched),
                               'taken_up_line': up.strip()[:300] if up else None,
                               'taken_up_ms': rel_ms(t_ns_of(up)) if up else None}
            step('movement', **{k: (v[:160] if isinstance(v, str) else v) for k, v in rec['movement'].items()})
        if armed and cfg.get('fault') in ('pause', 'kill'):
            rec['ran_processes_before_fault'] = ran_state('before_fault')     # every RAN process runs before the fault
            sleep_until(due + 40 * MS)
            rec['du_pause'] = docker('pause', TARGET_DU)
            rec['du_pause']['ms_after_due'] = round((rec['du_pause']['mono_ns'] - due) / 1e6, 1)
            step('du_paused', **rec['du_pause'])
            assert rec['du_pause']['rc'] == 0, 'the target DU was not frozen'
            mark_set_up('du_frozen', rec['du_pause']['mono_ns'], radio=(TARGET_DU2, TARGET_DU3))
            ret = fol.wait(n_t0, lambda L: find_ev(L, 'RETIRE_REQUESTED', tue2), max(5.0, (endpoint - time.monotonic_ns()) / 1e9 + 5.0))
            rec['retire_requested'] = ret.strip() if ret else None
            step('retire_requested', seen=bool(ret))
            if cfg['fault'] == 'pause':
                time.sleep(0.3)
                rec['du_unpause'] = docker('unpause', TARGET_DU)
                step('du_unpaused', **rec['du_unpause'])
            else:
                time.sleep(1.0)
                rec['du_kill'] = docker('kill', TARGET_DU)
                step('du_killed', **rec['du_kill'])
                nu = fol.n()
                rec['ue1_restart'] = docker('restart', '-t', '2', UE1_CONTAINER, timeout=90)
                step('ue1_restarted', **rec['ue1_restart'])
                time.sleep(2.0)
                rec['du_start'] = docker('start', TARGET_DU)
                step('du_started', **rec['du_start'])
                ack = fol.wait(n_t0, lambda L: [x for x in L if 'RESET_ACK_SETTLED' in x or 'RESET_ACK_IGNORED' in x
                                                 or ('HOLDING_SETTLED' in x and f' ue={tue2} ' in x)], 90, interval=0.05)
                rec['reset_ack_seen'] = bool(ack)
                step('reset_path', seen=bool(ack))
        if armed and cfg.get('gap'):
            # ---- GAP: UE2's refresh first, then UE1's handover that times out; UE2 asks at the time-out --------------
            gp = {'requests': []}; rec['gap'] = gp
            kc = fol.wait(n_t0, lambda L: find_ev(L, 'KEY_CONFIRMED', tue2), max(1.0, (endpoint - time.monotonic_ns()) / 1e9))
            gp['ue2_key_confirmed_ms'] = rel_ms(t_ns_of(kc)) if kc else None
            assert kc, "UE2's refresh must be confirmed before UE1's handover is given"
            time.sleep(0.3)
            nb = fol.n()
            telnet.send(f"trigger_f1_ho_to {CELL_B},{ue1_tid}")
            gp['ue1_request_ms'] = rel_ms()
            booked = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_BOOKED', ue1_tid), 8)
            to = fol.wait(nb, lambda L: find_ev(L, 'ORDINARY_TIMEOUT', ue1_tid), 8) if booked else None
            t_seen = time.monotonic_ns()
            nr = fol.n()
            if to:                                   # at once, then every 20 ms until booked or for at most 3 s
                k = 0
                while True:
                    telnet.send(f"trigger_f1_ho_to {CELL_C},{tue2}")
                    gp['requests'].append(rel_ms())
                    k += 1
                    nxt = t_seen + k * GAP_RETRY_MS * MS
                    if nxt > t_seen + GAP_LAST_MS * MS:
                        break
                    sleep_until(nxt - 1 * MS)
                    if find_ev(fol.since(nr), 'ORDINARY_BOOKED', tue2):
                        break
                    sleep_until(nxt)
            ign = next((x.strip() for x in dlogs(UE1_CONTAINER).splitlines() if 'event=IGNORE_HO' in x), None)
            completed = any(f"UE ID {ue1_tid} " in x and 'RRCReconfigurationComplete' in x for x in fol.since(nb))
            b2 = find_ev(fol.since(nr), 'ORDINARY_BOOKED', tue2)
            gp.update(ue1_booked_line=booked.strip() if booked else None, ue1_timeout_line=to.strip() if to else None,
                      ue1_ignore_ho_line=ign, ue1_completed_at_cu=completed,
                      first_request_after_timeout_ms=round(gp['requests'][0] - rel_ms(t_ns_of(to)), 1) if to and gp['requests'] else None,
                      ue2_booked_line=b2.strip() if b2 else None, ue2_booked_ms=rel_ms(t_ns_of(b2)) if b2 else None,
                      n_requests=len(gp['requests']),
                      answers=[x.strip()[:260] for x in fol.since(nr) if f' ue={tue2} ' in x and ('event=ORDINARY_' in x or 'event=F1_REQUEST_REFUSED' in x)][:40])
            step('gap', **{k2: (v2[:160] if isinstance(v2, str) else v2) for k2, v2 in gp.items() if k2 not in ('answers', 'requests')})
            assert booked and to and ign is not None and not completed, 'UE1 must be booked, ignore the handover and time out'
            assert gp['first_request_after_timeout_ms'] is not None and gp['first_request_after_timeout_ms'] <= GAP_FIRST_LATE_MS, \
                "UE2's first request did not leave within %d ms of UE1's time-out" % GAP_FIRST_LATE_MS
            mark_set_up('ue2_first_request_after_timeout', exposure + int(gp['requests'][0] * MS))
            time.sleep(0.5)

        if armed and cfg.get('xn_out'):
            # ---- XNT_*: the outgoing Xn handover of UE2 toward the other gNB (PCI 0) ----------------------------------
            xo = {'scheduled_ms': cfg.get('xn_out_ms', XN_OUT_MS)}; rec['xn_out'] = xo
            sleep_until(at(xo['scheduled_ms']))
            telnet.send(f"trigger_xn_ho 0,{tue2}")
            xo['sent_ms'] = rel_ms()
            sched.append({'what': 'ue2_xn_out', 'scheduled_ms': xo['scheduled_ms'], 'sent_ms': xo['sent_ms']})
            assert xo['scheduled_ms'] <= xo['sent_ms'] <= xo['scheduled_ms'] + 20, 'trigger_xn_ho did not leave at o + %d ms' % xo['scheduled_ms']
            mark_set_up('xn_out_sent')
            if cfg.get('xn_again_ms'):
                send_at(cfg['xn_again_ms'], 'ue2_xn_out_again', f"trigger_xn_ho 0,{tue2}")
                xo['again_sent_ms'] = sched[-1]['sent_ms']
            step('xn_out', **xo)
        if armed and cfg.get('ue2_requests') and cfg.get('rlf_ms') is None:   # ARMFAIL_*: UE2's later handover request(s)
            for ms, cell in cfg['ue2_requests']:
                send_at(ms, 'ue2_request', f"trigger_f1_ho_to {cell},{tue2}")
        if armed and cfg.get('ue_gone_ms'):
            # ---- ARMFAIL_UE_GONE: UE2's context goes away (the UE deregisters; the AMF releases the context) --------------------
            sleep_until(at(cfg['ue_gone_ms']))
            ue_ci.send("ciUE deregistration")
            rec['ue_gone'] = {'sent_ms': rel_ms()}
            sched.append({'what': 'ue2_deregistration', 'scheduled_ms': cfg['ue_gone_ms'], 'sent_ms': rec['ue_gone']['sent_ms']})
        if armed and cfg.get('reoffer'):
            # ---- a second offer after a recorded failure of UE2's refresh before authorization ---------------------
            ro = {'offers': []}; rec['reoffer'] = ro
            fl = fol.wait(n_t0, lambda L: next((x for x in L if 'event=OBLIGATION_FAILED ' in x and f' ue={tue2} ' in x), None),
                          max(1.0, (due - time.monotonic_ns()) / 1e9 + REOFFER_WAIT_S))
            ro['failure_line'] = fl.strip()[:300] if fl else None
            ro['failure_ms'] = rel_ms(t_ns_of(fl)) if fl else None
            ro['failure_condition'] = kv(fl).get('condition_at_report') if fl else None
            authorized_before = any(('event=FALLBACK_AUTHORIZED' in x or 'event=OPPORTUNITY_AUTHORIZED' in x) and f' ue={tue2} ' in x
                                    for x in fol.since(n_t0))
            ro['authorized_before_failure'] = authorized_before
            if fl and not authorized_before:
                time.sleep(0.3)
                if cfg.get('reoffer_after_release'):     # after UE2's handover has been released (or refused)
                    hr = fol.wait(n_t0, lambda L: find_ev(L, 'ORDINARY_RELEASED', tue2) or find_ev(L, 'ORDINARY_REFUSED', tue2)
                                  or find_ev(L, 'ORDINARY_HO_REFUSED_SOURCE_LOCK', tue2), 3)
                    ro['ue2_request_answer'] = (kv(hr).get('event') if hr else None)
                    ro['ue2_request_answer_ms'] = rel_ms(t_ns_of(hr)) if hr else None
                    ro['ue2_booked'] = bool(find_ev(fol.since(n_t0), 'ORDINARY_BOOKED', tue2))
                # the collected record has no binding left: a new offer is prepared first (deadline kind 0, which
                # creates the binding and a new operation; nr_ebar_dl_message), then offered with that operation
                npre = fol.n()
                telnet.send(f"deadline 0,{tue2},0,0,0,0,0")
                fol.wait(npre, lambda L: find_ev(L, 'PREPARED', tue2), 3)
                ro['prepare_sent_ms'] = rel_ms()
                newer = [x for x in fol.since(n_t0) if 'event=PREPARED ' in x and f' ue={tue2} ' in x and t_ns_of(x) and t_ns_of(x) > t_ns_of(fl)]
                op2 = kv(newer[-1]).get('operation') if newer else operation
                ro['operation'] = 'new' if newer and str(op2) != str(operation) else 'same'
                ro['offered_operation'] = op2
                nxt = exposure + REOFFER_STEP_MS * MS * -(-(time.monotonic_ns() + 50 * MS - exposure) // (REOFFER_STEP_MS * MS))
                if nxt > exposure + REOFFER_LAST_MS * MS:
                    ro['stopped'] = 'no planned start left before o + %d ms' % REOFFER_LAST_MS
                else:
                    for attempt in range(4):
                        nn = fol.n(); vv = cur_version()
                        telnet.send(f"deadline 1,{tue2},{session_id},{op2},{nxt},{vv},{local}")
                        sent = rel_ms()
                        r = fol.wait(nn, lambda L: find_ev(L, 'ARMED', tue2) or find_ev(L, 'INSTALL_REJECTED', tue2)
                                     or find_ev(L, 'ADMISSION_REFUSED', tue2) or find_ev(L, 'ADMISSION_DEFERRED', tue2), 10)
                        q = next((x for x in fol.since(nn) if 'event=QUALIFICATION_REJECTED' in x and f' ue={tue2} ' in x), None)
                        ro['offers'].append({'due_ms': round((nxt - exposure) / 1e6, 1), 'sent_ms': sent, 'version': vv,
                                             'answer': kv(r).get('event') if r else None, 'code': kv(r).get('code') if r else None,
                                             'answer_ms': rel_ms(t_ns_of(r)) if r else None,
                                             'qualification_reason': kv(q).get('reason') if q else None})
                        if r and 'INSTALL_REJECTED' in r and kv(r).get('code') == '4' and attempt < 3:
                            continue
                        break
                    ro['accepted'] = bool(ro['offers'] and ro['offers'][-1]['answer'] == 'ARMED')
            step('reoffer', **{k: v for k, v in ro.items() if k not in ('offers', 'failure_line')})

        # ---- observation until o + 5 s: confirmation, release and settlement arrive on their own --
        sleep_until(at(a.obs_ms))
        # every RAN process of the fixture must still run at the end of the observation; read from the containers'
        # state before anything else is done (a precondition, not an outcome).  RESET restarts UE1, the radio client of
        # the three target DUs; the two DUs the scenario does not restart end with "Lost socket" at that instant and are
        # accepted at the end when their log ends with that line; every other process must run.
        rec['ran_processes_at_end'] = ran_state('end', RESET_EXEMPT if cfg.get('fault') == 'kill' else (), hard=False)
        L = fol.since(n_t0)
        conf = find_ev(L, 'KEY_CONFIRMED', tue2)
        rec['key_confirmed'] = None
        if conf:
            cf = kv(conf); ct = t_ns_of(conf)
            rec['key_confirmed'] = {'line': conf.strip(), 't_ns': ct, 'phase': cf.get('phase'), 'key_generation': cf.get('generation'),
                                    'ncc': cf.get('ncc'), 'ms_from_t_h': rel_ms(ct), 'ms_before_endpoint': round((endpoint - ct) / 1e6, 3),
                                    'confirmed_by_endpoint': ct <= endpoint,
                                    'key_generation_matches_material': (cf.get('generation') == mat.get('generation') and cf.get('ncc') == mat.get('ncc'))}
        rec['ue2_removed'] = any(f"removed UE CU UE ID {tue2}/" in x for x in L)
        step('observed', confirmed=bool(conf), ue2_removed=rec['ue2_removed'])
        lt_ = lambda x: int(float(x.split()[0]) * 1e9) if x[:1].isdigit() else None     # log time stamp, monotonic
        if cfg.get('xn_out') or cfg.get('armfail'):
            # XNT_*, ARMFAIL_*: every account line of UE2 after o, the Xn messages of both CU-CPs, the other gNB's test switch,
            # UE2's key derivations (recorded; the analysis reads the branches by their event names)
            pb = {}; rec['part_b'] = pb
            CLb = dlogs(TARGET_CUCP).splitlines(); SLb = dlogs(SOURCE_CUCP).splitlines(); U2 = dlogs(UE2_CONTAINER).splitlines()
            aft = lambda L: [x for x in L if (lt_(x) or 0) >= exposure]

            def xn(L):
                out = []
                for x in aft(L):
                    m = re.search(r'XNAP_(EVENT|STAGE) (\{.*\})', x)
                    if m:
                        try:
                            j = json.loads(m.group(2))
                        except Exception:
                            j = {}
                        out.append({'kind': m.group(1), 'event': j.get('event') or j.get('stage'), 'direction': j.get('direction'),
                                    'accepted': j.get('accepted'), 'reason': j.get('reason') or j.get('release_reason'), 'ms': rel_ms(lt_(x))})
                return out[:60]
            pb['ue2_dl_events'] = [{'event': kv(x).get('event'), 'ms': rel_ms(t_ns_of(x) or lt_(x)), 'code': kv(x).get('code'),
                                    'reason': kv(x).get('reason'), 'start': kv(x).get('start'), 'note': kv(x).get('note'),
                                    'executor': kv(x).get('executor'), 'condition': kv(x).get('condition_at_report'),
                                    'operation': kv(x).get('operation')}
                                   for x in aft(CLb) if 'EBAR_DL event=' in x and f' ue={tue2} ' in x][:120]
            pb['xnap_target'] = xn(CLb); pb['xnap_source'] = xn(SLb)
            pb['source_test_switch'] = [x.strip()[:200] for x in aft(SLb) if 'EBAR_T event=' in x][:6]
            pb['source_path_switch_lines'] = sum(1 for x in aft(SLb) if 'Path Switch' in x or 'PATH_SWITCH' in x)
            pb['ue2_keyderiv'] = [{k: kv(x).get(k) for k in ('pci', 'arfcn_ssb', 'branch', 'received_ncc')} | {'ms': rel_ms(lt_(x))}
                                  for x in aft(U2) if 'KEYDERIV' in x][:8]
            pb['ue2_ignore_ho'] = [x.strip()[:160] for x in aft(U2) if 'event=IGNORE_HO' in x][:3]
            pb['ue2_reest_requests_at_target'] = sum(1 for x in aft(CLb) if 'Received RRCReestablishmentRequest' in x)
            names = [e['event'] for e in pb['ue2_dl_events']]
            pb['event_names'] = sorted(set(names))
            step('part_b_observed', event_names=pb['event_names'], xnap_target=[(e['event'], e['direction']) for e in pb['xnap_target']][:12])
        if cfg.get('drb2'):
            # DRB2_*: the two DRBs of UE2 at the target and the E1 messages of its key change (recorded; checked by the
            # analysis).  CU-UP UE of UE2 at the target: the CU-CP's E1 line of UE2 names it.
            dr = rec['drb2']
            QL = dlogs(TARGET_CUUP).splitlines(); CL2 = dlogs(TARGET_CUCP).splitlines()
            req_lines = [x for x in CL2 if 'EBAR_E1X event=E1_REQ_SENT ' in x and f' ue={tue2} ' in x]
            cuup_ue = kv(req_lines[0]).get('cu_up_ue') if req_lines else None
            per = {}
            for ln in QL:
                m = re.search(r'\bUE (\d+): set up PDU session ID (\d+)', ln)
                if m and (lt_(ln) or 0) < exposure:
                    per.setdefault(m.group(1), set()).add(m.group(2))
            dr['target_cuup_ue2'] = cuup_ue
            dr['target_cuup_sessions_before_o'] = {k2: sorted(v2) for k2, v2 in per.items()}
            dr['ue2_two_sessions_at_target_before_o'] = bool(cuup_ue and {'1', str(DRB2_SESSION)} <= per.get(cuup_ue, set()))
            dr['e1_key_change_requests'] = [{'ms': rel_ms(t_ns_of(x)), 'pdu_sessions': kv(x).get('pdu_sessions'),
                                             'kind': kv(x).get('kind')}
                                            for x in req_lines if kv(x).get('key_change') == '1' and (t_ns_of(x) or 0) >= exposure]
            rcv = [x for x in QL if 'EBAR_E1X event=CUUP_REQ_RECEIVED ' in x and cuup_ue and f' cu_up_ue={cuup_ue} ' in x
                   and kv(x).get('key_change') == '1' and (t_ns_of(x) or 0) >= exposure]
            lists = [x for x in QL if 'EBAR_E1X event=CUUP_RESP_LISTS ' in x and cuup_ue and f' cu_up_ue={cuup_ue} ' in x
                     and (t_ns_of(x) or 0) >= exposure]
            dr['cuup_key_change_received'] = [{'ms': rel_ms(t_ns_of(x)), 'pdu_sessions': kv(x).get('pdu_sessions'),
                                               'drb': kv(x).get('drb'), 'selected': kv(x).get('selected')} for x in rcv]
            dr['cuup_answers'] = [{'ms': rel_ms(t_ns_of(x)), 'drb_modified': kv(x).get('drb_modified'),
                                   'drb_failed_to_modify': kv(x).get('drb_failed_to_modify')} for x in lists]
            dr['cuup_switch_lines'] = [x.strip()[:200] for x in QL if 'EBAR_E1X event=CUUP_DRB_' in x][:6]
            dr['up_evidence'] = [x.strip()[:220] for x in CL2 if ('UP_EVIDENCED' in x or 'UP_FAILED' in x or 'UP_COMPLETED' in x)
                                 and (t_ns_of(x) or 0) >= exposure][:10]
            dr['ue2_drbs_at_target'] = sorted(set(re.findall(r'UE %d: (?:created new|assigned) DRB (\d+)' % tue2, '\n'.join(CL2))))
            step('drb2_observed', **{k: v for k, v in dr.items() if k in ('target_cuup_ue2', 'ue2_two_sessions_at_target_before_o',
                                                                         'e1_key_change_requests', 'cuup_answers')})
        if cfg.get('setuplate'):
            # SETUPLATE, preconditions: the held answer is UE1's (its CU UE number, the target association of its
            # handover), it is delivered after UE1's time-out, and o is after that time-out
            A = fol.since(0)
            held = next((x for x in A if 'EBAR_PT event=TEST_SETUP_RESP_HELD ' in x), None)
            dlv = next((x for x in A if 'EBAR_PT event=TEST_SETUP_RESP_DELIVERED ' in x), None)
            pend = next((x for x in A if 'EBAR_PT event=TARGET_SETUP_PENDING ' in x and f' ue={ue1_tid} ' in x), None)
            t_to = t_ns_of(rec['UE1_pin'].get('timeout_line'))
            sl = {'held_line': held.strip()[:240] if held else None, 'delivered_line': dlv.strip()[:240] if dlv else None,
                  'pending_line': pend.strip()[:240] if pend else None,
                  'held_names_ue1': bool(held and kv(held).get('cu_ue') == str(ue1_tid)),
                  'held_on_ue1_target_assoc': bool(held and pend and kv(held).get('assoc') == kv(pend).get('assoc')),
                  'delivered_after_timeout': bool(dlv and t_to and t_ns_of(dlv) > t_to),
                  'o_after_timeout': bool(t_to and exposure > t_to),
                  'delivered_ms': rel_ms(t_ns_of(dlv)) if dlv else None}
            rec['setuplate'] = sl
            step('setuplate', **{k2: v2 for k2, v2 in sl.items() if not k2.endswith('_line')})
            # preconditions of SETUPLATE that can be read only at the end: a run that misses one is not set up
            miss = [n for n in ('held_names_ue1', 'held_on_ue1_target_assoc', 'delivered_after_timeout', 'o_after_timeout') if not sl[n]]
            if miss:
                rec['set_up'] = False
                rec['set_up_reason'] = 'SETUPLATE precondition not met: ' + ', '.join(miss)
        time.sleep(0.5)
        snapshot('after_refresh', tue2)

        # ---- another procedure asks the account for a permit --------------------------------------
        if a.scenario in ('ED', 'WD', 'MR', 'WC', 'FALLBACK', 'FAILSETTLE', 'DROPCONF_WC', 'DROPCONF_FB') or cfg.get('e1x'):
            admission('ue1_ordinary_handover', ue1_tid, CELL_B)
        elif a.scenario in ('R1REFUSE', 'R1RETRY', 'COMPLETING', 'R1K2', 'RESERVED', 'RESERVED2', 'MK1', 'MK0'):
            admission('ue1_second_ordinary_handover', ue1_tid, CELL_C)       # UE1 is in cell B after its first handover
        elif a.scenario.startswith('XNT_'):                                 # XNT_*: has the permit returned?
            admission('ue1_ordinary_handover', ue1_tid, CELL_B)
        elif a.scenario in ('NONCOMPLETE', 'NONCOMPLETE2_DELAY'):
            admission('ue2_ordinary_handover_after_refresh', tue2, CELL_B)   # UE1 has been released
        elif a.scenario == 'RESET' and nu is not None:
            sc = fol.wait(nu, lambda L: [x for x in L if env.SETUP_COMPLETE.search(x)], 120, interval=0.2)
            new_id = None
            if sc:
                m = env.SETUP_COMPLETE.search(sc[-1]); new_id = int(m.group('uid'))
                rec['later_ue'] = {'setup_line': sc[-1].strip()[:300], 'cu_ue_id': new_id, 'reuses_ue2_number': new_id == tue2}
                try:
                    env.wait_until('later UE TUN', lambda: len(env.UE_TUN_IPV4.findall(dlogs(UE1_CONTAINER))) >= 1, 60, interval=1.0)
                    time.sleep(2.0)
                    admission('later_ue', new_id, CELL_B)
                except Exception as ex:
                    rec['later_ue']['error'] = str(ex)[:200]
            step('later_ue', cu_ue_id=new_id)
        time.sleep(0.8)
        snapshot('final', tue2)

        # ---- everything the CU logged for this refresh, by its operation number -------------------
        ob_events = []
        for ln in fol.since(n_t0):
            if 'EBAR_DL event=' not in ln or ('operation=%s ' % operation) not in ln:
                continue
            f = kv(ln); tn = t_ns_of(ln)
            ob_events.append({'event': f.get('event'), 'code': f.get('code'), 'phase': f.get('phase'), 'reason': f.get('reason'),
                              'ms_from_t_h': round((tn - exposure) / 1e6, 1) if tn else None})
        rec['obligation_events'] = ob_events[:160]
        snap('procedure_cucp', fol.since(0))

        # ---- probe and endpoint table -------------------------------------------------------------
        probe_text = ''
        try:
            probe_text, _ = probe.communicate(timeout=probe_secs + 15)
        except Exception as pe:
            probe.kill(); rec['probe']['error'] = str(pe)[:200]
        rec['probe']['mono_minus_wall_ns_end'] = time.monotonic_ns() - time.time_ns()
        (outdir / 'probe_raw.txt').write_text(probe_text or '')
        rec['probe']['raw_file'] = 'probe_raw.txt'
        rec['probe']['conversion'] = ('reply_ms = (wall_stamp_ns + (offset_start + offset_end)//2 - t_h_ns)/1e6; '
                                      'send_ms = reply_ms - rtt_ms; offsets are monotonic minus wall clock')
        try:
            rec['endpoints'] = endpoints.build(
                exposure_ns=exposure, cu_ue=tue2, probe_text=probe_text,
                offset_ns=(rec['probe']['mono_minus_wall_ns_start'] + rec['probe']['mono_minus_wall_ns_end']) // 2,
                cucp=dlogs(TARGET_CUCP), cuup=dlogs(TARGET_CUUP), ue2=dlogs(UE2_CONTAINER),
                dus={'du': dlogs(TARGET_DU), 'du2': dlogs(TARGET_DU2), 'du3': dlogs(TARGET_DU3)},
                operation=operation, deadline_ms=(endpoint - exposure) / 1e6, reservation_event=rec['reservation'].get('event'),
                reservation_code=rec['reservation'].get('code'))
        except Exception as he:
            rec['endpoints_error'] = str(he)[:300]
        rec['status'] = 'OK'
    except Exception as e:
        rec['status'] = 'FAILED'
        rec['error'] = env.redact(str(e), records, token)[0]
        rec['traceback'] = env.redact(traceback.format_exc(), records, token)[0]
        # before the set-up instant the error is the reason the run is not set up; after it, it is part of the result
        rec['error_after_set_up'] = bool(rec.get('set_up'))
        rec['driver_ended_by_timeout'] = isinstance(e, DriverTimeout)
        if not rec.get('set_up'):
            rec.setdefault('set_up_reason', rec['error'])
        print('RUN_FAILED:', rec['error'], flush=True)
    finally:
        rec['ended_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        if rec.get('set_up') and rec.get('set_up_at'):
            # precondition at the set-up instant, read from the logs: the emulated radio advances on each DU the
            # scenario needs (a Frame.Slot line within RADIO_WINDOW_S before the instant)
            try:
                t_su = rec['set_up_at']['mono_ns']; stale = []
                for c in rec['set_up_at']['radio_required']:
                    ts = [int(float(x.split()[0]) * 1e9) for x in dlogs(c).splitlines() if '] I Frame.Slot ' in x and x[:1].isdigit()]
                    ok_ = any(t_su - RADIO_WINDOW_S * 1e9 <= t_ <= t_su for t_ in ts)
                    rec['set_up_at'].setdefault('radio_last_frame_slot_ms_before', {})[c] = \
                        round((t_su - max([t_ for t_ in ts if t_ <= t_su], default=0)) / 1e6, 1) if ts else None
                    if not ok_:
                        stale.append(c)
                if stale:
                    rec['set_up'] = False
                    rec['set_up_reason'] = 'emulated radio not advancing at the set-up instant: ' + ', '.join(stale)
            except Exception as ex:
                rec['set_up'] = False
                rec['set_up_reason'] = 'radio check at the set-up instant failed: ' + str(ex)[:120]
        if not rec.get('set_up'):
            rec['set_up'] = False
        if rec.get('du_drop'):
            # DUREL: what the DU did on its own, the CU's later command, the DU's answer, the settlement; times in ms
            # after UE1's booking.  Read here, so that the result is recorded whatever happened later in the run.
            try:
                dd = rec['du_drop']; r1 = (dd.get('ue1_rnti') or '').lower(); u1 = dd['ue1_cu_id']; b0 = dd['booked_t_ns']
                bms = lambda t: round((t - b0) / 1e6, 1) if t else None
                lt1 = lambda x: int(float(x.split()[0]) * 1e9) if x[:1].isdigit() else None
                DL1 = dlogs(TARGET_DU).splitlines(); CL3 = dlogs(TARGET_CUCP).splitlines()
                du_ev = [x for x in DL1 if ('EBAR_R5_DU event=' in x or 'EBAR_R_DU event=' in x)
                         and (f'rnti={r1}' in x.lower() or f' cu_ue={u1} ' in x)]
                dd['du_events'] = [{'event': kv(x).get('event'), 'ms': bms(t_ns_of(x)), 'cause': kv(x).get('cause'),
                                    'cu_ue': kv(x).get('cu_ue'), 'rnti': kv(x).get('rnti'), 'line': x.strip()[:260]} for x in du_ev][:24]
                first = lambda name: next((e for e in dd['du_events'] if e['event'] == name), None)
                drop = first('UL_FAILURE_DROP') or next((e for e in dd['du_events'] if e['event'] == 'CLEANUP_COMPLETE'
                                                         and e['cause'] == 'ul_failure_self_release'), None)
                cmd = next((e for e in dd['du_events'] if e['event'] == 'REL_CMD_RECEIVED' and (e['rnti'] or '').lower() == r1), None)
                dd['du_removed_on_its_own_ms'] = drop['ms'] if drop else None
                dd['release_command_at_du_ms'] = cmd['ms'] if cmd else None
                dd['command_after_own_removal'] = bool(drop and cmd and cmd['ms'] > drop['ms'])
                dd['du_answer'] = [e['event'] for e in dd['du_events'] if cmd and (e['rnti'] or '').lower() == r1 and e['ms'] >= cmd['ms']][:6]
                dd['du_removed_anything_at_command'] = any(e['event'] in ('CLEANUP_START', 'RLC_MAC_REMOVED') for e in dd['du_events']
                                                           if cmd and (e['rnti'] or '').lower() == r1 and e['ms'] >= cmd['ms'])
                cu_ev = [x for x in CL3 if f' ue={u1} ' in x and any(p in x for p in (
                    'event=STOP_DECISION', 'event=CORE_RELEASE_REQUESTED', 'event=HOLDING_SETTLED', 'event=ORDINARY_TIMEOUT',
                    'event=ORDINARY_RELEASED', 'event=E1_BEARER_RELEASE_CMD_SENT', 'event=REL_EVIDENCE', 'event=REL_',
                    'event=ORDINARY_CONTEXT_CLEARED'))]
                dd['cu_events'] = [{'event': kv(x).get('event'), 'ms': bms(t_ns_of(x)), 'line': x.strip()[:260]} for x in cu_ev][:24]
                dd['cu_settled'] = any(e['event'] == 'HOLDING_SETTLED' for e in dd['cu_events'])
                dd['ue1_reest_requests'] = sum(1 for x in CL3 if 'Received RRCReestablishmentRequest' in x
                                               and (lt1(x) or 0) >= dd['sent_mono_ns'])
            except Exception as ex:
                rec['du_drop']['collect_error'] = str(ex)[:200]
        rec['timeline'] = sorted([t for t in timeline if t['t_ns']], key=lambda x: x['t_ns'])
        if probe is not None and probe.poll() is None:
            try:
                probe.kill()
            except Exception:
                pass
        if fol is not None:
            fol.close()
        for tl in ('ue_ci', 'du_ci'):
            if locals().get(tl) is not None:
                try:
                    locals()[tl].close()
                except Exception:
                    pass
        if telnet is not None:
            try:
                telnet.close()
            except Exception:
                pass
        if staged is not None and payload is not None:
            try:   # never leave a paused container behind
                if env.container_state(TARGET_DU)[0] == 'paused':
                    subprocess.run(['docker', 'unpause', TARGET_DU], capture_output=True, timeout=30)
            except Exception:
                pass
            for c in bringup.COLLECTED + (env.UPF, 'ebarxn-amf', 'ebarxn-smf'):
                try:
                    (outdir / (c + '.log')).write_text(env.redact(dlogs(c), records, token)[0])
                except Exception:
                    pass
            try:   # the logs are on disk: end the containers of this compose project at once, all together, and remove
                   # them (a graceful stop waits for each container in turn, about 45 s per run)
                t_down = time.monotonic()
                env.run(bringup.compose_argv(staged, 'kill'), check=False, timeout=120, env=bringup.compose_env(payload))
                env.run(bringup.compose_argv(staged, 'down', '--volumes', '--remove-orphans', '--timeout', '0'),
                        check=False, timeout=180, env=bringup.compose_env(payload))
                rec['fast_down_seconds'] = round(time.monotonic() - t_down, 1)
            except Exception as ex:
                rec['fast_down_error'] = str(ex)[:200]
            try:
                rec['teardown'] = bringup.teardown(staged, payload)
            except Exception as ex:
                rec['teardown_error'] = str(ex)
        save('result.json', rec)
    print('DONE', a.tag, rec['status'], flush=True)
    raise SystemExit(0 if rec['status'] == 'OK' else 1)


if __name__ == '__main__':
    main()
