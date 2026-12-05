/* The finite-record order on the production core of the tree.
 *
 * 32 accepted refreshes fail and keep their holdings; then all their late retirements arrive.  Physical
 * occupancy becomes zero, but the retained FAILED records fill the task table: a new activation is refused
 * while an unrelated ordinary handover is still admitted.
 *
 * FB-E (directed_tests.c) runs an interleaved sequence through the adapter
 * (fail -> retire -> clear the context, 32 times).  The accumulate-first order
 * needs every failure to keep its holding until all 32 have failed, i.e. 32
 * unresolved holdings at once, and 32 live UE contexts; the adapter
 * test host has 6 (NUE).  This driver therefore calls the core API directly, with
 * the adapter's parameters:
 *   ebar_dl_init(slot 450 ms, guard 10 ms, C=2, K, bg=0)   nr_ebar_dl_initialize()
 *   isolate_task_failure = isolate_ordinary_overrun = true  (both env flags "1")
 *   task: exposure = release = t, last_authorize = t+2600 ms, endpoint = t+3100 ms,
 *         budget 500 ms, occupancy (holding) 800 ms, jitter 20 ms  (DL_PROFILE_*)
 *   ordinary envelope 800 ms                               (EBAR_ORD_ENVELOPE)
 * Each refresh: register, install (due t+400 ms), authorize at due (dedicated),
 * confirm at due+50 ms, no release -> watchdog at reserved_end: FAILED,
 * holding quarantined.  The next refresh is registered 50 ms later.  After the
 * loop every late release is delivered (ebar_dl_release), then a new
 * registration and an unrelated ordinary booking are attempted.
 *
 * Runs K = 2, 31 and 32 (32 = EBAR_DL_MAX, the largest K the adapter's
 * dl_cap_from_env() accepts).  No production source is modified.
 *
 * Guard and reporting:
 *   - the record read back after the key confirmation (ebar_dl_query()) is
 *     checked before its reserved_end is used; a missing record records a
 *     FAIL check and ends the scenario (core_abort), as fb_abort() does in
 *     directed_tests.c;
 *   - refreshes_tried (installed or refused) is reported next to the target,
 *     and the record table is reported by phase, so the K=31 check says what
 *     fills the table (31 FAILED + the UNARMED record of the refused
 *     installation).
 *
 * Output (run.sh reads the summary line):
 *   CORESCENARIO_BEGIN <id> | <description>
 *   CORECHECK <id> PASS|FAIL <text>
 *   COREOBS <id> <key>=<value>
 *   CORESCENARIO_END <id> checks=<n> failures=<m>
 *   CORE_SUMMARY scenarios=<n> checks=<n> failures=<m>
 */
#include "nr_ebar_deadline.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#define MS UINT64_C(1000000)
static unsigned n_checks, n_fails, n_scen, sc_checks, sc_fails;
static const char *cur = "";
static ebar_dl_cell cell;

static void CK(bool ok, const char *what)
{
  n_checks++;
  sc_checks++;
  if (!ok) {
    n_fails++;
    sc_fails++;
  }
  printf("CORECHECK %s %s %s\n", cur, ok ? "PASS" : "FAIL", what);
}
static const char *rcname(ebar_dl_result r)
{
  static const char *n[] = {"DL_OK", "DL_DUPLICATE", "DL_BAD_ID", "DL_BAD_TIME", "DL_BAD_VERSION", "DL_CAPACITY",
                            "DL_BAD_PLAN", "DL_FROZEN", "DL_BUSY", "DL_NOT_DUE", "DL_BROKEN"};
  return ((unsigned)r < sizeof n / sizeof n[0]) ? n[r] : "?";
}
static const char *acct(void)
{
  if (!cell.broken) return "OPEN";
  return cell.capacity_stop_only ? "CAPACITY_STOP" : "HARD_STOP";
}
static unsigned holders(void)
{
  unsigned h = 0;
  for (size_t i = 0; i < cell.count; i++)
    if (cell.records[i].resource_held && !cell.records[i].resource_released) h++;
  return h;
}
/* Records by phase: n[0..4] = UNARMED, ARMED, RUNNING, DONE, FAILED. */
static void phase_counts(unsigned n[5])
{
  memset(n, 0, 5 * sizeof n[0]);
  for (size_t i = 0; i < cell.count; i++)
    if ((unsigned)cell.records[i].phase < 5) n[cell.records[i].phase]++;
}
/* A record the rest of the scenario needs is missing: record a FAIL check and
 * end the scenario instead of dereferencing NULL (as fb_abort() does in
 * directed_tests.c). */
static void core_abort(const char *what)
{
  char msg[256];
  snprintf(msg, sizeof msg, "precondition missing, scenario ended early: %s", what);
  CK(false, msg);
  printf("COREOBS %s scenario_ended_early=%s\n", cur, what);
  printf("CORESCENARIO_END %s checks=%u failures=%u\n", cur, sc_checks, sc_fails);
}

static void run(unsigned K, unsigned target)
{
  static char id[64];
  snprintf(id, sizeof id, "CORE-S10.K%u", K);
  cur = id;
  n_scen++;
  sc_checks = sc_fails = 0;
  printf("CORESCENARIO_BEGIN %s | K=%u C=2, isolation on; %u refreshes fail and keep their holdings, then all late releases\n",
         id, K, target);
  uint64_t now = 1000 * MS;
  memset(&cell, 0, sizeof cell);
  ebar_dl_result rc = ebar_dl_init(&cell, 1, 450 * MS, 10 * MS, now, 2, K, 0);
  CK(rc == DL_OK, "ebar_dl_init(slot 450 ms, guard 10 ms, C=2, K, bg=0), as nr_ebar_dl_initialize()");
  if (rc != DL_OK) {
    printf("CORESCENARIO_END %s checks=%u failures=%u\n", id, sc_checks, sc_fails);
    return;
  }
  cell.isolate_task_failure = true;
  cell.isolate_ordinary_overrun = true;
  cell.resume_after_release = false;
  ebar_dl_id ids[EBAR_DL_MAX];
  unsigned acc = 0;
  int stop_at = -1;
  const char *stop_stage = "none";
  ebar_dl_result stop_rc = DL_OK;
  bool ever_broken = false;
  for (unsigned n = 0; n < target; n++) {
    const ebar_dl_task t = {.id = {1, 100 + n, 1000 + n, 1 + n},
                            .exposure = now, .release = now,
                            .last_authorize = now + 2600 * MS, .endpoint_deadline = now + 3100 * MS,
                            .issue_activation_budget = 500 * MS, .occupancy = 800 * MS, .jitter = 20 * MS};
    rc = ebar_dl_register(&cell, &t, now);
    if (rc != DL_OK) {
      stop_at = (int)n, stop_stage = "register", stop_rc = rc;
      break;
    }
    const ebar_dl_entry e = {t.id.operation, now + 400 * MS};
    rc = ebar_dl_install(&cell, cell.version, &e, 1, now);
    if (rc != DL_OK) {
      stop_at = (int)n, stop_stage = "install", stop_rc = rc;
      break;
    }
    rc = ebar_dl_authorize(&cell, t.id, false, e.due);
    if (rc != DL_OK) {
      stop_at = (int)n, stop_stage = "authorize", stop_rc = rc;
      break;
    }
    rc = ebar_dl_confirm(&cell, t.id, e.due + 50 * MS);
    if (rc != DL_OK) {
      stop_at = (int)n, stop_stage = "confirm", stop_rc = rc;
      break;
    }
    const ebar_dl_record *r = ebar_dl_query(&cell, t.id);
    if (!r) { /* guarded like directed_tests.c */
      core_abort("record present after its key confirmation (ebar_dl_query returned NULL)");
      return;
    }
    const uint64_t end = r->reserved_end;
    (void)ebar_dl_watchdog(&cell, end);
    ever_broken |= cell.broken;
    r = ebar_dl_query(&cell, t.id);
    if (!(r && r->phase == DL_FAILED && r->holding_quarantined && r->resource_held && !r->resource_released)) {
      stop_at = (int)n, stop_stage = "watchdog_not_failed_quarantined", stop_rc = DL_OK;
      break;
    }
    ids[acc++] = t.id;
    now = end + 50 * MS;
  }
  const unsigned h_acc = holders();
  /* refreshes tried = installed-and-executed ones plus the one refused (if any) */
  const unsigned tried = stop_at < 0 ? target : (unsigned)stop_at + 1;
  printf("COREOBS %s target_refreshes=%u\n", id, target);
  printf("COREOBS %s refreshes_tried=%u\n", id, tried);
  printf("COREOBS %s accumulated_failed_quarantined=%u\n", id, acc);
  printf("COREOBS %s stop_index=%d\n", id, stop_at);
  printf("COREOBS %s stop_stage=%s\n", id, stop_stage);
  printf("COREOBS %s stop_code=%d\n", id, (int)stop_rc);
  printf("COREOBS %s stop_code_name=%s\n", id, rcname(stop_rc));
  printf("COREOBS %s holders_after_accumulation=%u\n", id, h_acc);
  printf("COREOBS %s account_after_accumulation=%s\n", id, acct());
  CK(!ever_broken && !cell.broken, "account never stopped while the failures accumulated");
  CK(h_acc == acc, "every accumulated failure still holds (quarantined)");
  if (K >= target) {
    CK(acc == target && stop_at < 0, "K >= refreshes: all refreshes installed, executed and failed while the earlier failures held");
  } else {
    CK(acc == K, "exactly K failures can accumulate (each quarantined holding is an unbounded claim)");
    CK(stop_at == (int)K && !strcmp(stop_stage, "install") && stop_rc == DL_CAPACITY,
       "the (K+1)-th refresh is refused at installation with DL_CAPACITY");
  }
  /* consume every late release */
  unsigned settled = 0, late = 0;
  for (unsigned i = 0; i < acc; i++) {
    now += 10 * MS;
    rc = ebar_dl_release(&cell, ids[i], now);
    if (rc == DL_BAD_TIME) late++;
    const ebar_dl_record *r = ebar_dl_query(&cell, ids[i]);
    if (r && r->phase == DL_FAILED && r->resource_released && !r->resource_held) settled++;
  }
  unsigned pc[5];
  phase_counts(pc);
  const unsigned failed_records = pc[DL_FAILED];
  printf("COREOBS %s settled=%u\n", id, settled);
  printf("COREOBS %s late_release_answers=%u\n", id, late);
  printf("COREOBS %s records_retained=%zu\n", id, cell.count);
  printf("COREOBS %s failed_records=%u\n", id, failed_records);
  printf("COREOBS %s records_by_phase=UNARMED:%u,ARMED:%u,RUNNING:%u,DONE:%u,FAILED:%u\n", id, pc[DL_UNARMED], pc[DL_ARMED],
         pc[DL_RUNNING], pc[DL_DONE], pc[DL_FAILED]);
  printf("COREOBS %s inflight_after_releases=%" PRIu64 "\n", id, ebar_dl_inflight(&cell, now));
  printf("COREOBS %s account_after_releases=%s\n", id, acct());
  CK(settled == acc && late == acc, "each late release is booked (answer DL_BAD_TIME = late) and settles its own holding; the task stays FAILED");
  CK(holders() == 0 && ebar_dl_inflight(&cell, now) == 0, "physical occupancy and claims are zero after the releases");
  CK(!cell.broken, "account OPEN after the releases");
  /* a new activation */
  now += 10 * MS;
  const ebar_dl_task nt = {.id = {1, 100 + target, 1000 + target, 1 + target},
                           .exposure = now, .release = now,
                           .last_authorize = now + 2600 * MS, .endpoint_deadline = now + 3100 * MS,
                           .issue_activation_budget = 500 * MS, .occupancy = 800 * MS, .jitter = 20 * MS};
  const size_t count_before = cell.count;
  rc = ebar_dl_register(&cell, &nt, now);
  printf("COREOBS %s new_registration_code=%d\n", id, (int)rc);
  printf("COREOBS %s new_registration_code_name=%s\n", id, rcname(rc));
  /* the label says what fills the table.  A refresh
   * refused at installation stays registered (UNARMED), so at K<32 the table
   * holds the K FAILED records plus that one UNARMED record. */
  const unsigned others = (unsigned)count_before - failed_records;
  const unsigned exp_unarmed = (stop_at >= 0 && !strcmp(stop_stage, "install")) ? 1u : 0u;
  char lbl[320];
  if (count_before == EBAR_DL_MAX) {
    if (others == 0)
      snprintf(lbl, sizeof lbl,
               "record table full (%u FAILED): a new activation is refused at registration with DL_CAPACITY", failed_records);
    else
      snprintf(lbl, sizeof lbl,
               "record table full (%u FAILED + %u UNARMED: the registered refresh whose installation was refused): "
               "a new activation is refused at registration with DL_CAPACITY",
               failed_records, pc[DL_UNARMED]);
    CK(rc == DL_CAPACITY && cell.count == EBAR_DL_MAX && failed_records == acc && others == pc[DL_UNARMED]
           && pc[DL_UNARMED] == exp_unarmed,
       lbl);
  } else {
    snprintf(lbl, sizeof lbl,
             "record table has room (%zu of %d used: %u FAILED + %u UNARMED): a new activation can still register",
             count_before, EBAR_DL_MAX, failed_records, pc[DL_UNARMED]);
    CK(rc == DL_OK && failed_records == acc && others == pc[DL_UNARMED] && pc[DL_UNARMED] == exp_unarmed, lbl);
  }
  /* an unrelated ordinary booking */
  now += 10 * MS;
  const ebar_dl_id oid = {1, 900, 9000, 900};
  uint64_t nf = 0;
  rc = ebar_dl_ordinary_book(&cell, oid, now, 800 * MS, &nf);
  printf("COREOBS %s ordinary_book_code=%d\n", id, (int)rc);
  CK(rc == DL_OK, "an unrelated ordinary booking is admitted");
  rc = ebar_dl_ordinary_release(&cell, oid, now + 200 * MS);
  printf("COREOBS %s ordinary_release_code=%d\n", id, (int)rc);
  CK(rc == DL_OK && !cell.broken, "and it is retired by its own release; account OPEN");
  printf("CORESCENARIO_END %s checks=%u failures=%u\n", id, sc_checks, sc_fails);
}

int main(void)
{
  setvbuf(stdout, NULL, _IOLBF, 0);
  printf("CORE_BUILD core_accumulate_first EBAR_DL_MAX=%d\n", EBAR_DL_MAX);
  run(2, EBAR_DL_MAX);
  run(31, EBAR_DL_MAX);
  run(32, EBAR_DL_MAX);
  printf("CORE_SUMMARY scenarios=%u checks=%u failures=%u\n", n_scen, n_checks, n_fails);
  return n_fails ? 1 : 0;
}
