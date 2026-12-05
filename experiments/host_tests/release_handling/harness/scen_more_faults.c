/* Further fault scenarios (target association lost, duplicate target, lost source DU).  They reuse the helpers of scen_faults.c (R, f1_target_created, common_rows). */

/* RV-TGTLOST: F1 refresh dispatched, target context created at DU-B, then DU-B's association is lost while the
 * handover context is still attached to UE A (production: invalidate_du_connections only logs for such a UE; the
 * cell container is freed by rrc_cleanup_du; the host keeps a static cell, so only the accounting is observed).
 * A then fails unconfirmed.  The scenario checks that A's claim settles on A's own source evidence. */
static int rv_tgtlost(void)
{
  printf("== RV-TGTLOST F1 refresh in flight, target DU association lost before the obligation fails\n");
  boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  advance(dueA - vclock_ns); tick();
  CHECK(U(sA)->ho_context && R(sA) && R(sA)->phase == DL_RUNNING, "A's F1 refresh dispatched");
  f1_target_created(sA, 0x7001);
  advance(20 * XMS);
  association_lost(6);
  note("DU-B lost; A still has ho_context=%d target du_ue=%u", U(sA)->ho_context != NULL, U(sA)->ho_context ? U(sA)->ho_context->target->du_ue_id : 0);
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  dump_records("after A's failure"); dump_claims(); dump_rs();
  f1_round(); du_fire_release_timers(); f1_round(); tick();
  if (ue_present[sA] && U(sA)->ebar_object == objA) { amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick(); }
  dump_cmds(); dump_world(); dump_records("after A's release chain"); dump_claims(); dump_rs();
  CHECK(holders() == 0, "A's holding returned after A's own release chain (holders %d)", holders());
  /* DU-B comes back on a new association, full Reset, ack */
  cell_b.assoc_id = 9;
  association_reestablished(9, 1235); tick();
  note("DU-B re-setup on assoc 9: Reset sent toward 9 = %d", (int)(reset_sent_assoc == 9));
  if (reset_sent_assoc == 9) { advance(5 * XMS); nr_ebar_r_reset_ack(9, reset_txn); tick(); }
  for (int i = 0; i < 500; i++) { advance(5 * XMS); tick(); }
  dump_claims();
  note("holders after DU-B re-setup: %d", holders());
  /* the source side: DU-A restarts as well (the only certificate there is for a source instance whose cookie-less S4
   * was dropped by the registry), full Reset, ack */
  association_lost(5); advance(100 * XMS); tick();
  cell_a.assoc_id = 8;
  association_reestablished(8, 1234); tick();
  note("DU-A re-setup on assoc 8: Reset sent toward 8 = %d", (int)(reset_sent_assoc == 8));
  if (reset_sent_assoc == 8) { advance(5 * XMS); nr_ebar_r_reset_ack(8, reset_txn); tick(); }
  for (int i = 0; i < 100; i++) { advance(5 * XMS); tick(); }
  dump_claims(); dump_world();
  CHECK(holders() == 0, "A's holding returned at the latest after both DUs re-set up and acknowledged a Reset (holders %d)", holders());
  dump_records("final");
  return 0;
}

/* RV-TGTDUP: F1 refresh in flight, target context at DU-B created; A fails; the retirement runs; DU-B gives the id of
 * A's target context to a new UE N; UE A re-establishes on its source cell, so the CU runs the handover cancel
 * (production nr_rrc_cancel_f1_ho in rrc_gNB_mobility.c) which commands the target context. */
static int rv_tgtdup(void)
{
  printf("== RV-TGTDUP retirement + handover cancel both command A's target context; DU-B reuses the id in between\n");
  boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  advance(dueA - vclock_ns); tick();
  CHECK(U(sA)->ho_context && R(sA) && R(sA)->phase == DL_RUNNING, "A's F1 refresh dispatched");
  f1_target_created(sA, 0x7001);
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  dump_records("after A's failure"); dump_claims(); dump_rs();
  f1_round(); tick();                          /* retirement commands transmitted, Completes delivered */
  int sN = -1;
  if (!du_find(6, 0x7001)) { sN = ue_new(6, 0x7001); note("DU-B gave 0x7001 to new UE N (object %" PRIu64 ")", U(sN)->ebar_object); }
  else note("A's target context at DU-B still exists; no reuse possible");
  if (ue_present[sA] && U(sA)->ebar_object == objA && U(sA)->ho_context) {
    note("UE A re-establishes on its source cell: handover cancel");
    cur_sender = "S8(ho cancel)"; cur_object = objA;
    nr_rrc_cancel_f1_ho(&g_rrc, U(sA));
    cur_sender = "?"; cur_object = 0;
    U(sA)->ho_context = NULL;                  /* nr_rrc_finalize_ho */
  } else note("A has no handover context any more (removed=%d)", (int)!(ue_present[sA] && U(sA)->ebar_object == objA));
  f1_round(); du_fire_release_timers(); f1_round(); tick();
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  common_rows(sA, objA);
  if (sN >= 0) CHECK(ue_present[sN] && du_find(6, 0x7001) && du_find(6, 0x7001)->owner_object == U(sN)->ebar_object, "(ii) N keeps its DU context at DU-B");
  return 0;
}

/* RV-SCDULOST: same-cell refresh dispatched (exchange at phase 3), the serving DU's association is lost, the UE
 * object stays (SA: release request to the AMF), the obligation fails, then the AMF releases A and DU-A comes back. */
static int rv_scdulost(void)
{
  printf("== RV-SCDULOST same-cell refresh in flight, serving DU association lost before the obligation fails\n");
  boot("samecell-fallback");
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  advance(dueA - vclock_ns); tick();
  CHECK(R(sA) && R(sA)->phase == DL_RUNNING && sc_sent == 1, "A's same-cell refresh authorized and its query left the CU");
  U(sA)->ebar_samecell.phase = 3;
  advance(50 * XMS);
  association_lost(5);
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  dump_records("after A's failure"); dump_claims(); dump_rs();
  if (ue_present[sA] && U(sA)->ebar_object == objA) { amf_release(U(sA)->rrc_ue_id); f1_round(); tick(); }
  cell_a.assoc_id = 8;
  association_reestablished(8, 1234); tick();
  note("DU-A re-setup on assoc 8: Reset sent toward 8 = %d", (int)(reset_sent_assoc == 8));
  if (reset_sent_assoc == 8) { advance(5 * XMS); nr_ebar_r_reset_ack(8, reset_txn); tick(); }
  for (int i = 0; i < 500; i++) { advance(5 * XMS); tick(); }
  dump_world(); dump_claims(); dump_records("final");
  CHECK(holders() == 0, "A's holding returned after the DU-A Reset acknowledgement (holders %d)", holders());
  return 0;
}

static int run_review(const char *name)
{
  if (!strcmp(name, "rv_tgtlost")) return rv_tgtlost();
  if (!strcmp(name, "rv_tgtdup")) return rv_tgtdup();
  if (!strcmp(name, "rv_scdulost")) return rv_scdulost();
  return -1;
}
