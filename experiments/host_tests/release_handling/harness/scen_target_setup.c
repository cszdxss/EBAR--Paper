/* Scenarios of the UE Context Setup of a handover target for the release-handling host (host.c, -DRELEASE_STATE
 * '-DSCEN_FILE="scen_target_setup.c"'): the target context of a handover is held from the UE Context Setup Request on,
 * before the target DU has answered; an answer that arrives after the procedure gave up the handover is released.
 * The host stubs nr_initiate_handover() and does not extract the two rrc_gNB.c functions that call the new hooks, so
 * setup_sent() and setup_answer() below make those calls as rrc_f1_ue_context_setup_for_target_du() and
 * rrc_CU_process_ue_context_setup_response() do.  DU-A = assoc 5 (source), DU-B = assoc 6 (target). */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"

#define TGT 6
#define TID 0x7001u

/* rrc_gNB_mobility.c nr_initiate_handover() sets the source of the handover context, then
 * rrc_f1_ue_context_setup_for_target_du() records the target as pending and sends the request. */
static void setup_sent(int s)
{
  gNB_RRC_UE_t *u = U(s); assert(u->ho_context);
  u->ho_context->source->cell = rrc_get_pcell_for_ue(&g_rrc, u);
  u->ho_context->source->du_ue_id = f1tab[u->rrc_ue_id].d.secondary_ue;
  nr_ebar_dl_ho_target_setup_sent(u, u->ho_context->target->cell->assoc_id, u->rrc_ue_id);
}
/* The target DU creates the context (owner: the UE object that asked for it) and answers.  Model of
 * rrc_CU_process_ue_context_setup_response(): the adapter sees the answer before the lookup by CU UE id; otherwise the
 * handover branch stores the DU UE id and calls the two hooks.  Returns true when the adapter took the answer. */
static bool setup_answer(uint32_t cu, uint32_t tid, uint64_t owner)
{
  du_create(TGT, tid, owner, cu);
  ebar_test_log("HOST F1 UE_CONTEXT_SETUP_RESPONSE assoc=%d cu_ue=%u du_ue=%u crnti=present\n", TGT, cu, tid);
  if (nr_ebar_dl_ho_setup_answer(TGT, cu, tid, true)) return true;
  rrc_gNB_ue_context_t *c = rrc_gNB_get_ue_context(&g_rrc, cu);
  if (!c) { ebar_test_log("HOST RRC could not find UE context for CU UE ID %u\n", cu); return false; }
  gNB_RRC_UE_t *u = &c->ue_context;
  if (!u->ho_context) { ebar_test_log("HOST RRC answer without handover context (cu_ue=%u)\n", cu); return false; }
  u->ho_context->target->du_ue_id = tid;
  nr_ebar_rs_context_learned(TGT, tid);
  nr_ebar_dl_ho_target_learned(u, TGT, tid);
  return false;
}
static int cplt_of(int32_t assoc, uint32_t du)
{ for (int i = 0; i < n_cplts; i++) if (!cplts[i].delivered && cplts[i].assoc == assoc && cplts[i].du == du) return i; return -1; }
static bool ord_booked(int s)
{
  const int before = log_count("event=ORDINARY_BOOKED");
  nr_rrc_trigger_f1_ho(&g_rrc, U(s), rrc_get_pcell_for_ue(&g_rrc, U(s)), &cell_b);
  return log_count("event=ORDINARY_BOOKED") > before && U(s)->ho_context;
}
static bool permit_returned(void) { return log_has("event=ORDINARY_RELEASED"); }
static const ebar_r_claim *claim_of_op(uint64_t op)
{ for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); if (c && c->rec.operation == op) return c; } return NULL; }
static bool claim_settled(uint64_t op) { const ebar_r_claim *c = claim_of_op(op); return c && c->holding_settled; }
static bool claim_has_target(uint64_t op)
{ const ebar_r_claim *c = claim_of_op(op); for (size_t k = 0; c && k < c->n_inst; k++) if (c->inst[k].assoc == TGT && c->inst[k].du_ue_id == TID) return true; return false; }
static void run_ticks(int n, uint64_t step) { for (int i = 0; i < n; i++) { advance(step); tick(); } }
/* the end of an association epoch: the DU restarts, F1 Setup on a new epoch, full Reset, its acknowledgement */
static void epoch_end(int32_t assoc, uint64_t gnb_du)
{
  association_lost(assoc);
  const uint64_t txn0 = reset_txn;
  association_reestablished(assoc, gnb_du);
  if (reset_txn != txn0) nr_ebar_r_reset_ack(assoc, reset_txn);
  else ebar_test_log("HOST no F1 Reset sent on assoc %d\n", assoc);
}
/* the UE object goes away (the AMF's command after the retirement's request), its CU UE id becomes free */
static void remove_ue(int s)
{
  amf_release(U(s)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick();
}

/* ------------------------------------------------------------------ ordinary bookings */
/* A's ordinary handover is booked and its UE Context Setup Request sent; the booking times out and is retired. */
static int ord_prepare(int *sA, uint64_t *opA)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  *sA = ue_new(5, 0x4601);
  CHECK(ord_booked(*sA), "A's ordinary handover booked and dispatched");
  setup_sent(*sA);
  CHECK(log_has("event=TARGET_SETUP_PENDING"), "the target context is held from the request on (pending)");
  const ord_binding *ob = NULL; for (size_t i = 0; i < EBAR_DL_ORD_MAX; i++) if (ord_binds[i].active) ob = &ord_binds[i];
  *opA = ob ? ob->id.operation : 0;
  tick_object = U(*sA)->ebar_object;
  for (int i = 0; i < 200 && !log_has("event=ORDINARY_TIMEOUT"); i++) { advance(5 * XMS); tick(); }
  CHECK(log_has("event=ORDINARY_RETIRE_REQUESTED"), "A's booking timed out (800 ms) and was retired");
  CHECK(log_has("claim_instance_at_answer") && !claim_has_target(*opA), "the claim does not list the pending target (no DU UE id yet)");
  f1_round();
  CHECK(cmds_to_ctx(5, 0x4601) == 1 && cmds_to_ctx(TGT, TID) == 0, "the retirement commanded the source only");
  CHECK(!permit_returned() && log_has("ORDINARY_RELEASE_DEFERRED"), "the source's Complete alone does not return the permit");
  CHECK(!claim_settled(*opA) && log_has("note=target_setup_pending"), "the claim is held: its target setup is pending");
  return 0;
}
static int ord_unanswered_at_timeout(void)
{
  printf("== ORD-UNANSWERED the target never answers the UE Context Setup\n");
  int sA; uint64_t opA; ord_prepare(&sA, &opA);
  run_ticks(600, 10 * XMS);
  remove_ue(sA);
  CHECK(!ue_present[sA], "A's UE object is removed");
  run_ticks(100, 10 * XMS);
  CHECK(!permit_returned() && !claim_settled(opA), "6 s later and after A's removal the permit and the claim are still held");
  const int sB = ue_new(5, 0x4701);
  CHECK(!ord_booked(sB), "B's handover is not booked (K=1, A's permit held)");
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  return 0;
}
/* reuse: 0 = the answer reaches the CU while A's UE object still exists; 1 = after A was removed and its CU UE id
 * was given to C */
static int ord_late_answer(int reuse)
{
  printf("== ORD-LATE the target answers after the time-out (%s)\n", reuse ? "A removed, its CU UE id reused by C" : "A still exists");
  if (reuse) setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1);
  int sA; uint64_t opA; ord_prepare(&sA, &opA);
  const uint32_t cuA = U(sA)->rrc_ue_id; const uint64_t objA = U(sA)->ebar_object;
  int sC = -1;
  if (reuse) {
    remove_ue(sA);
    sC = ue_new(5, 0x4801);
    CHECK(U(sC)->rrc_ue_id == cuA, "C has A's CU UE id %u", cuA);
  }
  const int ncmd = n_cmds;
  CHECK(setup_answer(cuA, TID, objA), "the late answer is taken by the adapter, not by the UE object holding the id");
  CHECK(log_has("TARGET_SETUP_ANSWER_LATE") && log_has(reuse ? "note=cu_ue_id_reused" : "note=handover_given_up"), "logged as a late answer (%s)", reuse ? "id reused" : "handover given up");
  CHECK(claim_has_target(opA), "the target context is now an instance of the booking's claim");
  f1_transmit_all();
  CHECK(cmds_to_ctx(TGT, TID) == 1 && n_cmds == ncmd + 1 && !cmds[ncmd].container, "one Release Command without RRC container reached the target context");
  CHECK(log_has("note=release_table"), "the command is recorded in the release table");
  CHECK(!permit_returned(), "the permit is not returned before the target's Complete");
  if (reuse) CHECK(!U(sC)->ho_context && cmds_to_ctx(5, 0x4801) == 0, "C is untouched (no handover context, nothing sent to its DU context)");
  const int ci = cplt_of(TGT, TID);
  CHECK(ci >= 0, "the target DU removed the context and answered");
  advance(5 * XMS); if (ci >= 0) deliver_one_complete(ci);
  CHECK(permit_returned() && log_has("ORDINARY_RELEASE_COMPLETED"), "the target's Complete returns the permit");
  CHECK(claim_settled(opA), "and settles the booking's claim");
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  return 0;
}
static int ord_completed(void)
{
  printf("== ORD-COMPLETED the target answers in time and the handover completes\n");
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601); gNB_RRC_UE_t *a = U(sA);
  CHECK(ord_booked(sA), "A's ordinary handover booked");
  setup_sent(sA);
  CHECK(!setup_answer(a->rrc_ue_id, TID, a->ebar_object), "the answer in time goes to the UE object");
  CHECK(log_has("event=TARGET_CONTEXT_RECORDED") && !log_has("TARGET_SETUP_ANSWER_LATE"), "the target context is recorded with its DU UE id");
  cur_sender = "S7(HO complete)"; cur_object = a->ebar_object;
  nr_rrc_f1_ho_complete(&g_rrc, a);
  cur_sender = "?"; cur_object = 0;
  CHECK(log_has("TARGET_CONTEXT_KEPT"), "the completed handover drops the entry (the context is the UE's own)");
  f1tab[a->rrc_ue_id].d = (f1_ue_data_t){.secondary_ue = TID, .e1_assoc_id = -1, .du_assoc_id = TGT};
  a->ho_context = NULL;
  f1_round();
  CHECK(log_count("event=ORDINARY_RELEASED") == 1 && !log_has("ORDINARY_RELEASE_DEFERRED"), "the source's Complete returns the permit at once");
  CHECK(cmds_to_ctx(TGT, TID) == 0 && du_find(TGT, TID), "nothing was sent to the target context, which lives on");
  dump_cmds(); dump_world();
  return 0;
}
static int ord_reuse_refused(void)
{
  printf("== ORD-REUSE a handover of another UE object with the same CU UE id toward the same target, while pending\n");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1);
  int sA; uint64_t opA; ord_prepare(&sA, &opA);
  const uint32_t cuA = U(sA)->rrc_ue_id; const uint64_t objA = U(sA)->ebar_object;
  remove_ue(sA);
  const int sC = ue_new(5, 0x4801);
  CHECK(U(sC)->rrc_ue_id == cuA, "C has A's CU UE id %u", cuA);
  const int setups = log_count("event=TARGET_SETUP_PENDING");
  CHECK(!ord_booked(sC), "C's handover toward DU-B is not dispatched");
  CHECK(log_has("event=DISPATCH_REFUSED") && log_has("reason=target_setup_pending"), "refused: target_setup_pending");
  CHECK(!U(sC)->ho_context && log_count("event=TARGET_SETUP_PENDING") == setups, "no handover context and no UE Context Setup for C");
  CHECK(setup_answer(cuA, TID, objA), "the late answer for A is taken by the adapter");
  f1_transmit_all(); const int ci = cplt_of(TGT, TID); if (ci >= 0) deliver_one_complete(ci);
  CHECK(permit_returned(), "A's permit returns on the target's Complete");
  CHECK(ord_booked(sC), "C's handover is dispatched once A's target setup is no longer pending");
  dump_cmds(); dump_world(); dump_claims();
  return 0;
}
static int ord_epoch_end(void)
{
  printf("== ORD-EPOCH the target DU's association ends while the setup is pending\n");
  int sA; uint64_t opA; ord_prepare(&sA, &opA);
  epoch_end(5, 1234);
  CHECK(!permit_returned(), "the end of the source's epoch alone returns nothing");
  association_lost(TGT);
  CHECK(!permit_returned(), "the loss of the target's association alone returns nothing");
  const uint64_t txn0 = reset_txn;
  association_reestablished(TGT, 1235);
  CHECK(reset_txn != txn0 && reset_sent_assoc == TGT, "F1 Setup of DU-B on a new epoch: a full Reset is sent for the pending target");
  CHECK(!permit_returned(), "the permit waits for the Reset acknowledgement");
  nr_ebar_r_reset_ack(TGT, reset_txn);
  CHECK(log_has("note=association_epoch_ended"), "the acknowledgement releases the pending target");
  CHECK(permit_returned() && claim_settled(opA), "the permit returns and the claim settles");
  dump_cmds(); dump_world(); dump_claims();
  return 0;
}

/* ------------------------------------------------------------------ records executed by an F1 handover */
static int task_dispatch(int *sA, uint64_t *opA)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  *sA = ue_new(5, 0x4601);
  advance(5 * XMS);
  const uint64_t due = vclock_ns + 100 * XMS;
  *opA = arm(*sA, due, 1); tick_object = U(*sA)->ebar_object;
  advance(due - vclock_ns); tick();
  CHECK(U(*sA)->ho_context && R(*sA) && R(*sA)->phase == DL_RUNNING, "A's refresh dispatched as an F1 handover");
  setup_sent(*sA);
  CHECK(log_has("event=TARGET_SETUP_PENDING"), "the target context is held from the request on (pending)");
  return 0;
}
static void task_fail(int sA, uint64_t opA)
{
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  CHECK(log_has("event=RETIRE_REQUESTED") && log_has("claim_instance_at_answer") && !claim_has_target(opA), "the record failed; its claim does not list the pending target");
  f1_round();
}
static int task_unanswered_at_failure(void)
{
  printf("== TASK-UNANSWERED the record fails while the target setup is unanswered\n");
  int sA; uint64_t opA; task_dispatch(&sA, &opA); task_fail(sA, opA);
  epoch_end(5, 1234);   /* certifies the source instance (its cookie-less command is dropped at the queue) */
  CHECK(!claim_settled(opA) && log_has("note=target_setup_pending"), "with the source certified, the claim is held by the pending target");
  run_ticks(600, 10 * XMS);
  CHECK(!claim_settled(opA), "6 s later the claim is still held");
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  return 0;
}
static int task_late_answer(void)
{
  printf("== TASK-LATE the target answers after the record failed\n");
  int sA; uint64_t opA; task_dispatch(&sA, &opA); task_fail(sA, opA);
  epoch_end(5, 1234);
  CHECK(!claim_settled(opA), "held before the answer");
  const int ncmd = n_cmds;
  CHECK(setup_answer(U(sA)->rrc_ue_id, TID, U(sA)->ebar_object), "the late answer is taken by the adapter");
  CHECK(claim_has_target(opA), "the target context becomes an instance of the claim");
  f1_transmit_all();
  CHECK(cmds_to_ctx(TGT, TID) == 1 && n_cmds == ncmd + 1 && !cmds[ncmd].container, "one Release Command without RRC container reached the target context");
  CHECK(!claim_settled(opA), "the claim waits for the target's Complete");
  const int ci = cplt_of(TGT, TID); if (ci >= 0) deliver_one_complete(ci);
  CHECK(claim_settled(opA), "the target's Complete settles the claim");
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  return 0;
}
static int task_completed(void)
{
  printf("== TASK-COMPLETED the target answers in time and the handover completes\n");
  int sA; uint64_t opA; task_dispatch(&sA, &opA);
  gNB_RRC_UE_t *a = U(sA);
  CHECK(!setup_answer(a->rrc_ue_id, TID, a->ebar_object), "the answer in time goes to the UE object");
  key_confirm(sA);
  cur_sender = "S7(HO complete)"; cur_object = a->ebar_object;
  nr_rrc_f1_ho_complete(&g_rrc, a);
  cur_sender = "?"; cur_object = 0;
  CHECK(log_has("TARGET_CONTEXT_KEPT"), "the completed handover drops the entry");
  f1tab[a->rrc_ue_id].d = (f1_ue_data_t){.secondary_ue = TID, .e1_assoc_id = -1, .du_assoc_id = TGT};
  a->ho_context = NULL;
  f1_round();
  CHECK(log_has("event=RESOURCE_RELEASED") && cmds_to_ctx(TGT, TID) == 0, "released on the source's Complete; nothing sent to the target");
  dump_cmds(); dump_records("end");
  (void)opA;
  return 0;
}
static int task_reuse_refused(void)
{
  printf("== TASK-REUSE a refresh of another UE object with the same CU UE id toward the same target, while pending\n");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1);
  int sA; uint64_t opA; task_dispatch(&sA, &opA); task_fail(sA, opA);
  const uint32_t cuA = U(sA)->rrc_ue_id; const uint64_t objA = U(sA)->ebar_object;
  /* The source's cookie-less commands are dropped at the queue while the registry tracks the source tuple, so A is
   * removed here through the end of DU-A's epoch (the AMF's command then finds no DU association). */
  epoch_end(5, 1234);
  amf_release(cuA); f1_round(); tick();
  CHECK(!ue_present[sA], "A's UE object is removed");
  CHECK(!claim_settled(opA), "A's claim is held by the pending target");
  const int sC = ue_new(5, 0x4801);
  CHECK(U(sC)->rrc_ue_id == cuA, "C has A's CU UE id %u", cuA);
  tick_object = U(sC)->ebar_object;
  advance(5 * XMS);
  const uint64_t due = vclock_ns + 100 * XMS; arm(sC, due, 1);
  advance(due - vclock_ns); tick();
  CHECK(!U(sC)->ho_context && R(sC) && R(sC)->phase == DL_ARMED, "C's refresh is not dispatched and stays ARMED");
  CHECK(log_has("event=DISPATCH_REFUSED") && log_has("DISPATCH_DEFERRED"), "deferred: target_setup_pending");
  CHECK(setup_answer(cuA, TID, objA), "the late answer for A is taken by the adapter");
  CHECK(!U(sC)->ho_context, "C is not given A's answer");
  f1_transmit_all(); const int ci = cplt_of(TGT, TID); if (ci >= 0) deliver_one_complete(ci);
  advance(5 * XMS); tick();
  CHECK(U(sC)->ho_context && R(sC) && R(sC)->phase == DL_RUNNING, "C's refresh is dispatched on the next tick");
  dump_cmds(); dump_world(); dump_claims(); dump_records("end");
  return 0;
}
static int task_epoch_end(void)
{
  printf("== TASK-EPOCH the target DU's association ends while the setup is pending\n");
  int sA; uint64_t opA; task_dispatch(&sA, &opA); task_fail(sA, opA);
  epoch_end(5, 1234);
  CHECK(!claim_settled(opA), "held by the pending target after the source's epoch end");
  epoch_end(TGT, 1235);
  CHECK(log_has("note=association_epoch_ended") && claim_settled(opA), "the target DU's epoch end releases the pending target and the claim settles");
  dump_cmds(); dump_world(); dump_claims();
  return 0;
}

static int run_scenario(const char *name)
{
  if (!strcmp(name, "ord_unanswered_at_timeout")) return ord_unanswered_at_timeout();
  if (!strcmp(name, "ord_late_answer")) return ord_late_answer(0);
  if (!strcmp(name, "ord_late_answer_reused")) return ord_late_answer(1);
  if (!strcmp(name, "ord_completed")) return ord_completed();
  if (!strcmp(name, "ord_reuse_refused")) return ord_reuse_refused();
  if (!strcmp(name, "ord_epoch_end")) return ord_epoch_end();
  if (!strcmp(name, "task_unanswered_at_failure")) return task_unanswered_at_failure();
  if (!strcmp(name, "task_late_answer")) return task_late_answer();
  if (!strcmp(name, "task_completed")) return task_completed();
  if (!strcmp(name, "task_reuse_refused")) return task_reuse_refused();
  if (!strcmp(name, "task_epoch_end")) return task_epoch_end();
  printf("unknown scenario %s\n", name); return 2;
}
