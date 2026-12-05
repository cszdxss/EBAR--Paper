/* Fault-path scenarios (SC-W, DUP, RST-0, lost before transmission) on the production adapter and the
 * extracted production RRC bodies.  Every scenario carries a BYSTANDER UE Z whose refresh is in flight on the same
 * account (K=2): its holding must not be returned by A's events (no unrelated permit returned) and must return on its
 * own evidence at the end (no permit lost). */

static int sZ = -1;                 /* bystander slot */
/* Ageing of outstanding release commands (OAI_EBAR_RS_AGEING=1); without the table every command is sent. */
static bool rs_ageing_on(void) { const char *v = getenv("OAI_EBAR_RS_AGEING"); return v && !strcmp(v, "1"); }
static bool rs_resend_expected(void) { return !table_on() || rs_ageing_on(); }
static bool rs_outstanding(int32_t assoc, uint32_t du)
{ for (size_t i = 0; i < EBAR_RS_MAX; i++) if (r_rs.e[i].used && r_rs.e[i].assoc == assoc && r_rs.e[i].du_ue_id == du && r_rs.e[i].phase == EBAR_RS_COMMANDED) return true; return false; }
static size_t rec_of(int s) { binding *b = for_ue(U(s)); return b ? (size_t)(b - binds) : (size_t)-1; }
static const ebar_dl_record *R(int s) { size_t i = rec_of(s); return i == (size_t)-1 ? NULL : &cell.records[i]; }
/* dispatch-side model of an F1 handover that is under way: the target DU created the context and the CU learned it */
static void f1_target_created(int s, uint32_t tid)
{
  gNB_RRC_UE_t *u = U(s); assert(u->ho_context);
  const int32_t ta = u->ho_context->target->cell->assoc_id;
  du_create(ta, tid, u->ebar_object, u->rrc_ue_id); u->ho_context->target->du_ue_id = tid;
  u->ho_context->source->cell = rrc_get_pcell_for_ue(&g_rrc, u); u->ho_context->source->du_ue_id = f1tab[u->rrc_ue_id].d.secondary_ue;
#ifdef RELEASE_STATE
  nr_ebar_rs_context_learned(ta, tid);       /* as in rrc_gNB.c */
#endif
  ebar_test_log("HOST F1 UE_CONTEXT_SETUP_RESPONSE target assoc=%d du_ue=%u cu_ue=%u\n", ta, tid, u->rrc_ue_id);
}
/* the UE executes: reconfiguration bound, Complete received (key confirmed) */
static void key_confirm(int s)
{
  gNB_RRC_UE_t *u = U(s); u->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACTIVATED;
  nr_ebar_dl_sent(u->rrc_ue_id, 1, 77, true); nr_ebar_dl_complete(u, 1, 77);
}
static void bystander_arm(const char *carrier, uint64_t due)
{
  sZ = ue_new(7, 0x6001);
  arm(sZ, due, 1);
  (void)carrier;
}
/* Z's own evidence: same-cell: DU retirement after a real completion; F1: S7 with cookie, DU removes the source */
static void bystander_finish(void)
{
  if (sZ < 0 || !ue_present[sZ]) return;
  gNB_RRC_UE_t *z = U(sZ);
  const ebar_dl_record *r = R(sZ);
  if (!r || r->phase != DL_RUNNING) { note("bystander record not RUNNING (phase %d)", r ? (int)r->phase : -1); return; }
  if (z->ho_context) {                      /* F1 carrier */
    f1_target_created(sZ, 0x6101);
    key_confirm(sZ);
    const nr_rrc_cell_container_t *t = z->ho_context->target->cell; const uint32_t tid = z->ho_context->target->du_ue_id;
    cur_sender = "S7(bystander HO complete)"; cur_object = z->ebar_object;
    nr_rrc_f1_ho_complete(&g_rrc, z);       /* production body: S7 to the source with the registry cookie */
    cur_sender = "?";
    f1tab[z->rrc_ue_id].d = (f1_ue_data_t){.secondary_ue = tid, .e1_assoc_id = -1, .du_assoc_id = t->assoc_id};
    z->ho_context = NULL;
    f1_round();
  } else {                                  /* same-cell */
    key_confirm(sZ); z->ebar_samecell.phase = 4; nr_ebar_dl_samecell_retired(z); z->ebar_samecell.phase = 0;
  }
  r = R(sZ);
  note("bystander Z after its own evidence: phase=%d held=%d released=%d", r ? (int)r->phase : -1, r ? (int)r->resource_held : -1, r ? (int)r->resource_released : -1);
}
static bool bystander_held(void) { const ebar_dl_record *r = sZ >= 0 && ue_present[sZ] ? R(sZ) : NULL; return r && r->resource_held && !r->resource_released; }
static int cmds_to_ctx(int32_t assoc, uint32_t du) { int n = 0; for (int i = 0; i < n_cmds; i++) if (cmds[i].assoc == assoc && cmds[i].du == du && !strcmp(cmds[i].tx, "TRANSMITTED")) n++; return n; }
static int removals_of_object_by_other(void)
{ int n = 0; for (int i = 0; i < n_cmds; i++) if (cmds[i].du_action && cmds[i].du_owner && cmds[i].for_object && cmds[i].du_owner != cmds[i].for_object
      && (!strcmp(cmds[i].du_action, "REMOVED") || !strncmp(cmds[i].du_action, "RRCRelease", 10))) n++; return n; }
static void common_rows(int sA, uint64_t objA)
{
  printf("  ---- rows\n");
  /* (i) each real DU context is the object of at most one effective release */
  int worst = 0; uint32_t wg = 0;
  for (uint32_t g = 1; g <= ghost_ctr; g++) { int n = 0; for (int i = 0; i < n_cmds; i++) if (cmds[i].du_ghost == g && cmds[i].du_action && (!strcmp(cmds[i].du_action, "REMOVED") || !strncmp(cmds[i].du_action, "RRCRelease", 10) || !strncmp(cmds[i].du_action, "already", 7))) n++; if (n > worst) { worst = n; wg = g; } }
  CHECK(worst <= 1, "(i) every real DU context received at most one effective Release Command (max %d, ghost %u)", worst, wg);
  CHECK(removals_of_object_by_other() == 0, "(ii) no command sent for one UE object acted on a DU context of another UE object");
}

/* ------------------------------------------------------------------- SC-W */
static int scw(bool amf_after_first_complete)
{
  printf("== SC-W same-cell refresh dispatched, never confirmed; AMF command %s the first Release Complete\n", amf_after_first_complete ? "AFTER" : "BEFORE");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1); boot("samecell-fallback");
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  bystander_arm("samecell-fallback", dueA + 700 * XMS);
  advance(dueA - vclock_ns); tick();
  CHECK(R(sA) && R(sA)->phase == DL_RUNNING && sc_sent == 1, "A's same-cell refresh authorized and its query left the CU");
  U(sA)->ebar_samecell.phase = 3;           /* MODEL: the DU answered, the RRC command went to the UE; the UE never confirms */
  /* run the clock to the failure (occupancy 800 ms after authorization); Z executes at its due on the way */
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  note("A failed at +%" PRIu64 " ms after its due; Z phase=%d held=%d", (vclock_ns - dueA) / XMS, R(sZ) ? (int)R(sZ)->phase : -1, (int)bystander_held());
  dump_records("after A's failure"); dump_claims(); dump_rs();
  const bool z_held_before = bystander_held();
  const int retire_cmds = n_cmds;
  note("Release Commands sent by the retirement: %d; core release requests: %d", retire_cmds, n_amf_req);
  if (!amf_after_first_complete) {
    amf_release(U(sA)->rrc_ue_id);
    f1_round(); du_fire_release_timers(); f1_round();
  } else {
    f1_round(); du_fire_release_timers(); f1_round();
    note("first Release Complete(s) delivered: %d", n_cplts);
    if (ue_present[sA] && U(sA)->ebar_object == objA) amf_release(U(sA)->rrc_ue_id);
    f1_round(); du_fire_release_timers(); f1_round();
  }
  tick();
  /* (ii): the DU gives A's DU UE id to a new UE object; a late echo / second command must not touch it */
  const int sN = ue_new(5, 0x4601);
  f1_round(); du_fire_release_timers(); f1_round(); tick();
  dump_cmds(); dump_world(); dump_records("after the release chain"); dump_claims(); dump_rs();
  common_rows(sA, objA);
  CHECK(ue_present[sN] && du_find(5, 0x4601) && du_find(5, 0x4601)->owner_object == U(sN)->ebar_object, "(ii) the new UE object that reuses A's DU UE id keeps its DU context");
  CHECK(z_held_before && bystander_held(), "(iv) the bystander's holding was not returned by A's events");
  const int heldA = holders() - (bystander_held() ? 1 : 0);
  CHECK(heldA == 0, "A's holding came back after the release chain finished (holders other than Z: %d)", heldA);
  bystander_finish();
  CHECK(!bystander_held(), "(iv) the bystander's holding returned on its own evidence (no permit lost)");
  note("holders at end: %d", holders());
  return 0;
}

/* -------------------------------------------------------------------- DUP */
static int dup(bool reuse)
{
  printf("== DUP second NGAP UE Context Release Command for the same UE object while the first is outstanding; DU id reuse=%d\n", (int)reuse);
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1); boot("samecell-fallback");
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  bystander_arm("samecell-fallback", vclock_ns + 100 * XMS);
  advance(101 * XMS); tick();
  amf_release(U(sA)->rrc_ue_id);           /* first command: S6 with RRCRelease */
  f1_transmit_all();
  int sN = -1;
  if (reuse) {
    du_fire_release_timers();               /* the DU removes A's context and queues its Complete (not yet at the CU) */
    sN = ue_new(5, 0x4601);                 /* the DU gives the freed id to a new UE; the CU creates object N */
  }
  advance(2 * XMS);
  amf_release(U(sA)->rrc_ue_id);           /* second command for the same UE object (AMF retransmission / T_ret re-request / lost-connection request) */
  f1_transmit_all(); deliver_completes();
  du_fire_release_timers(); f1_round(); tick();
  dump_cmds(); dump_world(); dump_rs();
  common_rows(sA, objA);
  if (reuse) CHECK(ue_present[sN] && du_find(5, 0x4601) && du_find(5, 0x4601)->owner_object == U(sN)->ebar_object, "(ii) the new UE object that reuses A's DU UE id keeps its DU context");
  CHECK(!ue_present[sA] || U(sA)->ebar_object != objA, "A's UE object was removed");
  CHECK(n_ngap_cplt >= 1, "the AMF got an NGAP UE Context Release Complete for A (count %d)", n_ngap_cplt);
  CHECK(bystander_held(), "(iv) the bystander's holding was not returned by A's events");
  bystander_finish();
  CHECK(!bystander_held(), "(iv) the bystander's holding returned on its own evidence");
  return 0;
}

/* ------------------------------------------------------------------ RST-0 */
static int rst0(void)
{
  printf("== RST-0 DU-A association lost while a release is outstanding and a claim instance is open; F1 Setup on a new epoch; Reset acknowledgement\n");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  const int sB = ue_new(5, 0x4701); const uint64_t objB = U(sB)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  bystander_arm(NULL, dueA + 700 * XMS);
  advance(dueA - vclock_ns); tick();
  CHECK(U(sA)->ho_context && R(sA)->phase == DL_RUNNING, "A's F1 refresh dispatched (UE Context Setup left the CU)");
  f1_target_created(sA, 0x7001);           /* DU-B created A's target context; the UE never executes */
  while (R(sA) && R(sA)->phase == DL_RUNNING) { advance(5 * XMS); tick(); }
  note("A failed at +%" PRIu64 " ms; bystander Z phase=%d held=%d", (vclock_ns - dueA) / XMS, R(sZ) ? (int)R(sZ)->phase : -1, (int)bystander_held());
  dump_records("after A's failure"); dump_claims(); dump_rs();
  f1_round();
  /* B's release is outstanding at DU-A when the association goes: transmitted, the DU's release timer running */
  amf_release(U(sB)->rrc_ue_id); f1_transmit_all();
  /* and C's release command is still in the F1AP task queue (accepted at the queue stage, not yet transmitted) */
  const int sC = ue_new(5, 0x4801); const uint64_t objC = U(sC)->ebar_object;
  tx_hold = true; amf_release(U(sC)->rrc_ue_id); tx_hold = false;
  const bool z_held_before = bystander_held();
  const int heldA0 = holders() - (int)bystander_held();
  note("before the loss: claims=%zu settled=%d holders(A)=%d", ebar_r_claims_size(&r_claims), settled_claims(), heldA0);
  association_lost(5); advance(1 * XMS);
  f1_transmit_all();                         /* the F1AP task reaches C's command after the loss */
  advance(4 * XMS); tick();
  dump_rs();
  /* the AMF answers the lost-connection release requests of B and C (A's later, so that N can take B's CU number) */
  const uint32_t cuB = U(sB)->rrc_ue_id;
  amf_release(cuB); amf_release(U(sC)->rrc_ue_id); f1_round(); tick();
  CHECK(!ue_present[sB] || U(sB)->ebar_object != objB, "B (command transmitted, no Complete at the loss) was removed through the DU-offline branch");
  CHECK(!ue_present[sC] || U(sC)->ebar_object != objC, "C (command still queued at the loss) was removed through the DU-offline branch");
  note("after the loss: claims settled=%d holders(A)=%d", settled_claims(), holders() - (int)bystander_held());
  /* DU-A comes back on a NEW SCTP association (assoc id 8; Linux SCTP does not hand out the old id again) */
  cell_a.assoc_id = 8;
  association_reestablished(8, 1234); tick();
  const bool reset = reset_sent_assoc == 8;
  note("F1 Setup of DU-A on assoc 8 epoch %" PRIu64 ": full Reset sent=%d, gate toward DU-A closed=%d", ebar_f1_association_epoch(8), (int)reset, (int)nr_ebar_r_du_gate_closed_assoc(8));
  const int heldA1 = holders() - (int)bystander_held();
  note("before the Reset acknowledgement: holders other than Z=%d", heldA1);
  if (reset) { advance(5 * XMS); nr_ebar_r_reset_ack(8, reset_txn); tick(); }
  note("after the Reset acknowledgement: gate closed=%d holders other than Z=%d", (int)nr_ebar_r_du_gate_closed_assoc(8), holders() - (int)bystander_held());
  /* (ii) a new UE object on the new association reuses B's CU number and B's DU UE id */
  const int sN = ue_new(8, 0x4701); const uint64_t objN = U(sN)->ebar_object;
  note("new UE object N: cu_ue=%u (B had %u), DU UE id 0x4701 (B's), assoc 8 epoch %" PRIu64, U(sN)->rrc_ue_id, cuB, ebar_f1_association_epoch(8));
  if (ue_present[sA] && U(sA)->ebar_object == objA) { amf_release(U(sA)->rrc_ue_id); f1_round(); tick(); }   /* A's lost-connection release */
  f1_round(); du_fire_release_timers(); f1_round(); tick();
  CHECK(ue_present[sN] && U(sN)->ebar_object == objN && du_find(8, 0x4701) && du_find(8, 0x4701)->owner_object == objN,
        "(ii) the new UE object reusing B's numbers keeps its UE object and DU context (no late message of B reached it)");
  du_fire_release_timers(); f1_round(); tick();
  dump_cmds(); dump_world(); dump_records("after the Reset acknowledgement"); dump_claims(); dump_rs();
  common_rows(sA, objA);
  const int heldA = holders() - (int)bystander_held();
  CHECK(heldA == 0, "(iii) after the Reset acknowledgement A's held capacity is back (holders other than Z: %d)", heldA);
  CHECK(z_held_before && bystander_held(), "(iv) the bystander's holding was not returned by A's or B's events");
  bystander_finish();
  CHECK(!bystander_held(), "(iv) the bystander's holding returned on its own evidence");
  (void)objB;
  return 0;
}

/* --------------------------------------------- (v) command queued, never transmitted */
static int lostq(void)
{
  printf("== LOSTQ the AMF-commanded Release Command is accepted at the queue stage (transport true) and lost before transmission\n");
  setenv("OAI_EBAR_DEADLINE_CAP_K", "2", 1); boot("samecell-fallback");
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  bystander_arm("samecell-fallback", vclock_ns + 100 * XMS);
  advance(101 * XMS); tick();
  drop_after_queue = true; amf_release(U(sA)->rrc_ue_id); drop_after_queue = false;
  f1_round();
  CHECK(bystander_held(), "(iv) the bystander's holding was not returned by A's lost command");
  bystander_finish();                        /* before the long waits: Z's own occupancy would otherwise run out */
  CHECK(!bystander_held(), "(iv) the bystander's holding returned on its own evidence");
  const int cert0 = certified_instances(), set0 = settled_claims();
  for (int k = 0; k < 3; k++) {
    advance(k == 0 ? 1000 * XMS : 1500 * XMS);
    note("t=+%d ms: the AMF repeats its UE Context Release Command", k == 0 ? 1000 : k == 1 ? 2500 : 4000);
    amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick();
    if (!ue_present[sA] || U(sA)->ebar_object != objA) { note("A removed after repeat %d", k + 1); break; }
  }
  dump_cmds(); dump_world(); dump_rs();
  CHECK(certified_instances() == cert0 && settled_claims() == set0, "(v) nothing was certified or settled by the lost command or by its expiry");
  if (rs_resend_expected())
    CHECK(!ue_present[sA] || U(sA)->ebar_object != objA, "(v) A's release finished after a repeated command (T_ret bound)");
  else
    CHECK(ue_present[sA] && U(sA)->ebar_object == objA && rs_outstanding(5, 0x4601) && log_count("wait_for_outstanding_complete") == 3,
          "(v) no ageing: the lost command is not sent again, its entry stays outstanding and the three repeats wait (until the association ends)");
  common_rows(sA, objA);
  return 0;
}

/* ---------------- DUP with a short T_ret: a command answered after T_ret, against the release table ---------------
 * T_ret = 50 ms.  A's refresh fails (F1 carrier, refused for an outstanding RRC transaction: T7 path), the retirement
 * asks the core; the AMF's first command (S6 with RRCRelease) reaches DU-A at +3 ms, the DU answers only after 200 ms.
 * At T_ret the retirement asks the core again; the AMF's second command arrives about 5 ms later.
 * lost=true: the first command is accepted at the queue and never transmitted; the DU answers nothing; the AMF
 * repeats once more on its own at +2.5 s. */
static int dup_tretshort(bool lost)
{
  printf("== DUP-TRETSHORT T_ret=50 ms, DU release time 200 ms, second AMF command at T_ret+5 ms%s\n", lost ? "; first command LOST before transmission" : "");
  setenv("OAI_EBAR_R_TRET_MS", "50", 1);
  boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  advance(5 * XMS);
  const uint64_t dueA = vclock_ns + 100 * XMS;
  arm(sA, dueA, 1); tick_object = objA;
  U(sA)->xids[2] = RRC_ACTION_HOST_OTHER;
  advance(dueA - vclock_ns); tick();                 /* refused dispatch -> failure -> retirement (1st core request) */
  const uint64_t t0 = vclock_ns;
  CHECK(n_amf_req == 1, "retirement asked the core once at the failure");
  advance(3 * XMS);
  if (lost) drop_after_queue = true;
  amf_release(U(sA)->rrc_ue_id);                     /* AMF command #1 */
  drop_after_queue = false;
  f1_transmit_all();
  while (n_amf_req < 2 && vclock_ns < t0 + 500 * XMS) { advance(5 * XMS); tick(); }
  note("second core request at +%" PRIu64 " ms (T_ret bound)", (vclock_ns - t0) / XMS);
  advance(5 * XMS);
  if (ue_present[sA] && U(sA)->ebar_object == objA) { amf_release(U(sA)->rrc_ue_id); f1_transmit_all(); }   /* AMF command #2 */
  /* the DU answers what it received after its release time (200 ms after the first command that reached it) */
  while (vclock_ns < t0 + (lost ? 260 : 203) * XMS) { advance(5 * XMS); tick(); }
  du_fire_release_timers();
  f1_round(); tick();
  if (lost && ue_present[sA] && U(sA)->ebar_object == objA) {
    advance(t0 + 2500 * XMS - vclock_ns);
    note("t=+2500 ms: the AMF repeats its command on its own");
    amf_release(U(sA)->rrc_ue_id); f1_transmit_all(); du_fire_release_timers(); f1_round(); tick();
  }
  dump_cmds(); dump_world(); dump_claims(); dump_rs();
  int toA = 0, txA = 0;
  for (int i = 0; i < n_cmds; i++) if (cmds[i].assoc == 5 && cmds[i].du == 0x4601) { toA++; if (!strcmp(cmds[i].tx, "TRANSMITTED")) txA++; }
  note("commands to A's DU context (DU-A, 0x4601): recorded=%d transmitted=%d; suppressed lines=%d; HOLDING_SETTLED lines=%d",
       toA, txA, log_count("REL_CMD_SUPPRESSED"), log_count("event=HOLDING_SETTLED"));
  const bool resend = rs_resend_expected();
  if (!lost) CHECK(txA == 1, "exactly one Release Command reached A's DU context while the DU was serving the first");
  else if (resend) CHECK(txA >= 1, "after the lost command a command eventually reached A's DU context");
  else CHECK(txA == 0 && rs_outstanding(5, 0x4601), "no ageing: the lost command is not sent again (its entry stays outstanding)");
  if (!lost || resend) {
    CHECK(!ue_present[sA] || U(sA)->ebar_object != objA, "A's UE object was removed");
    CHECK(n_ngap_cplt == 1, "one NGAP UE Context Release Complete (count %d)", n_ngap_cplt);
  } else {
    CHECK(ue_present[sA] && U(sA)->ebar_object == objA, "no ageing: A's UE object waits for its outstanding command (until the association ends)");
    CHECK(n_ngap_cplt == 0, "no ageing: no NGAP UE Context Release Complete yet (count %d)", n_ngap_cplt);
  }
  CHECK(log_count("event=HOLDING_SETTLED") <= 1, "nothing settled twice");
  common_rows(sA, objA);
  return 0;
}

static int run_faults(const char *name)
{
  if (!strcmp(name, "dup_tretshort")) return dup_tretshort(false);
  if (!strcmp(name, "lostq_tretshort")) return dup_tretshort(true);
  if (!strcmp(name, "scw_before")) return scw(false);
  if (!strcmp(name, "scw_after")) return scw(true);
  if (!strcmp(name, "dup_reuse")) return dup(true);
  if (!strcmp(name, "dup_noreuse")) return dup(false);
  if (!strcmp(name, "rst0")) return rst0();
  if (!strcmp(name, "lostq")) return lostq();
  printf("unknown scenario %s\n", name); return 2;
}
