/* Re-planning of other UEs' reservations at a handover request, through the CU adapter, for the release-handling
 * host (host.c, -DRELEASE_STATE -DEBAR_ROOM_TEST_SEAM '-DSCEN_FILE="scen_replanning.c"').  The scenarios whose name
 * ends in _off run with OAI_EBAR_T_NO_MAKE_ROOM=1, which turns re-planning off.  Carrier samecell-fallback, K = 1,
 * C = 2, guard 10 ms.
 * T = the instant the refreshes are installed.  A = UE at DU-A whose request is admitted; B = UE at DU-C with a
 * dedicated refresh (local=1) planned at T + 800 ms; C = UE at DU-B without a refresh.  A request at T + 100 ms
 * holds the resource over [T + 100, T + 900) and meets B's reservation [T + 800, T + 1620). */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"

static void setup_sent(int s)
{
  gNB_RRC_UE_t *u = U(s); assert(u->ho_context);
  u->ho_context->source->cell = rrc_get_pcell_for_ue(&g_rrc, u);
  u->ho_context->source->du_ue_id = f1tab[u->rrc_ue_id].d.secondary_ue;
  nr_ebar_dl_ho_target_setup_sent(u, u->ho_context->target->cell->assoc_id, u->rrc_ue_id);
}
static bool setup_answer(int s, uint32_t tid)
{
  gNB_RRC_UE_t *u = U(s); const int32_t ta = u->ho_context->target->cell->assoc_id;
  du_create(ta, tid, u->ebar_object, u->rrc_ue_id);
  if (nr_ebar_dl_ho_setup_answer(ta, u->rrc_ue_id, tid, true)) return true;
  u->ho_context->target->du_ue_id = tid;
  nr_ebar_rs_context_learned(ta, tid);
  nr_ebar_dl_ho_target_learned(u, ta, tid);
  return false;
}
static void ho_execute(int s)
{
  gNB_RRC_UE_t *u = U(s); const nr_rrc_cell_container_t *t = u->ho_context->target->cell; const uint32_t tid = u->ho_context->target->du_ue_id;
  cur_sender = "S7(HO complete)"; cur_object = u->ebar_object;
  nr_rrc_f1_ho_complete(&g_rrc, u);
  cur_sender = "?"; cur_object = 0;
  f1tab[u->rrc_ue_id].d = (f1_ue_data_t){.secondary_ue = tid, .e1_assoc_id = -1, .du_assoc_id = t->assoc_id};
  u->ho_context = NULL;
  f1_round();
}
static ebar_dl_ho_verdict request(int s, nr_rrc_cell_container_t *to)
{
  const int before = n_ue_ctx_setup;
  nr_rrc_trigger_f1_ho(&g_rrc, U(s), rrc_get_pcell_for_ue(&g_rrc, U(s)), to);
  return n_ue_ctx_setup > before ? EBAR_DL_HO_PASS : EBAR_DL_HO_REFUSED;
}
static bool dispatched(int s) { return U(s)->ho_context != NULL; }
static void no_ride(int s)
{ char id[16]; snprintf(id, sizeof id, "%u", U(s)->rrc_ue_id); setenv("OAI_EBAR_T_NO_RIDE_UE", id, 1); setenv("OAI_EBAR_T_NO_RIDE_N", "10", 1); }
/* the same-cell refresh of s ran: key confirmed, the DU retired the exchange (its holding returns) */
static void samecell_finish(int s)
{
  gNB_RRC_UE_t *z = U(s);
  key_confirm(s); z->ebar_samecell.phase = 4; nr_ebar_dl_samecell_retired(z); z->ebar_samecell.phase = 0;
}
/* ticks until the record of s leaves ARMED; returns the instant it was authorized (0 if it did not run) */
static uint64_t run_until_started(int s)
{
  for (int i = 0; i < 1000 && R(s) && R(s)->phase == DL_ARMED; i++) { advance(5 * XMS); tick(); }
  return R(s) && R(s)->authorized_set ? R(s)->authorized : 0;
}
static uint64_t T;
#define MSOF(x) ((uint64_t)((x) / XMS))
static int sA = -1, sB = -1, sC = -1;
static void world(bool rule_on, unsigned localA, uint64_t dueA_ms, uint64_t dueB_ms)
{
  if (!rule_on) setenv("OAI_EBAR_T_NO_MAKE_ROOM", "1", 1);
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback");
  CHECK(log_has("EBAR_ROOM event=POLICY") == !rule_on, "re-planning %s (policy line only when switched off)", rule_on ? "on" : "off");
  sA = ue_new(5, 0x4601); sB = ue_new(7, 0x6001); sC = ue_new(6, 0x4701);
  advance(5 * XMS); T = vclock_ns;
  if (localA) { arm(sA, T + dueA_ms * XMS, localA); tick_object = U(sA)->ebar_object; }
  if (dueB_ms) arm(sB, T + dueB_ms * XMS, 1);
  CHECK((!localA || (R(sA) && R(sA)->phase == DL_ARMED)) && (!dueB_ms || (R(sB) && R(sB)->phase == DL_ARMED)) && !log_has("INSTALL_REJECTED"),
        "installed: A %s, B %s", localA ? "ARMED" : "none", dueB_ms ? "ARMED" : "none");
}
static void line_of(const char *needle)
{ const char *p = strstr(logbuf, needle); if (!p) { note("no line %s", needle); return; } const char *e = strchr(p, '\n'); note("line: %.*s", (int)(e ? e - p : 200), p); }
/* B's dedicated refresh starts at its (new) planned start, is confirmed before d and its holding returns */
static void b_runs_at(uint64_t due)
{
  const uint64_t d = R(sB)->task.endpoint_deadline;
  const uint64_t at = run_until_started(sB);
  CHECK(at >= due && at < due + 10 * XMS && R(sB)->phase == DL_RUNNING && !R(sB)->opportunity, "B's dedicated refresh starts at T+%" PRIu64 " ms (planned T+%" PRIu64 ")",
        MSOF(at - T), MSOF(due - T));
  advance(20 * XMS); samecell_finish(sB);
  CHECK(R(sB)->security_confirmed && R(sB)->confirmed <= d && R(sB)->resource_released, "B's key confirmed before d (T+%" PRIu64 " ms) and its holding returned", MSOF(d - T));
}

/* a request that takes over A's refresh; B's reservation is re-planned */
static int mk_takeover(bool rule_on)
{
  printf("== MK-TAKEOVER rule=%s: A's request carries A's refresh only if B's reservation moves\n", rule_on ? "on" : "off");
  world(rule_on, 3, 2500, 800);
  const uint64_t dueB = R(sB)->due, opB = R(sB)->task.id.operation; const ebar_dl_task taskB = R(sB)->task;
  advance(100 * XMS); tick();
  const uint64_t v0 = cell.version;
  const ebar_dl_ho_verdict v = request(sA, &cell_b);
  if (!rule_on) {
    CHECK(v == EBAR_DL_HO_REFUSED && !dispatched(sA) && log_has("ORDINARY_HO_REFUSED_SOURCE_LOCK"), "refused as without re-planning (ORDINARY_HO_REFUSED_SOURCE_LOCK)");
    CHECK(log_has("stage=resource passed=0 code=5") && !log_has("room=1") && !log_has("EBAR_ROOM event=REPLANNED"), "ride check refused for capacity, nothing re-planned");
    CHECK(R(sB)->due == dueB && cell.version == v0 && R(sA)->phase == DL_ARMED, "B's planned start, the version and A's refresh unchanged");
    return 0;
  }
  CHECK(v == EBAR_DL_HO_PASS && dispatched(sA) && log_has("event=ORDINARY_HO_RIDE") && log_has("room=1"), "the request carries A's refresh (ORDINARY_HO_RIDE, ride check room=1)");
  CHECK(log_count("EBAR_ROOM event=REPLANNED") == 1 && log_has("for_procedure=takeover"), "one REPLANNED line, for the takeover");
  line_of("EBAR_ROOM event=REPLANNED");
  const uint64_t newB = R(sB)->due;
  CHECK(newB == dueB + 100 * XMS && R(sB)->phase == DL_ARMED, "B re-planned T+800 -> T+%" PRIu64 " ms, still ARMED", MSOF(newB - T));
  CHECK(memcmp(&R(sB)->task, &taskB, sizeof taskB) == 0, "B's task (window, deadline, latest start) unchanged");
  CHECK(R(sA)->phase == DL_RUNNING && R(sA)->opportunity && cell.version == v0 + 1, "A runs on the opportunity; version +1 (the install of the re-planned family)");
  { char want[64]; snprintf(want, sizeof want, "version=%" PRIu64, cell.version); CHECK(log_has(want), "the REPLANNED line shows the version after the commit"); }
  /* an install computed on the family before the re-plan */
  const int rej = log_count("event=INSTALL_REJECTED");
  cmd(1, U(sB)->rrc_ue_id, opB, dueB, 1, v0);
  CHECK(log_count("event=INSTALL_REJECTED") == rej + 1 && log_has("code=4") && R(sB)->due == newB, "an install with the version before the re-plan is refused (DL_BAD_VERSION), B keeps T+%" PRIu64, MSOF(newB - T));
  const int armed = log_count("event=ARMED");
  cmd(1, U(sB)->rrc_ue_id, opB, newB, 1, cell.version);
  CHECK(log_count("event=ARMED") == armed + 1 && R(sB)->due == newB, "the same install with the current version is accepted");
  setup_sent(sA); CHECK(!setup_answer(sA, 0x7001), "A's target answers"); key_confirm(sA); ho_execute(sA);
  CHECK(R(sA)->security_confirmed && R(sA)->resource_released, "A's carried refresh confirmed, holding returned");
  b_runs_at(newB);
  dump_records("end");
  return 0;
}
/* a move before A's refresh (install value 7, A's request cannot take the refresh over); B's reservation is re-planned */
static int mk_move_first(bool rule_on)
{
  printf("== MK-MOVE-FIRST rule=%s: A moves first only if B's reservation moves\n", rule_on ? "on" : "off");
  world(rule_on, 7, 2500, 800);
  no_ride(sA);
  const uint64_t dueA = R(sA)->due, dueB = R(sB)->due;
  advance(100 * XMS); tick();
  const uint64_t v0 = cell.version;
  const ebar_dl_ho_verdict v = request(sA, &cell_b);
  if (!rule_on) {
    CHECK(v == EBAR_DL_HO_REFUSED && !log_has("RELOCATION_ADMITTED") && (log_has("event=ORDINARY_DEFERRED") || log_has("event=ORDINARY_REFUSED")),
          "refused for capacity, as without re-planning");
    line_of("event=ORDINARY_DEFERRED"); line_of("event=ORDINARY_REFUSED");
    CHECK(R(sB)->due == dueB && cell.version == v0 && !log_has("EBAR_ROOM event=REPLANNED"), "nothing re-planned, version unchanged");
    return 0;
  }
  CHECK(v == EBAR_DL_HO_PASS && log_has("RELOCATION_ADMITTED") && log_has("event=ORDINARY_BOOKED"), "moved first (RELOCATION_ADMITTED, booked)");
  CHECK(log_count("EBAR_ROOM event=REPLANNED") == 1 && log_has("for_procedure=move_first"), "one REPLANNED line, for the move");
  line_of("EBAR_ROOM event=REPLANNED");
  const uint64_t newB = R(sB)->due;
  CHECK(newB == dueB + 100 * XMS && R(sA)->due == dueA && R(sA)->phase == DL_ARMED, "B re-planned to T+%" PRIu64 " ms; A's own refresh untouched", MSOF(newB - T));
  CHECK(cell.version == v0 + 2, "version +2 (the booking and the install of the re-planned family)");
  setup_sent(sA); CHECK(!setup_answer(sA, 0x7001), "A's target answers"); ho_execute(sA);
  CHECK(log_has("event=ORDINARY_RELEASED"), "the move's permit returned");
  advance(5 * XMS); tick();
  CHECK(log_has("RELOCATION_REQUALIFIED") && R(sA)->due == dueA, "A requalified, planned start kept");
  b_runs_at(newB);
  const uint64_t dA = R(sA)->task.endpoint_deadline;
  const uint64_t atA = run_until_started(sA);
  CHECK(atA >= dueA && atA < dueA + 10 * XMS, "A's dedicated refresh at its planned start");
  advance(20 * XMS); samecell_finish(sA);
  CHECK(R(sA)->security_confirmed && R(sA)->confirmed <= dA, "A's key confirmed before d");
  dump_records("end");
  return 0;
}
/* an ordinary handover of C, a UE without a refresh; B's reservation is re-planned */
static int mk_ordinary(bool rule_on)
{
  printf("== MK-ORDINARY rule=%s: C (no refresh) moves only if B's reservation moves\n", rule_on ? "on" : "off");
  world(rule_on, 0, 0, 800);
  const uint64_t dueB = R(sB)->due;
  advance(100 * XMS); tick();
  const uint64_t v0 = cell.version;
  const ebar_dl_ho_verdict v = request(sC, &cell_a);
  if (!rule_on) {
    CHECK(v == EBAR_DL_HO_REFUSED && !dispatched(sC) && (log_has("event=ORDINARY_DEFERRED") || log_has("event=ORDINARY_REFUSED")), "refused for capacity, as without re-planning");
    line_of("event=ORDINARY_DEFERRED"); line_of("event=ORDINARY_REFUSED");
    CHECK(R(sB)->due == dueB && cell.version == v0 && !log_has("EBAR_ROOM event=REPLANNED"), "nothing re-planned, version unchanged");
    return 0;
  }
  CHECK(v == EBAR_DL_HO_PASS && dispatched(sC) && log_has("ORDINARY_HO_NO_OBLIGATION") && log_has("event=ORDINARY_BOOKED"), "C's handover booked and dispatched");
  CHECK(log_count("EBAR_ROOM event=REPLANNED") == 1 && log_has("for_procedure=ordinary"), "one REPLANNED line, for the ordinary handover");
  line_of("EBAR_ROOM event=REPLANNED");
  const uint64_t newB = R(sB)->due;
  CHECK(newB == dueB + 100 * XMS && cell.version == v0 + 2, "B re-planned to T+%" PRIu64 " ms; version +2", MSOF(newB - T));
  setup_sent(sC); CHECK(!setup_answer(sC, 0x7201), "C's target answers"); ho_execute(sC);
  CHECK(log_has("event=ORDINARY_RELEASED"), "C's permit returned");
  b_runs_at(newB);
  return 0;
}
/* no plan: B (T+900) can move only into D's reservation (T+1720), which is not in the minimal set */
static int mk_no_plan(bool rule_on)
{
  printf("== MK-NO-PLAN rule=%s: B cannot be placed; C's request is refused as before\n", rule_on ? "on" : "off");
  world(rule_on, 0, 0, 900);
  const int sD = ue_new(7, 0x6002); arm(sD, T + 1720 * XMS, 1);
  CHECK(R(sD) && R(sD)->phase == DL_ARMED, "D installed at T+1720 ms");
  const uint64_t dueB = R(sB)->due, dueD = R(sD)->due;
  advance(200 * XMS); tick();
  const uint64_t v0 = cell.version;
  CHECK(request(sC, &cell_a) == EBAR_DL_HO_REFUSED && !dispatched(sC), "C's request refused");
  CHECK(!log_has("EBAR_ROOM event=REPLANNED") && R(sB)->due == dueB && R(sD)->due == dueD && cell.version == v0, "nothing re-planned, version unchanged");
  line_of("event=ORDINARY_DEFERRED"); line_of("event=ORDINARY_REFUSED");
  return 0;
}
/* about to start: B's planned start is within now + guard when C asks */
static int mk_frozen(void)
{
  printf("== MK-ABOUT-TO-START: B's planned start is within now + guard; it is not moved\n");
  world(true, 0, 0, 800);
  const uint64_t dueB = R(sB)->due;
  advance(795 * XMS);
  const uint64_t v0 = cell.version;
  CHECK(request(sC, &cell_a) == EBAR_DL_HO_REFUSED && !dispatched(sC), "C's request (5 ms before B's start) refused");
  CHECK(!log_has("EBAR_ROOM event=REPLANNED") && R(sB)->due == dueB && cell.version == v0, "B not moved, version unchanged");
  b_runs_at(dueB);
  return 0;
}
/* margin: B (T+1500) could only move to T+1800, later than its latest start - 800 ms (T+1780) */
static int mk_margin(void)
{
  printf("== MK-MARGIN: the only start that fits is later than latest start - 800 ms\n");
  world(true, 0, 0, 1500);
  const uint64_t dueB = R(sB)->due;
  const uint64_t latest = R(sB)->task.last_authorize - R(sB)->task.jitter;
  advance(1000 * XMS); tick();
  const uint64_t v0 = cell.version;
  CHECK(request(sC, &cell_a) == EBAR_DL_HO_REFUSED && !dispatched(sC) && !log_has("EBAR_ROOM event=REPLANNED"), "C's request refused, nothing re-planned");
  CHECK(R(sB)->due == dueB && cell.version == v0, "B unchanged, version unchanged");
  /* the same decision without the margin finds T+1800 (a probe: commit = false leaves the cell unchanged) */
  ebar_dl_cell before = cell; ebar_room_params m0 = room_prm; m0.margin = 0; ebar_room_report rep;
  ebar_dl_id pid = {cell.session, ord_ctx_of(U(sC)), U(sC)->rrc_ue_id + 1, ordinary_serial + 1};
  const ebar_dl_result rc = ebar_room_admit(&cell, EBAR_ROOM_BOOKING, pid, U(sC)->ebar_deadline_context, vclock_ns, DL_CAPACITY, &m0, false, &room_hooks, &rep);
  note("probe without the margin: rc=%d outcome=%s others=%zu set=%zu moves=%zu new=T+%" PRIu64 " p_rc=%d", (int)rc, ebar_room_outcome_name(rep.outcome), rep.candidates_considered, rep.set_size, rep.nmoves, rep.nmoves ? MSOF(rep.moves[0].new_due - T) : 0, (int)rep.p_rc);
  CHECK(memcmp(&before, &cell, sizeof before) == 0, "the probe changed nothing");
  CHECK(rc == DL_OK && rep.nmoves == 1 && rep.moves[0].new_due == T + 1800 * XMS && T + 1800 * XMS <= latest && T + 1800 * XMS > latest - 800 * XMS,
        "without the margin B would move to T+1800 ms (latest start T+%" PRIu64 " ms)", MSOF(latest - T));
  return 0;
}

/* ---- the check at the commit instant (seam: the host defines EBAR_ROOM_TEST_SEAM; the hook calls this first) ---- */
static uint64_t seam_advance;   /* virtual time that passes between the decision and the commit check */
void ebar_room_test_before_commit(void) { advance(seam_advance); }
static int open_ord_binds(void) { int n = 0; for (size_t i = 0; i < EBAR_DL_ORD_MAX; i++) n += ord_binds[i].active; return n; }
/* C's ordinary handover with B re-planned; the commit check passes (5 ms) or refuses (11 ms > guard) */
static int mk_commit_ordinary(uint64_t adv_ms)
{
  printf("== MK-COMMIT-ORDINARY: %" PRIu64 " ms pass between the decision and the commit check (guard 10 ms)\n", adv_ms);
  world(true, 0, 0, 800);
  const uint64_t dueB = R(sB)->due;
  advance(100 * XMS); tick();
  const uint64_t v0 = cell.version, started = vclock_ns; const int ob0 = open_ord_binds();
  seam_advance = adv_ms * XMS;
  const ebar_dl_ho_verdict v = request(sC, &cell_a);
  seam_advance = 0;
  if (adv_ms <= 10) {
    CHECK(v == EBAR_DL_HO_PASS && dispatched(sC) && log_count("EBAR_ROOM event=REPLANNED") == 1 && !log_has("COMMIT_REFUSED"), "committed");
    CHECK(R(sB)->due == dueB + 100 * XMS && cell.version == v0 + 2 && cell.last_clock == started + adv_ms * XMS, "B re-planned; last_clock = the commit instant (T+%" PRIu64 " ms)", MSOF(cell.last_clock - T));
    return 0;
  }
  CHECK(v == EBAR_DL_HO_REFUSED && !dispatched(sC) && log_has("EBAR_ROOM event=COMMIT_REFUSED") && log_has("reason=elapsed"), "commit refused (reason=elapsed)");
  line_of("EBAR_ROOM event=COMMIT_REFUSED");
  CHECK((log_has("event=ORDINARY_DEFERRED") || log_has("event=ORDINARY_REFUSED")) && log_has("reason=capacity") && !log_has("EBAR_ROOM event=REPLANNED"),
        "the request keeps the refusal it has without re-planning (reason=capacity)");
  line_of("event=ORDINARY_DEFERRED");
  CHECK(R(sB)->due == dueB && cell.version == v0 && !pending_ord_active && open_ord_binds() == ob0 && !log_has("event=ORDINARY_BOOKED"),
        "nothing changed: B's start, the version, no booking, no binding slot, no pending booking");
  return 0;
}
/* the ride check finds room, the commit is refused: the request is refused cleanly (no ticket, no dispatch) */
static int mk_commit_takeover_refused(void)
{
  printf("== MK-COMMIT-TAKEOVER: the ride check finds room, the commit check refuses (11 ms)\n");
  world(true, 3, 2500, 800);
  const uint64_t dueB = R(sB)->due;
  advance(100 * XMS); tick();
  const uint64_t v0 = cell.version;
  seam_advance = 11 * XMS;
  const ebar_dl_ho_verdict v = request(sA, &cell_b);
  seam_advance = 0;
  CHECK(log_has("room=1") && log_has("EBAR_ROOM event=COMMIT_REFUSED") && log_has("reason=elapsed") && log_has("AUTHORIZE_REJECTED"),
        "ride check room=1, commit refused (elapsed), AUTHORIZE_REJECTED");
  CHECK(v == EBAR_DL_HO_REFUSED && !dispatched(sA) && !dispatch_ticket.active && log_has("ORDINARY_HO_REFUSED_SOURCE_LOCK"),
        "the request is refused as a non-carried request of local=3 (SOURCE_LOCK); no dispatch, no open ticket");
  binding *bA = for_ue(U(sA));
  CHECK(R(sA)->phase == DL_ARMED && !R(sA)->resource_held && bA->ride_origin == EBAR_DL_RIDE_NONE && !bA->relocation_pending,
        "A's refresh stays ARMED, nothing held, no ride origin recorded");
  CHECK(R(sB)->due == dueB && cell.version == v0 && !log_has("EBAR_ROOM event=REPLANNED"), "B unchanged, version unchanged");
  return 0;
}
/* the watchdog at the commit instant changes the account (D's holding overruns 1 ms before the commit) */
static int mk_commit_watchdog(void)
{
  printf("== MK-COMMIT-WATCHDOG: K = 2, C = 1; D's holding ends between the decision and the commit\n");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1);
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback"); cell.cap_c = 1;
  sB = ue_new(7, 0x6001); sC = ue_new(6, 0x4701); const int sD = ue_new(7, 0x6002);
  const uint64_t SL = 450 * XMS;
  advance(5 * XMS); advance((SL + 100 * XMS - (vclock_ns + 845 * XMS) % SL) % SL);   /* the request falls 100 ms into a slot */
  T = vclock_ns;
  arm(sD, T + 50 * XMS, 1); arm(sB, T + 865 * XMS, 1);
  CHECK(R(sD) && R(sD)->phase == DL_ARMED && R(sB) && R(sB)->phase == DL_ARMED, "D (T+50) and B (T+865) installed");
  advance(50 * XMS); tick();
  CHECK(R(sD)->phase == DL_RUNNING && R(sD)->authorized == T + 50 * XMS, "D's dedicated refresh runs from T+50 ms (holding until T+850)");
  advance(795 * XMS);
  const uint64_t dueB = R(sB)->due;
  seam_advance = 6 * XMS;
  const ebar_dl_ho_verdict v = request(sC, &cell_a);
  seam_advance = 0;
  CHECK(log_has("EBAR_ROOM event=COMMIT_REFUSED") && log_has("reason=watchdog_changed"), "commit refused (reason=watchdog_changed)");
  line_of("EBAR_ROOM event=COMMIT_REFUSED");
  CHECK(v == EBAR_DL_HO_REFUSED && !dispatched(sC) && R(sB)->due == dueB && !log_has("EBAR_ROOM event=REPLANNED"), "the request is refused, B unchanged");
  CHECK(R(sD)->phase == DL_FAILED, "D's overrun is in the account (the watchdog ran at the commit instant, as on the install path)");
  return 0;
}
/* the two start conditions of the check, on the CU's hook directly (white box; a decision cannot produce them
 * without more than a guard passing, which the elapsed condition already refuses) */
static int mk_commit_guard(void)
{
  printf("== MK-COMMIT-GUARD: old or new start inside commit + guard\n");
  world(true, 0, 0, 800);
  advance(100 * XMS);
  ebar_dl_cell fam = cell; ebar_room_report rep = {0}; rep.nmoves = 1;
  const uint64_t now = vclock_ns, v0 = cell.version;
  room_commit = (__typeof__(room_commit)){.started = now, .version = cell.version, .procedure = "test", .ue = 3, .operation = 1};
  rep.moves[0] = (ebar_room_move){R(sB)->task.id.operation, R(sB)->task.id.context, now + 10 * XMS, now + 500 * XMS};
  CHECK(room_precommit(NULL, &cell, &fam, &rep) != DL_OK && log_has("reason=old_start_in_guard"), "old start = commit + guard: refused (old_start_in_guard)");
  rep.moves[0] = (ebar_room_move){R(sB)->task.id.operation, R(sB)->task.id.context, now + 500 * XMS, now + 10 * XMS};
  CHECK(room_precommit(NULL, &cell, &fam, &rep) != DL_OK && log_has("reason=new_start_in_guard"), "new start = commit + guard: refused (new_start_in_guard)");
  rep.moves[0] = (ebar_room_move){R(sB)->task.id.operation, R(sB)->task.id.context, now + 11 * XMS, now + 11 * XMS};
  ebar_dl_cell copy = cell;
  CHECK(room_precommit(NULL, &copy, &fam, &rep) != DL_OK && log_has("reason=not_cu_cell"), "a copy of the cell is refused (not_cu_cell)");
  CHECK(room_precommit(NULL, &cell, &fam, &rep) == DL_OK && fam.last_clock == now && cell.version == v0, "both starts later than commit + guard: accepted, last_clock = commit");
  return 0;
}

/* ---- three cases that the adapter suite and portable/current_contract.c run with re-planning off, here with it on ---- */
/* R7-10#1 (B local=1 at +400 ms) and D6 (B local=3 at +100 ms): C, a UE without a refresh, asks at once */
static int mk_shape_ordinary(unsigned localB, uint64_t dueB_ms, uint64_t new_ms)
{
  printf("== MK-SHAPE: B local=%u at T+%" PRIu64 " ms, C (no refresh) asks at T; B is re-planned to T+%" PRIu64 " ms\n", localB, dueB_ms, new_ms);
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback");
  sB = ue_new(7, 0x6001); sC = ue_new(6, 0x4701);
  advance(5 * XMS); T = vclock_ns; arm(sB, T + dueB_ms * XMS, localB);
  CHECK(R(sB) && R(sB)->phase == DL_ARMED, "B installed");
  CHECK(request(sC, &cell_a) == EBAR_DL_HO_PASS && dispatched(sC) && log_has("ORDINARY_HO_NO_OBLIGATION") && log_has("event=ORDINARY_BOOKED"), "C's handover is admitted and booked");
  CHECK(log_count("EBAR_ROOM event=REPLANNED") == 1 && R(sB)->due == T + new_ms * XMS && R(sB)->phase == DL_ARMED, "B re-planned to T+%" PRIu64 " ms", MSOF(R(sB)->due - T));
  setup_sent(sC); CHECK(!setup_answer(sC, 0x7201), "C's target answers"); ho_execute(sC);
  CHECK(log_has("event=ORDINARY_RELEASED"), "C's permit returned");
  b_runs_at(T + new_ms * XMS);
  return 0;
}
/* portable current_contract, first case: A local=3 at o+2000, B local=1 at o+900; A asks at o+400 */
static int mk_shape_ride(void)
{
  printf("== MK-SHAPE-RIDE: A local=3 at T+2000, B local=1 at T+900, A's request at T+400 carries A's refresh\n");
  world(true, 3, 2000, 900);
  advance(400 * XMS);
  CHECK(request(sA, &cell_b) == EBAR_DL_HO_PASS && dispatched(sA) && log_has("event=ORDINARY_HO_RIDE"), "A's request carries A's refresh");
  CHECK(R(sB)->due == T + 1200 * XMS, "B re-planned from T+900 to T+%" PRIu64 " ms", MSOF(R(sB)->due - T));
  setup_sent(sA); CHECK(!setup_answer(sA, 0x7001), "A's target answers"); key_confirm(sA); ho_execute(sA);
  CHECK(R(sA)->security_confirmed && R(sA)->resource_released, "A's refresh confirmed, holding returned");
  b_runs_at(T + 1200 * XMS);
  return 0;
}

static int run_scenario(const char *name)
{
  if (!strcmp(name, "mk_shape_r7_10")) return mk_shape_ordinary(1, 400, 800);
  if (!strcmp(name, "mk_shape_d6")) return mk_shape_ordinary(3, 100, 800);
  if (!strcmp(name, "mk_shape_ride")) return mk_shape_ride();
  if (!strcmp(name, "mk_commit_pass")) return mk_commit_ordinary(5);
  if (!strcmp(name, "mk_commit_elapsed")) return mk_commit_ordinary(11);
  if (!strcmp(name, "mk_commit_takeover_refused")) return mk_commit_takeover_refused();
  if (!strcmp(name, "mk_commit_watchdog")) return mk_commit_watchdog();
  if (!strcmp(name, "mk_commit_guard")) return mk_commit_guard();
  if (!strcmp(name, "mk_takeover")) return mk_takeover(true);
  if (!strcmp(name, "mk_takeover_off")) return mk_takeover(false);
  if (!strcmp(name, "mk_move_first")) return mk_move_first(true);
  if (!strcmp(name, "mk_move_first_off")) return mk_move_first(false);
  if (!strcmp(name, "mk_ordinary")) return mk_ordinary(true);
  if (!strcmp(name, "mk_ordinary_off")) return mk_ordinary(false);
  if (!strcmp(name, "mk_no_plan")) return mk_no_plan(true);
  if (!strcmp(name, "mk_no_plan_off")) return mk_no_plan(false);
  if (!strcmp(name, "mk_frozen")) return mk_frozen();
  if (!strcmp(name, "mk_margin")) return mk_margin();
  printf("unknown scenario %s\n", name); return 2;
}
