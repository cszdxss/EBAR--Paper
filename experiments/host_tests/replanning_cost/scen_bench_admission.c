/* Timing of handover admissions through the CU adapter on the release-handling host (host.c, built with -O2 and
 * without sanitizers; '-DSCEN_FILE="scen_bench_admission.c"'), for the adapter with re-planning and for the adapter
 * without it (run_cost.sh removes it with without_rule.patch).
 *   admitted_* : the cell at the compiled bound (32 records, 8 bookings incl. the timed one), C = K = 32;
 *                an ordinary handover request of a UE without a refresh (booked at once), and the ride check of a
 *                UE whose refresh can be taken over (passes at once).  The code these paths execute is the same
 *                with and without re-planning.
 *   refused_*  : the test-bed shape (K = 1, C = 2): no_plan = C's request refused, B cannot be placed;
 *                without re-planning, refused_capacity = C's request refused while B's reservation is in the way;
 *   room_*     : with re-planning only: C's booking with B re-planned (committed, then restored),
 *                and A's ride check that finds a plan for the takeover (decision only).
 * Every sample times one call; the clock is the TSC (RDTSCP + LFENCE) calibrated against the real monotonic clock
 * (the host replaces clock_gettime() by its virtual clock, so the calibration calls the system directly). */
#include "scen_t7.c"
#include "scen_faults.c"
#include "scen_more_faults.c"
#include <sys/syscall.h>
#include <x86intrin.h>
extern long syscall(long number, ...);   /* <unistd.h> collides with a name of the host */

static inline uint64_t tsc(void) { unsigned a; uint64_t t = __rdtscp(&a); _mm_lfence(); return t; }
static uint64_t real_ns(void) { struct timespec t; syscall(SYS_clock_gettime, CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static double npt;
static double calib(void) { const uint64_t n0 = real_ns(), c0 = tsc(); uint64_t n1; do n1 = real_ns(); while (n1 - n0 < 300000000u); return (double)(n1 - n0) / (double)(tsc() - c0); }
static int cmpd(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return x < y ? -1 : x > y; }
static double *S; static unsigned NS;
#define WARM 1000u   /* unrecorded warm-up calls before every timed case (every case here is far below 0.5 ms) */
static void report(const char *name, unsigned n)
{
  qsort(S, n, sizeof(double), cmpd);
  printf("{\"case\":\"%s\",\"records\":%zu,\"bookings\":%zu,\"cap_k\":%" PRIu64 ",\"cap_c\":%" PRIu64 ",\"reps\":%u,\"median_us\":%.3f,\"p99_us\":%.3f,\"max_us\":%.3f,\"min_us\":%.3f}\n",
         name, cell.count, cell.ord_count, cell.cap_k, cell.cap_c, n, S[n / 2] / 1000, S[(size_t)(n * 0.99)] / 1000, S[n - 1] / 1000, S[0] / 1000);
  fflush(stdout);
}
static void setup_world(void)
{
  setenv("OAI_EBAR_R_RELEASE_STATE", "1", 1); boot("samecell-fallback");
}
static void cancel_pending(void) { nr_ebar_dl_ordinary_ho_done(false); }

static int bench_admitted(void)
{
  setenv("OAI_EBAR_DEADLINE_CAP_K", "32", 1);
  setup_world();
  cell.cap_c = 32;   /* the host boots with C = 2; every start in one slot must fit here */
  const int sA = ue_new(5, 0x4601), sC = ue_new(6, 0x4701);
  advance(5 * XMS);
  arm(sA, vclock_ns + 2500 * XMS, 3);
  const uint64_t now = vclock_ns;
  for (unsigned i = 0; cell.count < EBAR_DL_MAX; i++) {      /* other tasks: one per slot from now + 10 s */
    ebar_dl_task k = {.id = {cell.session, 0x9000 + i, 0x9000 + i, 0x900000 + i}, .exposure = now, .release = now,
                      .last_authorize = now + 1000000 * XMS, .endpoint_deadline = now + 1000500 * XMS, .issue_activation_budget = 500 * XMS,
                      .occupancy = 800 * XMS, .jitter = 20 * XMS};
    if (ebar_dl_register(&cell, &k, now) != DL_OK) { printf("register failed\n"); return 1; }
    ebar_dl_entry e[EBAR_DL_MAX]; size_t n = 0;
    for (size_t j = 0; j < cell.count; j++) { const ebar_dl_record *r = &cell.records[j];
      if (r->task.id.operation == k.id.operation) e[n++] = (ebar_dl_entry){k.id.operation, now + 10000 * XMS + i * 450 * XMS};
      else if (r->phase == DL_ARMED || r->phase == DL_RUNNING) e[n++] = (ebar_dl_entry){r->task.id.operation, r->due}; }
    if (ebar_dl_install(&cell, cell.version, e, n, now) != DL_OK) { printf("install failed\n"); return 1; }
  }
  for (unsigned j = 0; j < EBAR_DL_ORD_MAX - 1; j++)
    if (ebar_dl_ordinary_book(&cell, (ebar_dl_id){cell.session, (UINT64_C(1) << 63) | (0x9100 + j), 0x9100 + j, 0x910000 + j}, now, 800 * XMS, NULL) != DL_OK) { printf("book failed\n"); return 1; }
  echo_log = false;
  const unsigned reps = NS;
  binding *bA = for_ue(U(sA));
  for (unsigned w = 0; w < WARM; w++) {
    if (ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a) != EBAR_DL_HO_PASS) { printf("warm-up refused\n"); return 1; }
    cancel_pending();
  }
  for (unsigned i = 0; i < reps; i++) {
    const uint64_t t0 = tsc();
    const ebar_dl_ho_verdict v = ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a);
    const uint64_t t1 = tsc();
    if (v != EBAR_DL_HO_PASS) { printf("admission refused at rep %u\n", i); return 1; }
    cancel_pending();
    S[i] = (double)(t1 - t0) * npt;
  }
  report("admitted_ordinary_request", reps);
  for (unsigned w = 0; w < WARM; w++) if (!ride_possible(bA, U(sA))) { printf("ride check refused\n"); return 1; }
  for (unsigned i = 0; i < reps; i++) {
    const uint64_t t0 = tsc();
    const bool ok = ride_possible(bA, U(sA));
    const uint64_t t1 = tsc();
    if (!ok) { printf("ride check refused\n"); return 1; }
    S[i] = (double)(t1 - t0) * npt;
  }
  report("admitted_ride_check", reps);
  return 0;
}
/* the test-bed shape: B (dedicated refresh) at T + 800 ms or T + 900 ms, D at T + 1720 ms */
static int bench_testbed(bool no_plan)
{
  setup_world();
  const int sA = ue_new(5, 0x4601), sB = ue_new(7, 0x6001), sC = ue_new(6, 0x4701);
  advance(5 * XMS); const uint64_t T = vclock_ns;
  if (!no_plan) arm(sA, T + 2500 * XMS, 3);
  arm(sB, T + (no_plan ? 900 : 800) * XMS, 1);
  if (no_plan) { const int sD = ue_new(7, 0x6002); arm(sD, T + 1720 * XMS, 1); }
  advance((no_plan ? 200 : 100) * XMS);
  echo_log = false;
  const unsigned reps = NS;
  if (no_plan) {
    for (unsigned w = 0; w < WARM; w++)
      if (ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a) != EBAR_DL_HO_REFUSED) { printf("no-plan request admitted\n"); return 1; }
    for (unsigned i = 0; i < reps; i++) {
      const uint64_t v0 = cell.version, t0 = tsc();
      const ebar_dl_ho_verdict v = ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a);
      const uint64_t t1 = tsc();
      if (v != EBAR_DL_HO_REFUSED || cell.version != v0) { printf("no-plan request admitted\n"); return 1; }
      S[i] = (double)(t1 - t0) * npt;
    }
    report("refused_no_plan_ordinary_request", reps);
    return 0;
  }
#ifdef NR_EBAR_ROOM_H
  static ebar_dl_cell saved; saved = cell;
  for (unsigned w = 0; w < WARM; w++) {
    if (ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a) != EBAR_DL_HO_PASS) { printf("re-planning did not admit the request in the warm-up\n"); return 1; }
    cancel_pending(); cell = saved;
  }
  for (unsigned i = 0; i < reps; i++) {
    const uint64_t t0 = tsc();
    const ebar_dl_ho_verdict v = ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a);
    const uint64_t t1 = tsc();
    if (v != EBAR_DL_HO_PASS || R(sB)->due != T + 900 * XMS) { printf("re-planning did not admit the request at rep %u\n", i); return 1; }
    cancel_pending(); cell = saved;
    S[i] = (double)(t1 - t0) * npt;
  }
  report("room_ordinary_request_commit", reps);
  binding *bA = for_ue(U(sA));
  for (unsigned w = 0; w < WARM; w++) if (!ride_possible(bA, U(sA))) { printf("ride check: re-planning found no plan\n"); return 1; }
  for (unsigned i = 0; i < reps; i++) {
    const uint64_t t0 = tsc();
    const bool ok = ride_possible(bA, U(sA));
    const uint64_t t1 = tsc();
    if (!ok) { printf("ride check: re-planning found no plan\n"); return 1; }
    S[i] = (double)(t1 - t0) * npt;
  }
  report("room_ride_check_decision", reps);
#else
  (void)sA; (void)sB;
  for (unsigned w = 0; w < WARM; w++)
    if (ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a) != EBAR_DL_HO_REFUSED) { printf("request admitted without re-planning\n"); return 1; }
  for (unsigned i = 0; i < reps; i++) {
    const uint64_t v0 = cell.version, t0 = tsc();
    const ebar_dl_ho_verdict v = ordinary_ho_request_route(&g_rrc, U(sC)->rrc_ue_id, rrc_get_pcell_for_ue(&g_rrc, U(sC)), &cell_a);
    const uint64_t t1 = tsc();
    if (v != EBAR_DL_HO_REFUSED || cell.version != v0) { printf("request admitted without re-planning\n"); return 1; }
    S[i] = (double)(t1 - t0) * npt;
  }
  report("refused_capacity_ordinary_request", reps);
#endif
  return 0;
}
static int run_scenario(const char *name)
{
  NS = getenv("BENCH_REPS") ? (unsigned)atoi(getenv("BENCH_REPS")) : 20000;
  S = malloc(sizeof(double) * NS);
  npt = calib();
  if (!strcmp(name, "admitted")) return bench_admitted();
  if (!strcmp(name, "testbed")) return bench_testbed(false);
  if (!strcmp(name, "no_plan")) return bench_testbed(true);
  printf("unknown scenario %s\n", name); return 2;
}
