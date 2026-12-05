/* Xn takeover of a refresh and collection of the tasks that fail before authorization, for the release-handling host
 * (host_xn.c = host.c + the hook models that add_xn_hooks.py inserts; -DRELEASE_STATE -DEBAR_ROOM_TEST_SEAM
 * -DEBAR_PARTB_HOST_HOOKS '-DSCEN_FILE="scen_xn_takeover.c"').
 * Built twice: the normal build, and the arm build (-DEBAR_PARTB_TEST_ARMS) in which a scenario run with ARM=1 drops
 * one condition of a rule and checks that the property it protects then fails.  registry_full needs the small
 * registry (-DEBAR_MAT_MAX=2 -DEBAR_HOST_SMALL_REGISTRY).
 *
 * Model of the outgoing Xn handover (rrc_gNB_XNAP.c is not compiled on the host): the scenario calls the adapter's
 * nr_ebar_dl_xn_execute() with four steps: prepare (allocates the source handover context; may fail), take_and_derive
 * (vertical: the take of the NH as take_fresh_nh_with_xn_ownership() does it, nh predicate included, ACKED_PENDING ->
 * ACTIVATED; records the pair and whether the record was RUNNING at that instant), send (may fail), abandon.
 * The Handover Preparation Failure, the acknowledge with the command dispatched (commit point), the target's UE
 * Context Release and the source cleanup command (release table sender S10) are called as rrc_gNB_XNAP.c calls them.
 * Carrier samecell-fallback unless a scenario says F1; K = 1, C = 2, guard 10 ms, J 20 ms, L 800 ms. */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"

#ifdef EBAR_ROOM_TEST_SEAM
void ebar_room_test_before_commit(void) {}
#endif
#ifdef EBAR_PARTB_TEST_ARMS
extern bool ebar_partb_arm_derive_first, ebar_partb_arm_no_pair_check, ebar_partb_arm_rearm_after_commit, ebar_partb_arm_collect_holding, ebar_partb_arm_ack_as_commit;
#define ARMS_BUILT 1
#else
#define ARMS_BUILT 0
#endif
/* as rrc_gNB_xnap_arrival_release_sent() in rrc_gNB_XNAP.c */
bool rrc_gNB_xnap_arrival_release_sent(const gNB_RRC_UE_t *ue)
{ return ue != NULL && ue->test_path_switch.xn_source_released && !ue->test_path_switch.xn_source_release_retry; }
static bool ARM(void) { const char *a = getenv("ARM"); return ARMS_BUILT && a && !strcmp(a, "1"); }
static uint64_t T;
#define MSOF(x) ((uint64_t)((x) / XMS))
static int sA = -1, sB = -1;

/* ---- Xn executor model ---- */
static struct {
  bool prep_fail, send_fail;
  uint32_t pci, arfcn;
  int derivations, derivations_unauthorized;
  uint32_t dpci[16], darfcn[16];
} X;
static int x_slot;
static bool hx_prepare(void *a, uint32_t *pci, uint32_t *arfcn)
{
  const int s = *(int *)a; gNB_RRC_UE_t *u = U(s);
  if (X.prep_fail) { ebar_test_log("HOST XN prepare failed (model)\n"); return false; }
  u->ho_context = alloc_ho_ctx(HO_CTX_SOURCE);
  u->ho_context->source->cell = rrc_get_pcell_for_ue(&g_rrc, u);
  /* as xn_takeover_prepare() (rrc_gNB_XNAP.c): the source DU UE id and the old RNTI of the source context */
  u->ho_context->source->du_ue_id = cu_get_f1_ue_data(u->rrc_ue_id).secondary_ue;
  u->ho_context->source->old_rnti = u->rnti;
  *pci = X.pci; *arfcn = X.arfcn;
  return true;
}
static int hx_take(void *a, bool vertical, uint32_t pci, uint32_t arfcn)
{
  const int s = *(int *)a; gNB_RRC_UE_t *u = U(s);
  if (!vertical) { ebar_test_log("HOST XN horizontal derivation pci=%u arfcn=%u\n", pci, arfcn); return 0; }
  if (u->test_path_switch.phase != NR_TEST_PATH_SWITCH_ACKED_PENDING) return -1;
  if (getenv("HOST_TAKE_FAIL")) { ebar_test_log("HOST XN take refused (model: HOST_TAKE_FAIL)\n"); return -1; }
  if (!getenv("HOST_TAKE_IGNORES_NH_PREDICATE") && !nr_ebar_dl_nh_allowed(u)) { ebar_test_log("HOST XN take refused by the NH predicate\n"); return -1; }
  u->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACTIVATED; hx_snap = true;
  const ebar_dl_record *r = R(s);
  if (!r || r->phase != DL_RUNNING) X.derivations_unauthorized++;
  if (X.derivations < 16) { X.dpci[X.derivations] = pci; X.darfcn[X.derivations] = arfcn; }
  X.derivations++;
  ebar_test_log("HOST XN vertical derivation #%d pci=%u arfcn=%u record_running=%d\n", X.derivations, pci, arfcn, (int)(r && r->phase == DL_RUNNING));
  return u->test_path_switch.pending_ncc;
}
static bool hx_send(void *a) { (void)a; ebar_test_log("HOST XN HANDOVER_REQUEST %s\n", X.send_fail ? "send FAILED (model)" : "-> TASK_XNAP"); return !X.send_fail; }
static void hx_abandon(void *a) { const int s = *(int *)a; U(s)->ho_context = NULL; }
static bool xn(int s)
{
  x_slot = s;
  const nr_ebar_xn_exec_ops_t ops = {.arg = &x_slot, .prepare = hx_prepare, .take_and_derive = hx_take, .send = hx_send, .abandon = hx_abandon};
  return nr_ebar_dl_xn_execute(&g_rrc, U(s)->rrc_ue_id, &ops);
}
static void xn_refused(int s)   /* the target's Handover Preparation Failure (rrc_gNB_process_xnap_handover_failure) */
{ ebar_test_log("HOST XN <- HANDOVER_PREPARATION_FAILURE cu_ue=%u\n", U(s)->rrc_ue_id); nr_ebar_dl_xn_ho_failed(U(s), EBAR_DL_XN_FAIL_PREPARATION); U(s)->ho_context = NULL; }
static void xn_commit(int s) { ebar_test_log("HOST XN <- HANDOVER_REQUEST_ACK, command dispatched cu_ue=%u\n", U(s)->rrc_ue_id); nr_ebar_dl_xn_committed(U(s)); }
static void xn_release_from_target(int s)
{ gNB_RRC_UE_t *u = U(s); ebar_test_log("HOST XN <- UE_CONTEXT_RELEASE (target) cu_ue=%u\n", u->rrc_ue_id); nr_ebar_dl_xn_takeover(u, u->test_path_switch.generation, (uint8_t)(u->test_path_switch.pending_ncc & 7)); }
static void source_cleanup(int s, int32_t assoc, uint32_t du)   /* rrc_gNB_XNAP.c: F1 release of the source DU, sender S10 */
{
  gNB_RRC_UE_t *u = U(s);
  f1ap_ue_context_rel_cmd_t c = {.gNB_CU_ue_id = u->rrc_ue_id, .gNB_DU_ue_id = du, .cause_value = 5};
  uint64_t serial = 0;
  cur_sender = "S10(Xn source cleanup)"; cur_object = u->ebar_object;
  const int v = nr_ebar_rs_begin_cmd(u->ebar_object, assoc, &c, 10, &serial);
  if (v == EBAR_RS_SEND) host_release_command(assoc, &c);
  cur_sender = "?"; cur_object = 0;
  f1_round();
}
static void released_at_arrival(int s);
static const ebar_dl_record *find_op(uint64_t op);
static void prev_source(int s)   /* the UE arrived by an incoming Xn handover: a release toward that source is pending */
{
  gNB_RRC_UE_t *u = U(s);
  u->xnap_pending_release = (nr_xnap_pending_release_t){.valid = true, .assoc_id = 3, .stream = 1, .source_ue_xnap_id = 5, .target_ue_xnap_id = 6,
                                                        .path_switch_nonce = u->test_path_switch.nonce, .path_switch_generation = u->test_path_switch.generation};
}
/* takeover: OAI_EBAR_XN_TAKEOVER (Xn takeover of the refresh); collect: OAI_EBAR_ARMED_FAILURE_FREE (collection of
 * the records that failed before authorization) */
static void boot_policies(const char *carrier, bool takeover, bool collect)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1);
  if (takeover) setenv("OAI_EBAR_XN_TAKEOVER", "1", 1);
  if (collect) setenv("OAI_EBAR_ARMED_FAILURE_FREE", "1", 1);
  boot(carrier);
  CHECK(g_b1 == takeover && g_b2 == collect && log_has("XN_TAKEOVER_POLICY") && log_has("ARMED_FAILURE_POLICY"), "boot: Xn takeover %s, collection of failures before authorization %s", takeover ? "on" : "off", collect ? "on" : "off");
}
static ebar_dl_ho_verdict request(int s, nr_rrc_cell_container_t *to);
static uint64_t run_until_started(int s)
{
  for (int i = 0; i < 1000 && R(s) && R(s)->phase == DL_ARMED; i++) { advance(5 * XMS); tick(); }
  return R(s) && R(s)->authorized_set ? R(s)->authorized : 0;
}
static void samecell_finish(int s)
{ gNB_RRC_UE_t *z = U(s); key_confirm(s); z->ebar_samecell.phase = 4; nr_ebar_dl_samecell_retired(z); z->ebar_samecell.phase = 0; }
static void ticks_until(uint64_t t) { while (vclock_ns < t) { advance(5 * XMS); tick(); } }
static bool before(const char *a, const char *b) { const char *p = strstr(logbuf, a), *q = strstr(logbuf, b); return p && q && p < q; }
static bool src_release_since(int n0) { return n_src_release > n0; }

/* ---------------------------------------------------------------------------------------------------------------- *
 * An Xn preparation ends before the commit point without an acknowledge, and the task is re-armed.
 * ending: refused (Handover Preparation Failure) | send_failed | expired (preparation expiry with Handover Cancel).
 * timing (T = UE A's material, last authorization T+2600, J = 20 ms):
 *   before   planned start T+1000, ride T+200, ending T+300: start kept (or, not admitted: B in the gap);
 *   after    planned start T+400, ride T+200, ending T+405: reinstalled from the present instant;
 *   late     planned start T+400, ride T+200, ending T+430, after planned start + J but before the last
 *            authorization: reinstalled (admitted), or refused because UE B's reservation leaves no room;
 *   past     planned start T+2000, ride T+1850, ending T+2610, after the last authorization: refused.
 * The UE arrived by Xn and its previous source was released at the arrival (the slot is empty). */
static void released_at_arrival(int s)
{ U(s)->xnap_pending_release = (nr_xnap_pending_release_t){0}; U(s)->test_path_switch.xn_source_released = true;   /* as rrc_gNB_xnap_release_source_at_arrival() */
  ebar_test_log("HOST previous Xn source released at the arrival\n"); }
static int rearm_after_ending(const char *ending, const char *timing, bool admitted)
{
  printf("== preparation ends before the commit point: ending=%s timing=%s %s\n", ending, timing, admitted ? "admitted" : "not admitted");
  const bool before_t = !strcmp(timing, "before"), late = !strcmp(timing, "late"), past = !strcmp(timing, "past");
  const bool send = !strcmp(ending, "send_failed"), expiry = !strcmp(ending, "expired");
  const uint64_t due_off = before_t ? 1000 : past ? 2000 : 400, ride_off = past ? 1850 : 200;
  const uint64_t end_off = before_t ? 300 : past ? 2610 : late ? (admitted ? 430 : 600) : 405;
  if (expiry) { char h[16]; snprintf(h, sizeof h, "%" PRIu64, end_off - ride_off); setenv("OAI_EBAR_XN_PREP_HOLD_MS", h, 1); }
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  const uint64_t due = T + due_off * XMS;
  arm(sA, due, 3); released_at_arrival(sA);
  CHECK(R(sA)->phase == DL_ARMED, "A ARMED, planned start T+%" PRIu64 ", last authorization T+%" PRIu64, due_off, MSOF(R(sA)->task.last_authorize - T));
  X.pci = 9; X.arfcn = 620000; X.send_fail = send;
  /* the send ending happens at the ride: ride at the ending's instant */
  const uint64_t ride_at = T + (send ? end_off : ride_off) * XMS;
  advance(ride_at - vclock_ns);
  const int src0 = n_src_release;
  const bool started = xn(sA);
  if (send && (late || past)) {
    CHECK(!started && X.derivations == 0 && log_has("AUTHORIZE_REJECTED") && R(sA) && !R(sA)->authorized_set,
          "an ARMED task is not authorized after its planned start + J: the send ending cannot occur here; nothing derived");
    advance(5 * XMS); tick();
    CHECK(!R(sA) || (R(sA)->phase == DL_FAILED && !R(sA)->authorized_set), "the next tick fails it as an ARMED task");
    dump_records("end"); return 0;
  }
  CHECK(X.derivations == 1 && X.derivations_unauthorized == 0 && log_has("event=OPPORTUNITY_AUTHORIZED") && log_has("DERIVATION_PAIR_STORED"),
        "authorized, then one vertical derivation while RUNNING (the derivation follows the authorization); its pair stored");
  if (send) CHECK(!started, "the send failed");
  else CHECK(started && R(sA)->phase == DL_RUNNING, "Handover Request handed to XnAP; record RUNNING");
  if (!send && !admitted && (before_t || late)) {   /* UE B leaves no room for A's reservation / re-install */
    advance(50 * XMS); sB = ue_new(7, 0x6001); arm(sB, T + (before_t ? 1050 : 1010) * XMS, 1);
    CHECK(R(sB) && R(sB)->phase == DL_ARMED, "UE B ARMED while A is RUNNING");
  }
  if (!strcmp(ending, "refused")) { advance(T + end_off * XMS - vclock_ns); xn_refused(sA); advance(5 * XMS); tick(); }
  if (expiry) {
    for (int i = 0; i < 800 && !log_has("XN_PREPARATION_EXPIRED"); i++) { advance(5 * XMS); tick(); }
    CHECK(log_has("XN_PREPARATION_EXPIRED") && n_cancel == 1, "no answer within the preparation's holding interval: XN_PREPARATION_EXPIRED, Handover Cancel sent to the target");
  }
  const ebar_dl_record *r = R(sA);
  if (send && before_t && !admitted) {
    CHECK(r && r->phase == DL_ARMED && log_has("start=kept"), "send failed: not-admitted is unreachable (no step between authorization and send); re-armed with the planned start");
    dump_records("end"); return 0;
  }
  if (admitted && !past) {
    CHECK(r && r->phase == DL_ARMED && !r->authorized_set && U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING && log_has("FRESH_NH_RESTORED"),
          "re-armed: record ARMED, authorization undone, NH restored as pending material");
    if (before_t) CHECK(r->due == due && log_has("start=kept"), "planned start kept (T+%" PRIu64 ")", MSOF(r->due - T));
    else CHECK(r->due > due && log_has("start=reinstalled"),
               "%s: installed again from the present instant (due T+%" PRIu64 ")",
               late ? "after the planned start + J and before the last authorization" : "planned start passed", MSOF(r->due - T));
    CHECK(!src_release_since(src0), "nothing is sent toward the previous Xn source at the re-arm");
    const uint64_t at = run_until_started(sA);
    CHECK(at >= r->due && log_has("event=FALLBACK_AUTHORIZED"), "the dedicated refresh then starts at its planned start (T+%" PRIu64 ")", MSOF(at - T));
    advance(20 * XMS); samecell_finish(sA);
    CHECK(R(sA)->security_confirmed && R(sA)->resource_released, "key confirmed, holding returned");
  } else {
    if (before_t && !past) {
      /* When keeping the planned start is refused, the re-install from the present instant is tried; the task fails
       * only when that is refused too.  Both attempts, in order, with their reasons (DL_CAPACITY = 5: the restored
       * reservation does not fit; the install from the present instant does not fit either). */
      CHECK(log_has(expiry ? "why=preparation_expired code=5" : "why=preparation_failure code=5") && log_has("event=INSTALL_REJECTED")
            && before("event=XN_REARM_KEPT_START_REFUSED", "event=INSTALL_REJECTED")
            && before("event=INSTALL_REJECTED", "reason=reinstall_refused"),
            "kept start refused (code=5, capacity), then the re-install from the present instant refused (INSTALL_REJECTED code=5), in that order");
    }
    CHECK((!r || (r->phase == DL_FAILED && !r->authorized_set)) && log_has("XN_REARM_REFUSED")
          && log_has(past ? "reason=last_authorize_passed" : "reason=reinstall_refused"),
          "%s: the task fails as an ARMED task, no authorization left",
          past ? "after the last authorization instant" : before_t ? "the restored reservation does not fit" : "the account does not admit the re-install");
    CHECK(U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING, "the NH is unused (restored as pending material)");
    advance(5 * XMS); tick(); advance(5 * XMS); tick();
    CHECK(!log_has("SOURCE_RELEASE_DEFERRED") && !src_release_since(src0) && !log_has("SOURCE_RELEASE_SKIPPED_OWNER_MISMATCH"),
          "the source was released at the arrival: no held-back release, nothing sent at the failure, no cleanup record");
    CHECK(!R(sA) && log_has("UNAUTHORIZED_FAILURE_COLLECTED") && before("event=OBLIGATION_FAILED", "UNAUTHORIZED_FAILURE_COLLECTED"),
          "reported (OBLIGATION_FAILED) and then collected");
  }
  dump_records("end");
  return 0;
}
/* the command was dispatched (commit point) and the target's UE Context Release does not arrive */
static int committed_without_release(bool reestablish)
{
  printf("== committed, %s\n", reestablish ? "re-establishment at the source after the command" : "no arrival within the holding interval");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns; tick_object = U(sA)->ebar_object;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000;
  advance(195 * XMS); CHECK(xn(sA), "Xn takeover sent at T+200");
  advance(50 * XMS); xn_commit(sA);
  CHECK(log_has("XN_COMMAND_DISPATCHED") && !hx_snap, "commit point: command dispatched; the restorable copy of the NH wiped");
  if (reestablish) {
    advance(50 * XMS);
#ifdef EBAR_PARTB_TEST_ARMS
    if (ARM()) ebar_partb_arm_rearm_after_commit = true;
#endif
    if (ARM()) hx_snap = true;   /* ARM: the arm restores the NH as if a copy had been kept */
    const bool fallback = nr_ebar_dl_xn_reestablish_after_commit(U(sA));
    if (ARM()) {
      CHECK(R(sA) && R(sA)->phase == DL_ARMED, "ARM (re-arm after the commit point): the record is ARMED again");
      CHECK(R(sA)->phase == DL_ARMED && log_has("XN_REARM"), "ARM: the property fails: the key named by the dispatched command may be in use at the UE while the task can start a second key change from the same NH");
      dump_records("end"); return 0;
    }
    CHECK(fallback && R(sA)->phase == DL_FAILED && R(sA)->authorized_set, "failed after commit; the request is answered with an RRC setup");
    advance(5 * XMS); tick();
  } else {
    ticks_until(T + 1010 * XMS);
    CHECK(R(sA) && R(sA)->phase == DL_FAILED && R(sA)->authorized_set && log_has("condition_at_report=occupancy_overrun"), "no UE Context Release within the holding interval: failure after commit (occupancy_overrun)");
  }
  CHECK(log_has("event=RETIRE_REQUESTED") && !log_has("XN_REARMED"), "the context is retired as for an F1 takeover; no re-arm");
  if (!ARM()) {
    const uint64_t op = for_ue(U(sA))->id.operation;
    advance(20 * XMS); amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round();
    for (int i = 0; i < 4; i++) { advance(5 * XMS); tick(); }
    CHECK(!find_op(op) || find_op(op)->resource_released, "the permit is returned with the release of the retired context (the source DU context is a claim instance)");
  }
  dump_records("end");
  return 0;
}
/* confirmed on the target's UE Context Release, settled on the Release Complete of the source DU context */
static int confirmed_settlement(void)
{
  printf("== confirmed on the target's release, then settled on the source DU's Release Complete\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000;
  advance(195 * XMS); CHECK(xn(sA), "Xn takeover sent at T+200");
  advance(50 * XMS); xn_commit(sA);
  advance(100 * XMS); xn_release_from_target(sA);
  CHECK(R(sA)->security_confirmed && R(sA)->resource_held && !R(sA)->resource_released && log_has("XN_SETTLEMENT_PENDING"),
        "confirmed on the Xn UE Context Release; the permit is still held (not returned on the Xn release alone)");
  advance(5 * XMS); source_cleanup(sA, 5, 0x4601);
  CHECK(log_has("XN_SETTLED") && (!R(sA) || (R(sA)->phase == DL_DONE && R(sA)->resource_released)), "settled on the Release Complete of the source DU context, attributed through the release table (S10)");
  dump_records("end");
  return 0;
}
/* after a refused preparation (pair P stored) every executor kind is refused toward P */
static int pair_check(const char *executor)
{
  printf("== pair check, executor=%s\n", executor);
  const bool f1 = !strcmp(executor, "f1_dedicated");
  boot_policies(f1 ? NULL : "samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  /* P: the pair of the executor under test */
  X.pci = (!strcmp(executor, "serving_cell")) ? cell_a.info.pci : (!strcmp(executor, "xn")) ? 9 : cell_b.info.pci;
  X.arfcn = 620000;
  advance(195 * XMS); CHECK(xn(sA), "Xn preparation toward (pci %u, ssb %u)", X.pci, X.arfcn);
  advance(100 * XMS); xn_refused(sA);
  CHECK(R(sA)->phase == DL_ARMED && log_has("start=kept"), "refused, re-armed with the planned start; the pair stays stored with the material");
  if (!strcmp(executor, "xn")) {
    advance(50 * XMS);
#ifdef EBAR_PARTB_TEST_ARMS
    if (ARM()) ebar_partb_arm_no_pair_check = true;
#endif
    const int d0 = X.derivations;
    const bool again = xn(sA);
    if (ARM()) {
      CHECK(again && X.derivations == d0 + 1 && X.dpci[d0] == X.dpci[0] && X.darfcn[d0] == X.darfcn[0],
            "ARM (no pair check): property fails: a second key is derived toward the cell parameters of the refused preparation");
      dump_records("end"); return 0;
    }
    CHECK(!again && X.derivations == d0 && log_has("executor=xn") && R(sA)->phase == DL_ARMED, "a second Xn toward the same pair is refused before authorization; nothing derived; still ARMED");
    X.pci = 10; advance(10 * XMS);
    CHECK(xn(sA) && X.derivations == d0 + 1 && R(sA)->phase == DL_RUNNING, "an Xn toward other cell parameters is authorized");
  } else if (!strcmp(executor, "f1_takeover")) {
    advance(50 * XMS);
    const int ride0 = log_count("event=OPPORTUNITY_AUTHORIZED");
    (void)request(sA, &cell_b);
    CHECK(log_has("executor=f1") && log_count("event=OPPORTUNITY_AUTHORIZED") == ride0 && R(sA)->phase == DL_ARMED,
          "an F1 handover request toward cell B (pair P) cannot carry the refresh: refused as a route that is not available; still ARMED");
  } else {
    ticks_until(T + 1030 * XMS);
    CHECK(log_has(f1 ? "executor=f1" : "executor=serving_cell") && !log_has("event=FALLBACK_AUTHORIZED"),
          "the dedicated refresh (%s) toward P is refused at its authorization", f1 ? "F1 handover to cell B" : "same-cell, serving cell A");
    CHECK(log_has("condition_at_report=armed_past_due_jitter") && (!R(sA) || R(sA)->phase == DL_FAILED), "no other executor comes: fails as an ARMED task at its last start");
  }
  dump_records("end");
  return 0;
}
static uint64_t request_rc;
static ebar_dl_ho_verdict request(int s, nr_rrc_cell_container_t *to)
{
  const int before_n = n_ue_ctx_setup;
  nr_rrc_trigger_f1_ho(&g_rrc, U(s), rrc_get_pcell_for_ue(&g_rrc, U(s)), to);
  request_rc = (uint64_t)n_ue_ctx_setup;
  return n_ue_ctx_setup > before_n ? EBAR_DL_HO_PASS : EBAR_DL_HO_REFUSED;
}
/* the order of the serialized step: prepare, authorization, take and derivation, send.  A's authorization is refused
 * (UE B holds the one in-flight unit). */
static int step_order(void)
{
  printf("== step order: the authorization is refused; nothing may have been derived\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); advance(5 * XMS); T = vclock_ns;
  arm(sB, T + 100 * XMS, 1); arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  ticks_until(T + 110 * XMS);
  CHECK(R(sB)->phase == DL_RUNNING && R(sB)->resource_held, "B's dedicated refresh holds the in-flight unit");
#ifdef EBAR_PARTB_TEST_ARMS
  if (ARM()) ebar_partb_arm_derive_first = true;
#endif
  X.pci = 9; X.arfcn = 620000; advance(90 * XMS);
  const bool s = xn(sA);
  CHECK(!s && log_has("AUTHORIZE_REJECTED") && R(sA)->phase == DL_ARMED, "A's Xn: authorization refused; A still ARMED");
  if (ARM()) {
    /* With only the order dropped, the take is still refused by the account's NH predicate (the record is ARMED,
     * not RUNNING): the property is held by a second condition.  The arm that drops both shows the violation. */
    CHECK(X.derivations == 0 && log_has("HOST XN") , "ARM (derivation before the authorization, order only): the take is refused by nr_ebar_dl_nh_allowed() (ARMED record); nothing derived");
    setenv("HOST_TAKE_IGNORES_NH_PREDICATE", "1", 1);
    advance(5 * XMS); (void)xn(sA);
    CHECK(X.derivations_unauthorized == 1, "ARM (order dropped and the take not gated by the NH predicate): property fails: a key derived from the accepted NH without an authorization");
  }
  else CHECK(X.derivations == 0 && U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING, "nothing derived, the NH still pending (the derivation follows the authorization)");
  dump_records("end");
  return 0;
}
/* a task that fails while ARMED is reported, then collected; the NH stays refused outside the account; the material
 * can be offered again.  The test switch OAI_EBAR_T_HOLD_DISPATCH_UE holds the task's dedicated start. */
static int collected_failure(const char *what)
{
  printf("== failure before authorization, collected, then %s\n", what);
  setenv("OAI_EBAR_T_HOLD_DISPATCH_UE", "1", 1);
  boot_policies("samecell-fallback", false, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  const uint32_t ue = U(sA)->rrc_ue_id;
  CHECK(nr_ebar_dl_nh_allowed(U(sA)), "before any offer, the test re-key is allowed");
  arm(sA, T + 400 * XMS, 1); released_at_arrival(sA);
  CHECK(!nr_ebar_dl_nh_allowed(U(sA)), "once offered, the NH is taken only through an authorization of the account (test re-key refused)");
  const uint64_t d = R(sA)->task.endpoint_deadline, la = R(sA)->task.last_authorize;
  const int src0 = n_src_release;
  ticks_until(T + 430 * XMS);
  CHECK(log_count("TEST_DISPATCH_HELD") == 1 && log_has("condition_at_report=armed_past_due_jitter") && !log_has("event=FALLBACK_AUTHORIZED"),
        "the dedicated start held (one TEST_DISPATCH_HELD line); the task fails at its planned start + J");
  CHECK(!R(sA) && log_has("UNAUTHORIZED_FAILURE_COLLECTED") && before("event=OBLIGATION_FAILED", "UNAUTHORIZED_FAILURE_COLLECTED"),
        "failure record first (OBLIGATION_FAILED), then the record collected");
  CHECK(nr_ebar_dl_ho_allowed(U(sA)) && !nr_ebar_dl_material_locked(U(sA)) && !nr_ebar_dl_nh_allowed(U(sA)),
        "the UE's handovers are admitted as for a UE without a task; the NH is still refused outside the account");
  CHECK(!log_has("SOURCE_RELEASE_DEFERRED") && !src_release_since(src0), "previous source released at the arrival: no held-back release; nothing toward it at the failure");
  if (!strcmp(what, "reoffer")) {
    advance(100 * XMS);
    /* a kind-1 command naming the collected operation (as the testbed driver sends it) */
    const uint64_t old_op = cell.collected_operation;
    cmd(1, ue, old_op, vclock_ns + 300 * XMS, 1, cell.version);
    CHECK(log_has("event=COMMAND_BAD_ID") && log_has("reason=operation_collected"), "an install naming the collected operation is refused, and the reason is logged (COMMAND_BAD_ID_DETAIL reason=operation_collected)");
    cmd(0, ue, 0, 0, 0, 0);
    binding *b = for_ue(U(sA));
    CHECK(b && R(sA) && R(sA)->phase == DL_UNARMED && R(sA)->task.endpoint_deadline == d && b->id.operation > old_op,
          "the same material offered again (kind 0): registered under a new operation, with the material's deadline");
    cmd(1, ue, b->id.operation, vclock_ns + 300 * XMS, 1, cell.version);
    const uint64_t at = run_until_started(sA);
    CHECK(at && log_count("event=FALLBACK_AUTHORIZED") == 1 && log_count("TEST_DISPATCH_HELD") == 1, "second task runs (the hold switch counts tasks: N=1)");
    advance(20 * XMS); samecell_finish(sA);
    CHECK(R(sA)->security_confirmed && R(sA)->confirmed <= d, "second offer confirmed before d");
  } else if (!strcmp(what, "no_reoffer")) {
    ticks_until(la + 10 * XMS);
    CHECK(U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING && !nr_ebar_dl_nh_allowed(U(sA)), "the NH stays unused");
    CHECK(!src_release_since(src0), "nothing is sent toward the previous source at the last authorization instant");
    cmd(0, ue, 0, 0, 0, 0);
    CHECK(!for_ue(U(sA)) && log_has("PREPARE_REJECTED"), "an offer after the last authorization instant is not accepted");
  } else if (!strcmp(what, "ue_gone")) {
    advance(50 * XMS);
    amf_release(ue); f1_round(); du_fire_release_timers(); deliver_completes();
    CHECK(n_removed >= 1 && log_has("MATERIAL_ENDED") && n_release_now == 0 && !src_release_since(src0),
          "the UE object goes away: its material ends; nothing is owed toward the previous source (released at the arrival)");
  }
  dump_records("end");
  return 0;
}
/* a committed failure (authorized, then overrun) still holds its resource and is not collected; the arm drops the
 * condition "holds nothing" from the collection clause */
static int committed_not_collected(void)
{
  printf("== a committed failure that still holds its resource\n");
  boot_policies("samecell-fallback", false, true);
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); advance(5 * XMS); T = vclock_ns; tick_object = U(sA)->ebar_object;
  arm(sA, T + 100 * XMS, 1);
  ticks_until(T + 920 * XMS);
  CHECK(R(sA) && R(sA)->phase == DL_FAILED && R(sA)->authorized_set && R(sA)->resource_held && R(sA)->holding_quarantined, "A authorized, overran: FAILED, holding quarantined");
#ifdef EBAR_PARTB_TEST_ARMS
  if (ARM()) ebar_partb_arm_collect_holding = true;
#endif
  const uint64_t n0 = cell.count; tick_object = 0;
  arm(sB, vclock_ns + 600 * XMS, 1);   /* B's prepare() runs the collection */
  advance(5 * XMS); tick();
  (void)n0;
  if (ARM()) CHECK(!R(sA), "ARM: property fails: the quarantined holding leaves the account without release evidence");
  else CHECK(R(sA) && R(sA)->resource_held, "the committed failure is not collected: its holding stays on the account");
  dump_records("end");
  return 0;
}
/* with the Xn takeover off, the Xn gate does not authorize a task for an Xn handover that will not derive from the NH */
static int xn_gate(bool vertical)
{
  printf("== Xn gate, takeover off, vertical switch %s\n", vertical ? "set" : "unset");
  if (vertical) setenv("OAI_EBAR_XN_VERTICAL_NH", "1", 1);
  boot_policies("samecell-fallback", false, false);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); advance(200 * XMS);
  const ebar_dl_ho_verdict v = nr_ebar_dl_xn_ho_request(&g_rrc, U(sA)->rrc_ue_id);
  if (vertical) CHECK(v == EBAR_DL_HO_RIDE && R(sA)->phase == DL_RUNNING, "vertical switch set: the gate authorizes");
  else CHECK(v == EBAR_DL_HO_REFUSED && log_has("XN_HO_NOT_VERTICAL") && R(sA)->phase == DL_ARMED, "vertical switch unset: refused (XN_HO_NOT_VERTICAL), still ARMED");
  dump_records("end");
  return 0;
}
/* The target acknowledged, but the handover command could not be dispatched to the UE
 * (rrc_gNB_process_xnap_handover_ack(): F1 dispatch failed, or the container could not be decoded).  Model of the
 * handler: Handover Cancel queued toward the target, then the AFTER_COMMAND report, then the source context dropped.
 * path_gone: the UE's F1 path at this CU is gone (the reason the command could not be dispatched). */
static int ack_not_dispatched(bool path_gone)
{
  printf("== acknowledge, command not dispatched%s\n", path_gone ? " (the UE's path at this CU is gone)" : "");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns; tick_object = U(sA)->ebar_object;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000;
  advance(195 * XMS); CHECK(xn(sA), "Xn takeover sent at T+200");
#ifdef EBAR_PARTB_TEST_ARMS
  if (ARM()) ebar_partb_arm_ack_as_commit = true;
#endif
  advance(30 * XMS);
  if (path_gone) { f1tab[U(sA)->rrc_ue_id].used = false; ebar_test_log("HOST the UE's F1 UE data at this CU is gone\n"); }
  ebar_test_log("HOST XN <- HANDOVER_REQUEST_ACK, command not dispatched cu_ue=%u\n", U(sA)->rrc_ue_id);
  (void)nr_rrc_ebar_xn_cancel_preparation(&g_rrc, U(sA), false);
  const int src0 = n_src_release;
  nr_ebar_dl_xn_ho_failed(U(sA), EBAR_DL_XN_FAIL_AFTER_COMMAND); U(sA)->ho_context = NULL;
  advance(5 * XMS); tick();
  if (ARM()) {
    CHECK(R(sA) && R(sA)->phase == DL_FAILED && R(sA)->authorized_set, "ARM (treated as a failure after commit): the task fails with its authorization");
    CHECK(log_has("event=RETIRE_REQUESTED") && !src_release_since(src0),
          "ARM: no safety property fails (no key reached the UE, nothing is derived again); the refresh is lost and the UE context retired although the key was never used");
    dump_records("end"); return 0;
  }
  CHECK(n_cancel == 1 && R(sA) && R(sA)->phase == DL_ARMED && !R(sA)->authorized_set && log_has("why=acknowledged_not_dispatched")
        && U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING,
        "Handover Cancel toward the target, task re-armed (ARMED, NH restored)");
  CHECK(!src_release_since(src0), "no release toward the previous Xn source at the re-arm");
  if (!path_gone) {
    const uint64_t at = run_until_started(sA);
    CHECK(at >= T + 1000 * XMS && log_has("event=FALLBACK_AUTHORIZED"), "the dedicated refresh starts at its planned start");
    advance(20 * XMS); samecell_finish(sA);
    CHECK(R(sA)->security_confirmed && R(sA)->resource_released, "key confirmed, holding returned");
  } else {
    ticks_until(T + 1010 * XMS);
    CHECK(log_has("QUALIFICATION_LOST") && (!R(sA) || (R(sA)->phase == DL_FAILED && !R(sA)->authorized_set)),
          "the re-armed task fails as an ARMED task that lost its qualification (QUALIFICATION_LOST, never authorized)");
    CHECK(log_has("UNAUTHORIZED_FAILURE_COLLECTED"), "then collected");
  }
  dump_records("end");
  return 0;
}
/* the registry is full (host build with -DEBAR_MAT_MAX=2): the next offer is refused, nothing is derived for it; when
 * one UE context ends, the next offer is accepted. */
static int registry_full(void)
{
  printf("== registry full (EBAR_MAT_MAX=%d)\n", (int)EBAR_MAT_MAX);
  boot_policies("samecell-fallback", true, true);
  int s[3]; for (int k = 0; k < 3; k++) s[k] = ue_new(5 + (k == 2 ? 2 : 0), 0x4601 + k);
  advance(5 * XMS); T = vclock_ns;
  arm(s[0], T + 1000 * XMS, 3); arm(s[1], T + 1100 * XMS, 1);
  CHECK(log_count("MATERIAL_REGISTERED") == 2 && R(s[0]) && R(s[1]), "two materials registered: the registry is full");
  const int d0 = X.derivations;
  (void)arm(s[2], T + 1200 * XMS, 3);
  CHECK(!for_ue(U(s[2])) && log_has("reason=material_registry_full") && log_has("event=PREPARE_REJECTED"),
        "the third UE's offer is refused (PREPARE_REJECTED, PREPARE_REJECTED_DETAIL reason=material_registry_full): no record");
  X.pci = 9; X.arfcn = 620000; advance(200 * XMS); sA = s[2];
  (void)xn(s[2]);
  CHECK(X.derivations == d0 && !log_has("DERIVATION_PAIR_STORED"), "an Xn handover of that UE derives nothing from its NH (plain handover, horizontal)");
  U(s[2])->ho_context = NULL;   /* that preparation ends (model) */
  amf_release(U(s[0])->rrc_ue_id); f1_round(); du_fire_release_timers(); deliver_completes();
  CHECK(log_has("MATERIAL_ENDED"), "the first UE context ends: its registry entry is dropped");
  cmd(0, U(s[2])->rrc_ue_id, 0, 0, 0, 0);
  CHECK(for_ue(U(s[2])) != NULL && log_count("MATERIAL_REGISTERED") == 3, "the next offer of the third UE is accepted and registered");
  dump_records("end");
  return 0;
}
/* the derivation-pair predicate refuses off the owning thread, and for a live task whose registry entry is missing. */
static bool off_answer;
static void *off_thread_call(void *a) { off_answer = nr_ebar_dl_derivation_allowed(U(*(int *)a), 9, 620000); return NULL; }
static int pair_check_unknown(void)
{
  printf("== pair predicate: off the owning thread, and a live task without a registry entry\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3);
  CHECK(nr_ebar_dl_derivation_allowed(U(sA), 9, 620000), "on the owning thread, empty set: allowed");
  pthread_t th; off_answer = true; pthread_create(&th, NULL, off_thread_call, &sA); pthread_join(th, NULL);
  CHECK(!off_answer && log_has("DERIVATION_ALLOWED"), "off the owning thread: refused, with the off-thread event");
  memset(mat, 0, sizeof mat);   /* the registry entry of A's live material is missing */
  CHECK(!nr_ebar_dl_derivation_allowed(U(sA), 9, 620000) && log_has("DERIVATION_PAIR_UNKNOWN"),
        "a live task of the present material without a registry entry: refused (DERIVATION_PAIR_UNKNOWN)");
  nr_ebar_dl_derivation_made(U(sA), 9, 620000);
  CHECK(log_has("DERIVATION_PAIR_NOT_STORED"), "a derivation with no entry to store it in: an error line (DERIVATION_PAIR_NOT_STORED)");
  dump_records("end");
  return 0;
}
/* ===== record lookup and further scenarios ===== */
static const ebar_dl_record *find_op(uint64_t op) { for (size_t i = 0; i < cell.count; i++) if (cell.records[i].task.id.operation == op) return &cell.records[i]; return NULL; }
/* an unauthorized failure on a message path, then another UE's offer calls the collection before the tick */
static int reported_before_collection(void)
{
  printf("== reported before collection\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); advance(5 * XMS); T = vclock_ns;
  const uint64_t op = arm(sA, T + 2000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(1845 * XMS); CHECK(xn(sA), "Xn takeover at T+1850");
  advance(760 * XMS); xn_refused(sA);   /* T+2610: after the last authorization: fails as an ARMED task, no tick yet */
  CHECK(find_op(op) && find_op(op)->phase == DL_FAILED && !log_has("event=OBLIGATION_FAILED"), "A FAILED before authorization on the message path; not reported yet");
  arm(sB, vclock_ns + 300 * XMS, 1);   /* B's prepare() calls the collection */
  CHECK(log_count("event=OBLIGATION_FAILED") == 1 && (!find_op(op) || binds[find_op(op) - cell.records].terminal_reported),
        "A's failure is reported (OBLIGATION_FAILED) before, or instead of, any collection of its record");
  dump_records("end"); return 0;
}
/* while the re-install is pending (one tick) the task exists */
static int pending_reinstall_is_task(void)
{
  printf("== the pending re-install is a task\n");
  boot_policies("samecell-fallback", true, false);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 400 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  advance(205 * XMS); xn_refused(sA);   /* T+405: after the planned start: the re-install waits for the next tick */
  CHECK(log_has("XN_REARM_DEFERRED") && R(sA) && R(sA)->phase == DL_UNARMED, "re-install deferred: record UNARMED until the next tick");
  const int plain0 = log_count("XN_HO_PLAIN");
  const bool locked = nr_ebar_dl_material_locked(U(sA)), nh = nr_ebar_dl_nh_allowed(U(sA));
  X.pci = 10; const bool x2 = xn(sA);
  CHECK(locked && !nh && log_count("XN_HO_PLAIN") == plain0 && (!x2 || (R(sA) && R(sA)->phase == DL_RUNNING)),
        "material locked, NH not available outside the account; an Xn request is not let through as for no task: it is refused or carries the (re-installed) task (locked=%d nh=%d xn=%d)", locked, nh, x2);
  /* the key count (collection off): a path outside the account that the NH predicate lets through takes the NH and
   * sends a key; the task then sends its own.  Exactly one key of this NH may reach the UE. */
  int keys = 0;
  if (nh) { keys++; U(sA)->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACTIVATED; ebar_test_log("HOST key #%d to the UE: NH taken outside the account\n", keys); }
  if (x2) { xn_commit(sA); keys++; ebar_test_log("HOST key #%d to the UE: Handover Command of the re-installed task\n", keys); }
  else {
    run_until_started(sA);
    if (R(sA) && R(sA)->authorized_set && R(sA)->phase == DL_RUNNING) { keys++; ebar_test_log("HOST key #%d to the UE: the task's dedicated refresh\n", keys); }
  }
  CHECK(keys == 1, "exactly one key of the NH reaches the UE (keys=%d)", keys);
  dump_records("end"); return 0;
}
/* the re-install meets a transient reason (the source handover context is dropped two ticks late) */
static int reinstall_transient(void)
{
  printf("== re-install retried over a transient reason\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 400 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  advance(205 * XMS);
  ebar_test_log("HOST XN <- HANDOVER_PREPARATION_FAILURE cu_ue=%u (source context dropped two ticks later)\n", U(sA)->rrc_ue_id);
  nr_ebar_dl_xn_ho_failed(U(sA), EBAR_DL_XN_FAIL_PREPARATION);
  advance(5 * XMS); tick(); advance(5 * XMS); tick();
  U(sA)->ho_context = NULL; advance(5 * XMS); tick();
  CHECK(R(sA) && R(sA)->phase == DL_ARMED && log_has("start=reinstalled"), "re-installed once the transient reason (ue_not_ready) has cleared");
  dump_records("end"); return 0;
}
/* the Release Complete of the source DU context answers a command of another sender */
static int settle_by_instance(void)
{
  printf("== settlement by the DU context instance, not the sender\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  U(sA)->ho_context->source->du_ue_id = 0x4601;
  advance(50 * XMS); xn_commit(sA); advance(100 * XMS); xn_release_from_target(sA);
  gNB_RRC_UE_t *u = U(sA);
  f1ap_ue_context_rel_cmd_t c = {.gNB_CU_ue_id = u->rrc_ue_id, .gNB_DU_ue_id = 0x4601, .cause_value = 5};
  uint64_t serial = 0; cur_sender = "S6(AMF release, crossing)"; cur_object = u->ebar_object;
  if (nr_ebar_rs_begin_cmd(u->ebar_object, 5, &c, 6, &serial) == EBAR_RS_SEND) host_release_command(5, &c);
  cur_sender = "?"; cur_object = 0; f1_round();
  CHECK(log_has("XN_SETTLED"), "the Release Complete of the UE's source DU context settles the permit although it answers another sender's command");
  dump_records("end"); return 0;
}
/* the tick is late around authorization + L; another UE's install runs the core's watchdog first */
static int expiry_before_core(void)
{
  printf("== expiry before every core call\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  arm(sB, T + 2000 * XMS, 1);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  advance(795 * XMS);   /* T+995: the tick is late by J; the expiry instant T+975 has passed, reserved_end T+1000 not yet */
  binding *bb = for_ue(U(sB)); cmd(1, U(sB)->rrc_ue_id, bb->id.operation, T + 2100 * XMS, 1, cell.version);   /* another UE's install: core watchdog */
  CHECK(log_has("XN_PREPARATION_EXPIRED") && R(sA) && !R(sA)->authorized_set,
        "the expiry ran before the core's watchdog: A re-armed or failed before authorization, not as an overrun after authorization");
  dump_records("end"); return 0;
}
/* the adapter is later than J: no call between the expiry (T+990) and reserved_end (T+1000); the next call is the
 * tick at T+1015.  Outside the timing assumption: the record fails after its authorization; no key reached the UE;
 * the NH is not restored into the failed record; the preparation is cancelled toward the target; the permit is
 * returned. */
static int expiry_beyond_jitter(void)
{
  printf("== adapter later than J\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  const uint64_t op = arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  const int c0 = n_cancel, rs0 = log_count("FRESH_NH_RESTORED");
  advance(815 * XMS); tick();   /* T+1015 */
  const ebar_dl_record *r = find_op(op);
  CHECK(log_has("XN_PREPARATION_EXPIRED") && n_cancel == c0 + 1, "the preparation is cancelled toward the target (Handover Cancel)");
  CHECK(log_has("event=OBLIGATION_FAILED") && (!r || (r->phase == DL_FAILED && r->authorized_set)),
        "the record fails after its authorization (reported)");
  CHECK(log_count("FRESH_NH_RESTORED") == rs0 && U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACTIVATED,
        "the NH is not restored into the failed record");
  CHECK(!log_has("HANDOVER_REQUEST_ACK") && X.derivations == 1, "no key reached the UE (no Handover Command; the one derivation went to the target only)");
  CHECK(n_amf_req >= 1, "as for every failure after authorization: the context is retired (UE Context Release Request to the AMF)");
  advance(20 * XMS); amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round();
  for (int i = 0; i < 4; i++) { advance(5 * XMS); tick(); }
  r = find_op(op);
  CHECK(!r || r->resource_released, "the permit is returned with the release of the retired context (AMF Release Command, F1 Release Complete)");
  dump_records("end"); return 0;
}
/* at the bound: no adapter call from the authorization until the code's own expiry instant + J (the tick is late by
 * exactly J); then the tick.  Within the timing assumption: cancelled toward the target and re-armed, no failure, no
 * key reached the UE. */
static int expiry_tick_late_by_jitter(void)
{
  printf("== the tick late by exactly J\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  const uint64_t op = arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  const binding *b = for_ue(U(sA));
  const uint64_t expiry = b->xn_prep_started + g_xn_prep_hold_ns, at = expiry + DL_PROFILE_JITTER_MS * XMS;
  printf("  expiry T+%" PRIu64 " ms (hold %" PRIu64 " ms), tick at T+%" PRIu64 ", reserved_end T+%" PRIu64 "\n",
         MSOF(expiry - T), g_xn_prep_hold_ns / XMS, MSOF(at - T), MSOF(R(sA)->reserved_end - T));
  const int c0 = n_cancel;
  advance(at - vclock_ns); tick();
  const ebar_dl_record *r = find_op(op);
  CHECK(log_has("XN_PREPARATION_EXPIRED") && n_cancel == c0 + 1, "cancelled toward the target (Handover Cancel)");
  CHECK(r && (r->phase == DL_ARMED || r->phase == DL_UNARMED) && !r->authorized_set && !log_has("event=OBLIGATION_FAILED") && !log_has("XN_REARM_TOO_LATE"),
        "re-armed, no failure (phase=%d)", r ? (int)r->phase : -1);
  CHECK(!log_has("HANDOVER_REQUEST_ACK") && U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING,
        "no key reached the UE; the NH is pending again for the task");
  dump_records("end"); return 0;
}
/* the target's Handover Preparation Failure is handled after the expiry instant and before the first tick after it.
 * nr_ebar_dl_xn_ho_failed() runs the expiry scan first, which cancels the preparation and drops the handover context;
 * the handler (rrc_gNB_process_xnap_handover_failure(), not compiled here) therefore re-reads ue->ho_context before it
 * finalizes.  The scenario shows the state the handler sees after the call. */
static int failure_in_expiry_window(void)
{
  printf("== Preparation Failure inside the expiry window\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  const binding *b = for_ue(U(sA));
  const uint64_t expiry = b->xn_prep_started + g_xn_prep_hold_ns;
  advance(expiry - vclock_ns + 1 * XMS);   /* 1 ms after the expiry instant, no tick yet */
  CHECK(U(sA)->ho_context != NULL, "before the answer: the source handover context is open");
  ebar_test_log("HOST XN <- HANDOVER_PREPARATION_FAILURE cu_ue=%u (handler: nr_ebar_dl_xn_ho_failed, then finalize if still open)\n", U(sA)->rrc_ue_id);
  const int c0 = n_cancel;
  nr_ebar_dl_xn_ho_failed(U(sA), EBAR_DL_XN_FAIL_PREPARATION);
  const bool open_after = U(sA)->ho_context != NULL;
  CHECK(!open_after && log_has("XN_PREPARATION_EXPIRED") && n_cancel == c0 + 1,
        "the call ran the expiry scan, which cancelled the preparation and dropped the context: the handler does not finalize again");
  CHECK(log_count("event=XN_REARMED") == 1 && R(sA) && R(sA)->phase == DL_ARMED, "re-armed once (by the scan); the failure report finds no ride");
  if (open_after) U(sA)->ho_context = NULL;   /* the handler's finalize of an open context */
  dump_records("end"); return 0;
}
/* a task fails after an Xn arrival.  released: the release went out at the arrival -> no cleanup call, no record,
 * nothing sent.  retry: the arrival release could not be queued and is being retried -> the cleanup still owns the
 * tuple and sends exactly one release. */
static int failed_after_arrival(bool retry)
{
  printf("== cleanup after an Xn arrival (%s)\n", retry ? "arrival release being retried" : "released at the arrival");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 2000 * XMS, 3);
  if (retry) { prev_source(sA); U(sA)->test_path_switch.xn_source_released = true; U(sA)->test_path_switch.xn_source_release_retry = true;
               ebar_test_log("HOST arrival release not queued: retried at the next tick (model)\n"); }
  else released_at_arrival(sA);
  const int src0 = n_src_release;
  X.pci = 9; X.arfcn = 620000; advance(1845 * XMS); CHECK(xn(sA), "Xn takeover at T+1850");
  advance(760 * XMS); xn_refused(sA); advance(5 * XMS); tick();   /* after the last authorization: the task fails */
  CHECK(log_has("event=OBLIGATION_FAILED"), "the task failed and was reported");
  CHECK(!log_has("SOURCE_RELEASE_SKIPPED_OWNER_MISMATCH"), "no cleanup record");
  CHECK(n_src_release == src0 + (retry ? 1 : 0), retry ? "the cleanup sends the one release still owed" : "no second release is sent");
  dump_records("end"); return 0;
}
/* the NH take is refused after the authorization, inside the guard zone of the planned start */
static int take_refused_rearm(void)
{
  printf("== refused take goes through the re-arm\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 400 * XMS, 3); released_at_arrival(sA);
  setenv("HOST_TAKE_FAIL", "1", 1);
  X.pci = 9; X.arfcn = 620000; advance(390 * XMS);   /* T+395 */
  CHECK(!xn(sA) && log_has("XN_TAKE_REFUSED"), "authorized, then the take is refused");
  advance(5 * XMS); tick();
  CHECK(R(sA) && R(sA)->phase == DL_ARMED && binds[rec_of(sA)].ride_origin == EBAR_DL_RIDE_NONE && !xn_ride_ticket.active,
        "re-armed through the re-install (no stale ride origin or ticket)");
  dump_records("end"); return 0;
}
/* an N2 trigger discharges the task but the UE object stays: its material and its derivation-pair set stay */
static int n2_trigger_keeps_registry(void)
{
  printf("== the registry outlives an N2 trigger whose preparation fails\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn preparation toward P");
  advance(100 * XMS); xn_refused(sA);
  CHECK(log_has("DERIVATION_PAIR_STORED") && R(sA)->phase == DL_ARMED, "refused: re-armed, P stored");
  ebar_test_log("HOST N2 trigger (rrc_gNB_mobility.c): task discharge; the Handover Required is not queued; the UE object stays\n");
  nr_ebar_dl_context_discharge(U(sA));  /* the call rrc_gNB_mobility.c makes at an N2 trigger */
  for (int i = 0; i < 3; i++) { advance(5 * XMS); tick(); }
  cmd(0, U(sA)->rrc_ue_id, 0, 0, 0, 0);
  binding *b = for_ue(U(sA));
  CHECK(b != NULL, "second offer of the same material accepted");
  if (b) cmd(1, U(sA)->rrc_ue_id, b->id.operation, vclock_ns + 400 * XMS, 3, cell.version);
  advance(50 * XMS); const int d0 = X.derivations;
  const bool again = xn(sA);
  CHECK(!again && X.derivations == d0 && log_has("executor=xn"), "an Xn request toward P is refused by the pair check (the set survives)");
  dump_records("end"); return 0;
}
/* the kept start is refused; the re-install from the present instant is tried and admitted */
static int kept_start_refused_reinstall(void)
{
  printf("== kept start refused, re-install from the present instant admitted\n");
  boot_policies("samecell-fallback", true, true);
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1000 * XMS, 3); released_at_arrival(sA);
  X.pci = 9; X.arfcn = 620000; advance(195 * XMS); CHECK(xn(sA), "Xn takeover at T+200");
  advance(50 * XMS); arm(sB, T + 1150 * XMS, 1);   /* B overlaps A's original reservation only */
  CHECK(R(sB) && R(sB)->phase == DL_ARMED, "UE B ARMED at T+1150");
  advance(50 * XMS); xn_refused(sA); advance(5 * XMS); tick();
  CHECK(R(sA) && R(sA)->phase == DL_ARMED && log_has("start=reinstalled"), "keeping the start is refused (B), the re-install from the present instant is admitted");
  dump_records("end"); return 0;
}
static int run_scenario(const char *name)
{
  if (!strcmp(name, "reported_before_collection")) return reported_before_collection();
  if (!strcmp(name, "pending_reinstall_is_task")) return pending_reinstall_is_task();
  if (!strcmp(name, "reinstall_transient")) return reinstall_transient();
  if (!strcmp(name, "settle_by_instance")) return settle_by_instance();
  if (!strcmp(name, "expiry_before_core")) return expiry_before_core();
  if (!strcmp(name, "take_refused_rearm")) return take_refused_rearm();
  if (!strcmp(name, "expiry_beyond_jitter")) return expiry_beyond_jitter();
  if (!strcmp(name, "expiry_tick_late_by_jitter")) return expiry_tick_late_by_jitter();
  if (!strcmp(name, "failure_in_expiry_window")) return failure_in_expiry_window();
  if (!strcmp(name, "failed_after_arrival_released")) return failed_after_arrival(false);
  if (!strcmp(name, "failed_after_arrival_retry")) return failed_after_arrival(true);
  if (!strcmp(name, "n2_trigger_keeps_registry")) return n2_trigger_keeps_registry();
  if (!strcmp(name, "kept_start_refused_reinstall")) return kept_start_refused_reinstall();
  if (!strcmp(name, "registry_full")) return registry_full();
  if (!strcmp(name, "pair_check_unknown")) return pair_check_unknown();
  if (!strcmp(name, "ack_not_dispatched")) return ack_not_dispatched(false);
  if (!strcmp(name, "ack_not_dispatched_path_gone")) return ack_not_dispatched(true);
  memset(&X, 0, sizeof X);
  static const char *endings[] = {"refused", "send_failed", "expired"};
  for (int e = 0; e < 3; e++) {
    char n[64];
    snprintf(n, sizeof n, "rearm_%s_before_admitted", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "before", true);
    snprintf(n, sizeof n, "rearm_%s_before_not_admitted", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "before", false);
    snprintf(n, sizeof n, "rearm_%s_after_admitted", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "after", true);
    snprintf(n, sizeof n, "rearm_%s_late_admitted", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "late", true);
    snprintf(n, sizeof n, "rearm_%s_late_not_admitted", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "late", false);
    snprintf(n, sizeof n, "rearm_%s_past_last_authorize", endings[e]); if (!strcmp(name, n)) return rearm_after_ending(endings[e], "past", false);
  }
  if (!strcmp(name, "committed_no_arrival")) return committed_without_release(false);
  if (!strcmp(name, "committed_reestablishment")) return committed_without_release(true);
  if (!strcmp(name, "confirmed_settlement")) return confirmed_settlement();
  if (!strcmp(name, "pair_check_xn")) return pair_check("xn");
  if (!strcmp(name, "pair_check_f1_dedicated")) return pair_check("f1_dedicated");
  if (!strcmp(name, "pair_check_f1_takeover")) return pair_check("f1_takeover");
  if (!strcmp(name, "pair_check_serving_cell")) return pair_check("serving_cell");
  if (!strcmp(name, "step_order")) return step_order();
  if (!strcmp(name, "collected_reoffer")) return collected_failure("reoffer");
  if (!strcmp(name, "collected_no_reoffer")) return collected_failure("no_reoffer");
  if (!strcmp(name, "collected_ue_gone")) return collected_failure("ue_gone");
  if (!strcmp(name, "committed_not_collected")) return committed_not_collected();
  if (!strcmp(name, "xn_gate_without_vertical_switch")) return xn_gate(false);
  if (!strcmp(name, "xn_gate_with_vertical_switch")) return xn_gate(true);
  printf("unknown scenario %s\n", name); return 2;
}
