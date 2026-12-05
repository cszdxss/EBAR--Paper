/* Production-function witness: the main installation path of nr_ebar_dl_message
 * can overwrite a commit-time watchdog result.
 *
 * nr_ebar_dl_message computes the installation on a copy of the account at `started`,
 * runs ebar_dl_watchdog on the live account at `commit`, then replaces the live account
 * with the copy (`cell=candidate`).  If another record crosses its holding end between
 * the two instants, the watchdog's FAILED/quarantine is discarded, the new reservation has
 * been admitted against a finite claim, and the next watchdog tick fail-stops the account.
 *
 * The adapter test host of the tree is #included verbatim (main renamed). Its virtual
 * clock is given one fixture addition by the build script: a one-shot jump applied after
 * the next clock read, so that `commit` is read 2 ms after `started` (inside the guard).
 * Three cases:
 *   STALE    : unmodified adapter order, record crosses its end inside the window
 *   CONTROL  : same instants, but the watchdog runs before the installation
 *   (the second variant compiles the same driver against the adapter with the version check)
 */
#define main prior_adapter_main
#include "test_nr_ebar_deadline_oai.c"
#undef main
#define WMS 1000000ULL

static const char *phase_name(int p)
{
  static const char *n[] = {"UNARMED", "ARMED", "RUNNING", "DONE", "FAILED"};
  return (p >= 0 && p <= 4) ? n[p] : "?";
}

/* arm() of the host, but with the clock jump armed only for the installation command */
static uint64_t arm_with_jump(int i, uint64_t due_abs, uint32_t local_bits, uint64_t jump)
{
  ps_ready(i);
  cmd(0, U(i)->rrc_ue_id, 0, 0, 0, 0);
  uint64_t op = for_ue(U(i))->id.operation;
  iw_jump_ns = jump;
  cmd(1, U(i)->rrc_ue_id, op, due_abs, local_bits, cell.version);
  iw_jump_ns = 0;
  return op;
}

static int scenario(int watchdog_first)
{
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE", "1", 1);
  setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN", "1", 1);
  vclock_ns = 900 * WMS;
  boot("2", "1", "0");                                  /* C=2, K=1 */
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc = 0;
  ue_add(0, 11); ue_add(1, 22); source_du[1] = 78;
  const uint64_t o = vclock_ns;
  arm(0, o + 500 * WMS, 1);                             /* UE1's fallback */
  advance(500 * WMS); nr_ebar_dl_timer(7);              /* authorized: holding [o+500, end) */
  const ebar_dl_record *r0 = ebar_dl_query(&cell, for_ue(U(0))->id);
  if (!r0 || r0->phase != DL_RUNNING) { printf("SETUP_FAILED ue1_phase=%s\n", r0 ? phase_name(r0->phase) : "none"); return 2; }
  const uint64_t end = r0->reserved_end;
  const uint64_t due2 = end + 100 * WMS;                /* UE2's reservation starts after UE1's finite claim */
  vclock_ns = end - 1 * WMS;                            /* no release evidence for UE1: an overrun */
  nr_ebar_dl_timer(7);                                  /* still before the end: nothing fails */
  const uint64_t version_before = cell.version;
  if (watchdog_first) {
    advance(2 * WMS);                                   /* commit instant, watchdog first */
    nr_ebar_dl_timer(7);
    arm_with_jump(1, due2, 1, 0);
  } else {
    arm_with_jump(1, due2, 1, 2 * WMS);                 /* started = end-1 ms, commit = end+1 ms */
  }
  const uint64_t after_install = vclock_ns;
  r0 = ebar_dl_query(&cell, for_ue(U(0))->id);
  const ebar_dl_record *r1 = ebar_dl_query(&cell, for_ue(U(1))->id);
  const int ue1_stale_running = r0 && r0->phase == DL_RUNNING && after_install >= end;
  const int ue2_armed = r1 && r1->phase == DL_ARMED;
  const int broken_after_install = cell.broken;
  advance(5 * WMS); nr_ebar_dl_timer(7);                /* next watchdog tick */
  r0 = ebar_dl_query(&cell, for_ue(U(0))->id);
  r1 = ebar_dl_query(&cell, for_ue(U(1))->id);
  printf("CASE %s ue1_phase_after_install=%s ue1_stale_running=%d ue2_armed=%d broken_after_install=%d "
         "after_next_tick: broken=%d capacity_stop_only=%d ue1_phase=%s ue1_quarantined=%d ue2_phase=%s version_delta=%llu\n",
         watchdog_first ? "CONTROL_watchdog_first" : "STALE_window",
         ue1_stale_running ? "RUNNING" : "not_running", ue1_stale_running, ue2_armed, broken_after_install,
         cell.broken, cell.capacity_stop_only, r0 ? phase_name(r0->phase) : "none",
         r0 ? r0->holding_quarantined : 0, r1 ? phase_name(r1->phase) : "none",
         (unsigned long long)(cell.version - version_before));
  return 0;
}

int main(void)
{
  verbose = false;
  int rc = scenario(0);
  rc |= scenario(1);
#ifdef IW_FIX
  printf("BUILD with_version_check\n");
#else
  printf("BUILD without_version_check\n");
#endif
  return rc;
}
