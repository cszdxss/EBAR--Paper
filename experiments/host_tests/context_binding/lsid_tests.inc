
/* ====================================================================== *
 * Binding of state to the UE context object: adapter scenarios.
 * Appended to the stock adapter suite (whose main is renamed stock_main).
 * `ue_add(i,id)` zeroes ues[i] like calloc, so calling it again for the same
 * slot and number models a new UE object at the same address with the same
 * rrc_ue_id, a case that a pointer witness or a missed cleanup hook cannot tell
 * apart.  Parts that need the patched helpers are under LSID_PATCHED.
 * ====================================================================== */
static int last_code(const char *event)
{
  const char *p = NULL, *q = logbuf; const size_t n = strlen(event);
  while ((q = strstr(q, event))) { p = q; q += n; }
  if (!p) return -1;
  const char *c = strstr(p, " code="); const char *nl = strchr(p, '\n');
  if (!c || (nl && c > nl)) return -1;
  return atoi(c + 6);
}
static bool arm_try(int i, uint32_t local_bits)
{
  ps_ready(i);
  cmd(0, U(i)->rrc_ue_id, 0, 0, 0, 0);
  binding *b = for_ue(U(i));
  if (!b) return false;
  cmd(1, U(i)->rrc_ue_id, b->id.operation, vclock_ns + 100 * XMS, local_bits, cell.version);
  const ebar_dl_record *r = ebar_dl_query(&cell, b->id);
  return r && r->phase == DL_ARMED;
}
static bool g_old_cmd_tracked;
/* Old UE (rrc_ue_id 11, DU UE id 77) takes an ordinary handover, never completes it, the booking
 * times out; the old UE object is freed and a new object with the same number appears (DU UE id 78). */
static void old_ue_times_out_then_number_reused(const char *k, int ret_return)
{
  boot_r5("2", k, "0", /*iso*/1, /*retire*/1, /*retire_ord*/1, /*resume*/0, ret_return);
  ue_add(0, 11);
  assert(itti_f1_ho(0) == EBAR_DL_HO_PASS);
  a_book = ord_bind_for_ue(11)->id;
  advance(900 * XMS); r5_du_rel_n = 0;
  nr_ebar_dl_timer(7);
  g_old_cmd_tracked = log_has("ORDINARY_RELEASE_COMMAND_TRACKED");
  nr_ebar_dl_context_clear(U(0));      /* what rrc_gNB_free_mem_ue_context() calls before free() */
  ue_add(0, 11);                       /* new object: same address, same number, zeroed */
  source_du[0] = 78;
  log_reset();
}
static void t_lsid_k1_capacity_still_blocks(void)
{
  banner("LSID / K=1: the old UE's unsettled booking still holds the only permit; the new UE with the same number is refused DL_CAPACITY");
  old_ue_times_out_then_number_reused("1", 0);
  const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(o && o->state == DL_ORD_TIMEOUT && ord_live() == 1, "old booking still TIMEOUT and in flight after the old UE object is gone");
  CHECK(!arm_try(0, 1), "new UE's obligation is not armed");
  printf("     [K=1 refusal code=%d]\n", last_code("event=INSTALL_REJECTED"));
  CHECK(last_code("event=INSTALL_REJECTED") == DL_CAPACITY, "refusal code is DL_CAPACITY");
  CHECK(!log_has("QUALIFICATION_REJECTED"), "not a per-UE qualification refusal");
}
static void t_lsid_k2_new_ue_not_blocked_by_old_booking(void)
{
  banner("LSID / K=2: the new UE is not refused ordinary_still_held on account of the old UE's booking; the old booking stays counted");
  old_ue_times_out_then_number_reused("2", 0);
  const bool armed = arm_try(0, 1);
  if (!armed) printf("     [K=2 refusal code=%d %s]\n", last_code("event=INSTALL_REJECTED"),
                     log_has("reason=ordinary_still_held") ? "reason=ordinary_still_held" : "");
  CHECK(armed, "new UE's obligation is armed");
  CHECK(!log_has("reason=ordinary_still_held"), "no ordinary_still_held attributed to the new UE");
  const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(o && o->state == DL_ORD_TIMEOUT && ord_live() == 1, "old booking still TIMEOUT and counted (no permit returned by timeout or by freeing the UE)");
}
static void t_lsid_same_ue_still_blocked(void)
{
  banner("LSID / same UE object: its own in-flight booking still refuses its refresh, also after the early (N2-commit) hook call");
  boot_r5("2", "2", "0", 1, 0, 0, 0, 0);
  ue_add(0, 11);
  assert(itti_f1_ho(0) == EBAR_DL_HO_PASS);
  U(0)->ho_context = NULL;                       /* the handover is not executed; the UE object stays */
  const uint64_t ctx_before = ord_ctx_of(U(0));
  nr_ebar_dl_context_clear(U(0));                /* rrc_gNB_mobility.c calls the hook on a live UE */
  CHECK(ctx_before != 0 && ord_ctx_of(U(0)) == ctx_before, "ordinary identity unchanged by the early hook call");
  CHECK(itti_f1_ho(0) == EBAR_DL_HO_REFUSED && binds_of_ue(11) == 1, "a second booking of the same UE is refused (one live booking per UE)");
  U(0)->ho_context = NULL;
  log_reset();
  CHECK(!arm_try(0, 1), "same UE: obligation not armed while its own booking is in flight");
  CHECK(log_has("reason=ordinary_still_held"), "refused by the same-UE gate ordinary_still_held");
}
static void t_lsid_late_release_hits_only_the_old_booking(void)
{
  banner("LSID / late Release Complete of the OLD process after the number was reused: retires only the old booking, leaves the new UE untouched");
  old_ue_times_out_then_number_reused("2", 1);
  CHECK(g_old_cmd_tracked, "the old booking's cookie-bearing release command was sent before the UE object went away");
  const bool armed = arm_try(0, 1);
  CHECK(armed, "new UE's obligation is armed (K=2)");
  binding *b = for_ue(U(0));
  if (!b) { CHECK(false, "new UE has a binding"); return; }
  const ebar_dl_id nid = b->id;
  const uint64_t nctx = U(0)->ebar_deadline_context, nnonce = U(0)->test_path_switch.nonce;
  const ebar_dl_record *r = ebar_dl_query(&cell, nid);
  const uint64_t ndue = r ? r->due : 0;
  /* A Release Complete naming the new UE's tuple is untracked and leaves the old booking unchanged. */
  (void)deliver_release_complete(11, 5, 78);
  const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(o && o->state == DL_ORD_TIMEOUT && ord_live() == 1, "a Release Complete for the new UE's tuple does not retire the old booking");
  /* The old process's own evidence: saved cookie, saved (ue, assoc, du) = (11, 5, 77), saved booking id. */
  CHECK(deliver_release_complete(11, 5, 77) == 1, "late Release Complete of the old process is accepted");
  o = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(o && o->state == DL_ORD_RELEASED && ord_live() == 0, "exactly the old booking is RELEASED");
  r = ebar_dl_query(&cell, nid);
  CHECK(r && r->phase == DL_ARMED && r->due == ndue, "new UE's obligation record unchanged (still ARMED, same due)");
  CHECK(for_ue(U(0)) == b && id_equal(b->id, nid), "new UE's binding unchanged");
  CHECK(U(0)->ebar_deadline_context == nctx && U(0)->test_path_switch.nonce == nnonce
        && U(0)->test_path_switch.phase == NR_TEST_PATH_SWITCH_ACKED_PENDING, "new UE's identity and pending key material untouched");
  CHECK(!cell.broken, "cell not stopped");
  const size_t ords_before = cell.ord_count;
  (void)deliver_release_complete(11, 5, 77);
  o = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(cell.ord_count == ords_before && (!o || o->state == DL_ORD_RELEASED) && ord_live() == 0, "a duplicate of the late evidence changes nothing");
}
static void t_lsid_k1_old_evidence_returns_the_permit(void)
{
  banner("LSID / K=1: only the old booking's own release evidence returns the permit; then the new UE is admitted");
  old_ue_times_out_then_number_reused("1", 1);
  CHECK(!arm_try(0, 1) && last_code("event=INSTALL_REJECTED") == DL_CAPACITY, "before: new UE refused DL_CAPACITY");
  CHECK(deliver_release_complete(11, 5, 77) == 1, "old booking's Release Complete accepted");
  binding *b = for_ue(U(0));
  if (!b) { CHECK(false, "new UE has a binding"); return; }
  cmd(1, 11, b->id.operation, vclock_ns + 100 * XMS, 1, cell.version);
  const ebar_dl_record *r = ebar_dl_query(&cell, b->id);
  CHECK(r && r->phase == DL_ARMED, "after: new UE's obligation armed");
}
static void t_lsid_distinct_objects(void)
{
  banner("LSID / identity scope: two UE objects never share an ordinary identity, also when they carry the same number");
  boot_r5("2", "2", "0", 1, 0, 0, 0, 0);
  ue_add(0, 11); ue_add(1, 12);
  assert(itti_f1_ho(0) == EBAR_DL_HO_PASS);
  source_du[1] = 79;
  assert(itti_f1_ho(1) == EBAR_DL_HO_PASS);
  const uint64_t c0 = ord_ctx_of(U(0)), c1 = ord_ctx_of(U(1));
  CHECK(c0 && c1 && c0 != c1 && (c0 & EBAR_ORD_CTX_TAG) && (c1 & EBAR_ORD_CTX_TAG)
        && c0 != EBAR_ORD_CTX_TAG && c1 != EBAR_ORD_CTX_TAG, "two booking UEs: distinct tagged identities, never the bare tag");
  ue_add(2, 11);                                  /* a second object carrying the number 11 (e.g. another instance) */
  CHECK(ord_ctx_of(U(2)) != c0, "an object with the same number does not get the booking UE's identity");
#ifdef LSID_PATCHED
  ue_add(3, 33);
  CHECK(ord_ctx_of(U(3)) == 0 && ord_live_of(U(3)) == NULL && ord_ctx_of(U(2)) == 0,
        "an object that never booked or prepared has no ordinary identity and owns no booking");
#endif
}
#ifdef LSID_PATCHED
static void t_lsid_identity_exhaustion_fails_closed(void)
{
  banner("LSID / identity source exhausted: no identity, no booking (fail closed)");
  boot_r5("2", "2", "0", 1, 0, 0, 0, 0);
  ue_add(0, 11);
  nonce_ctr = (UINT64_C(1) << 63) - 1;            /* the next nonce would reach the tag bit */
  CHECK(itti_f1_ho(0) == EBAR_DL_HO_REFUSED, "handover refused when the nonce reaches the tag bit");
  CHECK(ord_live() == 0 && binds_active() == 0 && U(0)->ebar_deadline_context == 0, "nothing booked, nothing bound, no identity stored");
  CHECK(log_has("lifecycle_identity_unavailable"), "refusal is named in the log");
  nonce_ctr = UINT64_MAX;                         /* stub wraps to 0, the production 'saturated' answer */
  CHECK(itti_f1_ho(0) == EBAR_DL_HO_REFUSED && ord_live() == 0 && U(0)->ebar_deadline_context == 0,
        "handover refused when the nonce source answers 0");
}
#endif
/* ---- further scenarios ------------------------------------------------------------------------- */
static bool find_book_of(const gNB_RRC_UE_t *ue, ebar_dl_id *out)
{
  const uint64_t oc = ord_ctx_of(ue);
  for (size_t i = 0; oc && i < EBAR_DL_ORD_MAX; i++)
    if (ord_binds[i].active && ord_binds[i].id.context == oc) { *out = ord_binds[i].id; return true; }
  return false;
}
/* Case 1: with an old unsettled booking and a booking of the new UE under one number, the
 * retirement of the new booking is expected to address the new booking's own claim and DU instance. */
static void t_lsid_two_bookings_one_number(void)
{
  banner("LSID / two bookings under one number (old unsettled + the new UE's own): the new booking's timeout retires its OWN DU instance; each permit returns only on its own evidence");
  old_ue_times_out_then_number_reused("2", 1);
  if (itti_f1_ho(0) != EBAR_DL_HO_PASS) { CHECK(false, "new UE can book its own ordinary handover (K=2)"); return; }
  CHECK(true, "new UE can book its own ordinary handover (K=2)");
  ebar_dl_id nb = {0};
  CHECK(find_book_of(U(0), &nb) && !id_equal(nb, a_book) && nb.context != a_book.context, "the new booking has its own identity");
  CHECK(binds_of_ue(11) == 2, "two bindings carry the number 11");
  advance(900 * XMS); r5_du_rel_n = 0; r5_core_release_calls = 0; log_reset();
  nr_ebar_dl_timer(7);
  const ebar_dl_ordinary *on = ebar_dl_ordinary_query(&cell, nb);
  CHECK(on && on->state == DL_ORD_TIMEOUT, "the new booking timed out");
  CHECK(du_rel_sent_for(78) == 1, "its release command went to the new UE's own DU instance (78)");
  CHECK(du_rel_sent_for(77) == -1, "no command was addressed to the old UE's DU instance (77) on its behalf");
  CHECK(r5_core_release_calls == 1, "core release requested once, for the booking's own UE object");
  CHECK(deliver_release_complete(11, 5, 78) == 1, "the new process's Release Complete is accepted");
  on = ebar_dl_ordinary_query(&cell, nb);
  const ebar_dl_ordinary *oo = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(on && on->state == DL_ORD_RELEASED && oo && oo->state == DL_ORD_TIMEOUT && ord_live() == 1,
        "only the new booking's permit returned; the old booking is still held");
  CHECK(deliver_release_complete(11, 5, 77) == 1, "the old process's Release Complete is accepted");
  oo = ebar_dl_ordinary_query(&cell, a_book);
  CHECK(oo && oo->state == DL_ORD_RELEASED && ord_live() == 0 && !cell.broken, "then the old booking's permit returns; cell not stopped");
}
/* Case 2: the number is reused before the old booking reaches its envelope. */
static void t_lsid_old_timeout_after_reuse_spares_the_new_ue(void)
{
  banner("LSID / number reused BEFORE the old booking times out: the old timeout does not release or absorb the new UE");
  boot_r5("2", "2", "0", 1, 1, 1, 0, 1);
  ue_add(0, 11);
  assert(itti_f1_ho(0) == EBAR_DL_HO_PASS);
  a_book = ord_bind_for_ue(11)->id;
  advance(300 * XMS);                             /* still inside the 800 ms envelope */
  nr_ebar_dl_context_clear(U(0));
  ue_add(0, 11); source_du[0] = 78;               /* new UE object, same number */
  if (itti_f1_ho(0) != EBAR_DL_HO_PASS) { CHECK(false, "new UE books its own handover while the old booking is inside its envelope"); return; }
  CHECK(true, "new UE books its own handover while the old booking is inside its envelope");
  ebar_dl_id nb = {0}; (void)find_book_of(U(0), &nb);
  advance(600 * XMS);                             /* old booking past its envelope, new one not */
  r5_du_rel_n = 0; r5_core_release_calls = 0; log_reset();
  nr_ebar_dl_timer(7);
  const ebar_dl_ordinary *oo = ebar_dl_ordinary_query(&cell, a_book), *on = ebar_dl_ordinary_query(&cell, nb);
  CHECK(oo && oo->state == DL_ORD_TIMEOUT && on && on->state == DL_ORD_BOOKED, "old booking TIMEOUT, new booking still BOOKED");
  CHECK(r5_core_release_calls == 0, "the old booking's timeout does not ask the core to release the new UE");
  CHECK(du_rel_sent_for(78) == -1, "no release command is addressed to the new UE's DU instance");
  CHECK(du_rel_sent_for(77) == 1, "the old booking's own DU instance gets its release command");
  CHECK(log_has("claim_instances=1 table="), "the old claim lists exactly one DU instance (the old process's)");
#ifdef LSID_V3
  CHECK(log_count("event=STOP_DECISION ") == 1 && log_has("cause=ordinary_timeout_retire") && log_has("ue_object=gone"),
        "one STOP_DECISION line is still logged for the retirement, marked ue_object=gone");
#endif
  CHECK(deliver_release_complete(11, 5, 77) == 1, "old process's Release Complete accepted");
  oo = ebar_dl_ordinary_query(&cell, a_book); on = ebar_dl_ordinary_query(&cell, nb);
  CHECK(oo && oo->state == DL_ORD_RELEASED && on && on->state == DL_ORD_BOOKED && ord_live() == 1, "old permit returned; new booking untouched");
}
#ifdef LSID_PATCHED
/* Case 3: the re-establishment fence of a retiring record. */
static void t_lsid_retiring_fence_is_per_object(void)
{
  banner("LSID / re-establishment fence: a retiring record fences its own UE object, not a new UE with the same number");
  boot_r5("2", "2", "0", 1, 1, 0, 0, 0);
  ue_add(0, 11);
  if (!arm_try(0, 1)) { CHECK(false, "obligation armed"); return; }
  binding *b = for_ue(U(0)); const size_t idx = (size_t)(b - binds);
  b->retiring = true; cell.records[idx].phase = DL_FAILED;     /* white box: a committed failure in retirement */
  CHECK(nr_ebar_dl_retiring(U(0)), "the retiring record fences its own UE object");
  ue_add(0, 11);
  CHECK(!nr_ebar_dl_retiring(U(0)), "a new UE object with the same number is not fenced");
  (void)ebar_ue_lifecycle(U(0));
  CHECK(!nr_ebar_dl_retiring(U(0)), "nor once it has an identity of its own");
}
#endif
#ifdef LSID_PATCHED
/* The settlement path under number reuse (white box: the failed record and its
 * claim are set up directly; the settle/collect code under test is the real one). */
static void t_lsid_settle_after_number_reuse(void)
{
  banner("LSID / (white box, hand-built FAILED record) settle decision after number reuse: the old object counts as gone; the new UE's obligation is untouched");
  boot_r5("2", "2", "0", 1, 1, 0, 0, 0);
  ue_add(0, 11);
  if (!arm_try(0, 1)) { CHECK(false, "old UE's obligation armed"); return; }
  binding *ob = for_ue(U(0)); const ebar_dl_id old_id = ob->id; const size_t oi = (size_t)(ob - binds);
  cell.records[oi].phase = DL_FAILED;                      /* a committed failure awaiting retirement */
  const uint64_t ep = ebar_f1_association_epoch(5);
  const int ci = ebar_r_claim_open(&r_claims, old_id, 11);
  CHECK(ci >= 0 && ebar_r_claim_add_instance(&r_claims, ci, 5, ep, ebar_f1_association_du(5), 11, 77),
        "claim over the old process's DU instance");
  ebar_r_claims_release_sent(&r_claims, 11, 5, 77);
  ue_add(0, 11); source_du[0] = 78;                         /* old object gone, number reused */
  const bool new_armed = arm_try(0, 1);
  binding *nb = for_ue(U(0));
  CHECK(new_armed && nb && !id_equal(nb->id, old_id), "new UE's obligation armed under its own identity");
  if (!nb) return;
  const ebar_dl_id new_id = nb->id;
  log_reset();
  CHECK(ebar_r_claims_crel(&r_claims, 11, 5, ep, 77) == ci, "the old instance's Release Complete certifies the old claim");
  r_try_settle(ci, "crel");
  { const char *h = strstr(logbuf, "event=HOLDING_SETTLED"); const char *e = h ? strchr(h, '\n') : NULL;
    const char *rr = h ? strstr(h, "release_rc=") : NULL;
    if (rr && e && rr < e) printf("     [%.*s]\n", (int)(e - rr), rr); }
  CHECK(log_has("HOLDING_SETTLED") && log_has("ue_context_released=1"),
        "settlement treats the old UE object as gone although its number is in use");
  const ebar_dl_record *old_r = ebar_dl_query(&cell, old_id);
  CHECK(!old_r || old_r->context_released, "the old record is marked context-released (or already collected)");
  const ebar_dl_record *nr = ebar_dl_query(&cell, new_id);
  binding *nb2 = for_ue(U(0));
  CHECK(nr && nr->phase == DL_ARMED && nb2 && id_equal(nb2->id, new_id), "new UE's record and binding are intact");
  CHECK(!cell.broken, "cell not stopped");
}
#endif
#ifdef LSID_V2
/* Real path: an armed obligation misses its endpoint, the glue itself retires it
 * (claim, DU release command, core release); the number is reused before the DU's Release Complete. */
static void dump_r_events(void)
{
  for (const char *p = logbuf; p && *p; ) {
    const char *e = strchr(p, '\n'); const size_t n = e ? (size_t)(e - p) : strlen(p);
    const char *ev = strstr(p, "event=");
    if (ev && ev < p + n && (strstr(p, "EBAR_R") && strstr(p, "EBAR_R") < p + n)) {
      const char *sp = memchr(ev, ' ', (size_t)(p + n - ev));
      const char *t = strstr(ev, "ue="); if (!t || t >= p + n) t = sp ? sp : ev;
      printf("     | %.*s  %.*s\n", (int)((sp ? sp : p + n) - ev), ev, (int)((p + n - t) > 170 ? 170 : (p + n - t)), t);
    }
    p = e ? e + 1 : NULL;
  }
}
static void t_lsid_obligation_retire_then_number_reuse(void)
{
  banner("LSID / an obligation that missed its endpoint is retired by the glue; the number is reused before the DU's Release Complete");
  boot_r5("2", "2", "0", 1, 1, 0, 0, 1);
  ue_add(0, 11);
  (void)arm(0, vclock_ns + 400 * XMS, 3);                   /* bit1: may ride an ordinary handover */
  binding *ob = for_ue(U(0));
  if (!ob) { CHECK(false, "old UE's obligation armed"); return; }
  const ebar_dl_id old_id = ob->id;
  CHECK(itti_f1_ho(0) == EBAR_DL_HO_RIDE && log_has("event=OPPORTUNITY_AUTHORIZED"),
        "old UE's obligation is authorized on an ordinary handover (committed)");
  advance(3300 * XMS); r5_du_rel_n = 0; r5_core_release_calls = 0; log_reset();
  nr_ebar_dl_timer(7);                                      /* never confirmed: fails, the glue retires it */
  dump_r_events();
  const ebar_dl_record *old_r = ebar_dl_query(&cell, old_id);
  CHECK(old_r && old_r->phase == DL_FAILED && !cell.broken, "old obligation FAILED, cell not stopped (task isolation)");
  CHECK(log_count("event=RETIRE_REQUESTED ") == 1 && nr_ebar_dl_retiring(U(0)), "retirement requested once; the old UE object is fenced");
  printf("     [DU release to 77: %d, core release calls: %d]\n", du_rel_sent_for(77), r5_core_release_calls);
  nr_ebar_dl_context_clear(U(0));
  ue_add(0, 11); source_du[0] = 78;                         /* old object gone, number reused */
  CHECK(!nr_ebar_dl_retiring(U(0)), "the new UE object is not fenced by the old retiring record");
  log_reset();
  (void)arm(0, vclock_ns + 2250 * XMS, 1);                  /* dedicated only, due after the old record's T_ret (2 s) */
  if (getenv("LSID_DUMP")) printf("%s", logbuf);
  binding *nb = for_ue(U(0));
  const ebar_dl_record *nr = nb ? ebar_dl_query(&cell, nb->id) : NULL;
  CHECK(nb && !id_equal(nb->id, old_id) && nr && nr->phase == DL_ARMED, "new UE's obligation armed under its own identity");
  if (!nb) return;
  const ebar_dl_id new_id = nb->id;
  /* (a) the old record's local bound T_ret fires while the number belongs to the new UE */
  advance(2050 * XMS); r5_du_rel_n = 0; r5_core_release_calls = 0; log_reset();
  nr_ebar_dl_timer(7);
  dump_r_events();
  CHECK(log_count("event=RETIRE_LOCAL_BOUND ") == 1, "the old record's local bound fires once");
  CHECK(r5_core_release_calls == 0, "the bound does not ask the core to release the new holder of the number");
  nr = ebar_dl_query(&cell, new_id);
  CHECK(nr && nr->phase == DL_ARMED && !nr->authorized_set, "new UE's obligation still ARMED, not yet due");
  old_r = ebar_dl_query(&cell, old_id);
  CHECK(old_r && old_r->phase == DL_FAILED && !old_r->context_released, "the bound alone settles nothing: the old record is still held");
  /* (b) the old DU instance's release evidence arrives.  The harness F1 layer dropped the cookie-less
   * command (as it does unpatched), so the evidence is injected at the claim table; settle is the real code. */
  log_reset();
  const int ci = ebar_r_claims_crel(&r_claims, 11, 5, ebar_f1_association_epoch(5), 77);
  CHECK(ci >= 0, "the old instance's Release Complete certifies the old claim");
  if (ci >= 0) r_try_settle(ci, "crel");
  dump_r_events();
  /* release_rc=3: the core books a release that arrives after reserved_end and reports it late
   * (DL_BAD_TIME, rule A11 in release_book); the holding is released all the same. */
  CHECK(log_has("HOLDING_SETTLED") && log_has("release_rc=3 ue_context_released=1 context_released_rc=0"),
        "old claim settled (late release booked); the old object counts as gone; context released");
  CHECK(!ebar_dl_query(&cell, old_id), "the old record is collected");
  nr = ebar_dl_query(&cell, new_id);
  binding *nb2 = for_ue(U(0));
  CHECK(nr && nr->phase == DL_ARMED && nb2 && id_equal(nb2->id, new_id), "new UE's record and binding are intact");
  CHECK(!cell.broken, "cell not stopped");
}
static void t_lsid_prepare_without_identity(void)
{
  banner("LSID / prepare(): no identity available -> no preparation (same rule as the booking entry)");
  boot_r5("2", "2", "0", 1, 0, 0, 0, 0);
  ue_add(0, 11); ps_ready(0);
  nonce_ctr = (UINT64_C(1) << 63) - 1;            /* the next nonce would reach the tag bit */
  cmd(0, 11, 0, 0, 0, 0);
  CHECK(cell.count == 0 && U(0)->ebar_deadline_context == 0 && log_has("PREPARE_NO_IDENTITY"),
        "nothing registered, no identity stored, refusal named in the log");
}
#endif
int main(int argc, char **argv)
{
  (void)argc;
  const int rc = stock_main(1, argv);
  const unsigned c0 = checks, f0 = fails;
  t_lsid_k1_capacity_still_blocks();
  t_lsid_k2_new_ue_not_blocked_by_old_booking();
  t_lsid_same_ue_still_blocked();
  t_lsid_late_release_hits_only_the_old_booking();
  t_lsid_k1_old_evidence_returns_the_permit();
  t_lsid_distinct_objects();
  t_lsid_two_bookings_one_number();
  t_lsid_old_timeout_after_reuse_spares_the_new_ue();
#ifdef LSID_PATCHED
  t_lsid_identity_exhaustion_fails_closed();
  t_lsid_retiring_fence_is_per_object();
  t_lsid_settle_after_number_reuse();
#endif
#ifdef LSID_V2
  t_lsid_obligation_retire_then_number_reuse();
  t_lsid_prepare_without_identity();
#endif
  printf("LSID checks=%u failures=%u (stock rc=%d)\n", checks - c0, fails - f0, rc);
  return (rc || fails) ? 1 : 0;
}
