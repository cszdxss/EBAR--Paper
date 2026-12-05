/* T7 scenarios: an obligation authorized for an F1 dispatch whose dispatch nr_rrc_trigger_f1_ho (production body)
 * refuses before nr_ebar_dl_f1_begin.  Names: t7_<cause>_<path>[_victim]
 *   cause: nd1   the AMF has commanded the UE's release (an_release, rrc_gNB_mobility.c:576)
 *          query a configuration query is pending (:583)
 *          xid   an RRC transaction is outstanding (:590-596)
 *          drb / hoctx  no DRB / an existing handover context (:612 / :620); not expected to occur after authorization
 *   path:  timer   the 5 ms watchdog executes the ARMED local obligation at its due (nr_ebar_dl_timer -> issue)
 *          telnet  `deadline <op> 3` (RRC_EBAR_DEADLINE_COMMAND kind 3 -> issue) at due, before the next tick
 *   victim: DU-B (the handover target) has given the same DU UE id to another UE object. */
static uint32_t SRC_DU = 0x4601;   /* the DU UE id DU-A drew for UE A */

static int count_cmds_to(int32_t assoc, uint32_t du, const char *sender_prefix)
{ int n = 0; for (int i = 0; i < n_cmds; i++) if (cmds[i].assoc == assoc && cmds[i].du == du && !strncmp(cmds[i].sender, sender_prefix, strlen(sender_prefix))) n++; return n; }
static int victim_removed_by_s4(uint64_t victim_obj)
{ int n = 0; for (int i = 0; i < n_cmds; i++) if (!strncmp(cmds[i].sender, "S4", 2) && cmds[i].du_action && !strcmp(cmds[i].du_action, "REMOVED") && cmds[i].du_owner == victim_obj) n++; return n; }
static int echo_certifications(void)
{ int n = 0; for (int i = 0; i < n_cplts; i++) if (cplts[i].echo && cplts[i].certified > 0) n++; return n; }

static int t7(const char *cause, const char *path, bool victim)
{
  printf("== T7 cause=%s path=%s victim=%d\n", cause, path, (int)victim);
  boot(!strcmp(path, "sctimer") ? "samecell-fallback" : NULL);   /* carrier f1 (the code default), or same-cell fallback (the radio runs) */
  const int sA = ue_new(5, SRC_DU);              /* UE A at DU-A (source) */
  int sV = -1;
  if (victim) sV = ue_new(6, SRC_DU);            /* another UE object at DU-B holding the same DU UE id */
  const uint64_t victim_obj = sV >= 0 ? U(sV)->ebar_object : 0;
  advance(5 * XMS);
  const uint64_t due = vclock_ns + 100 * XMS;
  const uint64_t op = arm(sA, due, 1);
  const binding *b = for_ue(U(sA));
  CHECK(op && b && ebar_dl_query(&cell, b->id)->phase == DL_ARMED && b->qualified, "obligation of UE A ARMED with qualification q_assoc=%d q_du=%u q_target=%d (target = DU-B)",
        b ? b->qualified_assoc : -1, b ? b->qualified_du : 0, b ? b->qualified_target : -1);
  /* the refusal cause */
  if (!strcmp(cause, "nd1")) { amf_release(U(sA)->rrc_ue_id); f1_transmit_all(); }  /* S6 with RRCRelease; DU-A arms its release timer */
  else if (!strcmp(cause, "query")) host_pending_query[U(sA)->rrc_ue_id] = true;
  else if (!strcmp(cause, "xid")) U(sA)->xids[2] = RRC_ACTION_HOST_OTHER;
  else if (!strcmp(cause, "drb")) U(sA)->drbs.n = 0;
  else if (!strcmp(cause, "hoctx")) U(sA)->ho_context = alloc_ho_ctx(HO_CTX_BOTH);
  advance(due - vclock_ns);
  note("due reached; executing via %s", path);
  const int setups0 = n_ue_ctx_setup;
  if (!strcmp(path, "telnet")) { cmd(3, U(sA)->rrc_ue_id, op, 0, 0, 0); advance(5 * XMS); tick(); }
  else tick();
  const bool authorized = log_has("FALLBACK_AUTHORIZED");
  note("authorized=%d issue_failed=%d ue_context_setup_sent=%d", (int)authorized, log_count("event=ISSUE_FAILED"), n_ue_ctx_setup - setups0);
  advance(5 * XMS); tick();                       /* one more tick (sweep + report for the telnet path) */
  dump_records("after the refused dispatch");
  dump_claims(); dump_rs();
  printf("  claim instances vs. DU contexts (who owns each value):\n");
  for (int i = 0; i < EBAR_R_CLAIM_MAX; i++) { const ebar_r_claim *c = ebar_r_claim_at(&r_claims, i); for (size_t k = 0; c && k < c->n_inst; k++) {
      const ebar_r_instance *in = &c->inst[k]; const du_ctx *x = du_find(in->assoc, in->du_ue_id);
      printf("    inst assoc=%d is %s (association of the %s); du_ue=%u was drawn by %s for UE A; context at %s with that id: %s\n",
             in->assoc, du_name(in->assoc), in->assoc == 6 ? "TARGET" : "SOURCE", in->du_ue_id, in->du_ue_id == SRC_DU ? "DU-A (SOURCE)" : "?",
             du_name(in->assoc), x ? (x->owner_object == U(sA)->ebar_object ? "UE A's own" : "ANOTHER UE OBJECT's") : "none"); } }
  /* the F1 side acts */
  f1_round(); tick(); du_fire_release_timers(); f1_round(); tick();
  dump_cmds(); dump_world(); dump_records("after the DU answered"); dump_claims(); dump_rs();
  const int t7_cmds = count_cmds_to(6, SRC_DU, "S4");
  note("S4 commands to DU-B naming DU-A's id %u: %d (queued: %s)", SRC_DU, t7_cmds, t7_cmds ? cmds[0].queue : "-");
  CHECK(t7_cmds == 0, "no Release Command to the target DU naming the source DU's UE id");
  CHECK(victim_removed_by_s4(victim_obj) == 0, "no DU context of another UE object removed by the retirement");
  CHECK(echo_certifications() == 0, "no claim instance certified by a DU echo");
  if (authorized) CHECK(n_amf_req >= 1, "the failed refresh still leads to a core release request for UE A (stop decision kept)");
  /* capacity */
  const int held = holders();
  note("records holding capacity now: %d (K=1)", held);
  /* the AMF completes UE A's release if it was asked to (retirement or nd1) */
  rrc_gNB_ue_context_t *ca = rrc_gNB_get_ue_context(&g_rrc, 1);
  if (ca && ca->ue_context.ebar_object == 1 && !ca->ue_context.an_release && n_amf_req) { amf_release(1); f1_round(); du_fire_release_timers(); f1_round(); }
  advance(50 * XMS); tick();                      /* past due + jitter of an obligation that never authorized */
  dump_world();
  const int sB = ue_new(5, 0x5002);
  const bool admitted = second_ue_admitted(sB);
  CHECK(admitted, "after UE A is gone, a second UE's obligation is authorized (capacity came back)");
  dump_records("after the probe"); dump_claims();
  if (!admitted && authorized) {
    /* what releases the claim, if anything? */
    const uint64_t t0 = vclock_ns;
    if (sV >= 0 && ue_present[sV]) {
      note("recovery 1: the other UE object at DU-B is released normally (AMF)");
      amf_release(U(sV)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick();
      note("  claims settled=%d holders=%d", settled_claims(), holders());
    }
    note("recovery 2: 3 s pass (T_ret bound = 2 s)");
    for (int i = 0; i < 600; i++) { advance(5 * XMS); tick(); }
    f1_round(); tick();
    note("  claims settled=%d holders=%d", settled_claims(), holders());
    note("recovery 3: DU-B restarts (association lost, F1 Setup on a new epoch, full Reset, Reset acknowledged)");
    association_lost(6); advance(100 * XMS); tick();
    association_reestablished(6, 1235); tick();
    if (reset_sent_assoc == 6) { advance(5 * XMS); nr_ebar_r_reset_ack(6, reset_txn); tick(); }
    else note("  no Reset was sent toward DU-B (no older-epoch claim instance of gNB-DU 1235)");
    note("  claims settled=%d holders=%d after %" PRIu64 " ms", settled_claims(), holders(), (vclock_ns - t0) / XMS);
    note("recovery 4: DU-A restarts likewise");
    association_lost(5); advance(100 * XMS); tick();
    association_reestablished(5, 1234); tick();
    if (reset_sent_assoc == 5) { advance(5 * XMS); nr_ebar_r_reset_ack(5, reset_txn); tick(); }
    else note("  no Reset was sent toward DU-A");
    note("  claims settled=%d holders=%d after %" PRIu64 " ms", settled_claims(), holders(), (vclock_ns - t0) / XMS);
    dump_claims();
    const int sC = ue_new(6, 0x5003);
    const bool admitted2 = second_ue_admitted(sC);
    note("after the recovery attempts a new UE's obligation is %s", admitted2 ? "AUTHORIZED" : "STILL REFUSED");
  }
  dump_records("final");
  return 0;
}

static int run_t7(const char *name)
{
  char cause[16] = {0}, path[16] = {0}; int victim = strstr(name, "_victim") != NULL;
  if (sscanf(name, "t7_%15[^_]_%15[^_]", cause, path) != 2) return -1;
  return t7(cause, path, victim);
}
