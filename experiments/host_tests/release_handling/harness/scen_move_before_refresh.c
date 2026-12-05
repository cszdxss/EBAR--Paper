/* Scenarios of a handover request that does not take an accepted refresh over, for the release-handling host
 * (host.c, -DRELEASE_STATE '-DSCEN_FILE="scen_move_before_refresh.c"').  In the takeover mode (install value 7) such
 * a request moves the UE first with the current key when the account admits the move and the move's envelope ends by
 * the refresh's planned start; the refresh keeps its reservation and planned start, is requalified in the new cell
 * once the move's holding is settled, and the UE may move again.  Install value 3 takes requests over and holds the
 * others back.  Carrier samecell-fallback.  DU-A = assoc 5, DU-B = assoc 6, DU-C = assoc 7.  The test switches
 * OAI_EBAR_T_NO_RIDE_UE and OAI_EBAR_T_NO_RIDE_N make the next requests of one UE unable to take the refresh over.
 * The host stubs nr_initiate_handover() and does not extract the setup response handler; setup_sent() and
 * setup_answer() make the calls of rrc_gNB.c as in scen_target_setup.c. */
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
/* the UE executes the handover: S7 to the source with its cookie, the CU's F1 identity moves to the target */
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
/* boot, UE A at DU-A with its refresh installed (due in due_ms, install value local) */
static int prepare_mode(unsigned local, uint64_t due_ms, uint64_t *due)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback");
  const int sA = ue_new(5, 0x4601);
  advance(5 * XMS);
  *due = vclock_ns + due_ms * XMS;
  arm(sA, *due, local); tick_object = U(sA)->ebar_object;
  CHECK(R(sA) && R(sA)->phase == DL_ARMED && !log_has("INSTALL_REJECTED"), "install value %u accepted (ARMED, due +%" PRIu64 " ms)", local, due_ms);
  return sA;
}
/* the next n requests of UE s cannot take its refresh over */
static void not_taken_over(int s, int n)
{
  char id[16], cnt[16]; snprintf(id, sizeof id, "%u", U(s)->rrc_ue_id); snprintf(cnt, sizeof cnt, "%d", n);
  setenv("OAI_EBAR_T_NO_RIDE_UE", id, 1); setenv("OAI_EBAR_T_NO_RIDE_N", cnt, 1);
}

/* a qualified request takes the refresh over, in either mode */
static int carried(unsigned local)
{
  printf("== CARRIED install value %u: a qualified request takes the refresh over\n", local);
  uint64_t due; const int sA = prepare_mode(local, 1500, &due);
  advance(100 * XMS); tick();
  request(sA, &cell_b);
  CHECK(dispatched(sA) && log_has("event=ORDINARY_HO_RIDE"), "the request takes the refresh over (ORDINARY_HO_RIDE, handover dispatched)");
  CHECK(R(sA) && R(sA)->phase == DL_RUNNING && R(sA)->opportunity, "the record runs in the handover");
  CHECK(!log_has("RELOCATION_ADMITTED") && !log_has("ORDINARY_HO_REFUSED_SOURCE_LOCK"), "no move before the refresh, no refusal");
  dump_records("end");
  return 0;
}
/* a request that does not take the refresh over moves the UE first; the refresh is requalified in the new cell.
 * then_taken_over: a later qualified request takes it over; otherwise the dedicated refresh runs at its due. */
static int move_then(bool then_taken_over)
{
  printf("== MOVE install value 7: the request moves the UE first; then %s\n", then_taken_over ? "a request takes the refresh over" : "the dedicated refresh runs");
  uint64_t due; const int sA = prepare_mode(7, 2500, &due);
  not_taken_over(sA, 1);
  advance(100 * XMS); tick();
  request(sA, &cell_b);
  CHECK(log_has("TEST_RIDE_NOT_ELIGIBLE"), "the test switch makes this request unable to take the refresh over");
  CHECK(dispatched(sA) && log_has("RELOCATION_ADMITTED") && log_has("event=ORDINARY_BOOKED"), "the UE moves first (RELOCATION_ADMITTED, booked)");
  CHECK(R(sA) && R(sA)->phase == DL_ARMED && !R(sA)->resource_held, "the refresh stays ARMED, not authorized");
  setup_sent(sA);
  CHECK(!setup_answer(sA, 0x7001), "the target answers in time");
  ho_execute(sA);
  CHECK(log_has("event=ORDINARY_RELEASED"), "the move's permit returns on the source's Complete (completed handover)");
  advance(5 * XMS); tick();
  CHECK(log_has("RELOCATION_REQUALIFIED") && R(sA) && R(sA)->phase == DL_ARMED, "requalified in the new cell, still ARMED");
  CHECK(R(sA)->due == due && !log_has("RELOCATION_ADVANCED"), "the planned start is kept");
  if (then_taken_over) {
    advance(50 * XMS); tick();
    request(sA, &cell_a);
    CHECK(dispatched(sA) && log_count("event=ORDINARY_HO_RIDE") == 1, "a later qualified request (DU-B -> DU-A) takes the refresh over");
    CHECK(R(sA) && R(sA)->phase == DL_RUNNING && R(sA)->opportunity, "the record runs in that handover");
  } else {
    const uint64_t d = R(sA)->task.endpoint_deadline;
    for (int i = 0; i < 1000 && R(sA) && R(sA)->phase == DL_ARMED; i++) { advance(5 * XMS); tick(); }
    CHECK(R(sA) && R(sA)->phase == DL_RUNNING && log_has("FALLBACK_AUTHORIZED") && sc_sent == 1, "the dedicated same-cell refresh runs at its due");
    advance(20 * XMS);
    key_confirm(sA);
    CHECK(R(sA) && R(sA)->security_confirmed && vclock_ns <= d, "the key is confirmed by d");
  }
  dump_cmds(); dump_records("end");
  return 0;
}
/* the account admits neither: K=1 and another UE's booking holds the permit */
static int refused(unsigned local)
{
  printf("== REFUSED install value %u: the account admits neither the takeover nor the move\n", local);
  uint64_t due; const int sA = prepare_mode(local, 2500, &due);
  const int sB = ue_new(5, 0x4701);
  request(sB, &cell_b);
  CHECK(dispatched(sB), "B's ordinary handover booked (holds the permit, K=1)");
  advance(50 * XMS); tick();
  CHECK(request(sA, &cell_b) == EBAR_DL_HO_REFUSED && !dispatched(sA), "A's request is refused");
  CHECK(R(sA) && R(sA)->phase == DL_ARMED, "the refresh stays ARMED");
  printf("  ## refusal lines: SOURCE_LOCK=%d RELOCATION_REFUSED=%d ORDINARY_REFUSED=%d\n", log_count("ORDINARY_HO_REFUSED_SOURCE_LOCK"),
         log_count("RELOCATION_REFUSED"), log_count("event=ORDINARY_REFUSED"));
  return 0;
}
/* further requests that cannot take the refresh over: refused while the move is under way and before the
 * requalification; after it, a second move when the account admits it (blocked=0), refused for capacity when another
 * UE holds the permit at K=1 (blocked=1) */
static int second_move(bool blocked)
{
  printf("== SECOND MOVE install value 7: a second request that does not take the refresh over (%s)\n", blocked ? "permit held by B" : "account admits");
  uint64_t due; const int sA = prepare_mode(7, 2500, &due);
  not_taken_over(sA, 10);
  advance(100 * XMS); tick();
  request(sA, &cell_b);
  CHECK(log_count("RELOCATION_ADMITTED") == 1, "the first request moves the UE");
  setup_sent(sA); setup_answer(sA, 0x7001);
  CHECK(request(sA, &cell_c) == EBAR_DL_HO_REFUSED, "a request during the move is refused");
  ho_execute(sA);
  CHECK(request(sA, &cell_a) == EBAR_DL_HO_REFUSED && log_count("RELOCATION_ADMITTED") == 1, "a request after the move, before the requalification, is refused");
  advance(5 * XMS); tick();
  CHECK(log_has("RELOCATION_REQUALIFIED"), "requalified in the new cell");
  if (blocked) {
    const int sB = ue_new(7, 0x6001);   /* B at DU-C takes the one permit with an ordinary handover */
    request(sB, &cell_b);
    CHECK(dispatched(sB), "B's ordinary handover holds the permit (K=1)");
    const int before = log_count("event=ORDINARY_REFUSED");
    CHECK(request(sA, &cell_a) == EBAR_DL_HO_REFUSED && log_count("RELOCATION_ADMITTED") == 1 && log_count("event=ORDINARY_REFUSED") == before + 1,
          "A's second request is refused for capacity (ORDINARY_REFUSED)");
    CHECK(R(sA) && R(sA)->phase == DL_ARMED, "the refresh stays ARMED");
  } else {
    CHECK(request(sA, &cell_c) == EBAR_DL_HO_PASS && dispatched(sA) && log_count("RELOCATION_ADMITTED") == 2, "A's second request moves the UE again");
    CHECK(R(sA) && R(sA)->phase == DL_ARMED && R(sA)->due == due, "the refresh stays ARMED with its planned start");
  }
  return 0;
}
/* two moves in a row, then the dedicated refresh at the planned start; both moves' DU contexts are settled */
static int two_moves(void)
{
  printf("== TWO MOVES install value 7: DU-A -> DU-B -> DU-C, then the dedicated refresh\n");
  uint64_t due; const int sA = prepare_mode(7, 2500, &due);
  not_taken_over(sA, 2);
  advance(100 * XMS); tick();
  CHECK(request(sA, &cell_b) == EBAR_DL_HO_PASS && log_count("RELOCATION_ADMITTED") == 1, "first move admitted");
  setup_sent(sA); CHECK(!setup_answer(sA, 0x7001), "first target answers in time");
  ho_execute(sA);
  advance(5 * XMS); tick();
  CHECK(log_count("RELOCATION_REQUALIFIED") == 1, "requalified at DU-B");
  advance(100 * XMS); tick();
  CHECK(request(sA, &cell_c) == EBAR_DL_HO_PASS && log_count("RELOCATION_ADMITTED") == 2, "second move admitted");
  setup_sent(sA); CHECK(!setup_answer(sA, 0x7101), "second target answers in time");
  ho_execute(sA);
  advance(5 * XMS); tick();
  CHECK(log_count("RELOCATION_REQUALIFIED") == 2 && R(sA) && R(sA)->phase == DL_ARMED && R(sA)->due == due, "requalified at DU-C, planned start kept");
  const uint64_t d = R(sA)->task.endpoint_deadline;
  for (int i = 0; i < 1000 && R(sA) && R(sA)->phase == DL_ARMED; i++) { advance(5 * XMS); tick(); }
  CHECK(R(sA) && R(sA)->phase == DL_RUNNING && log_has("FALLBACK_AUTHORIZED") && sc_sent == 1, "the dedicated same-cell refresh runs at its due");
  advance(20 * XMS); key_confirm(sA);
  CHECK(R(sA) && R(sA)->security_confirmed && vclock_ns <= d, "the key is confirmed by d");
  CHECK(log_count("event=ORDINARY_RELEASED") == 2 && log_count("TARGET_CONTEXT_KEPT") == 2 && !log_has("ORDINARY_RELEASE_DEFERRED"),
        "both moves' permits returned; each target became the UE's own context");
  CHECK(cmds_to_ctx(5, 0x4601) == 1 && cmds_to_ctx(6, 0x7001) == 1 && !du_find(5, 0x4601) && !du_find(6, 0x7001) && du_find(7, 0x7101),
        "each source context was commanded once and removed; the UE lives at DU-C");
  int open_pt = 0; for (size_t i = 0; i < EBAR_PT_MAX; i++) open_pt += r_pt.e[i].used && !r_pt.e[i].released;
  CHECK(open_pt == 0 && ebar_dl_ordinary_live(&cell, ord_ctx_of(U(sA))) == NULL, "no target-context entry and no booking left open");
  dump_cmds(); dump_records("end");
  return 0;
}
/* a move whose envelope would end after the planned start is refused */
static int move_after_planned_start(void)
{
  printf("== MOVE AFTER PLANNED START install value 7: the move's 800 ms envelope would end after the due\n");
  uint64_t due; const int sA = prepare_mode(7, 700, &due);
  not_taken_over(sA, 1);
  advance(5 * XMS); tick();
  CHECK(request(sA, &cell_b) == EBAR_DL_HO_REFUSED && !dispatched(sA), "refused");
  CHECK(log_has("RELOCATION_REFUSED") && !log_has("RELOCATION_ADMITTED"), "the move is refused (RELOCATION_REFUSED)");
  CHECK(R(sA) && R(sA)->phase == DL_ARMED, "the refresh stays ARMED");
  return 0;
}
/* the UE never executes the move: the permit waits for every DU context of the move */
static int move_not_completed(bool answered)
{
  printf("== MOVE NOT COMPLETED install value 7: the UE never executes the move; target %s\n", answered ? "answered" : "answers only after the time-out");
  uint64_t due; const int sA = prepare_mode(7, 2500, &due);
  not_taken_over(sA, 1);
  advance(100 * XMS); tick();
  request(sA, &cell_b);
  CHECK(log_has("RELOCATION_ADMITTED"), "the UE moves first");
  setup_sent(sA);
  if (answered) setup_answer(sA, 0x7001);
  for (int i = 0; i < 200 && !log_has("event=ORDINARY_TIMEOUT"); i++) { advance(5 * XMS); tick(); }
  CHECK(log_has("event=ORDINARY_RETIRE_REQUESTED"), "the move's booking timed out and was retired");
  f1_transmit_all();
  int cs = -1; for (int i = 0; i < n_cplts; i++) if (!cplts[i].delivered && cplts[i].assoc == 5) cs = i;
  if (cs >= 0) deliver_one_complete(cs);
  CHECK(cs >= 0 && !log_has("event=ORDINARY_RELEASED") && log_has("ORDINARY_RELEASE_DEFERRED"), "the source's Complete alone does not return the permit");
  if (!answered) {
    CHECK(setup_answer(sA, 0x7001), "the late answer is taken by the adapter");
    CHECK(log_has("TARGET_RELEASE_COMMANDED"), "and its context commanded released");
  }
  f1_transmit_all();
  int ci = -1; for (int i = 0; i < n_cplts; i++) if (!cplts[i].delivered && cplts[i].assoc == 6 && cplts[i].du == 0x7001) ci = i;
  CHECK(ci >= 0, "the target context was removed and answered");
  if (ci >= 0) deliver_one_complete(ci);
  CHECK(log_count("event=ORDINARY_RELEASED") == 1 && log_has("ORDINARY_RELEASE_COMPLETED"), "the permit returns only after the target's Complete");
  dump_cmds(); dump_claims();
  return 0;
}

static int run_scenario(const char *name)
{
  if (!strcmp(name, "carried_takeover_only")) return carried(3);
  if (!strcmp(name, "carried")) return carried(7);
  if (!strcmp(name, "move_then_takeover")) return move_then(true);
  if (!strcmp(name, "move_then_dedicated")) return move_then(false);
  if (!strcmp(name, "refused_takeover_only")) return refused(3);
  if (!strcmp(name, "refused")) return refused(7);
  if (!strcmp(name, "second_move_admitted")) return second_move(false);
  if (!strcmp(name, "second_move_capacity")) return second_move(true);
  if (!strcmp(name, "two_moves")) return two_moves();
  if (!strcmp(name, "move_after_planned_start")) return move_after_planned_start();
  if (!strcmp(name, "move_not_completed")) return move_not_completed(true);
  if (!strcmp(name, "move_not_completed_late_answer")) return move_not_completed(false);
  printf("unknown scenario %s\n", name); return 2;
}
