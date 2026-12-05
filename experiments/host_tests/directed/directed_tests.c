/* Directed tests FB-A .. FB-F of the production adapter and core.
 *
 * Build: run.sh (group directed) copies openair2/RRC/NR of the tree
 * into a scratch directory laid out as tests/adapter/run.sh does (stub/ plus
 * the seven production sources, copied unchanged) and compiles this driver
 * there with AddressSanitizer and UndefinedBehaviorSanitizer.
 * The tree's adapter test host tests/adapter/test_nr_ebar_deadline_oai.c
 * is #included verbatim with main renamed, the same pattern as the tree's
 * test_time_profile.c and test_security_qualification.c.  That host
 * includes the production adapter nr_ebar_deadline_oai.c, the F1 lifecycle
 * registry nr_ebar_f1_lifecycle.c and the extracted common F1 entry
 * production_f1_entry.inc; the core nr_ebar_deadline.c is a second
 * translation unit.  No production source is edited, except for the FB-A
 * negative control (-DNO_VERSION_CHECK), which compiles this same driver against a
 * copy of nr_ebar_deadline_oai.c without the installation version check
 * (harness/mutate.py no-install-version-check).
 *
 * Production entries driven (rrc_gNB.c unless named):
 *   refresh preparation / installation  nr_ebar_dl_message() kind 0 / kind 1
 *                                        (rrc_gnb_task(), case RRC_EBAR_DEADLINE_COMMAND)
 *   5 ms watchdog / dedicated fallback  nr_ebar_dl_timer()   (rrc_gnb_task(), TIMER_HAS_EXPIRED)
 *   CI/ITTI F1 handover to a target     nr_HO_F1_trigger_target() then
 *                                        nr_ebar_dl_ordinary_ho_done(), as in
 *                                        rrc_gNB_handle_trigger_f1_ho_req() (RRC_TRIGGER_KIND_F1_HO_TO)
 *   A3 measurement-report F1 handover   nr_rrc_trigger_f1_ho(rrc,ue,source,target)
 *                                        directly, as the A3 measurement-report branch
 *   UE context removal                  nr_ebar_dl_context_clear()
 *                                        (rrc_gNB_UE_context.c:136)
 *   key confirmation                    nr_ebar_dl_sent() + nr_ebar_dl_complete()
 *   same-cell retirement evidence       nr_ebar_dl_samecell_retired()
 *   F1 source release evidence          the host's ho_complete() + receive_wire()
 *                                        (Release Command cookie, queue, transmit,
 *                                        captured Release Complete)
 *   F1 preparation failure              the HO context is freed with no deadline-
 *                                        ledger (nr_ebar_dl_*) call.  This is a
 *                                        host abstraction: the CU has no handler for
 *                                        an F1 UE Context Setup Failure (FB-D; nr_rrc_finalize_ho() calls only the
 *                                        H1 key-arm helpers)
 * The host's itti_f1_ho() helper (nr_ebar_dl_ordinary_ho_request()) is
 * not used, since the tree has no production caller of that function.
 *
 * Guards and negative controls:
 *   - Every place where the driver needs a binding or record that could be
 *     missing records a FAIL check and ends the scenario (fb_abort)
 *     instead of dereferencing NULL; the host's arm() (which dereferences
 *     for_ue() itself) is replaced by fb_arm(), the same call sequence with a
 *     NULL check.
 *   - -DNO_CONTAINMENT: second negative control.  The driver is compiled against a
 *     copy of nr_ebar_deadline.c in which ebar_dl_invalidate() stops the whole
 *     account on a committed record (`if(was_committed)break_hard(c);`,
 *     harness/mutate.py no-per-ue-containment).  All scenarios run first with
 *     the expectations of the evaluated code (a scenario that fails there
 *     depends on the per-UE containment); the context-clear scenarios then run
 *     again as NC1.* with the expectations of the code without it.
 *   - FB-C.K1.iso_off.* are controls with isolation off; FB-E2.* run the
 *     accumulate-then-retire order at the adapter level with K=2 and K=6.
 *
 * Further scenarios:
 *   - isolation-off controls for the three late-admission
 *     variants (FB-B.K2.iso_off.ride.ctxclear.late_admission,
 *     FB-C.K1.iso_off.fallback.watchdog.late_admission,
 *     FB-C.K1.iso_off.ride.ctxclear.late_admission), so every isolation-on
 *     FB-B/FB-C pass has an isolation-off control;
 *   - FB-F executes ebar_dl_invalidate()'s early return
 *     (`if(c->broken)return DL_BROKEN;`): an ARMED record whose UE context is
 *     cleared on an account that is already in CAPACITY_STOP is not failed by
 *     the invalidation; it stays ARMED and is failed later by the watchdog;
 *   - FB-E2 reports refreshes_tried (installed or refused) and
 *     the record table by phase.
 *
 * Output (run.sh reads the summary line; the host's verbose mode streams every
 * EBAR_DL ledger line to stdout in between, so stdout is also the raw log):
 *   FBSCENARIO_BEGIN <id> | <description>
 *   FBCHECK <id> PASS|FAIL <text>
 *   FBOBS <id> <key>=<value>
 *   FBSCENARIO_END <id> checks=<n> failures=<m>
 *   FB_SUMMARY build=<name> scenarios=<n> checks=<n> failures=<m>
 */
#include <inttypes.h>
#define main fb_inherited_adapter_main
#include "test_nr_ebar_deadline_oai.c"
#undef main

#if defined(NO_VERSION_CHECK)
#define FB_BUILD "control_without_version_check"
#elif defined(NO_CONTAINMENT)
#define FB_BUILD "control_without_per_ue_containment"
#else
#define FB_BUILD "evaluated"
#endif
#define FB_JITTER (20 * XMS) /* DL_PROFILE_JITTER_MS */

/* ---- bookkeeping --------------------------------------------------------- */
static unsigned fb_checks, fb_fails, fb_scenarios;
static const char *fb_id = "";
static unsigned sc_checks, sc_fails;
static bool ever_broken, ever_hard;
static uint64_t max_claims;
static unsigned max_holders;

static void FB(bool ok, const char *what)
{
  fb_checks++;
  sc_checks++;
  if (!ok) {
    fb_fails++;
    sc_fails++;
  }
  printf("FBCHECK %s %s %s\n", fb_id, ok ? "PASS" : "FAIL", what);
}
static void obs_s(const char *k, const char *v) { printf("FBOBS %s %s=%s\n", fb_id, k, v); }
static void obs_u(const char *k, uint64_t v) { printf("FBOBS %s %s=%" PRIu64 "\n", fb_id, k, v); }
static void obs_ms(const char *k, uint64_t t, uint64_t origin)
{
  const int64_t d = (int64_t)(t - origin);
  printf("FBOBS %s %s=%.3f\n", fb_id, k, (double)d / 1e6);
}
static const char *phn(int p)
{
  static const char *n[] = {"UNARMED", "ARMED", "RUNNING", "DONE", "FAILED"};
  return (p >= 0 && p <= 4) ? n[p] : "none";
}
static const char *acct(void)
{
  if (!cell.broken) return "OPEN";
  return cell.capacity_stop_only ? "CAPACITY_STOP" : "HARD_STOP";
}
static const ebar_dl_record *fb_rec(ebar_dl_id id) { return ebar_dl_query(&cell, id); }
static int fb_ph(ebar_dl_id id)
{
  const ebar_dl_record *r = fb_rec(id);
  return r ? (int)r->phase : -1;
}
/* Physically held resources right now: task holdings plus ordinary bookings
 * that are BOOKED or TIMEOUT (both are still out).  Unlike
 * ebar_dl_inflight(), this does not count reservations. */
static unsigned fb_holders(void)
{
  unsigned h = 0;
  for (size_t i = 0; i < cell.count; i++) {
    const ebar_dl_record *r = &cell.records[i];
    if (r->resource_held && !r->resource_released) h++;
  }
  return h + (unsigned)ord_live();
}
static void observe(void)
{
  if (cell.broken) {
    ever_broken = true;
    if (!cell.capacity_stop_only) ever_hard = true;
  }
  const uint64_t c = ebar_dl_inflight(&cell, vclock_ns);
  if (c > max_claims) max_claims = c;
  const unsigned h = fb_holders();
  if (h > max_holders) max_holders = h;
}
/* The production timer is periodic at 5 ms (nr_ebar_dl_initialize). */
static void fb_tick(void)
{
  advance(5 * XMS);
  nr_ebar_dl_timer(7);
  observe();
}
static void fb_tick_to(uint64_t t)
{
  while (vclock_ns < t) {
    uint64_t step = t - vclock_ns;
    if (step > 5 * XMS) step = 5 * XMS;
    advance(step);
    nr_ebar_dl_timer(7);
    observe();
  }
}
static uint64_t fb_tick_until_failed(ebar_dl_id id, uint64_t limit)
{
  while (fb_ph(id) != DL_FAILED && vclock_ns < limit) fb_tick();
  return vclock_ns;
}

/* ---- ledger text queries -------------------------------------------------- */
/* Number of captured ledger lines of `event` that also contain `token` (any
 * line when NULL).  When `key` is given, `out` receives that field's value on
 * the last such line. */
static int log_scan(const char *event, const char *token, const char *key, char *out, size_t outsz)
{
  char needle[160];
  snprintf(needle, sizeof needle, "event=%s ", event);
  int n = 0;
  if (out && outsz) out[0] = 0;
  const char *p = logbuf;
  while (*p) {
    const char *e = strchr(p, '\n');
    const size_t len = e ? (size_t)(e - p) : strlen(p);
    char line[4096];
    const size_t m = len < sizeof line - 1 ? len : sizeof line - 1;
    memcpy(line, p, m);
    line[m] = 0;
    if (strstr(line, needle) && (!token || strstr(line, token))) {
      n++;
      if (key && out && outsz) {
        char k[96];
        snprintf(k, sizeof k, " %s=", key);
        const char *v = strstr(line, k);
        out[0] = 0;
        if (v) {
          v += strlen(k);
          size_t j = 0;
          while (v[j] && v[j] != ' ' && j + 1 < outsz) {
            out[j] = v[j];
            j++;
          }
          out[j] = 0;
        }
      }
    }
    if (!e) break;
    p = e + 1;
  }
  return n;
}
static void obs_event_counts(void)
{
  enum { NMAX = 96 };
  static char names[NMAX][48];
  static unsigned cnt[NMAX];
  unsigned n = 0;
  for (const char *p = logbuf; (p = strstr(p, "event="));) {
    p += 6;
    char nm[48];
    size_t j = 0;
    while (p[j] && p[j] != ' ' && p[j] != '\n' && j + 1 < sizeof nm) {
      nm[j] = p[j];
      j++;
    }
    nm[j] = 0;
    p += j;
    unsigned k = 0;
    while (k < n && strcmp(names[k], nm)) k++;
    if (k == n) {
      if (n == NMAX) continue;
      memcpy(names[n], nm, j + 1);
      cnt[n] = 0;
      n++;
    }
    cnt[k]++;
  }
  printf("FBOBS %s event_counts=", fb_id);
  for (unsigned k = 0; k < n; k++) printf("%s%s:%u", k ? "," : "", names[k], cnt[k]);
  printf("\n");
}
static void scn_begin(const char *id, const char *desc)
{
  fb_id = id;
  sc_checks = sc_fails = 0;
  fb_scenarios++;
  ever_broken = ever_hard = false;
  max_claims = 0;
  max_holders = 0;
  printf("FBSCENARIO_BEGIN %s | %s\n", id, desc);
}
static void scn_end(void)
{
  obs_event_counts();
  obs_u("ledger_bytes", loglen);
  obs_s("account_final", acct());
  obs_u("ever_stopped", ever_broken);
  obs_u("ever_hard_stop", ever_hard);
  obs_u("max_claims_in_account", max_claims);
  obs_u("max_physical_holders", max_holders);
  FB(loglen + 8192 < sizeof logbuf, "ledger capture buffer did not overflow (text queries are complete)");
  printf("FBSCENARIO_END %s checks=%u failures=%u\n", fb_id, sc_checks, sc_fails);
}
/* A precondition the rest of the scenario needs (a binding or a record) is
 * missing: record it as a FAILED check and end the scenario, instead of
 * dereferencing NULL and aborting the whole run. */
static void fb_abort(const char *what)
{
  char msg[256];
  snprintf(msg, sizeof msg, "precondition missing, scenario ended early: %s", what);
  FB(false, msg);
  obs_s("scenario_ended_early", what);
  scn_end();
}

/* ---- configuration and UE-side fixtures ----------------------------------- */
static void fb_flags(bool iso, bool resume)
{
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE", iso ? "1" : "0", 1);
  setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN", iso ? "1" : "0", 1);
  setenv("OAI_EBAR_DL_RESUME_AFTER_RELEASE", resume ? "1" : "0", 1);
  unsetenv("OAI_EBAR_V8_DISPOSAL");
}
/* The evaluated carrier: dedicated fallback = intra-cell exchange, consuming
 * handover = intra-CU F1 handover (samecell-fallback). */
static void fb_boot(const char *c, const char *k, bool iso, bool resume)
{
  fb_flags(iso, resume);
  boot(c, k, "0");
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK;
  sc_rc = 0;
  observe();
}
/* The host's arm() (ps_ready, prepare = kind 0, read the binding's operation,
 * install = kind 1 at the current version) with the binding checked: the host
 * helper dereferences for_ue() unconditionally.  Returns false, and installs
 * nothing, if the preparation was refused. */
static bool fb_arm(int i, uint64_t due_abs, uint32_t local_bits, ebar_dl_id *out)
{
  ps_ready(i);
  cmd(0, U(i)->rrc_ue_id, 0, 0, 0, 0);
  const binding *b = for_ue(U(i));
  if (!b) return false;
  const ebar_dl_id id = b->id;
  if (out) *out = id;
  cmd(1, U(i)->rrc_ue_id, id.operation, due_abs, local_bits, cell.version);
  return true;
}
/* RRCReconfiguration carrying the key change was sent and bound. */
static void fb_sent_samecell(int u)
{
  U(u)->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACTIVATED;
  U(u)->ebar_samecell.phase = 3;
  nr_ebar_dl_sent(U(u)->rrc_ue_id, 2, 100 + (unsigned long)u, true);
}
static void fb_sent_f1(int u)
{
  U(u)->test_path_switch.phase = NR_TEST_PATH_SWITCH_ACTIVATED;
  nr_ebar_dl_sent(U(u)->rrc_ue_id, 2, 100 + (unsigned long)u, true);
}
/* The matching RRCReconfigurationComplete: key confirmation. */
static void fb_confirm(int u) { nr_ebar_dl_complete(U(u), 2, 100 + (unsigned long)u); }
/* The matched DU retirement response of the intra-cell exchange. */
static void fb_sc_retire(int u)
{
  U(u)->ebar_samecell.phase = 4;
  nr_ebar_dl_samecell_retired(U(u));
  U(u)->ebar_samecell.phase = 0;
}
/* rrc_gNB_handle_trigger_f1_ho_req() in rrc_gNB.c, RRC_TRIGGER_KIND_F1_HO_TO. */
static bool prod_ci_f1_ho_to(int i, uint64_t target_cell_id)
{
  gNB_RRC_UE_t *ue = U(i);
  const void *before = ue->ho_context;
  const int hs = ho_started_count;
  nr_HO_F1_trigger_target(&g_rrc, ue->rrc_ue_id, target_cell_id);
  nr_ebar_dl_ordinary_ho_done(before == NULL && ue->ho_context != NULL);
  return ho_started_count > hs;
}
/* The A3 measurement-report branch of rrc_gNB.c for a known local DU. */
static bool prod_a3_f1_ho(int i)
{
  const int hs = ho_started_count;
  nr_rrc_trigger_f1_ho(&g_rrc, U(i), &cell_a, &cell_c);
  return ho_started_count > hs;
}
/* Target preparation failed / handover abandoned (host abstraction, see the
 * header): the HO context is freed with no deadline-ledger (nr_ebar_dl_*)
 * call; no Release Command for the source is ever sent, so no release evidence
 * can arrive. */
static void f1_preparation_failed(int i) { U(i)->ho_context = NULL; }
/* The source release of a completed F1 handover, end to end. */
static void f1_source_released(int i) { ho_complete(i, 5, source_du[i]); receive_wire(U(i)->rrc_ue_id, 5, source_du[i]); }

/* ========================================================================== *
 * FB-A  Installation window and the installation version check.
 * The fixture is the adapter suite's test t_install_commit_window
 * (test_nr_ebar_deadline_oai.c), re-driven here with the refusal code, the
 * version, the lease and the next tick asserted, plus the watchdog-first
 * reference.  With -DNO_VERSION_CHECK the same steps run on the copy without the
 * installation version check.
 * ========================================================================== */
static void fb_a(bool watchdog_first)
{
  scn_begin(watchdog_first ? "FB-A.control_watchdog_first" : "FB-A.install_window",
            watchdog_first ? "K=1 isolation on; UE1 holding crosses its end; watchdog tick at end+1ms BEFORE UE2's installation (reference outcome)"
                           : "K=1 isolation on; one-shot 2 ms clock jump between the installation's started (end-1ms) and commit (end+1ms) reads");
  fb_flags(true, false);
  vclock_ns = 900 * XMS;
  boot("2", "1", "0");
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK;
  sc_rc = 0;
  FB(cell.isolate_task_failure && cell.isolate_ordinary_overrun && !cell.resume_after_release && cell.cap_k == 1,
     "K=1, both isolation flags on, release-resume off");
  ue_add(0, 11);
  ue_add(1, 22);
  source_du[1] = 78;
  const uint64_t o = vclock_ns;
  ebar_dl_id id0;
  if (!fb_arm(0, o + 500 * XMS, 1, &id0)) {
    fb_abort("UE1 refresh prepared (binding exists)");
    return;
  }
  advance(500 * XMS);
  nr_ebar_dl_timer(7);
  const ebar_dl_record *r0 = fb_rec(id0);
  FB(r0 && r0->phase == DL_RUNNING && r0->resource_held, "UE1 fallback authorized at its due (holding open)");
  if (!r0) {
    fb_abort("UE1 record present at its due");
    return;
  }
  const uint64_t end = r0->reserved_end;
  vclock_ns = end - 1 * XMS;
  nr_ebar_dl_timer(7);
  FB(fb_ph(id0) == DL_RUNNING && !cell.broken, "1 ms before UE1's holding end nothing has failed");
  ps_ready(1);
  cmd(0, 22, 0, 0, 0, 0);
  binding *b1 = for_ue(U(1));
  FB(b1 != NULL, "UE2 prepared");
  if (!b1) {
    fb_abort("UE2 binding exists");
    return;
  }
  const ebar_dl_id id1 = b1->id;
  const uint64_t v_before = cell.version;
  const int armed_before = log_scan("ARMED", "ue=22 ", NULL, NULL, 0);
  const int rej_before = log_scan("INSTALL_REJECTED", "ue=22 ", NULL, NULL, 0);
  if (watchdog_first) {
    advance(2 * XMS);
    nr_ebar_dl_timer(7);
    cmd(1, 22, id1.operation, end + 100 * XMS, 1, cell.version);
  } else {
    iw_jump_ns = 2 * XMS; /* the host's one-shot jump: commit is read 2 ms after started */
    cmd(1, 22, id1.operation, end + 100 * XMS, 1, cell.version);
    iw_jump_ns = 0;
  }
  observe();
  char code[32];
  const int rej = log_scan("INSTALL_REJECTED", "ue=22 ", "code", code, sizeof code) - rej_before;
  const int armed = log_scan("ARMED", "ue=22 ", NULL, NULL, 0) - armed_before;
  r0 = fb_rec(id0);
  const ebar_dl_record *r1 = fb_rec(id1);
  /* state right after the installation command */
  const int i_ue1 = r0 ? (int)r0->phase : -1, i_ue2 = r1 ? (int)r1->phase : -1;
  const bool i_ue1_q = r0 && r0->holding_quarantined, i_ue1_held = r0 && r0->resource_held;
  const bool i_broken = cell.broken;
  const uint64_t v_after_install = cell.version;
  const size_t i_reserved = f1_identity_reserved;
  obs_ms("clock_after_install_minus_ue1_end_ms", vclock_ns, end);
  obs_s("install_event", rej ? "INSTALL_REJECTED" : (armed ? "ARMED" : "none"));
  obs_s("install_code", rej ? code : "0");
  obs_s("ue2_phase_after_install", phn(i_ue2));
  obs_s("ue1_phase_after_install", phn(i_ue1));
  obs_u("ue1_quarantined_after_install", i_ue1_q);
  obs_u("version_delta_install", v_after_install - v_before);
  obs_s("account_after_install", acct());
  obs_u("f1_identity_reserved_after_install", i_reserved);
  /* the next 5 ms watchdog tick */
  advance(5 * XMS);
  nr_ebar_dl_timer(7);
  observe();
  r0 = fb_rec(id0);
  r1 = fb_rec(id1);
  const int t_ue1 = r0 ? (int)r0->phase : -1, t_ue2 = r1 ? (int)r1->phase : -1;
  const bool t_ue1_q = r0 && r0->holding_quarantined;
  obs_s("account_after_next_tick", acct());
  obs_u("capacity_stop_only_after_next_tick", cell.capacity_stop_only);
  obs_s("ue1_phase_after_next_tick", phn(t_ue1));
  obs_u("ue1_quarantined_after_next_tick", t_ue1_q);
  obs_s("ue2_phase_after_next_tick", phn(t_ue2));
  obs_u("version_delta_next_tick", cell.version - v_after_install);
  if (!watchdog_first) {
#ifdef NO_VERSION_CHECK
    FB(armed == 1 && rej == 0, "NEGATIVE CONTROL (installation version check removed): the installation is accepted (ARMED)");
    FB(i_ue2 == DL_ARMED, "NEGATIVE CONTROL: UE2 ARMED against the stale copy of the account");
    FB(i_ue1 == DL_RUNNING && !i_ue1_q && i_ue1_held && !i_broken,
       "NEGATIVE CONTROL: the commit-time watchdog's FAILED/quarantine was overwritten (UE1 RUNNING past its holding end)");
    FB(cell.broken && cell.capacity_stop_only, "NEGATIVE CONTROL: the next tick stops the whole account (CAPACITY_STOP)");
    FB(t_ue1 == DL_FAILED && t_ue1_q && t_ue2 == DL_ARMED, "NEGATIVE CONTROL: UE1 re-failed and quarantined, UE2 ARMED on a stopped account");
#else
    FB(rej == 1 && armed == 0 && !strcmp(code, "4"), "installation refused with DL_BAD_VERSION (code 4): the installation version check");
    FB(i_ue2 == DL_UNARMED, "UE2 stays UNARMED (nothing installed)");
    FB(i_ue1 == DL_FAILED && i_ue1_q && i_ue1_held, "the commit-time watchdog result survives: UE1 FAILED, holding quarantined");
    FB(v_after_install == v_before + 1, "version advanced once (by the watchdog), not by an installation");
    FB(i_reserved == 0 && for_ue(U(1)) && !for_ue(U(1))->identity_reserved, "no F1 identity lease taken by the refused installation");
    FB(!i_broken, "account OPEN after the refused installation");
    FB(!cell.broken && !cell.capacity_stop_only, "no account stop on the next watchdog tick");
    FB(t_ue2 == DL_UNARMED && t_ue1 == DL_FAILED && t_ue1_q, "states unchanged by the next tick");
#endif
  } else {
    FB(rej == 1 && armed == 0 && !strcmp(code, "5"), "reference: installation refused with DL_CAPACITY (code 5) against the quarantined claim");
    FB(i_ue2 == DL_UNARMED, "reference: UE2 stays UNARMED");
    FB(i_ue1 == DL_FAILED && i_ue1_q, "reference: UE1 FAILED, holding quarantined");
    FB(!cell.broken && t_ue2 == DL_UNARMED, "reference: account OPEN after the next tick");
  }
  /* Consequence at UE2's own due, for the record. */
  const uint64_t due2 = end + 100 * XMS;
  fb_tick_to(due2 + FB_JITTER + 10 * XMS);
  r1 = fb_rec(id1);
  obs_s("ue2_phase_after_its_start_window", phn(r1 ? (int)r1->phase : -1));
  obs_s("account_after_ue2_start_window", acct());
#ifndef NO_VERSION_CHECK
  if (!watchdog_first) {
    /* A fresh installation computed on the live account gives the reference answer. */
    const int rej2_before = log_scan("INSTALL_REJECTED", "ue=22 ", NULL, NULL, 0);
    const binding *b = for_ue(U(1));
    if (b) cmd(1, 22, b->id.operation, vclock_ns + 400 * XMS, 1, cell.version);
    char code2[32];
    const int rej2 = log_scan("INSTALL_REJECTED", "ue=22 ", "code", code2, sizeof code2) - rej2_before;
    obs_s("retry_install_code", rej2 ? code2 : "accepted");
    FB(rej2 == 1 && !strcmp(code2, "5") && !cell.broken,
       "a retry computed on the live account is refused with DL_CAPACITY, as in the reference; account OPEN");
  }
#endif
  scn_end();
}

/* ========================================================================== *
 * FB-B / FB-C  A committed refresh of UE2 fails before key confirmation; does
 * UE1's later refresh get authorized and complete?
 *
 *   t0 (slot-aligned)  UE2 prepared; refresh due t0+2400 (fallback) or ride-allowed
 *   t0+1000            UE1 prepared; refresh due t0+3500 (dedicated fallback)
 *   t0+2400 / +2350    UE2 committed: fallback authorized by the timer, or a
 *                      consuming F1 handover (ride) dispatched through the CI entry;
 *                      the keyed RRCReconfiguration is sent and bound
 *   failure            (a) context cleared at a2+100 ms (UE left), or
 *                      (b) no Complete ever: the watchdog fails UE2 at the first
 *                          tick after its endpoint deadline t0+3100 (its holding,
 *                          [a2, a2+800), is still open then)
 *   t0+3500            UE1's due: the timer tries to authorize UE1.
 * `late` variant: UE1 is not prepared at t0+1000; its refresh is prepared and
 * installed only 50 ms after UE2's failure (due 400 ms later), so it is
 * admitted or refused against the account that already holds UE2's claim.
 *
 * `contained` is the outcome the scenario expects: isolation on, and either the
 * failure is not an invalidation (watchdog) or the per-UE containment is assumed present.  The
 * NC1.* runs of the -DNO_CONTAINMENT driver set fb_prefix1: then a context clear of
 * a committed record is expected to HARD_STOP although isolation is on, as
 * ebar_dl_invalidate() does without the per-UE containment.
 * ========================================================================== */
static bool fb_prefix1; /* expectations of the code without the per-UE containment (NC1 runs only) */
static void fb_bc(const char *id, const char *desc, unsigned K, bool iso, bool ride, bool ctxclear, bool late)
{
  scn_begin(id, desc);
  const bool contained = iso && !(fb_prefix1 && ctxclear);
  obs_u("expect_contained", contained);
  obs_u("expect_prefix1", fb_prefix1);
  char ks[16];
  snprintf(ks, sizeof ks, "%u", K);
  fb_boot("2", ks, iso, false);
  FB(cell.cap_k == K && cell.cap_c == 2 && cell.isolate_task_failure == iso && cell.isolate_ordinary_overrun == iso
         && !cell.resume_after_release,
     "configuration as stated (C=2, K, isolation flags, release-resume off)");
  ue_add(0, 11);
  ue_add(1, 22);
  source_du[0] = 77;
  source_du[1] = 78;
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  ebar_dl_id id2;
  if (!fb_arm(1, t0 + 2400 * XMS, ride ? 3 : 1, &id2)) {
    fb_abort("UE2 refresh prepared (binding exists)");
    return;
  }
  FB(fb_ph(id2) == DL_ARMED, "UE2 refresh accepted (ARMED)");
  fb_tick_to(t0 + 1000 * XMS);
  ebar_dl_id id1;
  memset(&id1, 0, sizeof id1);
  if (!late) {
    if (!fb_arm(0, t0 + 3500 * XMS, 1, &id1)) {
      fb_abort("UE1 refresh prepared (binding exists)");
      return;
    }
    FB(fb_ph(id1) == DL_ARMED, "UE1 refresh accepted (ARMED) next to UE2's");
  }
  if (ride) {
    fb_tick_to(t0 + 2350 * XMS);
    const bool st = prod_ci_f1_ho_to(1, 300);
    FB(st && actual_target == 300, "UE2 consuming F1 handover dispatched through the CI entry (target cell 300)");
  } else {
    fb_tick_to(t0 + 2400 * XMS);
  }
  const ebar_dl_record *r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_RUNNING && r2->resource_held && !r2->security_confirmed,
     "UE2 committed: RUNNING, holding, unconfirmed");
  FB(ride ? (r2 && r2->opportunity && ho_started_count == 1 && sc_calls == 0)
          : (r2 && !r2->opportunity && sc_calls == 1 && ho_started_count == 0),
     ride ? "carrier: ride (one F1 handover, no same-cell exchange)" : "carrier: dedicated same-cell exchange (no F1 handover)");
  if (!r2) {
    fb_abort("UE2 record present after its commit");
    return;
  }
  const uint64_t a2 = r2->authorized;
  obs_ms("ue2_authorized_ms", a2, t0);
  if (ride) fb_sent_f1(1);
  else fb_sent_samecell(1);
  FB(for_ue(U(1)) && for_ue(U(1))->sent, "UE2 keyed RRCReconfiguration sent and bound; no Complete will follow");
  uint64_t t_fail;
  if (ctxclear) {
    fb_tick_to(a2 + 100 * XMS);
    nr_ebar_dl_context_clear(U(1)); /* rrc_gNB_free_mem_ue_context(): the UE context is destroyed */
    ue_present[1] = false;
    observe();
    t_fail = vclock_ns;
  } else {
    const ebar_dl_record *r2e = fb_rec(id2);
    if (!r2e) {
      fb_abort("UE2 record present before its endpoint deadline");
      return;
    }
    const uint64_t endpoint = r2e->task.endpoint_deadline;
    fb_tick_to(endpoint);
    FB(fb_ph(id2) == DL_RUNNING, "UE2 still RUNNING at the instant of its endpoint deadline");
    t_fail = fb_tick_until_failed(id2, endpoint + 50 * XMS);
    obs_ms("ue2_failed_after_endpoint_ms", t_fail, endpoint);
  }
  obs_ms("ue2_failed_ms", t_fail, t0);
  r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_FAILED && !r2->security_confirmed && r2->resource_held && !r2->resource_released,
     "UE2 FAILED unconfirmed; its holding is kept (no release evidence)");
  FB(r2 && r2->holding_quarantined == contained,
     contained ? "UE2 holding quarantined"
               : (iso ? "per-UE containment removed: no quarantine (the invalidation hard-stops the account although isolation is on)"
                      : "isolation off: no quarantine (the account stops instead)"));
  const char *exp_acct = contained ? ((K >= 2 || late) ? "OPEN" : "CAPACITY_STOP") : "HARD_STOP";
  obs_s("account_at_failure", acct());
  FB(!strcmp(acct(), exp_acct),
     contained ? (K >= 2 ? "account OPEN after the failure (complete family fits K=2)"
                         : (late ? "account OPEN after the failure (the quarantined claim alone fits K=1)"
                                 : "account CAPACITY_STOP at the failure (quarantined claim + UE1 reservation > K=1)"))
               : (iso ? "per-UE containment removed: HARD_STOP at the context clear although isolation is on"
                      : "isolation off: HARD_STOP at the failure"));
  fb_tick();
  char cond[64], scope[32], unk[8];
  const int nf = log_scan("OBLIGATION_FAILED", "ue=22 ", "condition_at_report", cond, sizeof cond);
  log_scan("OBLIGATION_FAILED", "ue=22 ", "failure_scope", scope, sizeof scope);
  log_scan("OBLIGATION_FAILED", "ue=22 ", "holding_unknown", unk, sizeof unk);
  obs_s("ue2_failure_condition", cond);
  obs_s("ue2_failure_scope", scope);
  obs_s("ue2_holding_unknown", unk);
  FB(nf == 1, "exactly one OBLIGATION_FAILED report for UE2");
  FB(!strcmp(cond, ctxclear ? "invalidated" : "endpoint_unconfirmed"),
     ctxclear ? "UE2 failure recorded as invalidated (context cleared)" : "UE2 failure recorded as endpoint_unconfirmed (watchdog at the deadline)");
  if (late) {
    /* UE1's refresh is prepared and installed only now, against the account that holds UE2's claim. */
    fb_tick_to(t_fail + 50 * XMS);
    const int prj_before = log_scan("PREPARE_REJECTED", NULL, NULL, NULL, 0);
    const int rb = log_scan("INSTALL_REJECTED", "ue=11 ", NULL, NULL, 0);
    const int ab = log_scan("ARMED", "ue=11 ", NULL, NULL, 0);
    ps_ready(0);
    cmd(0, 11, 0, 0, 0, 0);
    binding *b = for_ue(U(0));
    char pcode[16] = "none", icode[16] = "none";
    const int prj = log_scan("PREPARE_REJECTED", NULL, "code", pcode, sizeof pcode) - prj_before;
    if (b) {
      id1 = b->id;
      cmd(1, 11, b->id.operation, vclock_ns + 400 * XMS, 1, cell.version);
    }
    const int irej = log_scan("INSTALL_REJECTED", "ue=11 ", "code", icode, sizeof icode) - rb;
    const int iarm = log_scan("ARMED", "ue=11 ", NULL, NULL, 0) - ab;
    const char *outcome = !b ? (prj ? "PREPARE_REJECTED" : "none") : (irej ? "INSTALL_REJECTED" : (iarm ? "ARMED" : "none"));
    obs_s("ue1_late_admission_outcome", outcome);
    obs_s("ue1_late_admission_code", !b ? pcode : (irej ? icode : "0"));
    obs_ms("ue1_late_admission_ms", vclock_ns, t0);
    if (contained && K >= 2) {
      FB(b && iarm == 1 && irej == 0, "UE1 refresh prepared and installed AFTER UE2's failure (ARMED): admitted");
    } else if (contained) {
      FB(b && irej == 1 && !strcmp(icode, "5") && !cell.broken,
         "K=1: UE1 refresh installed after the failure is refused, INSTALL_REJECTED DL_CAPACITY (code 5); account stays OPEN");
      fb_tick_to(vclock_ns + 1000 * XMS);
      const ebar_dl_record *r1 = b ? fb_rec(b->id) : NULL;
      FB(r1 && !r1->authorized_set && !r1->due_set && sc_calls == (ride ? 0 : 1) && ho_started_count == (ride ? 1 : 0),
         "K=1: UE1 is never armed, never authorized, nothing dispatched for it");
      FB(max_holders == 1 && !ever_broken, "K=1: one physical holder at most; account never stopped");
      obs_s("ue1_final_phase", phn(r1 ? (int)r1->phase : -1));
      r2 = fb_rec(id2);
      obs_s("ue2_final_phase", phn(r2 ? (int)r2->phase : -1));
      obs_u("ue2_final_holding_quarantined", r2 ? r2->holding_quarantined : 0);
      scn_end();
      return;
    } else {
      FB(!b && prj == 1 && !strcmp(pcode, "10"),
         iso ? "per-UE containment removed: UE1 refresh cannot even be registered after the HARD_STOP (PREPARE_REJECTED DL_BROKEN, code 10)"
             : "isolation off: UE1 refresh cannot even be registered after the HARD_STOP (PREPARE_REJECTED DL_BROKEN, code 10)");
      obs_s("ue1_final_phase", "none");
      r2 = fb_rec(id2);
      obs_s("ue2_final_phase", phn(r2 ? (int)r2->phase : -1));
      obs_u("ue2_final_holding_quarantined", r2 ? r2->holding_quarantined : 0);
      scn_end();
      return;
    }
  }
  /* UE1's due */
  const ebar_dl_record *r1d = fb_rec(id1);
  if (!r1d) {
    fb_abort("UE1 record present at its due (it was never registered)");
    return;
  }
  const uint64_t d1 = r1d->due;
  const int rejected_before = log_scan("AUTHORIZE_REJECTED", "ue=11 ", NULL, NULL, 0);
  fb_tick_to(d1 + FB_JITTER + 20 * XMS);
  const ebar_dl_record *r1 = fb_rec(id1);
  char acode[32];
  const int rejected = log_scan("AUTHORIZE_REJECTED", "ue=11 ", "code", acode, sizeof acode) - rejected_before;
  obs_u("ue1_authorize_rejected_lines", (uint64_t)rejected);
  obs_s("ue1_authorize_rejected_code", rejected ? acode : "none");
  const bool can = contained && K >= 2;
  if (can) {
    FB(r1 && r1->phase == DL_RUNNING && r1->authorized_set && rejected == 0, "UE1 authorized at its due");
    FB(r1 && r1->authorized > t_fail, "UE1 authorized AFTER UE2's failure");
    FB(r1 && r1->authorized >= d1 && r1->authorized <= d1 + FB_JITTER, "UE1 authorized inside its start window [due, due+J]");
    if (r1) obs_ms("ue1_authorized_ms", r1->authorized, t0);
    if (r1) obs_ms("ue1_authorized_after_ue2_failure_ms", r1->authorized, t_fail);
    fb_tick_to(d1 + 100 * XMS);
    fb_sent_samecell(0);
    fb_confirm(0);
    r1 = fb_rec(id1);
    FB(r1 && r1->security_confirmed && r1->phase == DL_RUNNING && r1->resource_held,
       "UE1 key confirmed; not DONE before its own settlement");
    fb_tick_to(d1 + 200 * XMS);
    const int ret_before = log_scan("SAMECELL_RESOURCES_RETIRED", "ue=11 ", NULL, NULL, 0);
    fb_sc_retire(0);
    char rcode[16];
    const int ret = log_scan("SAMECELL_RESOURCES_RETIRED", "ue=11 ", "code", rcode, sizeof rcode) - ret_before;
    r1 = fb_rec(id1);
    FB(ret == 1 && !strcmp(rcode, "0"), "UE1 settled on its OWN matched same-cell retirement (code 0)");
    FB(r1 && r1->phase == DL_DONE && r1->security_confirmed && r1->resource_released && !r1->resource_held,
       "UE1 DONE (key confirmation + settlement)");
    r2 = fb_rec(id2);
    FB(r2 && r2->phase == DL_FAILED && r2->resource_held && r2->holding_quarantined && !r2->resource_released,
       "UE2 still FAILED with its holding quarantined after UE1 completed");
    FB(!ever_broken, "account never stopped (neither CAPACITY_STOP nor HARD_STOP)");
    FB(max_holders <= K, "physical holders never exceeded K");
    if (r1) obs_s("ue1_final_phase", phn((int)r1->phase));
  } else {
    FB(r1 && r1->phase == DL_FAILED && !r1->authorized_set && !r1->resource_held,
       "UE1 never authorized; FAILED once its start window closed");
    FB(rejected >= 1 && !strcmp(acode, "10"), "UE1's authorization attempts refused with DL_BROKEN (code 10): the account is stopped");
    char c1[64], t1[32];
    log_scan("OBLIGATION_FAILED", "ue=11 ", "condition_at_report", c1, sizeof c1);
    log_scan("OBLIGATION_FAILED", "ue=11 ", "t_ns", t1, sizeof t1);
    obs_s("ue1_failure_condition", c1);
    if (t1[0]) obs_ms("ue1_failed_ms_after_its_due", strtoull(t1, NULL, 10), d1);
    if (r1) obs_ms("ue1_endpoint_deadline_ms_after_its_due", r1->task.endpoint_deadline, d1);
    FB(!strcmp(c1, "armed_past_due_jitter"), "UE1 recorded FAILED as armed_past_due_jitter");
    FB(ride ? (ho_started_count == 1 && sc_calls == 0) : (sc_calls == 1 && ho_started_count == 0),
       "no dispatch for UE1 (only UE2's one procedure ever started)");
    if (contained) {
      FB(!ever_hard && cell.broken && cell.capacity_stop_only, "account CAPACITY_STOP, never HARD_STOP");
      FB(max_holders == 1, "never a second physical holder at K=1");
    } else {
      FB(ever_hard && cell.broken && !cell.capacity_stop_only,
         iso ? "per-UE containment removed: HARD_STOP although isolation is on" : "isolation off: HARD_STOP");
    }
    if (r1) obs_s("ue1_final_phase", phn((int)r1->phase));
  }
  fb_tick_to(t0 + 5000 * XMS);
  r2 = fb_rec(id2);
  obs_s("ue2_final_phase", phn(r2 ? (int)r2->phase : -1));
  obs_u("ue2_final_holding_quarantined", r2 ? r2->holding_quarantined : 0);
  scn_end();
}

/* ========================================================================== *
 * FB-C2  K=1, isolation on: UE2 failed and its quarantined claim stopped the
 * account; attributed late release evidence for UE2 then arrives at
 * d1+offset.  Opt-in release-resume flag ON vs OFF.
 *   ride      : UE2's consuming F1 handover, never confirmed, fails at its
 *               endpoint; release = the cookie-matched source Release Complete
 *   confirmed : UE2's same-cell fallback, key confirmed, retirement late: fails
 *               at its holding end; release = the matched same-cell retirement
 * ========================================================================== */
static void fb_c2(const char *id, const char *desc, bool ride, bool resume, int rel_off_ms)
{
  scn_begin(id, desc);
  fb_boot("2", "1", true, resume);
  FB(cell.cap_k == 1 && cell.isolate_task_failure && cell.isolate_ordinary_overrun && cell.resume_after_release == resume,
     resume ? "K=1, isolation on, release-resume ON" : "K=1, isolation on, release-resume OFF");
  ue_add(0, 11);
  ue_add(1, 22);
  source_du[0] = 77;
  source_du[1] = 78;
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  ebar_dl_id id2, id1;
  if (!fb_arm(1, t0 + 2400 * XMS, ride ? 3 : 1, &id2)) {
    fb_abort("UE2 refresh prepared (binding exists)");
    return;
  }
  fb_tick_to(t0 + 1000 * XMS);
  if (!fb_arm(0, t0 + 3500 * XMS, 1, &id1)) {
    fb_abort("UE1 refresh prepared (binding exists)");
    return;
  }
  FB(fb_ph(id2) == DL_ARMED && fb_ph(id1) == DL_ARMED, "both refreshes accepted");
  if (ride) {
    fb_tick_to(t0 + 2350 * XMS);
    FB(prod_ci_f1_ho_to(1, 300), "UE2 consuming F1 handover dispatched (CI entry)");
  } else {
    fb_tick_to(t0 + 2400 * XMS);
    fb_tick_to(t0 + 2450 * XMS);
    fb_sent_samecell(1);
    fb_confirm(1);
    FB(fb_rec(id2) && fb_rec(id2)->security_confirmed, "UE2 key confirmed (retirement will be late)");
  }
  const ebar_dl_record *r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_RUNNING && r2->resource_held, "UE2 committed and holding");
  const uint64_t limit = t0 + 3400 * XMS;
  const uint64_t t_fail = fb_tick_until_failed(id2, limit);
  obs_ms("ue2_failed_ms", t_fail, t0);
  r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_FAILED && r2->resource_held && r2->holding_quarantined, "UE2 FAILED with its holding quarantined");
  FB(cell.broken && cell.capacity_stop_only, "account CAPACITY_STOP (quarantined claim + UE1 reservation > K=1)");
  const ebar_dl_record *r1d = fb_rec(id1);
  if (!r1d) {
    fb_abort("UE1 record present");
    return;
  }
  const uint64_t d1 = r1d->due;
  const uint64_t t_rel = (uint64_t)((int64_t)d1 + (int64_t)rel_off_ms * (int64_t)XMS);
  fb_tick_to(t_rel);
  obs_ms("release_evidence_ms", t_rel, t0);
  obs_ms("release_minus_ue1_due_ms", t_rel, d1);
  obs_s("ue1_phase_when_release_arrives", phn(fb_ph(id1)));
  obs_s("account_before_release", acct());
  if (ride && resume && rel_off_ms < 0) {
    const uint64_t cookie = nr_ebar_dl_f1_cookie(22, 5, 78);
    const bool took = nr_ebar_dl_release_complete_captured(22, 5, 78, true, cookie + 1000);
    FB(cookie != 0 && !took && cell.broken && fb_rec(id2) && fb_rec(id2)->resource_held,
       "an UNATTRIBUTED Release Complete (wrong cookie) is ignored: no settlement, no reopening");
  }
  const int res_before = log_scan("CAPACITY_RESUMED", NULL, NULL, NULL, 0);
  if (ride) f1_source_released(1);
  else fb_sc_retire(1);
  observe();
  const int resumed = log_scan("CAPACITY_RESUMED", NULL, NULL, NULL, 0) - res_before;
  r2 = fb_rec(id2);
  obs_s("account_after_release", acct());
  obs_u("capacity_resumed_lines", (uint64_t)resumed);
  obs_u("resume_count", cell.resume_count);
  FB(r2 && r2->resource_released && !r2->resource_held && r2->phase == DL_FAILED,
     "UE2's attributed late release settles its holding; UE2 stays FAILED (not revived)");
  if (resume) {
    FB(resumed == 1 && !cell.broken && cell.resume_count == 1, "flag ON: the account reopens on that release (CAPACITY_RESUMED)");
  } else {
    FB(resumed == 0 && cell.broken && cell.capacity_stop_only, "flag OFF: the account stays CAPACITY_STOP");
  }
  fb_tick_to(d1 + FB_JITTER + 30 * XMS);
  const ebar_dl_record *r1 = fb_rec(id1);
  const bool in_window = rel_off_ms * (int64_t)XMS < (int64_t)FB_JITTER;
  const bool expect_done = resume && in_window;
  if (r1 && r1->authorized_set) obs_ms("ue1_authorized_ms", r1->authorized, t0);
  if (expect_done) {
    FB(r1 && r1->phase == DL_RUNNING && r1->authorized >= d1 && r1->authorized <= d1 + FB_JITTER,
       "UE1 authorized inside its start window after the reopening");
    fb_tick_to(d1 + 200 * XMS);
    fb_sent_samecell(0);
    fb_confirm(0);
    fb_tick_to(d1 + 300 * XMS);
    fb_sc_retire(0);
    r1 = fb_rec(id1);
    FB(r1 && r1->phase == DL_DONE && r1->security_confirmed && r1->resource_released, "UE1 DONE (confirmation + own settlement)");
    FB(!cell.broken && !ever_hard, "account OPEN at the end, never HARD_STOP");
  } else {
    FB(r1 && r1->phase == DL_FAILED && !r1->authorized_set, resume ? "release after UE1's last authorization time: UE1 FAILED, not revived by the reopening"
                                                                    : "flag OFF: UE1 never authorized, FAILED at the end of its start window");
    FB(!ever_hard, "never HARD_STOP");
    if (resume) FB(!cell.broken, "account OPEN again (reopening changes permission only)");
  }
  r1 = fb_rec(id1);
  obs_s("ue1_final_phase", phn(r1 ? (int)r1->phase : -1));
  r2 = fb_rec(id2);
  obs_s("ue2_final_phase", phn(r2 ? (int)r2->phase : -1));
  scn_end();
}

/* ========================================================================== *
 * FB-D  Capacity exhaustion by claims whose release evidence can never arrive.
 * n claim UEs each start a procedure through the CI F1 entry; the target
 * preparation then fails (HO context freed, no EBAR call, no source release):
 *   RIDE : a consuming F1 handover of an accepted refresh -> RUNNING holding;
 *          the watchdog fails it at a+800 ms (occupancy overrun), quarantined
 *   ORD  : an ordinary F1 handover of a UE without refresh -> BOOKED; the
 *          watchdog times it out at start+800 ms, quarantined (infinite claim)
 * Then (i) a new refresh is prepared and installed, (ii) an ordinary F1 handover
 * of another UE is requested through the CI entry and through the A3 entry.
 * n = K is the exhaustion case, n = K-1 the boundary control.
 * ========================================================================== */
enum { CL_RIDE = 0, CL_ORD = 1 };
static void fb_d(const char *id, const char *desc, unsigned K, const int *kinds, unsigned n, bool preinstalled)
{
  scn_begin(id, desc);
  char ks[16], cs[16];
  snprintf(ks, sizeof ks, "%u", K);
  snprintf(cs, sizeof cs, "%u", K > 2 ? K : 2u);
  fb_boot(cs, ks, true, false);
  FB(cell.cap_k == K && cell.isolate_task_failure && cell.isolate_ordinary_overrun && !cell.resume_after_release,
     "configuration: C=max(2,K), K, both isolation flags on, release-resume off");
  for (unsigned i = 0; i < n; i++) {
    ue_add((int)i, 11 + i);
    source_du[i] = 77 + i;
  }
  ue_add(3, 31);
  source_du[3] = 90;
  ue_add(4, 41);
  source_du[4] = 91;
  ue_add(5, 51);
  source_du[5] = 92;
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  ebar_dl_id rid[3];
  memset(rid, 0, sizeof rid);
  ebar_dl_id pre;
  memset(&pre, 0, sizeof pre);
  for (unsigned i = 0; i < n; i++)
    if (kinds[i] == CL_RIDE) {
      if (!fb_arm((int)i, t0 + 2560 * XMS, 3, &rid[i])) {
        fb_abort("claim UE: ride-allowed refresh prepared (binding exists)");
        return;
      }
      FB(fb_ph(rid[i]) == DL_ARMED, "claim UE: ride-allowed refresh accepted");
    }
  if (preinstalled) {
    if (!fb_arm(3, t0 + 1500 * XMS, 1, &pre)) {
      fb_abort("pre-installed refresh prepared (binding exists)");
      return;
    }
    FB(fb_ph(pre) == DL_ARMED, "pre-installed refresh (UE31, due t0+1500) accepted before the claims become permanent");
  }
  unsigned rides = 0, ords = 0;
  for (unsigned i = 0; i < n; i++) {
    fb_tick_to(t0 + (100 + 460 * (uint64_t)i) * XMS);
    const bool st = prod_ci_f1_ho_to((int)i, 300);
    if (kinds[i] == CL_RIDE) {
      const ebar_dl_record *r = fb_rec(rid[i]);
      FB(st && r && r->phase == DL_RUNNING && r->opportunity && r->resource_held,
         "claim: consuming F1 handover of an accepted refresh committed and dispatched");
      rides++;
    } else {
      ords++;
      FB(st && (unsigned)ord_live() == ords, "claim: ordinary F1 handover booked and dispatched");
    }
    f1_preparation_failed((int)i);
  }
  if (n) fb_tick_to(t0 + (100 + 460 * (uint64_t)(n - 1) + 800 + 20) * XMS);
  else fb_tick_to(t0 + 100 * XMS);
  unsigned q_tasks = 0, q_ords = 0;
  for (size_t i = 0; i < cell.count; i++) {
    const ebar_dl_record *r = &cell.records[i];
    if (r->phase == DL_FAILED && r->holding_quarantined && r->resource_held && !r->resource_released && r->opportunity) q_tasks++;
  }
  for (size_t i = 0; i < cell.ord_count; i++)
    if (cell.ords[i].state == DL_ORD_TIMEOUT) q_ords++;
  obs_u("never_released_task_claims", q_tasks);
  obs_u("never_released_ordinary_claims", q_ords);
  obs_u("physical_holders_after_failures", fb_holders());
  obs_s("account_after_failures", acct());
  FB(q_tasks == rides && q_ords == ords, "every claim failed without release evidence and is kept (quarantined / TIMEOUT)");
  FB(fb_holders() == n, "physical holders = number of never-released claims");
  if (rides) {
    char cond[64];
    log_scan("OBLIGATION_FAILED", "ue=11 ", "condition_at_report", cond, sizeof cond);
    obs_s("ride_failure_condition", cond);
    FB(!strcmp(cond, "occupancy_overrun"), "ride claim failed by the watchdog at its holding end (occupancy_overrun)");
  }
  if (ords) FB(log_scan("ORDINARY_QUARANTINED", NULL, NULL, NULL, 0) == (int)ords, "each ordinary timeout reported ORDINARY_QUARANTINED");
  if (preinstalled) {
    FB(cell.broken && cell.capacity_stop_only, "second permanent claim + the pre-installed reservation exceed K: CAPACITY_STOP");
    fb_tick_to(t0 + (1500 + 40) * XMS);
    char acode[16];
    const int rj = log_scan("AUTHORIZE_REJECTED", "ue=31 ", "code", acode, sizeof acode);
    const ebar_dl_record *rp = fb_rec(pre);
    obs_s("preinstalled_refresh_phase", phn(rp ? (int)rp->phase : -1));
    obs_s("preinstalled_authorize_code", rj ? acode : "none");
    FB(rp && rp->phase == DL_FAILED && !rp->authorized_set && rj >= 1 && !strcmp(acode, "10"),
       "pre-installed refresh: authorization refused DL_BROKEN, FAILED at the end of its start window");
  } else {
    FB(!cell.broken, "account stays OPEN (K permanent claims fit K exactly)");
  }
  const bool exhausted = (n == K) || preinstalled;
  /* (i) a new refresh: registration (kind 0), then installation (kind 1) */
  const int prep_before = log_scan("PREPARED", "ue=41 ", NULL, NULL, 0);
  const int prj_before = log_scan("PREPARE_REJECTED", NULL, NULL, NULL, 0);
  ps_ready(4);
  cmd(0, 41, 0, 0, 0, 0);
  binding *b4 = for_ue(U(4));
  char pcode[16] = "none";
  const int prj = log_scan("PREPARE_REJECTED", NULL, "code", pcode, sizeof pcode) - prj_before;
  const bool prepared = b4 != NULL && log_scan("PREPARED", "ue=41 ", NULL, NULL, 0) == prep_before + 1;
  char icode[16] = "none";
  int irej = 0, iarm = 0;
  if (b4) {
    const int rb = log_scan("INSTALL_REJECTED", "ue=41 ", NULL, NULL, 0);
    const int ab = log_scan("ARMED", "ue=41 ", NULL, NULL, 0);
    cmd(1, 41, b4->id.operation, vclock_ns + 2500 * XMS, 1, cell.version);
    irej = log_scan("INSTALL_REJECTED", "ue=41 ", "code", icode, sizeof icode) - rb;
    iarm = log_scan("ARMED", "ue=41 ", NULL, NULL, 0) - ab;
  }
  const char *outcome = !prepared ? (prj ? "PREPARE_REJECTED" : "none") : (irej ? "INSTALL_REJECTED" : (iarm ? "ARMED" : "none"));
  obs_s("new_refresh_outcome", outcome);
  obs_s("new_refresh_code", !prepared ? (prj ? pcode : "none") : (irej ? icode : "0"));
  if (!exhausted) {
    FB(prepared, "(i) new refresh registered (the record table has room)");
    FB(iarm == 1 && irej == 0, "boundary control: with K-1 permanent claims a new refresh installs (ARMED)");
  } else if (preinstalled) {
    FB(!prepared && prj == 1 && !strcmp(pcode, "10"),
       "(i) new refresh refused already at registration: PREPARE_REJECTED DL_BROKEN (code 10), the account is stopped");
  } else {
    FB(prepared, "(i) new refresh registered (the record table has room)");
    FB(irej == 1 && !strcmp(icode, "5"), "(i) new refresh refused at installation: INSTALL_REJECTED DL_CAPACITY (code 5)");
  }
  /* Which check answers an ordinary request now: the read-only twin of the
   * adapter's first admission step (ordinary_admit_checked() calls
   * ebar_dl_ordinary_check() with the same envelope).  DL_BUSY (8) is the
   * physical-holder bound in ord_feasible_at(); DL_CAPACITY (5) would be the
   * coverage sweep caps_check().  No state is changed by this call. */
  {
    uint64_t nf = 0;
    const ebar_dl_result oc = ebar_dl_ordinary_check(&cell, vclock_ns, EBAR_ORD_ENVELOPE, &nf);
    obs_u("ordinary_check_readonly_code", (uint64_t)oc);
    obs_u("ordinary_check_next_free_ns", nf);
    obs_u("physical_holders_before_ordinary", fb_holders());
    obs_u("cap_k", cell.cap_k);
  }
  /* (ii) ordinary F1 handover of another UE, two production entries */
  const char *entry_name[2] = {"ci_f1_ho_to", "a3_measurement"};
  for (int e = 0; e < 2; e++) {
    const int bk_before = log_scan("ORDINARY_BOOKED", "ue=51 ", NULL, NULL, 0);
    const int rf_before = log_scan("ORDINARY_REFUSED", "ue=51 ", NULL, NULL, 0);
    const int df_before = log_scan("ORDINARY_DEFERRED", "ue=51 ", NULL, NULL, 0);
    const int hs = ho_started_count;
    const bool st = e == 0 ? prod_ci_f1_ho_to(5, 300) : prod_a3_f1_ho(5);
    char reason[48] = "none", rcode[16] = "none";
    const int bk = log_scan("ORDINARY_BOOKED", "ue=51 ", NULL, NULL, 0) - bk_before;
    const int rf = log_scan("ORDINARY_REFUSED", "ue=51 ", "reason", reason, sizeof reason) - rf_before;
    if (rf) log_scan("ORDINARY_REFUSED", "ue=51 ", "code", rcode, sizeof rcode);
    const int df = log_scan("ORDINARY_DEFERRED", "ue=51 ", NULL, NULL, 0) - df_before;
    char k[64];
    snprintf(k, sizeof k, "ordinary_%s_outcome", entry_name[e]);
    obs_s(k, st ? "ADMITTED_DISPATCHED" : (rf ? "REFUSED" : (df ? "DEFERRED" : "NOT_DISPATCHED")));
    snprintf(k, sizeof k, "ordinary_%s_reason", entry_name[e]);
    obs_s(k, rf ? reason : (bk ? "admitted" : "none"));
    snprintf(k, sizeof k, "ordinary_%s_code", entry_name[e]);
    obs_s(k, rf ? rcode : (bk ? "0" : "none"));
    if (!exhausted) {
      FB(st && bk == 1 && ho_started_count == hs + 1,
         e == 0 ? "boundary control: ordinary F1 handover admitted (CI entry)" : "boundary control: ordinary F1 handover admitted (A3 entry)");
      if (st) {
        fb_tick_to(vclock_ns + 200 * XMS);
        const int rel_before = log_scan("ORDINARY_RELEASED", "ue=51 ", NULL, NULL, 0);
        f1_source_released(5);
        char rr[48];
        const int rel = log_scan("ORDINARY_RELEASED", "ue=51 ", "reason", rr, sizeof rr) - rel_before;
        FB(rel == 1 && !strcmp(rr, "release_complete") && ord_live() == (int)q_ords,
           "the admitted ordinary handover retires on its own source release");
      }
      fb_tick_to(vclock_ns + 460 * XMS);
    } else {
      FB(!st && rf == 1 && bk == 0 && ho_started_count == hs && U(5)->ho_context == NULL,
         e == 0 ? "(ii) ordinary F1 handover of another UE refused (CI entry): nothing booked, nothing dispatched"
                : "(ii) ordinary F1 handover of another UE refused (A3 entry): nothing booked, nothing dispatched");
      FB(!strcmp(reason, preinstalled ? "broken" : "busy"),
         preinstalled ? "refusal reason=broken (account stopped)" : "refusal reason=busy (K physical holders)");
    }
  }
  if (exhausted && !preinstalled) {
    /* The claims never expire: nothing changes with time alone. */
    fb_tick_to(vclock_ns + 10000 * XMS);
    obs_s("account_after_10s", acct());
    ps_ready(4);
    cmd(0, 41, 0, 0, 0, 0);
    binding *b = for_ue(U(4));
    char c2[16] = "none";
    int rj2 = 0;
    if (b) {
      const int rb = log_scan("INSTALL_REJECTED", "ue=41 ", NULL, NULL, 0);
      cmd(1, 41, b->id.operation, vclock_ns + 2500 * XMS, 1, cell.version);
      rj2 = log_scan("INSTALL_REJECTED", "ue=41 ", "code", c2, sizeof c2) - rb;
    }
    const int rf_before = log_scan("ORDINARY_REFUSED", "ue=51 ", NULL, NULL, 0);
    const bool st2 = prod_ci_f1_ho_to(5, 300);
    char reason2[48];
    const int rf2 = log_scan("ORDINARY_REFUSED", "ue=51 ", "reason", reason2, sizeof reason2) - rf_before;
    obs_s("after_10s_install_code", rj2 ? c2 : "accepted");
    obs_s("after_10s_ordinary_reason", rf2 ? reason2 : "admitted");
    FB(b && rj2 == 1 && !strcmp(c2, "5") && !st2 && rf2 == 1 && !strcmp(reason2, "busy") && fb_holders() == n,
       "10 s later: both still refused, the claims are still held (no time-based reclamation)");
  }
  scn_end();
}

/* ========================================================================== *
 * FB-E  Failure-history (metadata) exhaustion: 32 FAILED records, every
 * holding settled by attributed evidence.  Each refresh: dedicated same-cell
 * fallback, key confirmed, retirement late (after the holding end) -> watchdog
 * FAILED + quarantined -> the matched late retirement settles it -> the UE's
 * context is then removed (a new UE takes its host slot).
 * The sequence is interleaved: each failure is settled and its
 * context cleared before the next refresh is prepared, unlike S10's
 * accumulate-then-retire order.  FB-E2 below and core_accumulate_first.c test
 * that order.
 * ========================================================================== */
static void fb_e(void)
{
  scn_begin("FB-E.failure_history_exhaustion",
            "K=2 C=2 isolation on; 32 accepted refreshes each FAILED (late retirement) and settled; then a new refresh vs ordinary F1 handovers");
  fb_boot("2", "2", true, false);
  FB(cell.cap_k == 2 && cell.isolate_task_failure && cell.isolate_ordinary_overrun, "configuration: K=2, isolation on");
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  unsigned prepared = 0, armed = 0, authorized = 0, confirmed = 0, failed_q = 0, settled = 0;
  size_t records_before_last = 0;
  for (unsigned n = 0; n < EBAR_DL_MAX; n++) {
    const int s = (int)(n % 4);
    ue_add(s, 100 + n);
    source_du[s] = 200 + n;
    if (n == EBAR_DL_MAX - 1) records_before_last = cell.count;
    ebar_dl_id eid;
    if (!fb_arm(s, vclock_ns + 400 * XMS, 1, &eid)) break; /* preparation refused: counted below */
    prepared++;
    const ebar_dl_record *r = fb_rec(eid);
    if (!r || r->phase != DL_ARMED) break;
    armed++;
    const uint64_t due = r->due;
    fb_tick_to(due);
    if (fb_ph(eid) != DL_RUNNING) break;
    authorized++;
    fb_tick_to(due + 50 * XMS);
    fb_sent_samecell(s);
    fb_confirm(s);
    r = fb_rec(eid);
    if (!r || !r->security_confirmed) break;
    confirmed++;
    const uint64_t end = r->reserved_end;
    fb_tick_to(end);
    r = fb_rec(eid);
    if (r && r->phase == DL_FAILED && r->holding_quarantined && r->resource_held) failed_q++;
    fb_tick_to(end + 50 * XMS);
    fb_sc_retire(s);
    r = fb_rec(eid);
    if (r && r->phase == DL_FAILED && r->resource_released && !r->resource_held) settled++;
    nr_ebar_dl_context_clear(U(s)); /* the UE context is removed afterwards */
    ue_present[s] = false;
    fb_tick_to(vclock_ns + 100 * XMS);
  }
  obs_u("prepared", prepared);
  obs_u("armed", armed);
  obs_u("authorized", authorized);
  obs_u("confirmed", confirmed);
  obs_u("failed_with_quarantine", failed_q);
  obs_u("settled_by_late_retirement", settled);
  obs_u("records_present_when_the_32nd_refresh_was_prepared", records_before_last);
  obs_ms("sequence_duration_ms", vclock_ns, t0);
  FB(prepared == 32 && armed == 32 && authorized == 32 && confirmed == 32,
     "32 refreshes prepared, installed, authorized and confirmed (the 32nd with 31 FAILED records present)");
  FB(failed_q == 32 && settled == 32, "all 32 FAILED at their holding end and then settled by their own matched late retirement");
  unsigned all_failed = 0;
  for (size_t i = 0; i < cell.count; i++) {
    const ebar_dl_record *r = &cell.records[i];
    if (r->phase == DL_FAILED && r->resource_released && !r->resource_held) all_failed++;
  }
  obs_u("records_retained", cell.count);
  FB(cell.count == EBAR_DL_MAX && all_failed == EBAR_DL_MAX, "32 FAILED records retained (none collected), each with its release recorded");
  FB(fb_holders() == 0 && ebar_dl_inflight(&cell, vclock_ns) == 0, "no holding and no claim remains in the account");
  FB(!ever_broken, "account never stopped during the sequence");
  /* (i) a new refresh */
  ue_add(4, 500);
  source_du[4] = 300;
  ps_ready(4);
  const int pr_before = log_scan("PREPARE_REJECTED", NULL, NULL, NULL, 0);
  cmd(0, 500, 0, 0, 0, 0);
  char pcode[16] = "none";
  const int pr = log_scan("PREPARE_REJECTED", NULL, "code", pcode, sizeof pcode) - pr_before;
  obs_s("new_refresh_prepare_code", pr ? pcode : "accepted");
  FB(pr == 1 && !strcmp(pcode, "5") && for_ue(U(4)) == NULL && cell.count == EBAR_DL_MAX,
     "(i) new refresh refused at registration: PREPARE_REJECTED DL_CAPACITY (code 5), record table full");
  /* (ii) ordinary F1 handovers of UEs without a refresh, both entries */
  ue_add(5, 600);
  source_du[5] = 301;
  const int bk0 = log_scan("ORDINARY_BOOKED", "ue=600 ", NULL, NULL, 0);
  const bool st1 = prod_ci_f1_ho_to(5, 300);
  FB(st1 && log_scan("ORDINARY_BOOKED", "ue=600 ", NULL, NULL, 0) == bk0 + 1 && actual_target == 300,
     "(ii) ordinary F1 handover admitted and dispatched (CI entry)");
  fb_tick_to(vclock_ns + 200 * XMS);
  if (st1) f1_source_released(5);
  char rr[48];
  log_scan("ORDINARY_RELEASED", "ue=600 ", "reason", rr, sizeof rr);
  FB(ord_live() == 0 && !strcmp(rr, "release_complete"), "it retires on its own source release");
  fb_tick_to(vclock_ns + 460 * XMS);
  ue_add(3, 700);
  source_du[3] = 302;
  const bool st2 = prod_a3_f1_ho(3);
  FB(st2 && log_scan("ORDINARY_BOOKED", "ue=700 ", NULL, NULL, 0) == 1, "(ii) ordinary F1 handover admitted and dispatched (A3 entry)");
  fb_tick_to(vclock_ns + 200 * XMS);
  if (st2) f1_source_released(3);
  FB(ord_live() == 0 && !cell.broken, "retired; account OPEN");
  obs_s("ordinary_ci_f1_ho_to_outcome", st1 ? "ADMITTED_DISPATCHED" : "REFUSED");
  obs_s("ordinary_a3_measurement_outcome", st2 ? "ADMITTED_DISPATCHED" : "REFUSED");
  /* persistence */
  fb_tick_to(vclock_ns + 10000 * XMS);
  ps_ready(4);
  const int pr2_before = log_scan("PREPARE_REJECTED", NULL, NULL, NULL, 0);
  cmd(0, 500, 0, 0, 0, 0);
  const int pr2 = log_scan("PREPARE_REJECTED", NULL, "code", pcode, sizeof pcode) - pr2_before;
  obs_s("after_10s_prepare_code", pr2 ? pcode : "accepted");
  FB(pr2 == 1 && !strcmp(pcode, "5") && cell.count == EBAR_DL_MAX,
     "10 s later still refused: FAILED records are never collected (history is finite)");
  scn_end();
}

/* ========================================================================== *
 * FB-E2  S10's order at the adapter level: accumulate the failures first, then
 * consume all their matching late retirements.  Each refresh: dedicated
 * same-cell fallback, key confirmed, retirement withheld -> the watchdog fails
 * it at its holding end with the holding quarantined (an unbounded claim).
 * The next refresh is prepared and installed 50 ms later while every earlier
 * failure still holds; no context is cleared.  The adapter test host has NUE=6 UE
 * contexts, so at most 6 refreshes can be outstanding here;
 * core_accumulate_first.c runs the same order with 32 on the production core.
 * ========================================================================== */
static void fb_e2(const char *id, const char *desc, unsigned K, unsigned target)
{
  scn_begin(id, desc);
  char ks[16];
  snprintf(ks, sizeof ks, "%u", K);
  fb_boot("2", ks, true, false);
  FB(cell.cap_k == K && cell.cap_c == 2 && cell.isolate_task_failure && cell.isolate_ordinary_overrun
         && !cell.resume_after_release,
     "configuration: C=2, K as stated, both isolation flags on, release-resume off");
  if (target > NUE) target = NUE;
  obs_u("target_refreshes", target);
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  ebar_dl_id ids[NUE];
  memset(ids, 0, sizeof ids);
  unsigned accumulated = 0;
  int stop_at = -1;
  const char *stop_event = "none";
  char stop_code[16] = "none";
  for (unsigned n = 0; n < target; n++) {
    const uint32_t ue = 100 + n;
    char tok[32];
    snprintf(tok, sizeof tok, "ue=%u ", ue);
    ue_add((int)n, ue);
    source_du[n] = 200 + n;
    const int prj_before = log_scan("PREPARE_REJECTED", NULL, NULL, NULL, 0);
    const int rej_before = log_scan("INSTALL_REJECTED", tok, NULL, NULL, 0);
    ebar_dl_id eid;
    if (!fb_arm((int)n, vclock_ns + 400 * XMS, 1, &eid)) {
      stop_at = (int)n;
      stop_event = "PREPARE_REJECTED";
      char pc[16] = "none";
      if (log_scan("PREPARE_REJECTED", NULL, "code", pc, sizeof pc) > prj_before) snprintf(stop_code, sizeof stop_code, "%s", pc);
      break;
    }
    char icode[16] = "none";
    if (log_scan("INSTALL_REJECTED", tok, "code", icode, sizeof icode) > rej_before) {
      stop_at = (int)n;
      stop_event = "INSTALL_REJECTED";
      snprintf(stop_code, sizeof stop_code, "%s", icode);
      break;
    }
    const ebar_dl_record *r = fb_rec(eid);
    if (!r || r->phase != DL_ARMED) {
      stop_at = (int)n;
      stop_event = "NOT_ARMED";
      break;
    }
    const uint64_t due = r->due;
    fb_tick_to(due);
    if (fb_ph(eid) != DL_RUNNING) {
      stop_at = (int)n;
      stop_event = "NOT_AUTHORIZED_AT_DUE";
      break;
    }
    fb_tick_to(due + 50 * XMS);
    fb_sent_samecell((int)n);
    fb_confirm((int)n);
    r = fb_rec(eid);
    if (!r || !r->security_confirmed) {
      stop_at = (int)n;
      stop_event = "NOT_CONFIRMED";
      break;
    }
    const uint64_t end = r->reserved_end;
    fb_tick_to(end);
    r = fb_rec(eid);
    if (!(r && r->phase == DL_FAILED && r->holding_quarantined && r->resource_held && !r->resource_released)) {
      stop_at = (int)n;
      stop_event = "NOT_FAILED_QUARANTINED";
      break;
    }
    ids[accumulated++] = eid;
    fb_tick_to(end + 50 * XMS);
  }
  /* refreshes actually tried = the executed
   * ones plus the refused one, not the target */
  obs_u("refreshes_tried", stop_at < 0 ? target : (uint64_t)stop_at + 1);
  obs_u("accumulated_failed_quarantined", accumulated);
  obs_s("accumulation_stopped_by", stop_event);
  obs_s("accumulation_stop_code", stop_code);
  obs_u("accumulation_stop_index_plus1", (uint64_t)(stop_at + 1));
  obs_u("physical_holders_after_accumulation", fb_holders());
  obs_s("account_after_accumulation", acct());
  FB(fb_holders() == accumulated, "every accumulated failure still holds (quarantined, no release evidence yet)");
  FB(!ever_broken, "account never stopped while the failures accumulated");
  if (K >= target) {
    FB(accumulated == target && stop_at < 0,
       "K >= refreshes: every refresh was installed, executed and failed while all earlier failures still held");
  } else {
    FB(accumulated == K, "the account holds at most K unresolved holdings: K failures accumulated");
    FB(stop_at == (int)K && !strcmp(stop_event, "INSTALL_REJECTED") && !strcmp(stop_code, "5"),
       "the next refresh is refused at installation, INSTALL_REJECTED DL_CAPACITY (code 5): the accumulate-first order stops at K");
  }
  /* then consume every matching late retirement */
  unsigned settled = 0;
  for (unsigned i = 0; i < accumulated; i++) {
    fb_tick_to(vclock_ns + 10 * XMS);
    fb_sc_retire((int)i);
    const ebar_dl_record *r = fb_rec(ids[i]);
    if (r && r->phase == DL_FAILED && r->resource_released && !r->resource_held) settled++;
  }
  obs_u("settled_by_late_retirement", settled);
  obs_u("records_retained", cell.count);
  {
    unsigned pc[5] = {0, 0, 0, 0, 0};
    for (size_t i = 0; i < cell.count; i++)
      if ((unsigned)cell.records[i].phase < 5) pc[cell.records[i].phase]++;
    printf("FBOBS %s records_by_phase=UNARMED:%u,ARMED:%u,RUNNING:%u,DONE:%u,FAILED:%u\n", fb_id, pc[DL_UNARMED], pc[DL_ARMED],
           pc[DL_RUNNING], pc[DL_DONE], pc[DL_FAILED]);
  }
  obs_s("account_after_retirements", acct());
  FB(settled == accumulated, "every accumulated failure settled by its own matched late retirement; records stay FAILED");
  FB(fb_holders() == 0 && ebar_dl_inflight(&cell, vclock_ns) == 0, "no holding and no claim remains after the retirements");
  FB(!ever_broken, "account never stopped");
  obs_ms("sequence_duration_ms", vclock_ns, t0);
  scn_end();
}

/* ========================================================================== *
 * FB-F  ebar_dl_invalidate() on an
 * account that is already stopped.  nr_ebar_deadline.c of the tree:
 *     ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
 *     if(c->broken)return DL_BROKEN;
 * precedes the per-UE containment hunk, so on a CAPACITY_STOP (or HARD_STOP) account an
 * invalidation changes nothing: no DL_FAILED, no quarantine, no version step.
 * The record is failed later by the watchdog (task_failure()).
 *   K=1, isolation on.  UE2's dedicated fallback is authorized at its due and
 *   never confirmed: the watchdog fails it at its endpoint, and its quarantined
 *   claim plus UE1's installed reservation exceed K -> CAPACITY_STOP (as in
 *   FB-C.K1.iso_on.fallback.watchdog).  50 ms later, before UE1's due, UE1's
 *   context is cleared (nr_ebar_dl_context_clear(), invalidation site 2285).
 *   From UE1's due the timer's issue_route() finds no UE context and invalidates
 *   again (site 971, STALE_MATERIAL), which is also refused.  UE1 stays ARMED until
 *   the watchdog fails it after its start window [due, due+J].
 * The -DNO_CONTAINMENT driver runs it too: the early return precedes the per-UE
 * containment, so the outcome is expected to be the same there.
 * ========================================================================== */
static void fb_f(void)
{
  scn_begin("FB-F.K1.iso_on.armed_ctxclear_on_capacity_stop",
            "K=1 isolation on; UE2 fallback fails at its endpoint -> CAPACITY_STOP; then UE1's ARMED refresh loses its UE context before its due");
  fb_boot("2", "1", true, false);
  FB(cell.cap_k == 1 && cell.cap_c == 2 && cell.isolate_task_failure && cell.isolate_ordinary_overrun && !cell.resume_after_release,
     "configuration: C=2, K=1, both isolation flags on, release-resume off");
  ue_add(0, 11);
  ue_add(1, 22);
  source_du[0] = 77;
  source_du[1] = 78;
  align_to_slot();
  const uint64_t t0 = vclock_ns;
  ebar_dl_id id2, id1;
  if (!fb_arm(1, t0 + 2400 * XMS, 1, &id2)) {
    fb_abort("UE2 refresh prepared (binding exists)");
    return;
  }
  fb_tick_to(t0 + 1000 * XMS);
  if (!fb_arm(0, t0 + 3500 * XMS, 1, &id1)) {
    fb_abort("UE1 refresh prepared (binding exists)");
    return;
  }
  FB(fb_ph(id2) == DL_ARMED && fb_ph(id1) == DL_ARMED, "both refreshes accepted (ARMED)");
  fb_tick_to(t0 + 2400 * XMS);
  const ebar_dl_record *r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_RUNNING && r2->resource_held && !r2->security_confirmed && !r2->opportunity && sc_calls == 1,
     "UE2 committed: dedicated fallback authorized at its due, holding, unconfirmed");
  if (!r2) {
    fb_abort("UE2 record present after its commit");
    return;
  }
  fb_sent_samecell(1);
  const uint64_t endpoint = r2->task.endpoint_deadline;
  const uint64_t t_fail = fb_tick_until_failed(id2, endpoint + 50 * XMS);
  obs_ms("ue2_failed_ms", t_fail, t0);
  r2 = fb_rec(id2);
  FB(r2 && r2->phase == DL_FAILED && r2->holding_quarantined && cell.broken && cell.capacity_stop_only,
     "UE2 FAILED by the watchdog, holding quarantined; account CAPACITY_STOP (quarantined claim + UE1 reservation > K=1)");
  /* UE1's context is cleared while its record is ARMED and the account is stopped */
  fb_tick_to(t_fail + 50 * XMS);
  const ebar_dl_record *r1 = fb_rec(id1);
  if (!r1) {
    fb_abort("UE1 record present before its due");
    return;
  }
  const uint64_t d1 = r1->due;
  FB(r1->phase == DL_ARMED && vclock_ns < d1, "UE1 still ARMED, before its due, when its context is cleared");
  obs_s("account_before_clear", acct());
  obs_ms("ue1_context_cleared_ms_before_its_due", d1, vclock_ns);
  const uint64_t v_before = cell.version;
  const int of_before = log_scan("OBLIGATION_FAILED", "ue=11 ", NULL, NULL, 0);
  const int cc_before = log_scan("CONTEXT_CLEARED", "ue=11 ", NULL, NULL, 0);
  nr_ebar_dl_context_clear(U(0)); /* rrc_gNB_UE_context.c:136; invalidation site 2285 */
  ue_present[0] = false;
  observe();
  char ccode[16] = "none";
  const int cc = log_scan("CONTEXT_CLEARED", "ue=11 ", "code", ccode, sizeof ccode) - cc_before;
  r1 = fb_rec(id1);
  obs_s("context_cleared_code", cc ? ccode : "none");
  obs_s("ue1_phase_after_clear", phn(r1 ? (int)r1->phase : -1));
  obs_u("version_delta_at_clear", cell.version - v_before);
  obs_s("account_after_clear", acct());
  FB(cc == 1 && !strcmp(ccode, "10"),
     "CONTEXT_CLEARED carries ebar_dl_invalidate()'s answer DL_BROKEN (code 10): the account is already stopped");
  FB(r1 && r1->phase == DL_ARMED && !r1->authorized_set && cell.version == v_before && cell.broken && cell.capacity_stop_only,
     "the invalidation changed nothing: UE1 still ARMED, version unchanged, account still CAPACITY_STOP (not HARD_STOP)");
  FB(log_scan("OBLIGATION_FAILED", "ue=11 ", NULL, NULL, 0) == of_before, "no OBLIGATION_FAILED for UE1 at the context clear");
  /* UE1's start window [due, due+J]: the timer's issue_route() finds no UE context (site 971) */
  const int stale_before = log_scan("STALE_MATERIAL", "ue=11 ", NULL, NULL, 0);
  fb_tick_to(d1 + FB_JITTER);
  const int stale = log_scan("STALE_MATERIAL", "ue=11 ", NULL, NULL, 0) - stale_before;
  r1 = fb_rec(id1);
  obs_u("stale_material_lines_in_start_window", (uint64_t)stale);
  obs_s("ue1_phase_at_end_of_start_window", phn(r1 ? (int)r1->phase : -1));
  FB(stale >= 1 && r1 && r1->phase == DL_ARMED && cell.version == v_before,
     "in UE1's start window the timer's STALE_MATERIAL invalidations (site 971) are refused too: UE1 still ARMED at due+J, version unchanged");
  /* the watchdog fails UE1 after its start window closes */
  fb_tick_to(d1 + FB_JITTER + 20 * XMS);
  r1 = fb_rec(id1);
  char c1[64] = "", t1[32] = "", sr[48] = "";
  const int of = log_scan("OBLIGATION_FAILED", "ue=11 ", "condition_at_report", c1, sizeof c1) - of_before;
  log_scan("OBLIGATION_FAILED", "ue=11 ", "t_ns", t1, sizeof t1);
  log_scan("OBLIGATION_FAILED", "ue=11 ", "source_release", sr, sizeof sr);
  obs_s("ue1_failure_condition", c1);
  obs_s("ue1_source_release", sr);
  if (t1[0]) obs_ms("ue1_failed_ms_after_its_due", strtoull(t1, NULL, 10), d1);
  obs_u("version_delta_after_watchdog", cell.version - v_before);
  FB(r1 && r1->phase == DL_FAILED && !r1->authorized_set && !r1->resource_held && !r1->holding_quarantined,
     "the watchdog fails UE1 after its start window (task_failure): FAILED, never authorized, nothing to quarantine");
  FB(of == 1 && !strcmp(c1, "armed_past_due_jitter"),
     "exactly one OBLIGATION_FAILED for UE1, condition armed_past_due_jitter (the watchdog), not armed_invalidated");
  FB(cell.version == v_before + 1, "the version advances once, at the watchdog failure (not at the refused invalidations)");
  FB(!ever_hard && cell.broken && cell.capacity_stop_only, "account CAPACITY_STOP throughout, never HARD_STOP");
  obs_s("ue1_final_phase", phn(r1 ? (int)r1->phase : -1));
  r2 = fb_rec(id2);
  obs_s("ue2_final_phase", phn(r2 ? (int)r2->phase : -1));
  scn_end();
}

int main(int argc, char **argv)
{
  (void)argc;
  (void)argv;
  setvbuf(stdout, NULL, _IOLBF, 0);
  verbose = true; /* stream every EBAR_DL ledger line: stdout is the raw log */
  printf("FB_BUILD %s\n", FB_BUILD);
  fb_a(false);
  fb_a(true);
#ifndef NO_VERSION_CHECK
  /* FB-B: K=2 */
  fb_bc("FB-B.K2.iso_on.fallback.ctxclear", "K=2 isolation on; UE2 dedicated fallback committed, then its UE context is cleared", 2, true, false, true, false);
  fb_bc("FB-B.K2.iso_on.fallback.watchdog", "K=2 isolation on; UE2 dedicated fallback committed, Complete never arrives: watchdog at the endpoint", 2, true, false, false, false);
  fb_bc("FB-B.K2.iso_on.ride.ctxclear", "K=2 isolation on; UE2 consuming F1 handover committed, then its UE context is cleared", 2, true, true, true, false);
  fb_bc("FB-B.K2.iso_on.ride.watchdog", "K=2 isolation on; UE2 consuming F1 handover committed, Complete never arrives: watchdog at the endpoint", 2, true, true, false, false);
  fb_bc("FB-B.K2.iso_off.fallback.ctxclear", "NEGATIVE CONTROL K=2 isolation off; as FB-B fallback ctxclear", 2, false, false, true, false);
  fb_bc("FB-B.K2.iso_off.fallback.watchdog", "NEGATIVE CONTROL K=2 isolation off; as FB-B fallback watchdog", 2, false, false, false, false);
  fb_bc("FB-B.K2.iso_off.ride.ctxclear", "NEGATIVE CONTROL K=2 isolation off; as FB-B ride ctxclear", 2, false, true, true, false);
  fb_bc("FB-B.K2.iso_off.ride.watchdog", "NEGATIVE CONTROL K=2 isolation off; as FB-B ride watchdog", 2, false, true, false, false);
  /* FB-C: K=1 */
  fb_bc("FB-C.K1.iso_on.fallback.ctxclear", "K=1 isolation on; UE2 dedicated fallback committed, then its UE context is cleared", 1, true, false, true, false);
  fb_bc("FB-C.K1.iso_on.fallback.watchdog", "K=1 isolation on; UE2 dedicated fallback committed, Complete never arrives: watchdog at the endpoint", 1, true, false, false, false);
  fb_bc("FB-C.K1.iso_on.ride.ctxclear", "K=1 isolation on; UE2 consuming F1 handover committed, then its UE context is cleared", 1, true, true, true, false);
  fb_bc("FB-C.K1.iso_on.ride.watchdog", "K=1 isolation on; UE2 consuming F1 handover committed, Complete never arrives: watchdog at the endpoint", 1, true, true, false, false);
  /* isolation-off controls at K=1 as well, so every FB-C pass can be classified */
  fb_bc("FB-C.K1.iso_off.fallback.ctxclear", "NEGATIVE CONTROL K=1 isolation off; as FB-C fallback ctxclear", 1, false, false, true, false);
  fb_bc("FB-C.K1.iso_off.fallback.watchdog", "NEGATIVE CONTROL K=1 isolation off; as FB-C fallback watchdog", 1, false, false, false, false);
  fb_bc("FB-C.K1.iso_off.ride.ctxclear", "NEGATIVE CONTROL K=1 isolation off; as FB-C ride ctxclear", 1, false, true, true, false);
  fb_bc("FB-C.K1.iso_off.ride.watchdog", "NEGATIVE CONTROL K=1 isolation off; as FB-C ride watchdog", 1, false, true, false, false);
  /* late admission: UE1's refresh is prepared and installed only after UE2's failure */
  fb_bc("FB-B.K2.iso_on.fallback.watchdog.late_admission", "K=2 isolation on; as FB-B fallback watchdog, but UE1's refresh is prepared and installed 50 ms after UE2's failure", 2, true, false, false, true);
  fb_bc("FB-B.K2.iso_on.ride.ctxclear.late_admission", "K=2 isolation on; as FB-B ride ctxclear, but UE1's refresh is prepared and installed 50 ms after UE2's failure", 2, true, true, true, true);
  fb_bc("FB-B.K2.iso_off.fallback.watchdog.late_admission", "NEGATIVE CONTROL K=2 isolation off; late admission after the failure", 2, false, false, false, true);
  fb_bc("FB-C.K1.iso_on.fallback.watchdog.late_admission", "K=1 isolation on; UE1's refresh prepared and installed 50 ms after UE2's failure", 1, true, false, false, true);
  fb_bc("FB-C.K1.iso_on.ride.ctxclear.late_admission", "K=1 isolation on; UE1's refresh prepared and installed 50 ms after UE2's failure (ride, context cleared)", 1, true, true, true, true);
  /* isolation-off controls for the three late-admission variants */
  fb_bc("FB-B.K2.iso_off.ride.ctxclear.late_admission", "NEGATIVE CONTROL K=2 isolation off; as FB-B ride ctxclear late admission", 2, false, true, true, true);
  fb_bc("FB-C.K1.iso_off.fallback.watchdog.late_admission", "NEGATIVE CONTROL K=1 isolation off; as FB-C fallback watchdog late admission", 1, false, false, false, true);
  fb_bc("FB-C.K1.iso_off.ride.ctxclear.late_admission", "NEGATIVE CONTROL K=1 isolation off; as FB-C ride ctxclear late admission", 1, false, true, true, true);
  /* FB-C2: late attributed release before / inside / after UE1's last authorization time */
  fb_c2("FB-C2.ride.resume_on.rel_due-200ms", "ride unconfirmed; source Release Complete at d1-200 ms; release-resume ON", true, true, -200);
  fb_c2("FB-C2.ride.resume_off.rel_due-200ms", "ride unconfirmed; source Release Complete at d1-200 ms; release-resume OFF", true, false, -200);
  fb_c2("FB-C2.ride.resume_on.rel_due+10ms", "ride unconfirmed; source Release Complete at d1+10 ms (inside UE1's start window); ON", true, true, 10);
  fb_c2("FB-C2.ride.resume_off.rel_due+10ms", "ride unconfirmed; source Release Complete at d1+10 ms; OFF", true, false, 10);
  fb_c2("FB-C2.ride.resume_on.rel_due+25ms", "ride unconfirmed; source Release Complete at d1+25 ms (after UE1's last authorization time d1+20); ON", true, true, 25);
  fb_c2("FB-C2.confirmed.resume_on.rel_due-200ms", "fallback confirmed, retirement late; retirement at d1-200 ms; ON", false, true, -200);
  fb_c2("FB-C2.confirmed.resume_off.rel_due-200ms", "fallback confirmed, retirement late; retirement at d1-200 ms; OFF", false, false, -200);
  fb_c2("FB-C2.confirmed.resume_on.rel_due+10ms", "fallback confirmed, retirement late; retirement at d1+10 ms; ON", false, true, 10);
  fb_c2("FB-C2.confirmed.resume_off.rel_due+10ms", "fallback confirmed, retirement late; retirement at d1+10 ms; OFF", false, false, 10);
  fb_c2("FB-C2.confirmed.resume_on.rel_due+25ms", "fallback confirmed, retirement late; retirement at d1+25 ms; ON", false, true, 25);
  /* FB-D */
  {
    static const int R1[] = {CL_RIDE}, R2[] = {CL_RIDE, CL_RIDE}, R3[] = {CL_RIDE, CL_RIDE, CL_RIDE};
    static const int O1[] = {CL_ORD}, O2[] = {CL_ORD, CL_ORD}, M2[] = {CL_RIDE, CL_ORD};
    fb_d("FB-D.K1.rides.n1", "K=1: one consuming F1 handover whose preparation failed", 1, R1, 1, false);
    fb_d("FB-D.K1.control.n0", "K=1 boundary control: no never-released claim", 1, R1, 0, false);
    fb_d("FB-D.K1.ordinary.n1", "K=1: one ordinary F1 handover whose preparation failed", 1, O1, 1, false);
    fb_d("FB-D.K2.rides.n2", "K=2: two consuming F1 handovers whose preparation failed", 2, R2, 2, false);
    fb_d("FB-D.K2.rides.n1", "K=2 boundary control: one such claim", 2, R2, 1, false);
    fb_d("FB-D.K2.ordinary.n2", "K=2: two ordinary F1 handovers whose preparation failed", 2, O2, 2, false);
    fb_d("FB-D.K2.ordinary.n1", "K=2 boundary control: one such ordinary claim", 2, O2, 1, false);
    fb_d("FB-D.K2.mixed.n2", "K=2: one consuming + one ordinary F1 handover whose preparation failed", 2, M2, 2, false);
    fb_d("FB-D.K2.rides.n2.preinstalled", "K=2: two such rides while another refresh (due t0+1500) is already installed", 2, R2, 2, true);
    fb_d("FB-D.K3.rides.n3", "K=3 (C=3): three consuming F1 handovers whose preparation failed", 3, R3, 3, false);
    fb_d("FB-D.K3.rides.n2", "K=3 boundary control: two such claims", 3, R3, 2, false);
  }
  /* FB-E */
  fb_e();
  /* FB-E2: S10's accumulate-then-retire order */
  fb_e2("FB-E2.accumulate_first.K2", "K=2 C=2 isolation on; 6 refreshes, each fails (late retirement) while the earlier failures still hold; then all retirements", 2, 6);
  fb_e2("FB-E2.accumulate_first.K6", "K=6 C=2 isolation on; the same with K = the host's 6 UE contexts", 6, 6);
  /* FB-F: ebar_dl_invalidate()'s early return on an already stopped account */
  fb_f();
#endif
#ifdef NO_CONTAINMENT
  /* NC1: the context-clear scenarios again, now with the expectations of the
   * code without the per-UE containment (isolation on): the invalidation hard-stops. */
  fb_prefix1 = true;
  fb_bc("NC1.FB-B.K2.iso_on.fallback.ctxclear", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-B fallback ctxclear", 2, true, false, true, false);
  fb_bc("NC1.FB-B.K2.iso_on.ride.ctxclear", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-B ride ctxclear", 2, true, true, true, false);
  fb_bc("NC1.FB-C.K1.iso_on.fallback.ctxclear", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-C fallback ctxclear", 1, true, false, true, false);
  fb_bc("NC1.FB-C.K1.iso_on.ride.ctxclear", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-C ride ctxclear", 1, true, true, true, false);
  fb_bc("NC1.FB-B.K2.iso_on.ride.ctxclear.late_admission", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-B ride ctxclear late admission", 2, true, true, true, true);
  fb_bc("NC1.FB-C.K1.iso_on.ride.ctxclear.late_admission", "NEGATIVE CONTROL per-UE containment removed, isolation ON; as FB-C ride ctxclear late admission", 1, true, true, true, true);
  fb_prefix1 = false;
#endif
  printf("FB_SUMMARY build=%s scenarios=%u checks=%u failures=%u\n", FB_BUILD, fb_scenarios, fb_checks, fb_fails);
  return fb_fails ? 1 : 0;
}
