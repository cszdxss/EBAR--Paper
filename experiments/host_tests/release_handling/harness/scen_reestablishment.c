/* Requalification of an armed task after an RRC re-establishment, for the release-handling host (host.c,
 * -DRELEASE_STATE '-DSCEN_FILE="scen_reestablishment.c"').  Built twice: with -DWITH_REQUALIFICATION (the adapter
 * requalifies the task for the new DU context) and without it (the control without requalification); each scenario
 * states what each build does.  The scenarios run with the collection of tasks that fail before authorization
 * switched off (OAI_EBAR_ARMED_FAILURE_FREE unset).
 * Carrier samecell-fallback, K = 1, C = 2, guard 10 ms.  A re-establishment is modelled at the point where the CU has
 * accepted it: the CU F1 UE table names the new DU context (rrc_gNB.c updates it before sending RRCReestablishment);
 * with WITH_REQUALIFICATION, nr_ebar_dl_reestablished() is called at that point, as rrc_gNB.c calls it.  The host does
 * not model the NH take itself (rrc_gNB.c is not compiled); key_confirm() marks the material ACTIVATED, as the take
 * does. */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"

#ifdef EBAR_ROOM_TEST_SEAM
void ebar_room_test_before_commit(void) {}
#endif
#ifdef WITH_REQUALIFICATION
#define REQUALIFY 1
#else
#define REQUALIFY 0
#endif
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
static void samecell_finish(int s)
{ gNB_RRC_UE_t *z = U(s); key_confirm(s); z->ebar_samecell.phase = 4; nr_ebar_dl_samecell_retired(z); z->ebar_samecell.phase = 0; }
static uint64_t run_until_started(int s)
{
  for (int i = 0; i < 1000 && R(s) && R(s)->phase == DL_ARMED; i++) { advance(5 * XMS); tick(); }
  return R(s) && R(s)->authorized_set ? R(s)->authorized : 0;
}
static int count_ue(const char *ev, uint32_t ue)
{
  char u[24]; snprintf(u, sizeof u, " ue=%u ", ue); int n = 0; const char *p = logbuf;
  while ((p = strstr(p, ev))) { const char *e = strchr(p, '\n'); size_t len = e ? (size_t)(e - p) : strlen(p);
    char line[1024]; size_t k = len < sizeof line - 1 ? len : sizeof line - 1; memcpy(line, p, k); line[k] = 0; if (strstr(line, u)) n++; p += strlen(ev); }
  return n;
}
static void line_of(const char *needle)
{ const char *p = strstr(logbuf, needle); if (!p) { note("no line %s", needle); return; } const char *e = strchr(p, '\n'); note("line: %.*s", (int)(e ? e - p : 200), p); }
static uint64_t T;
#define MSOF(x) ((uint64_t)((x) / XMS))
/* the CU has accepted a re-establishment of s: the CU F1 UE table names the new DU context (assoc, du) */
static void reestablish(int s, int32_t assoc, uint32_t du)
{
  gNB_RRC_UE_t *u = U(s);
  du_create(assoc, du, u->ebar_object, u->rrc_ue_id);
  f1tab[u->rrc_ue_id].d.secondary_ue = du; f1tab[u->rrc_ue_id].d.du_assoc_id = assoc;
  nr_ebar_rs_context_learned(assoc, du);
  ebar_test_log("HOST RRC_REESTABLISHMENT_ACCEPTED cu_ue=%u new assoc=%d du_ue=%u\n", u->rrc_ue_id, assoc, du);
#ifdef WITH_REQUALIFICATION
  nr_ebar_dl_reestablished(u);
#endif
}
static int sA = -1;
static void boot_world(void)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback");
  CHECK(REQUALIFY == log_has("REESTABLISH_POLICY") && !log_has("UNAUTHORIZED_FAILURE_POLICY"), "build: %s", REQUALIFY ? "with requalification (collection of failures before authorization off)" : "control without requalification (no REESTABLISH_POLICY line)");
}
/* the fence of a UE context, read through the four exported gates and the F1 request route */
static void fence(int s, bool expect_fenced, const char *who)
{
  const bool ho = nr_ebar_dl_ho_allowed(U(s)), nh = nr_ebar_dl_nh_allowed(U(s)), locked = nr_ebar_dl_material_locked(U(s));
  const int x0 = log_count("FAILED_CONTEXT_XN_REFUSED");
  const ebar_dl_ho_verdict xv = nr_ebar_dl_xn_ho_request(&g_rrc, U(s)->rrc_ue_id);
  if (expect_fenced)
    CHECK(!ho && !nh && locked && xv == EBAR_DL_HO_REFUSED && log_count("FAILED_CONTEXT_XN_REFUSED") == x0 + 1,
          "%s fenced: F1 gate refuses (FAILED_CONTEXT_HO_REFUSED), NH not released, material locked, Xn refused (FAILED_CONTEXT_XN_REFUSED)", who);
  else
    CHECK(ho && nh && !locked && xv == EBAR_DL_HO_PASS, "%s not fenced: F1 gate passes, NH predicate true, not locked, Xn gate passes", who);
}

/* re-establishment while ARMED, then the dedicated refresh at its planned start */
static int reest_dedicated(bool other_du)
{
  printf("== reest_dedicated (%s DU): UE A re-establishes before its planned start\n", other_du ? "another" : "the same");
  boot_world(); sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 900 * XMS, 1);
  const uint64_t due = R(sA)->due, d = R(sA)->task.endpoint_deadline, op = R(sA)->task.id.operation;
  CHECK(R(sA)->phase == DL_ARMED && binds[rec_of(sA)].qualified && binds[rec_of(sA)].qualified_du == 0x4601, "A ARMED, qualified for DU-A ue 0x4601, planned start T+900");
  advance(200 * XMS); tick();
  if (other_du) reestablish(sA, 6, 0x5101); else reestablish(sA, 5, 0x4602);
  advance(5 * XMS); tick();
  if (REQUALIFY) {
    CHECK(log_has("event=REESTABLISH_REQUALIFY_PENDING") && log_has("event=REESTABLISH_REQUALIFIED"), "requalified (REESTABLISH_REQUALIFY_PENDING, REESTABLISH_REQUALIFIED)");
    line_of("event=REESTABLISH_REQUALIFIED");
    CHECK(R(sA)->phase == DL_ARMED && R(sA)->due == due && R(sA)->task.id.operation == op && binds[rec_of(sA)].qualified_du == (other_du ? 0x5101u : 0x4602u)
          && binds[rec_of(sA)].qualified_assoc == (other_du ? 6 : 5), "same record, planned start and deadline; qualified for the new DU context");
    const uint64_t at = run_until_started(sA);
    CHECK(at >= due && at < due + 10 * XMS && log_has("event=FALLBACK_AUTHORIZED") && !log_has("QUALIFICATION_LOST"), "dedicated refresh starts at its planned start T+%" PRIu64 " ms", MSOF(at - T));
    advance(20 * XMS); samecell_finish(sA);
    CHECK(R(sA)->security_confirmed && R(sA)->confirmed <= d && R(sA)->resource_released, "key confirmed before d, holding returned");
  } else {
    run_until_started(sA); advance(5 * XMS); tick();
    CHECK(log_has("event=QUALIFICATION_LOST") && log_has("reason=qualification_changed") && R(sA) && R(sA)->phase == DL_FAILED && !R(sA)->authorized_set,
          "control: at the planned start QUALIFICATION_LOST reason=qualification_changed, FAILED, never authorized");
    line_of("event=QUALIFICATION_LOST");
    CHECK(log_has("condition_at_report=armed_invalidated") && !log_has("event=FALLBACK_AUTHORIZED"), "OBLIGATION_FAILED condition_at_report=armed_invalidated; nothing authorized");
    CHECK(U(sA)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING, "the NH is unused (material still ACKED_PENDING)");
    fence(sA, true, "A");
    CHECK(request(sA, other_du ? &cell_a : &cell_b) == EBAR_DL_HO_REFUSED && log_has("reason=material_locked"), "a later F1 handover request of A is refused (ORDINARY_REFUSED reason=material_locked)");
  }
  dump_records("end");
  return 0;
}
/* re-establishment while ARMED, and the new DU context cannot be qualified (no route): the task fails before
 * authorization.  With the collection switched off the FAILED record stays and fences the UE, as every failure
 * before authorization does without the collection. */
static int reest_unqualified_fenced(void)
{
  printf("== reest_unqualified_fenced: the new DU context has no route; the failed record stays\n");
  boot_world(); sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 900 * XMS, 1); advance(200 * XMS); tick();
  reestablish(sA, 9, 0x4602);   /* an association the host has no cell for: rrc_get_pcell_for_ue() is NULL */
  advance(5 * XMS); tick(); advance(5 * XMS); tick();
  if (REQUALIFY) {
    CHECK(log_has("event=REESTABLISH_QUALIFICATION_FAILED") && log_has("reason=route_unavailable"), "REESTABLISH_QUALIFICATION_FAILED reason=route_unavailable");
    CHECK(log_has("condition_at_report=armed_invalidated") && R(sA) && R(sA)->phase == DL_FAILED && !R(sA)->authorized_set,
          "failed before authorization and reported; the record stays (FAILED, never authorized)");
    CHECK(!log_has("UNAUTHORIZED_FAILURE_COLLECTED") && !log_has("SOURCE_RELEASE_DEFERRED") && !log_has("SOURCE_RELEASE_OWED"),
          "no collection (switched off) and no held-back source release");
    fence(sA, true, "A");
  } else {
    CHECK(R(sA) && R(sA)->phase == DL_ARMED, "control: nothing happens before the planned start (record ARMED)");
  }
  dump_records("end");
  return 0;
}
/* re-establishment while ARMED, then a qualifying handover request takes the refresh over (local=3) */
static int reest_takeover(void)
{
  printf("== reest_takeover: UE A (local=3) re-establishes, then requests a handover that can carry its refresh\n");
  boot_world(); sA = ue_new(5, 0x4601); advance(5 * XMS); T = vclock_ns;
  arm(sA, T + 1700 * XMS, 3); const uint64_t d = R(sA)->task.endpoint_deadline;
  advance(100 * XMS); tick(); reestablish(sA, 5, 0x4602); advance(5 * XMS); tick();
  advance(100 * XMS); tick();
  const ebar_dl_ho_verdict v = request(sA, &cell_b);
  if (REQUALIFY) {
    CHECK(v == EBAR_DL_HO_PASS && log_has("event=ORDINARY_HO_RIDE") && R(sA)->phase == DL_RUNNING && R(sA)->opportunity, "the request carries A's refresh (ORDINARY_HO_RIDE)");
    setup_sent(sA); CHECK(!setup_answer(sA, 0x7001), "target answers"); key_confirm(sA); ho_execute(sA);
    CHECK(R(sA)->security_confirmed && R(sA)->confirmed <= d && R(sA)->resource_released, "carried refresh confirmed before d, holding returned");
  } else {
    CHECK(v == EBAR_DL_HO_REFUSED && log_has("stage=qualification passed=0 reason=qualification_changed") && log_has("ORDINARY_HO_REFUSED_SOURCE_LOCK"),
          "control: ride check fails (qualification_changed); request refused (ORDINARY_HO_REFUSED_SOURCE_LOCK)");
    run_until_started(sA); advance(5 * XMS); tick();
    CHECK(log_has("event=QUALIFICATION_LOST") && R(sA)->phase == DL_FAILED && !R(sA)->authorized_set, "at the planned start QUALIFICATION_LOST, FAILED before authorization");
    fence(sA, true, "A");
  }
  dump_records("end");
  return 0;
}
static int run_scenario(const char *name)
{
  if (!strcmp(name, "reest_dedicated")) return reest_dedicated(false);
  if (!strcmp(name, "reest_dedicated_other_du")) return reest_dedicated(true);
  if (!strcmp(name, "reest_unqualified_fenced")) return reest_unqualified_fenced();
  if (!strcmp(name, "reest_takeover")) return reest_takeover();
  printf("unknown scenario %s\n", name); return 2;
}
