/* Scenarios of the target context of a handover for the release-handling host (host.c, -DRELEASE_STATE
 * '-DSCEN_FILE="scen_target_context.c"'): a handover's permit or holding waits for the Release Complete of the target
 * DU context as well as the source, unless the handover completed.  The host's f1_target_created() (scen_faults.c)
 * does not call nr_ebar_dl_ho_target_learned(), which the setup response handler of rrc_gNB.c calls for a handover,
 * so tgt_created() below calls it as that handler does. */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"

static void tgt_created(int s, uint32_t tid)
{
  f1_target_created(s, tid);
  nr_ebar_dl_ho_target_learned(U(s), U(s)->ho_context->target->cell->assoc_id, tid);   /* as rrc_CU_process_ue_context_setup_response() */
}
static int cplt_index(int32_t assoc, uint32_t du)
{ for (int i = 0; i < n_cplts; i++) if (!cplts[i].delivered && cplts[i].assoc == assoc && cplts[i].du == du) return i; return -1; }
static bool booked_now(int s)
{
  const int before = log_count("event=ORDINARY_BOOKED");
  nr_rrc_trigger_f1_ho(&g_rrc, U(s), rrc_get_pcell_for_ue(&g_rrc, U(s)), &cell_b);
  return log_count("event=ORDINARY_BOOKED") > before;
}

/* ABANDON-ORD: UE A's ordinary F1 handover from DU-A to DU-B; DU-B sets up the target context; the UE never
 * executes; the booking times out and is retired.  mode 0: the target answers after the source; mode 1: the target
 * answers first; mode 2: the target never answers (the DU is alive, its Complete is lost). */
static int abandon_ord(int mode)
{
  printf("== ABANDON-ORD ordinary handover not executed; target Complete %s\n", mode == 0 ? "after the source's" : mode == 1 ? "before the source's" : "missing");
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  const int sB = ue_new(5, 0x4701);
  CHECK(booked_now(sA) && U(sA)->ho_context, "A's ordinary handover booked and dispatched (K=1)");
  tgt_created(sA, 0x7001);
  CHECK(log_has("TARGET_CONTEXT_RECORDED"), "the target context (DU-B, 0x7001) is recorded for A's booking");
  tick_object = objA;
  for (int i = 0; i < 200 && !log_has("event=ORDINARY_TIMEOUT"); i++) { advance(5 * XMS); tick(); }
  CHECK(log_has("event=ORDINARY_TIMEOUT") && log_has("event=ORDINARY_RETIRE_REQUESTED"), "A's booking timed out and was retired");
  CHECK(log_has("TARGET_CONTEXT_CLAIM_INSTANCE"), "the target context is an instance of the booking's claim");
  f1_transmit_all();
  CHECK(cmds_to_ctx(5, 0x4601) == 1 && cmds_to_ctx(6, 0x7001) == 1, "one Release Command reached each DU context (source %d, target %d)",
        cmds_to_ctx(5, 0x4601), cmds_to_ctx(6, 0x7001));
  const int ci_s = cplt_index(5, 0x4601), ci_t = cplt_index(6, 0x7001);
  CHECK(ci_s >= 0 && ci_t >= 0, "both DU contexts were removed and answered");
  if (mode == 1 && ci_t >= 0) { deliver_one_complete(ci_t); CHECK(!log_has("event=ORDINARY_RELEASED"), "1: the target's Complete alone returns nothing"); }
  if (mode == 2 && ci_t >= 0) cplts[ci_t].delivered = true;     /* lost on the way */
  if (ci_s >= 0) deliver_one_complete(ci_s);
  if (mode == 1) {
    CHECK(log_count("event=ORDINARY_RELEASED") == 1 && !log_has("ORDINARY_RELEASE_DEFERRED"), "1: the source's Complete then returns the permit at once");
  } else {
    CHECK(!log_has("event=ORDINARY_RELEASED") && log_has("ORDINARY_RELEASE_DEFERRED"), "the source's Complete alone does not return the permit (deferred)");
    CHECK(!booked_now(sB), "while A's target context has no attributed Complete, B's handover is not booked (K=1)");
    if (mode == 0 && ci_t >= 0) {
      advance(170 * XMS); deliver_one_complete(ci_t);
      CHECK(log_count("event=ORDINARY_RELEASED") == 1 && log_has("ORDINARY_RELEASE_COMPLETED"), "0: the target's Complete returns the permit");
    } else {
      for (int i = 0; i < 600; i++) { advance(10 * XMS); tick(); }
      amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick();
      CHECK(!log_has("event=ORDINARY_RELEASED"), "2: 6 s later, after the AMF's command, the permit is still held (quarantine)");
      CHECK(log_count("wait_for_outstanding_complete") + log_count("REL_CMD_SUPPRESSED") >= 1 || !ue_present[sA], "2: no further command is sent for the target key while its command is outstanding");
    }
  }
  if (mode != 2) CHECK(booked_now(sB), "after both Completes B's handover is booked");
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  (void)objA;
  return 0;
}

/* COMPLETE-ORD: the UE executes; the source release (S7, cookie) returns the permit on its Complete alone. */
static int complete_ord(void)
{
  printf("== COMPLETE-ORD ordinary handover executed: the permit returns on the source's Complete\n");
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601);
  CHECK(booked_now(sA), "A's ordinary handover booked");
  tgt_created(sA, 0x7001);
  gNB_RRC_UE_t *a = U(sA);
  cur_sender = "S7(HO complete)"; cur_object = a->ebar_object;
  nr_rrc_f1_ho_complete(&g_rrc, a);
  cur_sender = "?"; cur_object = 0;
  CHECK(log_has("TARGET_CONTEXT_KEPT"), "the target context is no longer waited for (it is the UE's context now)");
  f1tab[a->rrc_ue_id].d = (f1_ue_data_t){.secondary_ue = 0x7001, .e1_assoc_id = -1, .du_assoc_id = 6};
  a->ho_context = NULL;
  f1_round();
  CHECK(log_count("event=ORDINARY_RELEASED") == 1 && log_has("reason=release_complete ") && !log_has("ORDINARY_RELEASE_DEFERRED"),
        "the source's Complete returned the permit at once (not deferred)");
  CHECK(cmds_to_ctx(6, 0x7001) == 0 && du_find(6, 0x7001), "nothing was sent to the target context, which lives on");
  dump_cmds(); dump_world();
  return 0;
}

/* ABANDON-TASK: a refresh executed by an F1 handover; the UE never executes; the record fails.  Its claim lists the
 * target context, the retirement commands it, and the target's Complete certifies that instance. */
static int abandon_task(void)
{
  printf("== ABANDON-TASK F1 refresh dispatched, target context created, the record fails\n");
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  advance(dueA - vclock_ns); tick();
  CHECK(U(sA)->ho_context && R(sA) && R(sA)->phase == DL_RUNNING, "A's F1 refresh dispatched");
  tgt_created(sA, 0x7001);
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  CHECK(log_has("TARGET_CONTEXT_CLAIM_INSTANCE"), "the failed record's claim lists the target context");
  int has_t = 0;
  for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); for (size_t k = 0; c && k < c->n_inst; k++) has_t += c->inst[k].assoc == 6 && c->inst[k].du_ue_id == 0x7001; }
  CHECK(has_t == 1, "one claim instance for (DU-B, 0x7001)");
  f1_round(); du_fire_release_timers(); f1_round(); tick();
  int cert_t = 0;
  for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); for (size_t k = 0; c && k < c->n_inst; k++) cert_t += c->inst[k].assoc == 6 && c->inst[k].du_ue_id == 0x7001 && c->inst[k].certified; }
  CHECK(cmds_to_ctx(6, 0x7001) == 1 && cert_t == 1, "the retirement commanded the target context and its Complete certified the instance");
  dump_cmds(); dump_world(); dump_records("end"); dump_claims(); dump_rs();
  return 0;
}

static int run_scenario(const char *name)
{
  if (!strcmp(name, "abandon_ord_tgt_after")) return abandon_ord(0);
  if (!strcmp(name, "abandon_ord_tgt_first")) return abandon_ord(1);
  if (!strcmp(name, "abandon_ord_tgt_missing")) return abandon_ord(2);
  if (!strcmp(name, "complete_ord")) return complete_ord();
  if (!strcmp(name, "abandon_task")) return abandon_task();
  printf("unknown scenario %s\n", name); return 2;
}
