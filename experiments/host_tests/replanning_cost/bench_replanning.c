/* bench_replanning.c: cost of one handover admission that re-plans reservations of other UEs
 * (ebar_room_admit, commit = true) on the account core at the compiled bound (EBAR_DL_MAX = 32 records,
 * EBAR_DL_ORD_MAX = 8 bookings), adapter profile: slot 450 ms, guard 10 ms, jitter 20 ms, occupancy 800 ms,
 * last_authorize = exposure + 2600 ms, envelope 800 ms; module parameters as in the CU.
 *
 * Every timed call starts from the same cell (copied from a template outside the timed interval) and its
 * outcome is checked, so no timing comes from a different path.  Single thread, pinned by the caller.
 * Samples: RDTSCP + LFENCE, converted with a factor calibrated against CLOCK_MONOTONIC (as scalability/bench.c).
 * Output: one JSON object per case on stdout.
 *   bench_replanning [--reps N] [--search N] [--seed S]
 */
#define _GNU_SOURCE
#include "nr_ebar_room.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <x86intrin.h>

#define MS UINT64_C(1000000)
#define TAG (UINT64_C(1) << 63)
static const ebar_room_params PRM = {.step = 100 * MS, .margin = 800 * MS, .envelope = 800 * MS, .min_after_exposure = 40 * MS, .ord_ctx_tag = TAG};

static inline uint64_t tnow(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return (uint64_t)t.tv_sec * 1000000000u + (uint64_t)t.tv_nsec; }
static inline uint64_t ticks(void) { unsigned aux; uint64_t t = __rdtscp(&aux); _mm_lfence(); return t; }
static double ns_per_tick = 1.0;
static double calibrate(uint64_t w) { const uint64_t n0 = tnow(), c0 = ticks(); uint64_t n1; do n1 = tnow(); while (n1 - n0 < w); return (double)(n1 - n0) / (double)(ticks() - c0); }

static uint64_t rng = 88172645463325252u;
static uint64_t rnd(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
static uint64_t rin(uint64_t lo, uint64_t hi) { return hi <= lo ? lo : lo + rnd() % (hi - lo + 1); }

static ebar_dl_id rid(uint64_t ctx, uint64_t op) { return (ebar_dl_id){1, ctx, 1000 + op, op}; }

typedef struct {
  const char *name;
  ebar_dl_cell cell;           /* the cell right after the production call refused P (same now) */
  ebar_room_proc proc; ebar_dl_id p; uint64_t uctx, now;
  ebar_room_report rep; ebar_dl_result rc;
} bcase;

/* registers a task (exposure t) and installs the pending family with it at `due`; false if refused */
static bool add_task(ebar_dl_cell *c, uint64_t ctx, uint64_t op, uint64_t t, uint64_t due, uint64_t now)
{
  ebar_dl_cell cp = *c;
  ebar_dl_task k = {.id = rid(ctx, op), .exposure = t, .release = t, .last_authorize = t + 2600 * MS,
                    .endpoint_deadline = t + 3100 * MS, .issue_activation_budget = 500 * MS, .occupancy = 800 * MS, .jitter = 20 * MS};
  if (ebar_dl_register(&cp, &k, now) != DL_OK) return false;
  ebar_dl_entry e[EBAR_DL_MAX]; size_t n = 0;
  for (size_t j = 0; j < cp.count; j++) {
    const ebar_dl_record *r = &cp.records[j];
    if (r->task.id.operation == op) e[n++] = (ebar_dl_entry){op, due};
    else if (r->phase == DL_ARMED || r->phase == DL_RUNNING) e[n++] = (ebar_dl_entry){r->task.id.operation, r->due};
  }
  if (ebar_dl_install(&cp, cp.version, e, n, now) != DL_OK) return false;
  *c = cp; return true;
}
static ebar_dl_result refuse(ebar_dl_cell *c, ebar_room_proc proc, ebar_dl_id p, uint64_t now)
{ return proc == EBAR_ROOM_TAKEOVER ? ebar_dl_authorize(c, p, true, now) : ebar_dl_ordinary_book(c, p, now, 800 * MS, NULL); }

static bool finish(bcase *b)
{
  b->rc = refuse(&b->cell, b->proc, b->p, b->now);
  if (b->rc != DL_CAPACITY) return false;
  ebar_dl_cell cp = b->cell;
  return ebar_room_admit(&cp, b->proc, b->p, b->uctx, b->now, b->rc, &PRM, false, NULL, &b->rep), true;
}

static int cmpd(const void *a, const void *b) { double x = *(const double *)a, y = *(const double *)b; return x < y ? -1 : x > y; }
static void timeit(bcase *b, unsigned reps)
{
  static ebar_dl_cell work;
  ebar_room_report rep;
  /* warm-up, not recorded: 1,000 calls, or 3 for a call longer than 0.5 ms, which then gets as many timed calls
   * as fit in 2 s (at least 21) */
  uint64_t est = UINT64_MAX;
  for (int k = 0; k < 3; k++) { work = b->cell; const uint64_t t0 = ticks(); ebar_room_admit(&work, b->proc, b->p, b->uctx, b->now, DL_CAPACITY, &PRM, true, NULL, &rep); const uint64_t t1 = ticks(); if (t1 - t0 < est) est = t1 - t0; }
  const double est_ns = (double)est * ns_per_tick;
  if (est_ns > 500000.0) { const double r = 2e9 / est_ns; reps = r < 21 ? 21 : (unsigned)r; }
  else for (int k = 0; k < 997; k++) { work = b->cell; ebar_room_admit(&work, b->proc, b->p, b->uctx, b->now, DL_CAPACITY, &PRM, true, NULL, &rep); }
  double *s = malloc(sizeof(double) * reps);
  for (unsigned i = 0; i < reps; i++) {
    work = b->cell;
    const uint64_t t0 = ticks();
    const ebar_dl_result rc = ebar_room_admit(&work, b->proc, b->p, b->uctx, b->now, DL_CAPACITY, &PRM, true, NULL, &rep);
    const uint64_t t1 = ticks();
    if ((rc == DL_OK) != (b->rep.outcome == EBAR_ROOM_ADMITTED) || rep.tries != b->rep.tries) { fprintf(stderr, "FATAL %s: outcome changed\n", b->name); exit(2); }
    s[i] = (double)(t1 - t0) * ns_per_tick;
  }
  qsort(s, reps, sizeof(double), cmpd);
  size_t others = 0, armed = 0, live = 0;
  for (size_t j = 0; j < b->cell.count; j++) armed += b->cell.records[j].phase == DL_ARMED;
  for (size_t j = 0; j < b->cell.ord_count; j++) live += b->cell.ords[j].state == DL_ORD_BOOKED;
  others = b->rep.candidates_considered;
  printf("{\"case\":\"%s\",\"proc\":\"%s\",\"records\":%zu,\"armed\":%zu,\"bookings_live\":%zu,\"cap_k\":%" PRIu64 ",\"cap_c\":%" PRIu64
         ",\"others\":%zu,\"set_size\":%zu,\"moves\":%zu,\"tries\":%zu,\"outcome\":\"%s\",\"reps\":%u,"
         "\"median_us\":%.2f,\"p99_us\":%.2f,\"max_us\":%.2f,\"min_us\":%.2f}\n",
         b->name, b->proc == EBAR_ROOM_TAKEOVER ? "takeover" : "booking", b->cell.count, armed, live, b->cell.cap_k, b->cell.cap_c,
         others, b->rep.set_size, b->rep.nmoves, b->rep.tries, ebar_room_outcome_name(b->rep.outcome), reps,
         s[reps / 2] / 1000, s[(size_t)(reps * 0.99)] / 1000, s[reps - 1] / 1000, s[0] / 1000);
  fflush(stdout);
  free(s);
}

static void init(ebar_dl_cell *c, uint64_t cap_c, uint64_t cap_k)
{ memset(c, 0, sizeof *c); if (ebar_dl_init(c, 1, 450 * MS, 10 * MS, 0, cap_c, cap_k, 0) != DL_OK) { fprintf(stderr, "init\n"); exit(2); } }

/* the test-bed shapes: K = 1, C = 2, T = 10 s */
static bool testbed(bcase *b, int kind)
{
  const uint64_t T = 10000 * MS; memset(b, 0, sizeof *b); init(&b->cell, 2, 1);
  switch (kind) {
  case 0: b->name = "testbed_booking_1task_2ue";   /* C (no refresh) asks; B's refresh moves */
    add_task(&b->cell, 2, 2, T, T + 800 * MS, T); b->proc = EBAR_ROOM_BOOKING; b->p = rid(TAG | 3, 50); b->uctx = 0; break;
  case 1: b->name = "testbed_takeover_2tasks_2ue"; /* A takes over its refresh; B's moves */
    add_task(&b->cell, 1, 1, T, T + 2500 * MS, T); add_task(&b->cell, 2, 2, T, T + 800 * MS, T);
    b->proc = EBAR_ROOM_TAKEOVER; b->p = rid(1, 1); b->uctx = 1; break;
  case 2: b->name = "testbed_movefirst_2tasks_2ue"; /* A moves first; B's moves */
    add_task(&b->cell, 1, 1, T, T + 2500 * MS, T); add_task(&b->cell, 2, 2, T, T + 800 * MS, T);
    b->proc = EBAR_ROOM_BOOKING; b->p = rid(TAG | 1, 50); b->uctx = 1; break;
  case 3: b->name = "testbed_no_plan_2tasks_3ue";   /* B cannot be placed (D behind it): refused after the search */
    add_task(&b->cell, 2, 2, T, T + 900 * MS, T); add_task(&b->cell, 4, 4, T, T + 1720 * MS, T);
    b->proc = EBAR_ROOM_BOOKING; b->p = rid(TAG | 3, 50); b->uctx = 0; b->now = T + 200 * MS; return finish(b);
  }
  b->now = T + 100 * MS;
  return finish(b);
}

/* a random cell at the compiled bound: 32 records (31 of other UEs for a booking; the requester's own + 31 for a
 * takeover) and 8 bookings, all accepted by the production calls; P refused with DL_CAPACITY */
static bool random_bound(bcase *b, uint64_t K, uint64_t C, bool takeover, unsigned live_target)
{
  memset(b, 0, sizeof *b); init(&b->cell, C, K);
  const uint64_t now = 100000 * MS;
  b->now = now;
  /* bookings: retired tombstones first, then live ones started within the last 790 ms */
  unsigned nb = 0, op = 100;
  for (unsigned j = 0; j < EBAR_DL_ORD_MAX - live_target; j++, nb++) {
    const uint64_t s = now - 5000 * MS + j * MS;
    if (ebar_dl_ordinary_book(&b->cell, rid(TAG | (200 + j), op++), s, 800 * MS, NULL) != DL_OK) return false;
    if (ebar_dl_ordinary_release(&b->cell, rid(TAG | (200 + j), op - 1), s + 100 * MS) != DL_OK) return false;
  }
  for (unsigned j = 0; j < live_target; j++, nb++) {
    const uint64_t s = now - rin(1, 790) * MS;
    if (ebar_dl_ordinary_book(&b->cell, rid(TAG | (300 + j), op++), s < b->cell.last_clock ? b->cell.last_clock : s, 800 * MS, NULL) != DL_OK) return false;
  }
  if (b->cell.last_clock > now) return false;
  unsigned tasks = 0, attempts = 0;
  if (takeover) {
    const uint64_t t = now - rin(0, 2000) * MS;
    if (!add_task(&b->cell, 1, 1, t < b->cell.last_clock ? b->cell.last_clock : t, now + rin(50, 500) * MS, now)) return false;
    tasks = 1;
  }
  while (tasks < EBAR_DL_MAX && attempts < 1500) {
    attempts++;
    uint64_t t = now - rin(0, 2400) * MS; if (t < b->cell.last_clock) t = b->cell.last_clock;
    const uint64_t lo = now + 11 * MS > t ? now + 11 * MS : t, hi = t + 2580 * MS;
    if (hi <= lo) continue;
    const uint64_t due = rin(lo / MS, hi / MS) * MS;
    if (add_task(&b->cell, 10 + tasks, 10 + tasks, t, due, now)) tasks++;
  }
  if (tasks < EBAR_DL_MAX) return false;
  b->proc = takeover ? EBAR_ROOM_TAKEOVER : EBAR_ROOM_BOOKING;
  b->p = takeover ? rid(1, 1) : rid(TAG | 9, op++);
  b->uctx = takeover ? 1 : 0;
  return finish(b);
}

int main(int argc, char **argv)
{
  unsigned reps = 20000, search = 20000;
  for (int i = 1; i < argc; i++) {
    if (!strcmp(argv[i], "--reps") && i + 1 < argc) reps = (unsigned)atoi(argv[++i]);
    else if (!strcmp(argv[i], "--search") && i + 1 < argc) search = (unsigned)atoi(argv[++i]);
    else if (!strcmp(argv[i], "--seed") && i + 1 < argc) rng = strtoull(argv[++i], NULL, 10) | 1;
  }
  ns_per_tick = calibrate(300 * MS);
  printf("{\"bound_records\":%d,\"bound_bookings\":%d,\"cell_bytes\":%zu,\"ns_per_tick_start\":%.6f}\n", EBAR_DL_MAX, EBAR_DL_ORD_MAX, sizeof(ebar_dl_cell), ns_per_tick);
  bcase b;
  for (int k = 0; k < 4; k++) { if (!testbed(&b, k)) { fprintf(stderr, "testbed case %d not refused for capacity\n", k); return 2; } timeit(&b, reps); }
  /* random cells at the bound: the first admitted case with one move (typical), and the admitted and the refused
   * case with the most trials (worst found) */
  static bcase typ[2], worst_adm[2], worst_ref[2]; bool have_typ[2] = {0}, have_adm[2] = {0}, have_ref[2] = {0};
  unsigned found = 0, refused_cap = 0; size_t max_set = 0;
  const uint64_t Ks[] = {10, 12, 16, 24, 32};
  for (unsigned i = 0; i < search; i++) {
    const uint64_t K = Ks[rnd() % 5], C = K + rnd() % (33 - K);
    const bool tk = rnd() & 1;
    const unsigned live = (unsigned)(rnd() % 9);
    if (!random_bound(&b, K, C, tk, live > EBAR_DL_ORD_MAX ? EBAR_DL_ORD_MAX : live)) continue;
    refused_cap++;
    if (b.rep.candidates_considered == 0) continue;
    found++;
    if (b.rep.set_size > max_set) max_set = b.rep.set_size;
    const int x = tk ? 1 : 0;
    if (b.rep.outcome == EBAR_ROOM_ADMITTED) {
      if (!have_typ[x] && b.rep.nmoves == 1) { typ[x] = b; typ[x].name = tk ? "bound_typical_takeover" : "bound_typical_booking"; have_typ[x] = true; }
      if (!have_adm[x] || b.rep.tries > worst_adm[x].rep.tries) { worst_adm[x] = b; worst_adm[x].name = tk ? "bound_worst_admitted_takeover" : "bound_worst_admitted_booking"; have_adm[x] = true; }
    } else if (!have_ref[x] || b.rep.tries > worst_ref[x].rep.tries) { worst_ref[x] = b; worst_ref[x].name = tk ? "bound_worst_refused_takeover" : "bound_worst_refused_booking"; have_ref[x] = true; }
  }
  printf("{\"search_cells\":%u,\"refused_for_capacity\":%u,\"with_reservations_of_others\":%u,\"largest_set_size\":%zu}\n", search, refused_cap, found, max_set);
  for (int x = 0; x < 2; x++) {
    if (have_typ[x]) timeit(&typ[x], reps);
    if (have_adm[x]) timeit(&worst_adm[x], reps);
    if (have_ref[x]) timeit(&worst_ref[x], reps);
  }
  printf("{\"ns_per_tick_end\":%.6f}\n", calibrate(300 * MS));
  return 0;
}
