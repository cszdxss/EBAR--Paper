/* Scenarios of the release table with and without ageing of outstanding release commands, for the release-handling
 * host (host.c, compiled with -DRELEASE_STATE '-DSCEN_FILE="scen_no_ageing.c"').
 * They drive the adapter's release-table entry points (nr_ebar_rs_begin_cmd, nr_ebar_rs_peek, nr_ebar_rs_unsent,
 * nr_ebar_rs_assoc_closed through association_lost) and the production Complete path
 * (nr_ebar_dl_release_complete_captured, the AMF command handler) on the virtual clock.
 * Expectations depend on OAI_EBAR_RS_AGEING: unset = no ageing (the default), 1 = ageing after T_ret. */
static bool ageing_env(void) { const char *v = getenv("OAI_EBAR_RS_AGEING"); return v && !strcmp(v, "1"); }
static f1ap_ue_context_rel_cmd_t rel(uint32_t cu, uint32_t du)
{ return (f1ap_ue_context_rel_cmd_t){.gNB_CU_ue_id = cu, .gNB_DU_ue_id = du, .cause = F1AP_CAUSE_RADIO_NETWORK, .cause_value = 10}; }
static int begin(uint64_t obj, int32_t assoc, uint32_t cu, uint32_t du, uint64_t *serial)
{ f1ap_ue_context_rel_cmd_t c = rel(cu, du); return nr_ebar_rs_begin_cmd(obj, assoc, &c, 6, serial); }
static const char *vn(int v) { return ebar_rs_verdict_name((ebar_rs_verdict)v); }

/* NOAGE-KEY: a command outstanding for object A on wire key (assoc, du); object B asks for the same key. */
static int noage_key(void)
{
  const bool age = ageing_env();
  printf("== NOAGE-KEY outstanding command of another object; ageing=%d (OAI_EBAR_RS_AGEING)\n", (int)age);
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  CHECK(table_on() && nr_ebar_rs_tracks(5) && nr_ebar_rs_tracks(6), "release table on, associations 5 and 6 tracked");
  CHECK(rs_max_age() == (age ? 2000 * MS : 0), "rs_max_age() = %" PRIu64 " ms", rs_max_age() / MS);
  const uint64_t A = 101, B = 202;

  /* 1. ended by the Release Complete */
  uint64_t sA = 0, s = 0;
  CHECK(begin(A, 5, 1, 0x4601, &sA) == EBAR_RS_SEND && sA, "1. A's command recorded (serial %" PRIu64 ")", sA);
  const uint64_t t0 = vclock_ns;
  const uint64_t at[] = {100, 1900, 2100, 10000, 60000};
  bool b_sent_early = false; uint64_t sB_early = 0;
  for (size_t i = 0; i < sizeof at / sizeof at[0]; i++) {
    advance(t0 + at[i] * XMS - vclock_ns);
    const int vb = begin(B, 5, 1, 0x4601, &s);
    if (!age) {
      CHECK(vb == EBAR_RS_WIRE_BUSY && s == sA, "1. +%" PRIu64 " ms: B's command withheld (%s, entry %" PRIu64 ")", at[i], vn(vb), s);
      const int va = begin(A, 5, 1, 0x4601, &s);
      CHECK(va == EBAR_RS_ALREADY_COMMANDED && s == sA, "1. +%" PRIu64 " ms: A's command not sent again (%s)", at[i], vn(va));
      CHECK(nr_ebar_rs_peek(A, 5, 0x4601) == EBAR_RS_ALREADY_COMMANDED, "1. +%" PRIu64 " ms: peek for A = already_commanded", at[i]);
    } else if (!b_sent_early) {
      if (at[i] < 2000) {
        CHECK(vb == EBAR_RS_WIRE_BUSY, "1a. +%" PRIu64 " ms (within the age): B withheld (%s)", at[i], vn(vb));
        const int va = begin(A, 5, 1, 0x4601, &s);
        CHECK(va == EBAR_RS_ALREADY_COMMANDED, "1a. +%" PRIu64 " ms: A not sent again (%s)", at[i], vn(va));
      } else {
        CHECK(vb == EBAR_RS_SEND && s != sA, "1a. +%" PRIu64 " ms (past the age): B's command sent, A's entry orphaned (serial %" PRIu64 ")", at[i], s);
        b_sent_early = true; sB_early = s;
      }
    }
  }
  /* A's Complete arrives (the DU released A's context) */
  nr_ebar_dl_release_complete_captured(1, 5, 0x4601, false, 0);
  if (!age) {
    CHECK(rs_last_valid && rs_last.serial == sA && rs_last.object == A, "1. the Complete is matched to A's command (serial %" PRIu64 ", object %" PRIu64 ")", rs_last.serial, rs_last.object);
    uint64_t sB = 0;
    const int vb = begin(B, 5, 1, 0x4601, &sB);
    CHECK(vb == EBAR_RS_SEND && sB && sB != sA, "1. after the Complete B's command is sent (%s, serial %" PRIu64 ")", vn(vb), sB);
  } else {
    CHECK(rs_last_valid && rs_last.serial == sB_early && rs_last.object == B,
          "1a. ageing: A's delayed Complete is matched to B's command (serial %" PRIu64 ", object %" PRIu64 ")", rs_last.serial, rs_last.object);
  }

  /* 1b. the same object after the age (ageing only re-sends) */
  { uint64_t s1 = 0, s2 = 0;
    CHECK(begin(A, 5, 1, 0x4605, &s1) == EBAR_RS_SEND, "1b. A's command on key 0x4605 recorded (serial %" PRIu64 ")", s1);
    advance(2100 * XMS);
    const int va = begin(A, 5, 1, 0x4605, &s2);
    if (!age) CHECK(va == EBAR_RS_ALREADY_COMMANDED && s2 == s1, "1b. +2100 ms: A's command is not sent again (%s)", vn(va));
    else CHECK(va == EBAR_RS_SEND && s2 == s1, "1b. ageing, +2100 ms: A's command is sent again under the same serial (%s)", vn(va)); }

  /* 2. ended by the transport's refusal */
  uint64_t s2A = 0;
  CHECK(begin(A, 5, 2, 0x4602, &s2A) == EBAR_RS_SEND, "2. A's command on key 0x4602 recorded (serial %" PRIu64 ")", s2A);
  advance(1000 * XMS);
  CHECK(begin(B, 5, 2, 0x4602, &s) == EBAR_RS_WIRE_BUSY, "2. +1000 ms: B withheld");
  nr_ebar_rs_unsent(s2A);
  CHECK(log_has("REL_CMD_UNSENT"), "2. the transport's refusal removed A's entry (REL_CMD_UNSENT)");
  { uint64_t s2B = 0; const int vb = begin(B, 5, 2, 0x4602, &s2B);
    CHECK(vb == EBAR_RS_SEND && s2B, "2. after ebar_rs_unsent B's command is sent (%s)", vn(vb)); }

  /* 3. ended by the end of the association epoch */
  uint64_t s3A = 0;
  const uint64_t e0 = ebar_f1_association_epoch(6);
  CHECK(begin(A, 6, 3, 0x4603, &s3A) == EBAR_RS_SEND, "3. A's command on DU-B key 0x4603 recorded (epoch %" PRIu64 ")", e0);
  advance(1000 * XMS);
  CHECK(begin(B, 6, 3, 0x4603, &s) == EBAR_RS_WIRE_BUSY, "3. +1000 ms: B withheld");
  association_lost(6);
  CHECK(!nr_ebar_rs_tracks(6) && log_has("REL_CMD_ORPHANED"), "3. association closed: A's entry ORPHANED, the association is no longer tracked");
  association_reestablished(6, 1235);
  const uint64_t e1 = ebar_f1_association_epoch(6);
  { uint64_t s3B = 0; const int vb = begin(B, 6, 3, 0x4603, &s3B);
    CHECK(e1 > e0 && vb == EBAR_RS_SEND && s3B, "3. on the new epoch %" PRIu64 " B's command is sent (%s)", e1, vn(vb)); }
  dump_rs();
  return 0;
}

/* NOAGE-AMF: the production AMF-command path for a UE whose command was accepted at the queue and lost before
 * transmission (the harness's drop_after_queue, as LOSTQ), with the AMF repeating its command. */
static int noage_amf(void)
{
  const bool age = ageing_env();
  printf("== NOAGE-AMF lost command, AMF repeats at +1000/+2500/+4000 ms; ageing=%d\n", (int)age);
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot(NULL);
  const int sA = ue_new(5, 0x4601); const uint64_t objA = U(sA)->ebar_object;
  drop_after_queue = true; amf_release(U(sA)->rrc_ue_id); drop_after_queue = false;
  f1_round();
  int k;
  for (k = 0; k < 3; k++) {
    advance(k == 0 ? 1000 * XMS : 1500 * XMS);
    amf_release(U(sA)->rrc_ue_id); f1_round(); du_fire_release_timers(); f1_round(); tick();
    if (!ue_present[sA] || U(sA)->ebar_object != objA) break;
  }
  dump_cmds(); dump_world(); dump_rs();
  const bool gone = !ue_present[sA] || U(sA)->ebar_object != objA;
  if (!age) {
    CHECK(!gone, "no ageing: A's UE object stays (its command is outstanding; the repeats wait for its Complete)");
    CHECK(log_count("wait_for_outstanding_complete") == 3, "no ageing: the three repeated AMF commands were withheld (%d)", log_count("wait_for_outstanding_complete"));
    association_lost(5); advance(5 * XMS);
    amf_release(U(sA)->rrc_ue_id); f1_round(); tick();
    CHECK(!ue_present[sA] || U(sA)->ebar_object != objA, "no ageing: after the association ends A is removed through the DU-offline branch");
  } else {
    CHECK(gone && k == 1, "ageing: A's release finished after the repeat at +2500 ms (k=%d)", k);
  }
  return 0;
}

static int run_scenario(const char *name)
{
  if (!strcmp(name, "noage_key")) return noage_key();
  if (!strcmp(name, "noage_amf")) return noage_amf();
  printf("unknown scenario %s\n", name); return 2;
}
