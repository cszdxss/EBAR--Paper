/* Exhaustive bounded exploration of the account core nr_ebar_deadline.c.
 *
 * The explorer is linked against the unmodified module (or, for a rule-removal arm, against a copy edited by
 * make_arms.py) and plays the role of the OAI adapter nr_ebar_deadline_oai.c and of the network around it.
 * Breadth-first search over every interleaving of the input events up to a time horizon; every reached state is
 * stored exactly (canonical serialization of the module state and of the harness state, compared byte by byte),
 * and the invariants are checked after every transition.
 *
 * What is the real code:  every call into ebar_dl_* (nr_ebar_deadline.c), ebar_sc_accept() (nr_ebar_sc_exchange.h)
 * and ebar_dl_xn_rollback_permitted() (nr_ebar_deadline_rollback_gate.h).
 * What is written here:   the order in which the adapter makes these calls (transcribed from nr_ebar_deadline_oai.c
 * and rrc_gNB.c), the physical state of each procedure and the invariants.
 *
 * Usage: explore [options]   (see usage() below); prints one RESULT line and, on a violation, the shortest trace.
 *
 * The move of a UE whose own refresh is ARMED (--moves 1), the takeover mode local=7 of the adapter
 * (nr_ebar_deadline_oai.c):
 *   - a handover request of such a UE is carried when it can be (F1_RIDE); otherwise it goes to
 *     relocation_admit: refused if a move is pending, if now + EBAR_ORD_ENVELOPE > due, or if the
 *     account refuses the ordinary booking for the UE's own context EBAR_ORD_CTX_TAG|context;
 *   - the dispatch that produced no handover cancels the booking and clears the move (nr_ebar_dl_ordinary_ho_done);
 *   - while the move is pending the dedicated refresh is not started (issue) and, while the UE is in
 *     a handover, neither a dedicated start nor a ride (ue_ride_ready);
 *   - the booking is released by its release evidence (release_recorded; RELOCATION_SOURCE_RETIRED);
 *     the target-context part of that settlement (source and target contexts) is explored by pt_explore.c and enters here
 *     as the one release-evidence event of the booking;
 *   - at every tick, before the issue of each record, relocation_refresh: a pending
 *     move whose booking was released, with the UE no longer in a handover and the record ARMED, is requalified
 *     (qualification_check is taken as passing; a faulty UE may instead fail it, which invalidates the record)
 *     and the move is no longer pending; with local=7 (ride_allowed) the due is not advanced;
 *   - a further move is allowed after requalification (relocation_used does not block when ride_allowed).
 * Arms (harness flags, the gate being transcribed here): --mv-arm 1 admits the move without the envelope
 * condition; --mv-arm 2 starts the dedicated refresh while the move is pending.
 * Added invariants: PERUE, a UE takes part in at most one physical procedure at a time (a handover or a refresh);
 * QUAL, a dedicated refresh is started only on a qualification of the UE's current serving cell (the harness keeps
 * the serving cell: a completed move changes it; installation and requalification qualify the record for it).
 * The adapter's qualification_check() itself is not transcribed: issue() would call it before dispatching
 * and invalidate the record on a lost qualification, so QUAL states what the pending-move block
 * protects rather than what the code would do without it.
 */
/* Re-planning of reservations (--room 1).
 * The rule's C module nr_ebar_room.c is compiled unmodified next to the account core; a removal arm compiles a copy
 * that make_room_arms.py edits in one place.  The harness calls ebar_room_admit() where the CU calls it
 * (nr_ebar_deadline_oai.c, the adapter), behind a DL_CAPACITY answer to the admission of an
 * intra-CU handover request:
 *   - the takeover of the UE's own refresh by an F1 ride: ride_check() decides with commit = false behind a
 *     DL_CAPACITY pre-check (ebar_dl_can_authorize), issue_route() commits with commit = true behind a DL_CAPACITY
 *     answer of ebar_dl_authorize(opportunity) (origin F1 ordinary only; the Xn ride is not a trigger);
 *   - a move under "move first" (EV_MREQ) and the ordinary handover of a UE without a refresh (EV_OBOOK):
 *     ordinary_admit_checked() decides with commit = false behind a DL_CAPACITY answer of ebar_dl_ordinary_check
 *     and commits with commit = true behind a DL_CAPACITY answer of ebar_dl_ordinary_book.  ue_context is the
 *     UE's refresh context (u + 1) for a move and 0 for a UE without a refresh.
 * Parameters (room_prm of the adapter): step 100 ms, margin 800 ms, envelope EBAR_ORD_ENVELOPE (800 ms),
 * min_after_exposure 40 ms, ord_ctx_tag EBAR_ORD_CTX_TAG.  Profile R uses them as they are; profile S maps them
 * onto its small integers in the same order as the other constants (100 ms and 40 ms lie between the jitter,
 * 20 ms -> 1, and the slot, 450 ms -> 2, so both are 1; 800 ms is the holding and the ordinary envelope, 3).
 * Movable predicate (room_movable of the adapter): a binding of the same record (every refresh record here), a dedicated
 * refresh (local bit 0: every record here) and no move under "move first" pending (m.pending).
 * Added invariants, checked on every transition that calls the module:
 *   RPWIN   a re-planned start lies in its task's window [release, last_authorize - jitter] and is later than
 *           now + guard at the instant of the re-plan;
 *   RPWHO   only ARMED records of other UEs whose planned start is later than now + guard and that the CU allows
 *           are re-planned; a re-planned record keeps every field except its planned start; no record is dropped;
 *           P itself is performed; the report lists exactly the records whose start changed;
 *   RPATOM  a call that does not commit (refused, or commit = false) leaves the cell bit-identical;
 *   RPJOINT the committed family passes the core's joint check (ebar_dl_install of every ARMED/RUNNING record at
 *           its planned start, on a copy).
 * The completeness of a re-planned refresh is the existing G1 (decided by its deadline) and COMPLETE (a refresh of a
 * UE without faults is DONE at the horizon); slot_t.rp_n counts the re-plans of each refresh (saturating at 2) so
 * that the final states with a once or twice re-planned refresh that was confirmed can be counted.  With --room 0
 * the module is never called, rp_n stays 0 and the search has no re-planning. */
#include "nr_ebar_deadline.h"
#include "nr_ebar_room.h"
#include "nr_ebar_sc_exchange.h"
#include "nr_ebar_deadline_rollback_gate.h"

#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/mman.h>
#include <unistd.h>

/* The state store.  By default the arena of serialized states and the per-state records are reserved once, as
 * virtual memory for the whole bound (pages are only backed when written), so the store never has to be copied
 * while it grows and a search can use nearly all of its memory bound.  With OLD_STORE the store grows by
 * realloc instead; both store the same bytes in the same order (compare with --dump). */
static void *reserve(size_t n)
{
  void *p = mmap(NULL, n, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
  if (p == MAP_FAILED) { perror("mmap"); exit(3); }
  return p;
}

/* The serialization below lists every field of the module's structures.  If the header changes, these fail. */
_Static_assert(sizeof(ebar_dl_task) == 88, "ebar_dl_task layout changed");
_Static_assert(sizeof(ebar_dl_record) == 144, "ebar_dl_record layout changed");
_Static_assert(sizeof(ebar_dl_ordinary) == 64, "ebar_dl_ordinary layout changed");
_Static_assert(sizeof(ebar_dl_cell) == 5264, "ebar_dl_cell layout changed");
_Static_assert(offsetof(ebar_dl_record, context_released) == 143, "ebar_dl_record layout changed");
_Static_assert(offsetof(ebar_dl_cell, ord_reclaimed_op) == 5256, "ebar_dl_cell layout changed");

#define MAXU 4 /* UEs with refreshes */
#define MAXR 2 /* refreshes per UE */
#define MAXO 2 /* UEs with one ordinary handover each */

/* ------------------------------------------------------------------ parameters */
typedef struct {
  const char *name;
  uint64_t step, slot, guard, J, L, budget, lasta, endp, ordenv, bsvc;
} profile_t;
/* S: small units, the orderings of the deployed profile (slot < L, J < slot, guard <= J, L < last_authorize).
 * R: the deployed values in ms. */
static const profile_t PROF_S = {"S", 1, 2, 1, 1, 3, 2, 8, 10, 3, 2};
static const profile_t PROF_R = {"R", 50, 450, 10, 20, 800, 500, 2600, 3100, 800, 100};
static profile_t P;

typedef struct {
  int nu, nr, no;       /* refresh UEs, refreshes per UE, ordinary UEs */
  uint64_t K, C;
  unsigned fault;       /* bit u: refresh UE u is faulty; bit 4+v: ordinary UE v is faulty */
  unsigned rides;       /* bit0 F1 ride, bit1 Xn ride */
  int dup;              /* deliveries of each piece of evidence: 1, or 2 (duplicates) */
  uint64_t offer_max;   /* offers and bookings at instants 0..offer_max */
  uint64_t H;           /* horizon */
  int iso, resume, retire;
  int complete;         /* check COMPLETE for the healthy refresh UEs at the horizon */
  int dupmat;           /* probe: the second refresh of a UE re-offers the material of the first */
  unsigned nodue;       /* number of due offsets used (0 = all) */
  unsigned checks;      /* invariants checked (bit mask) */
  uint64_t max_states;
  uint64_t max_bytes;
  const char *label;
  int moves;            /* 1: a refresh UE whose refresh is ARMED may move (local=7 relocation) */
  int mv_max;           /* moves per refresh (search bound) */
  int mv_arm;           /* 0 none; 1 no envelope condition; 2 dedicated start while the move is pending */
  int room;             /* 1: the reservation makes room (nr_ebar_room.c) */
  const char *room_arm; /* label of the module copy this binary was built with (informational) */
  int room_margin_set;  /* --room-margin given */
  int room_gap;         /* steps between the decision and the commit (0: same instant) */
  int mq_fix;           /* 1 (default): relocation stays pending when the invalidation is refused */
  int reest, rs_max, rwait_max, issue_check, re_noblock; /* the re-establishment window */
  int b1, b1_arm, b2, reoffer, reoffer_arm, hold; /* Xn takeover and collection */
  int f1fix, f2fix, f3fix, f4fix, f5fix, f7fix, f9fix, r2fix, late_tick; /* the corrections */
  int f12fix, f13fix;
  int room_gapchk;      /* 1: the commit-time check of the CU */
  uint64_t room_margin;
  const char *due_list; /* explicit due offsets, comma separated, in the profile unit */
} config_t;
static config_t CF;

enum { I_CAP = 1, I_SOUND = 2, I_DONE = 4, I_ONCE = 8, I_FEAS = 16, I_G3 = 32, I_ABSORB = 64, I_G1 = 128,
       I_TERM = 256, I_COMPLETE = 512, I_DEADLOCK = 1024, I_PERUE = 2048, I_QUAL = 4096,
       I_RPWIN = 8192, I_RPWHO = 16384, I_RPATOM = 32768, I_RPJOINT = 65536, I_RPLATE = 131072,
       I_RPEND = 262144, I_PAIR = 524288, I_COLLECT = 1048576, I_STALE = 2097152, I_PREC = 4194304,
       I_REPORT = 8388608, I_LOST = 16777216, I_SETTLE = 33554432 };
static const char *inv_name(unsigned b)
{
  switch (b) {
    case I_CAP: return "CAP";
    case I_SOUND: return "SOUND";
    case I_DONE: return "DONE";
    case I_ONCE: return "ONCE";
    case I_FEAS: return "FEAS";
    case I_G3: return "G3";
    case I_ABSORB: return "ABSORB";
    case I_G1: return "G1";
    case I_TERM: return "TERM";
    case I_COMPLETE: return "COMPLETE";
    case I_DEADLOCK: return "DEADLOCK";
    case I_PERUE: return "PERUE";
    case I_QUAL: return "QUAL";
    case I_RPWIN: return "RPWIN";
    case I_RPWHO: return "RPWHO";
    case I_RPATOM: return "RPATOM";
    case I_RPJOINT: return "RPJOINT";
    case I_RPLATE: return "RPLATE";
    case I_RPEND: return "RPEND";
    case I_PAIR: return "PAIR";
    case I_COLLECT: return "COLLECT";
    case I_STALE: return "STALE";
    case I_PREC: return "PREC";
    case I_REPORT: return "REPORT";
    case I_LOST: return "LOST";
    case I_SETTLE: return "SETTLE";
  }
  return "?";
}

/* ------------------------------------------------------------------ harness state (packed: no padding bytes) */
enum { ST_NONE = 0, ST_REF, ST_ACC };
enum { PH_NONE = 0, PH_PREP, PH_SENT, PH_XPREP, PH_XSENT, PH_REL, PH_NODISP, PH_DEADCMD, PH_XDU };
enum { K_NONE = 0, K_DED, K_F1R, K_XNR };
typedef struct __attribute__((packed)) {
  uint8_t st, op, hdl, phys, kind, use, scph, scseen, conf_n, ack_n, rel_n, take_n, rel_req, should_hold, term, rides;
  uint16_t au;
  uint8_t rp_n; /* times this refresh's planned start was re-planned by the rule (saturates at 2) */
  uint8_t rs_seen; /* the UE had a re-establishment window while this refresh was ARMED */
  uint8_t pairs, pair_bad, reinst; /* pair set of the material; a derivation toward a pair in it; re-install due */
  uint16_t t0; /* the instant of the material's first offer (the bounds of a second task) */
  uint8_t pid, rpid, pctr, ans_n, ans_pid[2], ppair[4]; /* open preparation (code, rule), counter, answers */
  uint8_t gpairs; /* every pair a key was derived for from this material (the ground truth of PAIR) */
  uint8_t xn_seen, stale, reported, lost, busy, ctxclr; /* the invariants of the corrections; re-install window; context cleared */
} slot_t;
/* the UE's own move (the ordinary booking of its relocation) */
typedef struct __attribute__((packed)) {
  uint8_t booked;     /* a booking of this move exists (from admission to release or cancel) */
  uint8_t in_ho;      /* the UE is in the handover of the move (ho_context set) */
  uint8_t phys;       /* 0 none, 1 DU resources of the move held, 2 released */
  uint8_t rel_n, should_hold, just, op;
  uint8_t pending, released, used, n; /* binding fields relocation_pending/_released/_used; moves made */
  uint8_t cell;       /* the UE's serving cell (0 or 1); a completed move changes it */
  uint8_t qcell;      /* the cell the record was qualified for (at installation, at requalification) */
  uint8_t qual_bad;   /* a dedicated refresh was started on a qualification of another cell */
  uint8_t rp, rs_n, rwait, pend_bad; /* reestablish_pending; windows opened; ticks waited; started while pending */
  uint16_t start;
} moveg_t;
typedef struct __attribute__((packed)) {
  slot_t s[MAXR];
  moveg_t m;
} ueg_t;
typedef struct __attribute__((packed)) {
  uint8_t st, op, phys, rel_n, should_hold, just;
  uint16_t start;
} ordg_t;
typedef struct __attribute__((packed)) {
  uint16_t now;
  uint8_t ticked, next_op, next_oop, late_n;
  ueg_t u[MAXU];
  ordg_t o[MAXO];
} ghost_t;

typedef struct {
  ebar_dl_cell cell;
  ghost_t g;
} world_t;

static int live_phys(uint8_t p) { return p == PH_PREP || p == PH_SENT || p == PH_XPREP || p == PH_XSENT || p == PH_XDU; }
static int faulty_u(int u) { return (CF.fault >> u) & 1; }
static int faulty_o(int v) { return (CF.fault >> (4 + v)) & 1; }
static ebar_dl_id sid(const slot_t *s, int u) { return (ebar_dl_id){1, (uint64_t)u + 1, s->hdl, s->op}; }
static ebar_dl_id oid(const ordg_t *o, int v) { return (ebar_dl_id){1, 50 + (uint64_t)v, 100 + (uint64_t)o->op, o->op}; }

/* ------------------------------------------------------------------ canonical serialization */
typedef struct {
  uint8_t *p;
  size_t n, cap;
} buf_t;
static void put(buf_t *b, const void *x, size_t n)
{
  if (b->n + n > b->cap) {
    fprintf(stderr, "serialization buffer overflow\n");
    exit(2);
  }
  memcpy(b->p + b->n, x, n);
  b->n += n;
}
static void put_v(buf_t *b, uint64_t v) /* LEB128 */
{
  do {
    uint8_t c = v & 0x7f;
    v >>= 7;
    if (v)
      c |= 0x80;
    put(b, &c, 1);
  } while (v);
}
static void put_b(buf_t *b, bool x) { uint8_t c = x ? 1 : 0; put(b, &c, 1); }
typedef struct {
  const uint8_t *p;
  size_t i;
} rd_t;
static uint64_t get_v(rd_t *r)
{
  uint64_t v = 0;
  int sh = 0;
  for (;;) {
    uint8_t c = r->p[r->i++];
    v |= (uint64_t)(c & 0x7f) << sh;
    if (!(c & 0x80))
      return v;
    sh += 7;
  }
}
static bool get_b(rd_t *r) { return r->p[r->i++] != 0; }

/* Every field of ebar_dl_cell, ebar_dl_record and ebar_dl_ordinary, in declaration order.  Records at index
 * >= count and bookings at index >= ord_count are not serialized: the module never reads them before writing the
 * whole element (ebar_dl_register, nr_ebar_deadline.c; ebar_dl_ordinary_book, :976), so two states that differ
 * only there behave the same. */
static void ser_task(buf_t *b, const ebar_dl_task *t)
{
  put_v(b, t->id.session); put_v(b, t->id.context); put_v(b, t->id.handle); put_v(b, t->id.operation);
  put_v(b, t->exposure); put_v(b, t->release); put_v(b, t->last_authorize); put_v(b, t->endpoint_deadline);
  put_v(b, t->issue_activation_budget); put_v(b, t->occupancy); put_v(b, t->jitter);
}
static void des_task(rd_t *r, ebar_dl_task *t)
{
  t->id.session = get_v(r); t->id.context = get_v(r); t->id.handle = get_v(r); t->id.operation = get_v(r);
  t->exposure = get_v(r); t->release = get_v(r); t->last_authorize = get_v(r); t->endpoint_deadline = get_v(r);
  t->issue_activation_budget = get_v(r); t->occupancy = get_v(r); t->jitter = get_v(r);
}
static void ser_world(const world_t *w, buf_t *b)
{
  const ebar_dl_cell *c = &w->cell;
  b->n = 0;
  put_v(b, c->session); put_v(b, c->version); put_v(b, c->slot); put_v(b, c->guard); put_v(b, c->last_clock);
  put_v(b, c->cap_c); put_v(b, c->cap_k); put_v(b, c->bg); put_v(b, (uint64_t)c->cap_mode);
  put_b(b, c->broken); put_b(b, c->resume_after_release); put_b(b, c->capacity_stop_only);
  put_v(b, c->resume_count); put_v(b, c->last_resume);
  put_b(b, c->isolate_ordinary_overrun); put_b(b, c->isolate_task_failure); put_b(b, c->retire_failed);
#ifdef EBAR_PARTB
  put_b(b, c->collect_unauthorized_failed);
#endif
  put_v(b, c->count);
  for (size_t i = 0; i < c->count; i++) {
    const ebar_dl_record *r = &c->records[i];
    ser_task(b, &r->task);
    put_v(b, (uint64_t)r->phase);
    put_v(b, r->due); put_v(b, r->authorized); put_v(b, r->confirmed); put_v(b, r->released); put_v(b, r->reserved_end);
    put_b(b, r->due_set); put_b(b, r->authorized_set); put_b(b, r->security_confirmed); put_b(b, r->resource_held);
    put_b(b, r->resource_released); put_b(b, r->opportunity); put_b(b, r->holding_quarantined);
    put_b(b, r->context_released);
  }
  put_v(b, c->collected_operation); put_v(b, c->collected_records);
  put_v(b, c->ord_count);
  for (size_t i = 0; i < c->ord_count; i++) {
    const ebar_dl_ordinary *o = &c->ords[i];
    put_v(b, o->id.session); put_v(b, o->id.context); put_v(b, o->id.handle); put_v(b, o->id.operation);
    put_v(b, o->start); put_v(b, o->end); put_v(b, o->released); put_v(b, (uint64_t)o->state);
    put_b(b, o->carried); put_b(b, o->late);
  }
  put_v(b, c->ord_reclaimed); put_v(b, c->ord_reclaimed_op);
  /* harness state: every byte of the slots and bookings in use (the others stay zero) */
  const ghost_t *g = &w->g;
  put_v(b, g->now); put_v(b, g->ticked); put_v(b, g->next_op); put_v(b, g->next_oop); put_v(b, g->late_n);
  for (int u = 0; u < CF.nu; u++)
    for (int k = 0; k < CF.nr; k++) {
      const uint8_t *p = (const uint8_t *)&g->u[u].s[k];
      for (size_t i = 0; i < sizeof(slot_t); i++) put_v(b, p[i]);
    }
  for (int u = 0; u < CF.nu; u++) {
    const uint8_t *p = (const uint8_t *)&g->u[u].m;
    for (size_t i = 0; i < sizeof(moveg_t); i++) put_v(b, p[i]);
  }
  for (int v = 0; v < CF.no; v++) {
    const uint8_t *p = (const uint8_t *)&g->o[v];
    for (size_t i = 0; i < sizeof(ordg_t); i++) put_v(b, p[i]);
  }
}
static void des_world(const uint8_t *p, world_t *w)
{
  memset(w, 0, sizeof(*w));
  rd_t r = {p, 0};
  ebar_dl_cell *c = &w->cell;
  c->session = get_v(&r); c->version = get_v(&r); c->slot = get_v(&r); c->guard = get_v(&r); c->last_clock = get_v(&r);
  c->cap_c = get_v(&r); c->cap_k = get_v(&r); c->bg = get_v(&r); c->cap_mode = (ebar_dl_cap_mode)get_v(&r);
  c->broken = get_b(&r); c->resume_after_release = get_b(&r); c->capacity_stop_only = get_b(&r);
  c->resume_count = get_v(&r); c->last_resume = get_v(&r);
  c->isolate_ordinary_overrun = get_b(&r); c->isolate_task_failure = get_b(&r); c->retire_failed = get_b(&r);
#ifdef EBAR_PARTB
  c->collect_unauthorized_failed = get_b(&r);
#endif
  c->count = get_v(&r);
  for (size_t i = 0; i < c->count; i++) {
    ebar_dl_record *x = &c->records[i];
    des_task(&r, &x->task);
    x->phase = (ebar_dl_phase)get_v(&r);
    x->due = get_v(&r); x->authorized = get_v(&r); x->confirmed = get_v(&r); x->released = get_v(&r);
    x->reserved_end = get_v(&r);
    x->due_set = get_b(&r); x->authorized_set = get_b(&r); x->security_confirmed = get_b(&r);
    x->resource_held = get_b(&r); x->resource_released = get_b(&r); x->opportunity = get_b(&r);
    x->holding_quarantined = get_b(&r); x->context_released = get_b(&r);
  }
  c->collected_operation = get_v(&r); c->collected_records = get_v(&r);
  c->ord_count = get_v(&r);
  for (size_t i = 0; i < c->ord_count; i++) {
    ebar_dl_ordinary *o = &c->ords[i];
    o->id.session = get_v(&r); o->id.context = get_v(&r); o->id.handle = get_v(&r); o->id.operation = get_v(&r);
    o->start = get_v(&r); o->end = get_v(&r); o->released = get_v(&r); o->state = (ebar_dl_ord_state)get_v(&r);
    o->carried = get_b(&r); o->late = get_b(&r);
  }
  c->ord_reclaimed = get_v(&r); c->ord_reclaimed_op = get_v(&r);
  ghost_t *g = &w->g;
  g->now = (uint16_t)get_v(&r); g->ticked = (uint8_t)get_v(&r); g->next_op = (uint8_t)get_v(&r);
  g->next_oop = (uint8_t)get_v(&r); g->late_n = (uint8_t)get_v(&r);
  for (int u = 0; u < CF.nu; u++)
    for (int k = 0; k < CF.nr; k++) {
      uint8_t *p = (uint8_t *)&g->u[u].s[k];
      for (size_t i = 0; i < sizeof(slot_t); i++) p[i] = (uint8_t)get_v(&r);
    }
  for (int u = 0; u < CF.nu; u++) {
    uint8_t *p = (uint8_t *)&g->u[u].m;
    for (size_t i = 0; i < sizeof(moveg_t); i++) p[i] = (uint8_t)get_v(&r);
  }
  for (int v = 0; v < CF.no; v++) {
    uint8_t *p = (uint8_t *)&g->o[v];
    for (size_t i = 0; i < sizeof(ordg_t); i++) p[i] = (uint8_t)get_v(&r);
  }
}

/* ------------------------------------------------------------------ events */
enum {
  EV_TICK = 1, EV_ADV, EV_OFFER, EV_RIDE, EV_XRIDE, EV_SEND, EV_LFAIL, EV_XOK, EV_XPFAIL, EV_XCFAIL, EV_XTAKE,
  EV_ACK2, EV_CONF, EV_EFAIL, EV_PHYSREL, EV_RELEV, EV_CLEAR, EV_OBOOK, EV_OCANCEL, EV_OPHYS, EV_OREL,
  EV_MREQ, EV_MNOSTART, EV_MDONE, EV_MABANDON, EV_MREL, EV_MQFAIL, EV_REEST, EV_RQOK, EV_RQFAIL, EV_REOFFER,
  EV_XANS, EV_XREEST, EV_NHOUT, EV_PLAINHO, EV_N2FAIL
};
static const char *ev_name(int t)
{
  static const char *n[] = {"?", "TICK", "ADVANCE", "OFFER", "F1_RIDE", "XN_RIDE", "STEP1_RESPONSE+COMMAND",
                            "STEP1_FAILURE", "XN_PREP_OK", "XN_PREP_FAILURE", "XN_FAIL_AFTER_COMMAND",
                            "XN_TAKEOVER", "STEP2_RESPONSE", "COMPLETE", "MOD_FAILURE", "PHYS_RELEASE",
                            "RELEASE_EVIDENCE", "CONTEXT_CLEARED", "ORD_BOOK", "ORD_CANCEL", "ORD_PHYS_RELEASE",
                            "ORD_RELEASE_EVIDENCE", "OWN_MOVE_REQUEST", "OWN_MOVE_NOT_DISPATCHED",
                            "OWN_MOVE_COMPLETED", "OWN_MOVE_ABANDONED", "OWN_MOVE_RELEASE_EVIDENCE",
                            "REQUALIFICATION_FAILS", "REESTABLISHMENT_ACCEPTED", "REESTABLISH_REQUALIFIED",
                            "REESTABLISH_QUAL_FAILED", "SECOND_OFFER", "XN_ANSWER", "REEST_BEFORE_COMMIT",
                            "NH_TAKE_OUTSIDE", "PLAIN_HO_REQUEST", "N2_TRIGGER_PREP_FAILED"};
  return (t > 0 && t <= EV_N2FAIL) ? n[t] : "?";
}
#define EV(t, a) ((uint16_t)(((t) << 10) | (a)))
#define EVT(e) ((e) >> 10)
#define EVA(e) ((e) & 0x3ff)
/* argument: bits 0-2 UE, bit 3 refresh slot, bits 4-9 due index */

static uint64_t due_off[64];
static int ndue;

static const char *rcname(ebar_dl_result r)
{
  static const char *n[] = {"OK", "DUPLICATE", "BAD_ID", "BAD_TIME", "BAD_VERSION", "CAPACITY", "BAD_PLAN",
                            "FROZEN", "BUSY", "NOT_DUE", "BROKEN"};
  return (unsigned)r <= DL_BROKEN ? n[r] : "?";
}
static FILE *LOG; /* trace output during replay, NULL during the search */
#define TR(...) do { if (LOG) fprintf(LOG, __VA_ARGS__); } while (0)

/* adapter: release_recorded() */
static ebar_dl_result core_release(world_t *w, slot_t *s, int u)
{
  ebar_dl_result rc = ebar_dl_release(&w->cell, sid(s, u), w->g.now);
  s->should_hold = 0;
  TR("      ebar_dl_release -> %s\n", rcname(rc));
  return rc;
}
/* adapter: nr_ebar_dl_samecell_retired(), reached from the step-3 response
 * */
static void samecell_retired(world_t *w, slot_t *s, int u)
{
  if (s->scph != 4)
    return;
  (void)core_release(w, s, u);
  s->scph = 0;
}
/* adapter: nr_ebar_dl_xn_ho_failed() */
static void xn_failed(world_t *w, slot_t *s, int u, ebar_dl_xn_fail_stage stage)
{
  const ebar_dl_record *r = ebar_dl_query(&w->cell, sid(s, u));
  if (!r || r->phase != DL_RUNNING || !r->opportunity) {
    TR("      XN_HO_FAILED_NO_RIDE\n");
    return;
  }
  const bool permitted = ebar_dl_xn_rollback_permitted(stage, EBAR_DL_RIDE_XN, false);
  if (!permitted) {
    ebar_dl_result rc = ebar_dl_invalidate(&w->cell, sid(s, u), w->g.now);
    TR("      rollback not permitted; ebar_dl_invalidate -> %s\n", rcname(rc));
    s->rel_req = 1;
    return;
  }
  ebar_dl_result rc = ebar_dl_rollback_opportunity(&w->cell, sid(s, u), w->g.now);
  TR("      ebar_dl_rollback_opportunity -> %s\n", rcname(rc));
  if (rc == DL_OK) {
    s->should_hold = 0;
    s->kind = K_NONE;
  } else {
    rc = ebar_dl_invalidate(&w->cell, sid(s, u), w->g.now);
    TR("      ebar_dl_invalidate -> %s\n", rcname(rc));
    s->rel_req = 1;
  }
}

/* xn_rearm() of the adapter, at an ending of the Xn preparation before the commit point */
static void xn_rearm(world_t *w, slot_t *s, int u, const char *why)
{
  s->pid = 0; s->rpid = 0; /* the preparation has ended (code and rule) */
#ifdef EBAR_PARTB
  ebar_dl_cell *c = &w->cell;
  const uint64_t now = w->g.now;
  const ebar_dl_record *r = ebar_dl_query(c, sid(s, u));
  s->phys = PH_NONE; /* kind stays K_XNR until the authorization is undone (PREC) */
  if (!r || r->phase != DL_RUNNING || !r->opportunity) { TR("      %s: XN_REARM_NOT_APPLICABLE\n", why); return; }
  if (now + c->guard < r->due) { /* the planned start can be kept */
    ebar_dl_result rc = ebar_dl_rollback_opportunity(c, sid(s, u), now);
    TR("      %s: ebar_dl_rollback_opportunity -> %s\n", why, rcname(rc));
    if (rc == DL_OK) { s->should_hold = 0; s->kind = K_NONE; TR("      XN_REARMED start=kept\n"); return; }
    rc = ebar_dl_rollback_unarm(c, sid(s, u), now);
    if (rc == DL_OK && CF.r2fix) { /* try the re-install from now before failing */
      s->should_hold = 0; s->kind = K_NONE; s->reinst = 1; TR("      ebar_dl_rollback_unarm -> OK; XN_REARM_DEFERRED (kept start refused)\n");
      return;
    }
    if (rc == DL_OK) { s->should_hold = 0; s->kind = K_NONE; } else s->rel_req = 1;
    ebar_dl_result rc2 = ebar_dl_invalidate(c, sid(s, u), now);
    TR("      ebar_dl_rollback_unarm -> %s; ebar_dl_invalidate -> %s; XN_REARM_REFUSED reason=not_admitted\n",
       rcname(rc), rcname(rc2));
    return;
  }
  ebar_dl_result rc = ebar_dl_rollback_unarm(c, sid(s, u), now);
  TR("      %s: ebar_dl_rollback_unarm -> %s\n", why, rcname(rc));
  if (rc != DL_OK) {
    rc = ebar_dl_invalidate(c, sid(s, u), now);
    TR("      ebar_dl_invalidate -> %s; XN_REARM_REFUSED reason=unarm_refused\n", rcname(rc));
    s->rel_req = 1;
    return;
  }
  s->should_hold = 0; s->kind = K_NONE;
  s->reinst = 1; /* XN_REARM_DEFERRED: installed again at the next tick (the handover context is still set) */
  TR("      XN_REARM_DEFERRED\n");
#else
  (void)w; (void)s; (void)u; (void)why;
#endif
}

/* xn_preparation_expiry_scan() (790 ms); before every call of the core */
static void xn_expiry_scan(world_t *w)
{
  for (int uu = 0; CF.b1 && uu < CF.nu; uu++)
    for (int kk = 0; kk < CF.nr; kk++) {
      slot_t *xs = &w->g.u[uu].s[kk];
      if (xs->st == ST_ACC && xs->kind == K_XNR && xs->phys == PH_XPREP
          && w->g.now >= (uint64_t)xs->au + P.L - (CF.f7fix ? P.J + P.step : P.step)) {
        TR("      UE%d XN_PREPARATION_EXPIRED: Handover Cancel\n", uu);
        xn_rearm(w, xs, uu, "preparation_expired");
      }
    }
}

/* Which release evidence is possible for a slot (0 none, 1 step-3 response, 2 Release Complete of an F1 ride,
 * 3 retirement Release Complete of a failed record).  Evidence is possible only after the CU asked for the release
 * (rel_req).  The physical release is not a separate event: RELEASE_EVIDENCE first releases the procedure
 * physically (if it is still live) and then delivers the evidence.  A physical release earlier than its evidence
 * only lowers the number of live procedures and is read by nothing else, so for the invariants checked here (all
 * of the form "live => held" or "number live <= K") the latest physical release is the worst case; a physical
 * release whose evidence is lost changes nothing the module sees. */
static int relev_kind(const world_t *w, int u, const slot_t *s, const ebar_dl_record *r)
{
  if (!s->rel_req)
    return 0;
  if (s->kind == K_DED && s->scph == 4 && (s->phys == PH_PREP || s->phys == PH_SENT || s->phys == PH_REL))
    return 1;
  if (s->kind == K_XNR && s->phys == PH_XDU) /* the source DU context of a confirmed Xn takeover */
    return 2;
  if (r && r->phase == DL_FAILED)
    return 3;
  if (s->kind == K_F1R && (s->phys == PH_SENT || s->phys == PH_REL))
    return 2;
  (void)w; (void)u;
  return 0;
}

/* healthy-environment deadlines; time may not pass an instant at which one of them falls */
static int must_act_now(const world_t *w)
{
  const uint64_t now = w->g.now;
  for (int u = 0; u < CF.nu; u++) {
    if (faulty_u(u))
      continue;
    for (int k = 0; k < CF.nr; k++) {
      const slot_t *s = &w->g.u[u].s[k];
      if (s->st != ST_ACC)
        continue;
      const ebar_dl_record *r = ebar_dl_query(&w->cell, sid(s, u));
      const uint64_t au = s->au, endl = au + P.L - P.step;
      if (s->phys == PH_PREP || s->phys == PH_XPREP)
        if (au <= now) return 1;
      if ((s->kind == K_DED || s->kind == K_F1R) && s->use && s->conf_n == 0 && s->phys != PH_NODISP)
        if (au + P.bsvc <= now) return 1;
      if (s->kind == K_XNR && s->phys == PH_XSENT && s->take_n == 0)
        if (au + P.bsvc <= now) return 1;
#ifdef ARM_R2
      if (s->kind == K_DED && s->scph >= 3 && s->ack_n == 0)
        if (endl <= now) return 1;
#endif
      if (s->rel_n == 0 && relev_kind(w, u, s, r))
        if (endl <= now) return 1;
    }
    /* a healthy UE's own move: the handover completes within the service bound, and its release evidence arrives
     * before the booking's envelope ends, as for an ordinary booking of another UE */
    const moveg_t *m = &w->g.u[u].m;
    if (m->in_ho && (uint64_t)m->start + P.bsvc <= now) return 1;
    if (m->booked && m->phys == 1 && m->rel_n == 0 && (uint64_t)m->start + P.ordenv - P.step <= now) return 1;
  }
  for (int v = 0; v < CF.no; v++) {
    if (faulty_o(v))
      continue;
    const ordg_t *o = &w->g.o[v];
    const uint64_t endl = (uint64_t)o->start + P.ordenv - P.step;
    if (o->phys == 1 && o->rel_n == 0 && endl <= now) return 1;
  }
  return 0;
}

/* The step-1 response and keyed command of a dedicated refresh (and the successful preparation of an Xn ride) of
 * a healthy UE is folded into the transition that authorizes it: these steps call nothing in the module, touch
 * only the UE's own harness state, no other event reads that state, and a healthy UE has no event that competes
 * with them; the states skipped differ only by one derivation less, which satisfies every invariant that the
 * folded state satisfies. */
static void dedicated_command(slot_t *s, int u)
{
  ebar_sc_exchange x = {.operation = s->op, .epoch = 1, .exchange = 1, .context = (uint64_t)u + 1, .step = 1};
  unsigned seen = s->scseen;
  bool ok = ebar_sc_accept(x, s->op, 1, s->scph, &seen);
  s->scseen = (uint8_t)seen;
  TR("      step-1 response: ebar_sc_accept -> %d%s\n", ok, ok ? ", keyed command sent" : "");
  if (ok) {
    s->scph = 3; s->phys = PH_SENT; s->use++;
  }
}

/* the slot of UE u whose record is ARMED, or -1 */
static int armed_slot(const world_t *w, int u)
{
  for (int k = 0; k < CF.nr; k++) {
    const slot_t *s = &w->g.u[u].s[k];
    if (s->st != ST_ACC) continue;
    const ebar_dl_record *r = ebar_dl_query(&w->cell, sid(s, u));
    if (r && r->phase == DL_ARMED) return k;
  }
  return -1;
}
/* the ordinary booking of UE u's own move: {session, ord_ctx_of(ue) = EBAR_ORD_CTX_TAG|context, rrc_ue_id+1,
 * ++ordinary_serial}; the CU UE id of refresh UE u is taken as u+1 */
#define EBAR_ORD_CTX_TAG (UINT64_C(1) << 63)
static ebar_dl_id mid(const moveg_t *m, int u)
{
  return (ebar_dl_id){1, EBAR_ORD_CTX_TAG | ((uint64_t)u + 1), (uint64_t)u + 2, m->op};
}

#ifdef EBAR_PARTB_TEST_ARMS
bool ebar_partb_arm_collect_holding = true; /* core arm: the clause reduced to phase == FAILED */
#endif
/* ------------------------------------------------------------------ the reservation makes room */
static ebar_room_params RPRM; /* the CU's parameters in the profile's unit (main) */
static unsigned RP_BAD;       /* room invariants violated by the transition being applied (reset by apply) */
static uint64_t GAP_TC; static int GAP_LATE, GAP_FORCE; /* a commit later than its decision (--room-gap) */
static struct {
  uint64_t calls, decided, committed, refused, replanned, maxset, maxmoves;
  uint64_t fin_rp1, fin_rp2, fin_rp_failed, gap_jumps, gap_refused, gap_late, fin_rs_done, fin_rs_not;
} RS; /* statistics of the search (not of a trace replay): transitions, not distinct states */

/* room_movable() of the adapter: binding of the same record, local bit 0, no move under "move first" pending */
static bool room_movable(void *arg, const ebar_dl_cell *c, const ebar_dl_record *r)
{
  const world_t *w = arg;
  (void)c;
  const int xu = (int)r->task.id.context - 1;
  if (xu < 0 || xu >= CF.nu) return false;
  if (CF.moves && w->g.u[xu].m.pending) return false;
  if (CF.reest && w->g.u[xu].m.rp) return false; /* room_movable: !reestablish_pending (adapter) */
  return true;
}

/* every field of a record except its planned start, as ser_world() writes it */
static void rec_bytes(const ebar_dl_record *r, buf_t *b)
{
  b->n = 0;
  ser_task(b, &r->task);
  put_v(b, (uint64_t)r->phase);
  put_v(b, r->authorized); put_v(b, r->confirmed); put_v(b, r->released); put_v(b, r->reserved_end);
  put_b(b, r->due_set); put_b(b, r->authorized_set); put_b(b, r->security_confirmed); put_b(b, r->resource_held);
  put_b(b, r->resource_released); put_b(b, r->opportunity); put_b(b, r->holding_quarantined);
  put_b(b, r->context_released);
}
static int rec_same_but_due(const ebar_dl_record *a, const ebar_dl_record *b)
{
  static uint8_t pa[512], pb[512];
  buf_t ba = {pa, 0, sizeof(pa)}, bb = {pb, 0, sizeof(pb)};
  rec_bytes(a, &ba);
  rec_bytes(b, &bb);
  return ba.n == bb.n && !memcmp(pa, pb, ba.n);
}
static slot_t *slot_of(world_t *w, uint64_t ctx, uint64_t op)
{
  const int xu = (int)ctx - 1;
  if (xu < 0 || xu >= CF.nu) return NULL;
  for (int k = 0; k < CF.nr; k++)
    if (w->g.u[xu].s[k].st != ST_NONE && w->g.u[xu].s[k].op == op) return &w->g.u[xu].s[k];
  return NULL;
}

/* The CU's pre-commit check (room_precommit of the adapter), at the commit instant `commit`:
 * commit - started <= guard; every re-planned record's old and new start later than commit + guard; the cell's
 * version is the one the family was built on; ebar_dl_watchdog(cell, commit) is DL_OK and leaves the version
 * unchanged; then family.last_clock = commit. */
typedef struct { uint64_t started, commit, version; } room_pc_t;
static ebar_dl_result room_precommit(void *arg, ebar_dl_cell *cell, ebar_dl_cell *family,
                                     const struct ebar_room_report_s *rep)
{
  const room_pc_t *a = arg;
  if (a->commit - a->started > cell->guard) return DL_BAD_TIME;
  for (size_t k = 0; k < rep->nmoves; k++)
    if (rep->moves[k].old_due <= a->commit + cell->guard || rep->moves[k].new_due <= a->commit + cell->guard)
      return DL_FROZEN;
  if (cell->version != a->version) return DL_BAD_VERSION;
  const uint64_t v = cell->version;
  if (ebar_dl_watchdog(cell, a->commit) != DL_OK || cell->version != v) return DL_BROKEN;
  family->last_clock = a->commit;
  return DL_OK;
}

/* One call of ebar_room_admit() as the CU makes it, with the checks of the added invariants. */
static ebar_dl_result room(world_t *w, ebar_room_proc proc, ebar_dl_id p, uint64_t ue_ctx, ebar_dl_result orig,
                           bool commit)
{
  ebar_dl_cell *c = &w->cell;
  static ebar_dl_cell before, fam;
  memcpy(&before, c, sizeof(before));
  ebar_room_hooks hk = {.movable = room_movable, .movable_arg = w};
  ebar_room_report rep;
  const uint64_t now = w->g.now;
  /* --room-gap: 1 = the CU's pre-commit check through the module's hook, commit (or refusal) at now + gap;
   * 2 = no check, commit at now + gap unless the environment must act earlier (decided at the end of apply) */
  int gap_mode = 0;
  room_pc_t pc = {now, now, 0};
  if (commit && CF.room_gap && CF.room_gap % (int)P.step == 0) {
    pc.commit = now + (uint64_t)CF.room_gap > CF.H ? CF.H : now + (uint64_t)CF.room_gap;
    pc.version = c->version;
    if (!CF.room_gapchk) gap_mode = 2;
    else if (!must_act_now(w)) { gap_mode = 1; hk.precommit = room_precommit; hk.precommit_arg = &pc; }
  }
  const ebar_dl_result rc = ebar_room_admit(c, proc, p, ue_ctx, now, orig, &RPRM, commit, &hk, &rep);
  if (gap_mode == 1 && rep.outcome == EBAR_ROOM_COMMIT_REFUSED) {
    /* refused at the commit instant: the cell is as before, or as before with the watchdog run at the commit
     * instant (the hook runs it on the real cell, as the CU's does); time has passed */
    static ebar_dl_cell wd;
    memcpy(&wd, &before, sizeof(wd));
    (void)ebar_dl_watchdog(&wd, pc.commit);
    if (memcmp(&before, c, sizeof(before)) && memcmp(&wd, c, sizeof(wd))) RP_BAD |= I_RPATOM;
    TR("      commit-time check at t=%llu refused the commit; the request keeps its refusal\\n", (unsigned long long)pc.commit);
    if (!LOG) { RS.gap_refused++; RS.calls++; RS.refused++; }
    GAP_TC = pc.commit; GAP_LATE = 0; GAP_FORCE = 1;
    return rc;
  }
  TR("      ebar_room_admit(%s, commit=%d) -> %s outcome=%s others=%zu set=%zu tries=%zu\n",
     proc == EBAR_ROOM_TAKEOVER ? "takeover" : "booking", (int)commit, rcname(rc), ebar_room_outcome_name(rep.outcome),
     rep.candidates_considered, rep.set_size, rep.tries);
  if (!LOG) {
    RS.calls++;
    if (rc != DL_OK) RS.refused++;
    else if (commit) RS.committed++;
    else RS.decided++;
    if (rep.set_size > RS.maxset) RS.maxset = rep.set_size;
  }
  if (rc != DL_OK || !commit) { /* RPATOM: nothing changed */
    if (memcmp(&before, c, sizeof(before))) RP_BAD |= I_RPATOM;
    return rc;
  }
  for (size_t i = 0; i < rep.nmoves; i++)
    TR("        re-planned op%llu of UE%llu: planned start %llu -> %llu\n", (unsigned long long)rep.moves[i].operation,
       (unsigned long long)rep.moves[i].context - 1, (unsigned long long)rep.moves[i].old_due,
       (unsigned long long)rep.moves[i].new_due);
  const uint64_t hz = now + before.guard;
  size_t moved = 0;
  if (c->count != before.count) RP_BAD |= I_RPWHO;
  for (size_t i = 0; i < before.count && i < c->count; i++) {
    const ebar_dl_record *a = &before.records[i], *b = &c->records[i];
    if (proc == EBAR_ROOM_TAKEOVER && a->task.id.operation == p.operation && a->task.id.context == p.context) {
      if (b->phase != DL_RUNNING) RP_BAD |= I_RPWHO; /* P is performed */
      continue;
    }
    if (!rec_same_but_due(a, b)) { RP_BAD |= I_RPWHO; continue; } /* kept record, phase, material, bounds */
    if (a->due == b->due) continue;
    moved++;
    if (a->phase != DL_ARMED || !a->due_set) RP_BAD |= I_RPWHO;  /* never a RUNNING (or unplanned) record */
    if (a->task.id.context == ue_ctx) RP_BAD |= I_RPWHO;           /* never the requesting UE's */
    if (a->due <= hz) RP_BAD |= I_RPWHO;                            /* never one about to start */
    if (!room_movable(w, &before, a)) RP_BAD |= I_RPWHO;            /* never one the CU would not start */
    const ebar_dl_task *t = &a->task;
    if (b->due < t->release || b->due + t->jitter > t->last_authorize || b->due <= hz) RP_BAD |= I_RPWIN;
    int listed = 0;
    for (size_t k = 0; k < rep.nmoves; k++)
      if (rep.moves[k].operation == t->id.operation && rep.moves[k].old_due == a->due && rep.moves[k].new_due == b->due)
        listed = 1;
    if (!listed) RP_BAD |= I_RPWHO;
    slot_t *s = slot_of(w, t->id.context, t->id.operation);
    if (s && s->rp_n < 2) s->rp_n++;
  }
  if (moved != rep.nmoves) RP_BAD |= I_RPWHO;
  if (proc == EBAR_ROOM_BOOKING) {
    const ebar_dl_ordinary *o = ebar_dl_ordinary_query(c, p);
    if (!o || o->state != DL_ORD_BOOKED) RP_BAD |= I_RPWHO; /* P is performed */
  }
  /* RPJOINT: the committed family, checked again by the core on a copy */
  fam = *c;
  ebar_dl_entry en[EBAR_DL_MAX];
  size_t n = 0;
  for (size_t j = 0; j < fam.count; j++) {
    const ebar_dl_record *r = &fam.records[j];
    if (r->phase == DL_ARMED || r->phase == DL_RUNNING) en[n++] = (ebar_dl_entry){r->task.id.operation, r->due};
  }
  if (n) {
    const ebar_dl_result jr = ebar_dl_install(&fam, fam.version, en, n, now);
    if (jr != DL_OK) {
      RP_BAD |= I_RPJOINT;
      TR("        joint check of the committed family -> %s\n", rcname(jr));
    }
  }
  if (gap_mode) { /* the commit happens room_gap units after the decision; the time jump is made at the end of apply() */
    int late = 0;
    for (size_t k = 0; k < rep.nmoves; k++)
      if (rep.moves[k].old_due <= pc.commit + before.guard || rep.moves[k].new_due <= pc.commit + before.guard) late = 1;
    GAP_TC = pc.commit; GAP_LATE = late; GAP_FORCE = gap_mode == 1;
  }
  if (!LOG) {
    RS.replanned += moved;
    if (moved > RS.maxmoves) RS.maxmoves = moved;
  }
  return rc;
}
/* ebar_dl_collect_completed with the check COLLECT: every record removed is DONE and released, withdrawn or
 * expired (never committed), retired (FAILED, released, context released), or FAILED without authorization, holding
 * nothing and with no key of its task sent.  A removed record's terminal phase is noted on its slot first. */
static ebar_dl_result collect_checked(world_t *w, uint64_t now, size_t *map, size_t *ncol)
{
  ebar_dl_cell *c = &w->cell;
  for (int uu = 0; CF.b2 && CF.f3fix && uu < CF.nu; uu++) /* every failure is reported before a collection */
    for (int kk = 0; kk < CF.nr; kk++) {
      slot_t *x = &w->g.u[uu].s[kk];
      const ebar_dl_record *rr = x->st == ST_ACC ? ebar_dl_query(c, sid(x, uu)) : NULL;
      if (rr && rr->phase == DL_FAILED) x->reported = 1;
    }
  static ebar_dl_cell before;
  memcpy(&before, c, sizeof(before));
  ebar_dl_result rc = ebar_dl_collect_completed(c, now, map, ncol);
  if (rc != DL_OK) return rc;
  for (size_t i = 0; i < before.count; i++) {
    if (map[i] != SIZE_MAX) continue;
    const ebar_dl_record *r = &before.records[i];
    slot_t *s = slot_of(w, r->task.id.context, r->task.id.operation);
    if (s && !s->term) s->term = r->phase == DL_DONE ? 1 : r->phase == DL_FAILED ? 2 : 0;
    const int ok = (r->phase == DL_DONE && r->security_confirmed && r->resource_released && !r->resource_held)
                   || (!r->due_set && !r->authorized_set && (r->phase == DL_FAILED || r->phase == DL_UNARMED))
                   || (r->phase == DL_FAILED && r->authorized_set && r->resource_released && r->context_released
                       && !r->resource_held)
                   || (r->phase == DL_FAILED && !r->authorized_set && !r->resource_held && !r->resource_released
                       && !r->security_confirmed && (!s || s->use == 0));
    if (!ok) RP_BAD |= I_COLLECT;
    if (r->phase == DL_FAILED && !r->authorized_set && r->due_set && s && !s->reported) RP_BAD |= I_REPORT; 
    TR("      collected op%llu (%s)%s\n", (unsigned long long)r->task.id.operation,
       r->phase == DL_DONE ? "DONE" : r->phase == DL_FAILED ? "FAILED" : "other", ok ? "" : ": not a collectable record");
  }
  return rc;
}
/* final states: a re-planned refresh confirmed (once, twice or more) or failed */
static void room_final_stats(const world_t *w)
{
  int r1 = 0, r2 = 0, rf = 0;
  for (int u = 0; u < CF.nu; u++)
    for (int k = 0; k < CF.nr; k++) {
      const slot_t *s = &w->g.u[u].s[k];
      if (s->st != ST_ACC || !s->rp_n) continue;
      if (s->term == 1) { r1 = 1; if (s->rp_n >= 2) r2 = 1; }
      else rf = 1;
    }
  RS.fin_rp1 += r1; RS.fin_rp2 += r2; RS.fin_rp_failed += rf;
  int sd = 0, sn = 0;
  for (int u = 0; u < CF.nu; u++)
    for (int k = 0; k < CF.nr; k++) {
      const slot_t *s = &w->g.u[u].s[k];
      if (s->st == ST_ACC && s->rs_seen) { if (s->term == 1) sd = 1; else sn = 1; }
    }
  RS.fin_rs_done += sd; RS.fin_rs_not += sn;
}
static void print_room(void)
{
  printf("ROOMB label=%s b1=%d b1_arm=%d b2=%d reoffer=%d reoffer_arm=%d hold=%d fix=%d%d%d%d%d%d%d%d late_tick=%d "
         "partb_build=%d\n", CF.label, CF.b1, CF.b1_arm, CF.b2, CF.reoffer, CF.reoffer_arm, CF.hold, CF.f1fix,
         CF.f2fix, CF.f3fix, CF.f4fix, CF.f5fix, CF.f7fix, CF.f9fix, CF.r2fix, CF.late_tick,
#ifdef EBAR_PARTB
         1
#else
         0
#endif
         );
  printf("ROOM label=%s room=%d arm=%s step=%llu margin=%llu envelope=%llu min_after_exposure=%llu "
         "calls=%llu decided=%llu committed=%llu refused=%llu replanned=%llu max_set=%llu max_moves=%llu "
         "final_states_replanned_done=%llu final_states_replanned_twice_done=%llu final_states_replanned_not_done=%llu "
         "reest=%d rs_max=%d rwait_max=%d issue_check=%d re_noblock=%d "
         "final_states_window_done=%llu final_states_window_not_done=%llu mq_fix=%d gap=%d gapchk=%d gap_jumps=%llu gap_refused=%llu gap_late=%llu\n",
         CF.label, CF.room, CF.room_arm ? CF.room_arm : "none", (unsigned long long)RPRM.step,
         (unsigned long long)RPRM.margin, (unsigned long long)RPRM.envelope,
         (unsigned long long)RPRM.min_after_exposure, (unsigned long long)RS.calls, (unsigned long long)RS.decided,
         (unsigned long long)RS.committed, (unsigned long long)RS.refused, (unsigned long long)RS.replanned,
         (unsigned long long)RS.maxset, (unsigned long long)RS.maxmoves, (unsigned long long)RS.fin_rp1,
         (unsigned long long)RS.fin_rp2, (unsigned long long)RS.fin_rp_failed, CF.reest, CF.rs_max, CF.rwait_max, CF.issue_check, CF.re_noblock,
         (unsigned long long)RS.fin_rs_done, (unsigned long long)RS.fin_rs_not, CF.mq_fix, CF.room_gap, CF.room_gapchk,
         (unsigned long long)RS.gap_jumps, (unsigned long long)RS.gap_refused, (unsigned long long)RS.gap_late);
}

/* Enumerate the enabled events, in a fixed order. */
static int gen(const world_t *w, uint16_t *ev)
{
  int n = 0;
  const ghost_t *g = &w->g;
  if (g->now >= CF.H && g->ticked)
    return 0;
  int tick_ok = 1; /* a UE without faults waits at most rwait_max ticks for its requalification */
  for (int u = 0; CF.reest && u < CF.nu; u++)
    if (!faulty_u(u) && g->u[u].m.rp && g->u[u].m.rwait >= CF.rwait_max && armed_slot(w, u) >= 0) tick_ok = 0;
  if (!g->ticked && tick_ok)
    ev[n++] = EV(EV_TICK, 0);
  if (CF.late_tick && !g->ticked && g->late_n < CF.late_tick && g->now < CF.H && !must_act_now(w))
    ev[n++] = EV(EV_ADV, 0); /* this instant's tick runs late (is skipped) */
  if (g->ticked && g->now < CF.H && !must_act_now(w))
    ev[n++] = EV(EV_ADV, 0);
  for (int u = 0; u < CF.nu; u++) {
    const int F = faulty_u(u);
    for (int k = 0; k < CF.nr; k++) {
      const slot_t *s = &g->u[u].s[k];
      const int a = u | (k << 3);
      if (CF.reoffer && k == 1 && s->st == ST_NONE) { /* a second offer on slot 0's material */
        const slot_t *s0 = &g->u[u].s[0];
        /* only after a collection: no key of the material was sent (after a sent key the NH is ACTIVATED and no
         * carrier can take it again, which the harness does not model otherwise) */
        if (s0->st == ST_ACC && (CF.reoffer_arm || (s0->term == 2 && s0->use == 0 && !ebar_dl_query(&w->cell, sid(s0, u))
                                                    && g->now <= (uint64_t)s0->t0 + P.lasta)))
          for (int d = 0; d < ndue; d++)
            ev[n++] = EV(EV_REOFFER, a | (d << 4));
        break;
      }
      if (s->st == ST_NONE) {
        int prev_done = 1;
        if (k > 0) {
          const slot_t *p = &g->u[u].s[k - 1];
          prev_done = p->st == ST_REF || (p->st == ST_ACC && p->term);
        }
        /* the window for the k-th refresh of a UE is shifted by k refresh lifetimes */
        if (prev_done && g->now <= CF.offer_max + (uint64_t)k * (P.endp + P.step))
          for (int d = 0; d < ndue; d++)
            ev[n++] = EV(EV_OFFER, a | (d << 4));
        break; /* later slots wait for this one */
      }
      if (s->st != ST_ACC)
        continue;
      const ebar_dl_record *r = ebar_dl_query(&w->cell, sid(s, u));
      /* at most two rides per refresh: a ride that is rolled back may be tried once more (search bound); no ride
       * while the UE is in the handover of its own move (ue_ride_ready) */
      if (r && r->phase == DL_ARMED && s->phys == PH_NONE && s->rides < 2 && !g->u[u].m.in_ho
          && !(CF.reest && (g->u[u].m.rp || g->u[u].m.qcell != g->u[u].m.cell))) { /* ride_possible (adapter) */
        if (CF.rides & 1) ev[n++] = EV(EV_RIDE, a);
        if ((CF.rides & 2) && !CF.b1) ev[n++] = EV(EV_XRIDE, a);
        if ((CF.rides & 2) && CF.b1) { ev[n++] = EV(EV_XRIDE, a); ev[n++] = EV(EV_XRIDE, a | 16); } /* two target pairs */
        if ((CF.rides & 2) && CF.b1 && F) ev[n++] = EV(EV_XRIDE, a | 32); /* the NH take refused */
      }
      if (s->kind == K_DED && s->phys == PH_PREP && s->scph == 1) {
        ev[n++] = EV(EV_SEND, a);
        if (F) ev[n++] = EV(EV_LFAIL, a);
      }
      if (!CF.b1 && s->kind == K_XNR && s->phys == PH_XPREP) {
        ev[n++] = EV(EV_XOK, a);
        if (F) ev[n++] = EV(EV_XPFAIL, a);
      }
      for (int i = 0; CF.b1 && i < s->ans_n; i++) { /* the target's answers, at any later instant */
        ev[n++] = EV(EV_XANS, a | (i << 4));
        ev[n++] = EV(EV_XANS, a | (i << 4) | 32);
      }
      if (CF.b1 && F && s->kind == K_XNR && s->phys == PH_XPREP) /* a re-establishment before the commit point */
        for (int loc = 0; loc < 4; loc++) ev[n++] = EV(EV_XREEST, a | (loc << 4));
      if (CF.b1 && F && s->reinst) { ev[n++] = EV(EV_NHOUT, a); ev[n++] = EV(EV_PLAINHO, a); } 
      if (CF.b1 && F && s->pairs && r && r->phase == DL_ARMED && s->phys == PH_NONE)
        ev[n++] = EV(EV_N2FAIL, a); 
      if (s->kind == K_XNR && s->phys == PH_XSENT) {
        if (s->take_n < CF.dup) ev[n++] = EV(EV_XTAKE, a);
        if (F) ev[n++] = EV(EV_XCFAIL, a);
      }
      if (s->kind == K_XNR && (s->phys == PH_REL || s->phys == PH_XDU) && s->take_n >= 1 && s->take_n < CF.dup)
        ev[n++] = EV(EV_XTAKE, a);
#ifndef ARM_R2
      /* With the step captured (rule R2 in place) a command response changes nothing but the UE's own seen-mask,
       * which only a later failure of the same UE reads; a healthy UE has no such failure, so the response is
       * delivered only to faulty UEs. */
      if (F)
#endif
      if (s->kind == K_DED && s->scph >= 3 && s->ack_n < CF.dup)
        ev[n++] = EV(EV_ACK2, a);
      if ((s->kind == K_DED || s->kind == K_F1R) && s->use && s->conf_n < CF.dup && s->phys != PH_NODISP)
        ev[n++] = EV(EV_CONF, a);
      if (F && s->kind == K_DED && (s->scph == 3 || s->scph == 4))
        ev[n++] = EV(EV_EFAIL, a);
      if (s->rel_n < CF.dup && relev_kind(w, u, s, r))
        ev[n++] = EV(EV_RELEV, a);
      if (F && r && (r->phase == DL_UNARMED || r->phase == DL_ARMED || r->phase == DL_RUNNING))
        ev[n++] = EV(EV_CLEAR, a);
    }
    if (CF.moves) { /* the UE's own move */
      const moveg_t *m = &g->u[u].m;
      const int k = armed_slot(w, u);
      /* a handover request of a UE whose refresh is ARMED and that is not refreshing; the gate decides */
      if (k >= 0 && !m->booked && !m->in_ho && m->phys != 1 && m->n < CF.mv_max && g->u[u].s[k].phys == PH_NONE
          && !(CF.reest && (m->rp || m->qcell != m->cell))) /* relocation_admit's qualification_check */
        ev[n++] = EV(EV_MREQ, u);
      if (m->booked && m->in_ho && m->just) ev[n++] = EV(EV_MNOSTART, u);
      if (m->booked && m->in_ho) {
        ev[n++] = EV(EV_MDONE, u);
        if (F) ev[n++] = EV(EV_MABANDON, u);
      }
      /* the release evidence of the current move's booking; a duplicate of an earlier move's evidence after a new
       * move is not delivered (the harness keys the evidence on the current booking) */
      if (!m->in_ho && m->phys && m->rel_n < CF.dup) ev[n++] = EV(EV_MREL, u);
      if (F && k >= 0 && m->pending && m->released && !m->in_ho) ev[n++] = EV(EV_MQFAIL, u);
    }
  }
  for (int u = 0; CF.reest && u < CF.nu; u++) { /* the re-establishment window */
    const moveg_t *m = &g->u[u].m;
    const int k = armed_slot(w, u);
    int kr = -1; /* a task whose re-install is pending */
    for (int kk = 0; CF.b1 && kk < CF.nr; kk++) if (g->u[u].s[kk].st == ST_ACC && g->u[u].s[kk].reinst) kr = kk;
    if (((k >= 0 && g->u[u].s[k].phys == PH_NONE) || kr >= 0) && !m->pending && !m->in_ho && !m->rp
        && m->rs_n < CF.rs_max && m->qcell == m->cell)
      ev[n++] = EV(EV_REEST, u);
    if (m->rp && !g->ticked && (k >= 0 || kr >= 0)) {
      ev[n++] = EV(EV_RQOK, u);
      if (faulty_u(u)) ev[n++] = EV(EV_RQFAIL, u);
    }
  }
  for (int v = 0; v < CF.no; v++) {
    const ordg_t *o = &g->o[v];
    const int F = faulty_o(v);
    if (o->st == 0 && g->now <= CF.offer_max)
      ev[n++] = EV(EV_OBOOK, v);
    if (F && o->st == 1 && o->just && o->phys == 1)
      ev[n++] = EV(EV_OCANCEL, v);
    if ((o->phys == 1 || o->phys == 2) && o->rel_n < CF.dup) /* physical release folded in, as for refreshes */
      ev[n++] = EV(EV_OREL, v);
  }
  return n;
}

static void apply(world_t *w, uint16_t e)
{
  RP_BAD = 0; GAP_TC = 0; GAP_LATE = 0; GAP_FORCE = 0;
  if (CF.b1 && CF.f7fix && EVT(e) != EV_ADV && EVT(e) != EV_TICK) xn_expiry_scan(w); /* the expiry scan */
  ghost_t *g = &w->g;
  ebar_dl_cell *c = &w->cell;
  const uint64_t now = g->now;
  const int t = EVT(e), a = EVA(e), u = a & 7, k = (a >> 3) & 1;
  slot_t *s = (t >= EV_OFFER && t <= EV_CLEAR) ? &g->u[u].s[k] : NULL;
  ordg_t *o = (t >= EV_OBOOK && t <= EV_OREL) ? &g->o[a] : NULL;
  moveg_t *m = (t >= EV_MREQ && t <= EV_RQFAIL) ? &g->u[a].m : NULL;
  if (m)
    TR("t=%-5llu %-24s UE%d", (unsigned long long)now, ev_name(t), a);
  else
  if (s)
    TR("t=%-5llu %-24s UE%d refresh%d", (unsigned long long)now, ev_name(t), u, k);
  else if (o)
    TR("t=%-5llu %-24s ordinary UE%d", (unsigned long long)now, ev_name(t), a);
  else
    TR("t=%-5llu %-24s", (unsigned long long)now, ev_name(t));
  switch (t) {
    case EV_TICK: { /* nr_ebar_dl_timer(): dedicated issue at due, then the watchdog */
      TR("\n");
      /* relocation_refresh: a pending move whose booking was
       * released, the UE out of its handover and the record ARMED, is requalified for the UE's current cell; with
       * local=7 the due is not advanced */
      for (int uu = 0; CF.moves && uu < CF.nu; uu++) {
        moveg_t *mm = &g->u[uu].m;
        if (mm->pending && mm->released && !mm->in_ho && armed_slot(w, uu) >= 0) {
          mm->pending = 0; mm->booked = 0; mm->qcell = mm->cell;
          TR("      UE%d RELOCATION_REQUALIFIED\n", uu);
        }
      }
      for (int uu = 0; CF.b1 && uu < CF.nu; uu++) /* xn_reinstall at the next tick; the expiry (790 ms) */
        for (int kk = 0; kk < CF.nr; kk++) {
          slot_t *xs = &g->u[uu].s[kk];
          if (xs->st != ST_ACC) continue;
          if (xs->kind == K_XNR && xs->phys == PH_XPREP && now >= (uint64_t)xs->au + P.L - (CF.f7fix ? P.J + P.step : P.step)) {
            TR("      UE%d XN_PREPARATION_EXPIRED\n", uu);
            xn_rearm(w, xs, uu, "preparation_expired");
          }
          if (!xs->reinst) continue;
          xs->reinst = 0;
          const ebar_dl_record *rr = ebar_dl_query(c, sid(xs, uu));
          if (!rr || rr->phase != DL_UNARMED) continue;
          ebar_dl_result irc;
          if (CF.b1_arm != 5 && now > rr->task.last_authorize) {
            irc = ebar_dl_invalidate(c, sid(xs, uu), now);
            TR("      UE%d XN_REARM_REFUSED reason=last_authorize_passed: ebar_dl_invalidate -> %s\n", uu, rcname(irc));
            continue;
          }
          if (xs->busy) { /* the present code: the install's qualification check refuses (ue_not_ready ...) */
            xs->busy = 0; xs->lost = 1;
            irc = ebar_dl_invalidate(c, sid(xs, uu), now);
            TR("      UE%d xn_reinstall: qualification refused: ebar_dl_invalidate -> %s\n", uu, rcname(irc));
            continue;
          }
          if (g->u[uu].m.rp) { xs->reinst = 1; TR("      UE%d xn_reinstall waits for the requalification\n", uu); continue; }
          ebar_dl_entry en[EBAR_DL_MAX];
          size_t ne = 0;
          for (size_t j = 0; j < c->count; j++) {
            const ebar_dl_record *v = &c->records[j];
            if (v->phase == DL_ARMED || v->phase == DL_RUNNING || v->task.id.operation == xs->op)
              en[ne++] = (ebar_dl_entry){v->task.id.operation, v->task.id.operation == xs->op ? now + 2 * c->guard : v->due};
          }
          irc = ebar_dl_install(c, c->version, en, ne, now);
          TR("      UE%d xn_reinstall: ebar_dl_install(due %llu) -> %s\n", uu, (unsigned long long)(now + 2 * c->guard),
             rcname(irc));
          if (irc != DL_OK) {
            irc = ebar_dl_invalidate(c, sid(xs, uu), now);
            TR("      XN_REARM_REFUSED reason=reinstall_refused: ebar_dl_invalidate -> %s\n", rcname(irc));
          }
        }
      for (int uu = 0; CF.reest && uu < CF.nu; uu++) { /* reestablish_refresh at this tick (adapter) */
        moveg_t *mm = &g->u[uu].m;
        if (!mm->rp) continue;
        int kr = 0;
        for (int kk = 0; kk < CF.nr; kk++) kr |= g->u[uu].s[kk].st == ST_ACC && g->u[uu].s[kk].reinst;
        if (armed_slot(w, uu) < 0 && !kr) { mm->rp = 0; TR("      UE%d reestablish_pending cleared (record not ARMED)\n", uu); }
        else { if (mm->rwait < 255) mm->rwait++; TR("      UE%d REESTABLISH: transient reason, waits\n", uu); }
      }
      for (size_t i = 0; i < c->count; i++) {
        const ebar_dl_record *r = &c->records[i];
        if (r->phase != DL_ARMED || now < r->due)
          continue;
        const ebar_dl_id id = r->task.id;
        slot_t *x = NULL;
        int xu = (int)id.context - 1;
        for (int kk = 0; kk < CF.nr && xu >= 0 && xu < CF.nu; kk++)
          if (g->u[xu].s[kk].op == id.operation && g->u[xu].s[kk].st != ST_NONE)
            x = &g->u[xu].s[kk];
        if (CF.hold && xu == 0 && x == &g->u[0].s[0]) { TR("      UE0 TEST_DISPATCH_HELD\n"); continue; } /* the test switch that holds the dispatch */
        if (CF.moves && xu >= 0 && xu < CF.nu) {
          const moveg_t *mm = &g->u[xu].m;
          if (mm->in_ho) { TR("      UE%d UE_BUSY (in handover)\n", xu); continue; }      /* issue */
          if (mm->pending && CF.mv_arm != 2) { TR("      UE%d RELOCATION_PENDING\n", xu); continue; } /* */
        }
        if (CF.reest && xu >= 0 && xu < CF.nu) {
          moveg_t *mm = &g->u[xu].m;
          if (mm->rp && !CF.re_noblock) { TR("      UE%d REESTABLISH_PENDING\n", xu); continue; } /* adapter */
          if (CF.issue_check && mm->qcell != mm->cell) { /* issue_route: qualification_check -> QUALIFICATION_LOST */
            ebar_dl_result irc = ebar_dl_invalidate(c, id, now);
            TR("      UE%d QUALIFICATION_LOST (qualification_changed): ebar_dl_invalidate -> %s\n", xu, rcname(irc));
            if (x) x->rel_req = 1;
            continue;
          }
        }
        ebar_dl_result rc = ebar_dl_authorize(c, id, false, now);
        if (rc == DL_OK && (CF.moves || CF.reest) && xu >= 0 && xu < CF.nu && g->u[xu].m.qcell != g->u[xu].m.cell)
          g->u[xu].m.qual_bad = 1;
        if (rc == DL_OK && CF.reest && xu >= 0 && xu < CF.nu && g->u[xu].m.rp) g->u[xu].m.pend_bad = 1;
        TR("      UE%d op%llu dedicated ebar_dl_authorize -> %s\n", xu, (unsigned long long)id.operation, rcname(rc));
        if (rc == DL_OK && x) {
          x->kind = K_DED; x->phys = PH_PREP; x->au = (uint16_t)now; x->should_hold = 1; x->scph = 1; x->scseen = 0;
          x->conf_n = x->ack_n = x->rel_n = 0; x->rel_req = 0;
          if (!faulty_u(xu))
            dedicated_command(x, xu);
        }
      }
      ebar_dl_result rc = ebar_dl_watchdog(c, now);
      TR("      ebar_dl_watchdog -> %s\n", rcname(rc));
      for (int uu = 0; CF.b2 && uu < CF.nu; uu++) /* dl_terminal_report in the timer: every FAILED record is reported */
        for (int kk = 0; kk < CF.nr; kk++) {
          slot_t *xs = &g->u[uu].s[kk];
          const ebar_dl_record *rr = xs->st == ST_ACC ? ebar_dl_query(c, sid(xs, uu)) : NULL;
          if (rr && rr->phase == DL_FAILED) xs->reported = 1;
        }
      for (int uu = 0; CF.b1 && uu < CF.nu; uu++) /* a committed Xn ride failed by the watchdog is retired */
        for (int kk = 0; kk < CF.nr; kk++) {
          slot_t *xs = &g->u[uu].s[kk];
          const ebar_dl_record *rr = xs->st == ST_ACC ? ebar_dl_query(c, sid(xs, uu)) : NULL;
          if (rr && xs->kind == K_XNR && xs->phys == PH_XSENT && rr->phase == DL_FAILED) xs->rel_req = 1;
        }
#ifdef EBAR_PARTB
      if (CF.b2 && !c->broken) { /* the evaluated build timer: UNAUTHORIZED_FAILURE_COLLECTED, then collect_completed() */
        int any = 0;
        for (size_t j = 0; j < c->count; j++) {
          const ebar_dl_record *v = &c->records[j];
          if (v->phase == DL_FAILED && !v->authorized_set && !v->resource_held && !v->resource_released) any = 1;
        }
        if (any) {
          size_t map[EBAR_DL_MAX], ncol = 0;
          ebar_dl_result crc = collect_checked(w, now, map, &ncol);
          TR("      UNAUTHORIZED_FAILURE_COLLECTED: ebar_dl_collect_completed -> %s collected=%zu\n", rcname(crc), ncol);
        }
      }
#endif
      g->ticked = 1;
      break;
    }
    case EV_ADV:
      TR("%s\n", g->ticked ? "" : " (tick late)");
      if (!g->ticked) g->late_n++;
      g->now = (uint16_t)(now + P.step);
      g->ticked = 0;
      for (int v = 0; v < MAXO; v++) g->o[v].just = 0;
      for (int uu = 0; uu < MAXU; uu++) g->u[uu].m.just = 0;
      break;
    case EV_OFFER: { /* nr_ebar_dl_prepare() and the install request in one step */
      const uint64_t d = now + due_off[(a >> 4) & 63];
      TR(" due=%llu deadline=%llu\n", (unsigned long long)d, (unsigned long long)(now + P.endp));
      size_t map[EBAR_DL_MAX], ncol = 0;
      ebar_dl_result rc = collect_checked(w, now, map, &ncol);
      TR("      ebar_dl_collect_completed -> %s collected=%zu\n", rcname(rc), ncol);
      s->op = g->next_op++;
      s->hdl = (CF.dupmat && k == 1) ? g->u[u].s[0].hdl : s->op;
      if (CF.reoffer) s->t0 = (uint16_t)now; /* t0 is read only by the second offer (the second offer) */
      ebar_dl_task tk = {.id = sid(s, u), .exposure = now, .release = now, .last_authorize = now + P.lasta,
                         .endpoint_deadline = now + P.endp, .issue_activation_budget = P.budget,
                         .occupancy = P.L, .jitter = P.J};
      rc = ebar_dl_register(c, &tk, now);
      TR("      ebar_dl_register op%u handle%u -> %s\n", s->op, s->hdl, rcname(rc));
      s->st = ST_REF;
      if (rc == DL_OK) {
        ebar_dl_entry en[EBAR_DL_MAX];
        size_t n = 0;
        for (size_t i = 0; i < c->count; i++) {
          const ebar_dl_record *r = &c->records[i];
          if (r->phase == DL_ARMED || r->phase == DL_RUNNING || r->task.id.operation == s->op)
            en[n++] = (ebar_dl_entry){r->task.id.operation, r->task.id.operation == s->op ? d : r->due};
        }
        rc = ebar_dl_install(c, c->version, en, n, now);
        TR("      ebar_dl_install -> %s\n", rcname(rc));
        if (rc == DL_OK) {
          s->st = ST_ACC;
          g->u[u].m.qcell = g->u[u].m.cell; /* qualified at installation for the current cell */
        }
      }
      break;
    }
    case EV_RIDE:
    case EV_XRIDE: { /* ordinary-mobility gate case 1 / nr_ebar_dl_xn_ho_request: pre-check, then authorize */
      TR("\n");
      const uint8_t pbit = (uint8_t)(1u << (1 + ((a >> 4) & 1))); /* the target pair (Xn targets 1, 2) */
      if (t == EV_XRIDE && CF.b1 && (s->pairs & pbit) && CF.b1_arm != 2) { /* the pair test (nr_ebar_dl_derivation_allowed) */
        TR("      DERIVATION_PAIR_REFUSED executor=xn pair=%d\n", 1 + ((a >> 4) & 1));
        break;
      }
      ebar_dl_result rc = ebar_dl_can_authorize(c, sid(s, u), true, now);
      TR("      ebar_dl_can_authorize -> %s\n", rcname(rc));
      /* the rule: ride_check (the adapter) decides without a change behind a DL_CAPACITY pre-check */
      if (rc == DL_CAPACITY && CF.room && t == EV_RIDE)
        rc = room(w, EBAR_ROOM_TAKEOVER, sid(s, u), sid(s, u).context, rc, false);
      if (rc != DL_OK)
        break;
      rc = ebar_dl_authorize(c, sid(s, u), true, now);
      TR("      ebar_dl_authorize(opportunity) -> %s\n", rcname(rc));
      /* the rule: issue_route (the adapter) commits behind a DL_CAPACITY answer, origin F1 ordinary only */
      if (rc == DL_CAPACITY && CF.room && t == EV_RIDE)
        rc = room(w, EBAR_ROOM_TAKEOVER, sid(s, u), sid(s, u).context, rc, true);
      if (rc != DL_OK)
        break;
      s->au = (uint16_t)now; s->should_hold = 1; s->rides++;
      if (t == EV_RIDE) { /* issue() dispatches the keyed handover command in the same call */
        s->kind = K_F1R; s->phys = PH_SENT; s->use++;
      } else {
        s->kind = K_XNR; s->phys = PH_XPREP;
        if (CF.b1 && ((a >> 5) & 1)) { /* the restorable NH take refused after the authorization */
          s->xn_seen = 1;
          if (CF.f9fix) { xn_rearm(w, s, u, "take_refused"); break; }
          ebar_dl_result xrc = ebar_dl_rollback_opportunity(c, sid(s, u), now);
          TR("      XN_TAKE_REFUSED: ebar_dl_rollback_opportunity -> %s\n", rcname(xrc));
          s->phys = PH_NONE;
          if (xrc == DL_OK) { s->should_hold = 0; s->kind = K_NONE; }
          else { xrc = ebar_dl_invalidate(c, sid(s, u), now); TR("      ebar_dl_invalidate -> %s\n", rcname(xrc)); s->rel_req = 1; }
          break;
        }
        if (CF.b1) { /* the preparation's identity */
          s->xn_seen = 1; s->pctr++; s->pid = s->rpid = s->pctr; s->ppair[s->pctr & 3] = pbit;
          if (faulty_u(u) && s->ans_n < 2) s->ans_pid[s->ans_n++] = s->pctr;
        }
        if (CF.b1) { /* the take and the vertical derivation; DERIVATION_PAIR_STORED */
          if (s->gpairs & pbit) s->pair_bad = 1; /* PAIR against every derivation made from the material */
          s->pairs |= pbit; s->gpairs |= pbit;
          TR("      derivation from the NH toward pair %d\n", 1 + ((a >> 4) & 1));
        }
        if (!faulty_u(u)) { /* folded successful preparation, see dedicated_command() */
          s->phys = PH_XSENT; s->use++;
          TR("      Xn preparation succeeds: target derives from the fresh NH\n");
          if (CF.b1) s->pid = s->rpid = 0; /* committed at once */
        }
      }
      break;
    }
    case EV_SEND: /* step-1 response -> phase 2 -> keyed command, phase 3 */
      TR("\n");
      dedicated_command(s, u);
      break;
    case EV_LFAIL: { /* modification failure of the step-1 query -> never dispatched */
      ebar_sc_exchange x = {.operation = s->op, .epoch = 1, .exchange = 1, .context = (uint64_t)u + 1, .step = 1};
      unsigned seen = s->scseen;
      bool ok = ebar_sc_accept(x, s->op, 1, s->scph, &seen);
      s->scseen = (uint8_t)seen;
      TR(" ebar_sc_accept(step1 failure) -> %d\n", ok);
      if (ok) {
        ebar_dl_result rc = ebar_dl_execution_failed(c, sid(s, u), now, true);
        TR("      ebar_dl_execution_failed(never_dispatched) -> %s\n", rcname(rc));
        if (rc == DL_OK)
          s->should_hold = 0;
        s->phys = PH_NODISP; s->scph = 0; s->rel_req = 1;
      }
      break;
    }
    case EV_XOK:
      TR(" target derives from the fresh NH\n");
      s->phys = PH_XSENT; s->use++;
      break;
    case EV_XPFAIL:
      TR("\n");
      s->phys = PH_NONE;
      if (CF.b1) xn_rearm(w, s, u, "preparation_ended_before_commit");
      else xn_failed(w, s, u, EBAR_DL_XN_FAIL_PREPARATION);
      break;
    case EV_XCFAIL:
      TR("\n");
      s->phys = PH_DEADCMD;
      if (CF.b1 && CF.b1_arm == 1) xn_rearm(w, s, u, "after_commit (arm)");
      else xn_failed(w, s, u, EBAR_DL_XN_FAIL_AFTER_COMMAND);
      break;
    case EV_XTAKE: { /* nr_ebar_dl_xn_takeover() */
      TR("\n");
      s->take_n++;
      if (s->phys == PH_XSENT)
        s->phys = CF.b1 ? PH_XDU : PH_REL; /* the source DU context stays until its Release Complete */
      const ebar_dl_record *r = ebar_dl_query(c, sid(s, u));
      if (!r || r->phase != DL_RUNNING || !r->opportunity) {
        TR("      XN_TAKEOVER_UNMATCHED\n");
        break;
      }
      ebar_dl_result rc = ebar_dl_confirm(c, sid(s, u), now);
      TR("      ebar_dl_confirm -> %s\n", rcname(rc));
      if (rc == DL_OK && CF.b1 && CF.b1_arm != 3) { s->rel_req = 1; TR("      XN_SETTLEMENT_PENDING\n"); }
      else if (rc == DL_OK)
        (void)core_release(w, s, u);
      break;
    }
    case EV_ACK2: { /* response to the step-2 command */
      ebar_sc_exchange x = {.operation = s->op, .epoch = 1, .exchange = 2, .context = (uint64_t)u + 1, .step = 2};
      unsigned seen = s->scseen;
      bool ok = ebar_sc_accept(x, s->op, 1, s->scph, &seen);
      s->scseen = (uint8_t)seen;
      s->ack_n++;
      TR(" ebar_sc_accept(step2) -> %d\n", ok);
#ifdef ARM_R2
      /* rule R2 removed: the settlement is keyed on the current phase, not on the captured step */
      if (ok && s->scph == 4)
        samecell_retired(w, s, u);
#endif
      break;
    }
    case EV_CONF: { /* verified Complete: rrc_gNB.c (phase 3 -> 4, step-3 retirement sent), nr_ebar_dl_complete */
      TR("\n");
      s->conf_n++;
      if (s->kind == K_DED && s->scph == 3)
        s->scph = 4;
      s->rel_req = 1;
      ebar_dl_result rc = ebar_dl_confirm(c, sid(s, u), now);
      TR("      ebar_dl_confirm -> %s\n", rcname(rc));
      break;
    }
    case EV_EFAIL: { /* DU modification failure of the command or of the retirement */
      const unsigned step = s->scph == 3 ? 2 : 3;
      ebar_sc_exchange x = {.operation = s->op, .epoch = 1, .exchange = step, .context = (uint64_t)u + 1, .step = step};
      unsigned seen = s->scseen;
      bool ok = ebar_sc_accept(x, s->op, 1, s->scph, &seen);
      s->scseen = (uint8_t)seen;
      TR(" ebar_sc_accept(step%u failure) -> %d\n", step, ok);
      if (ok) {
        ebar_dl_result rc = ebar_dl_execution_failed(c, sid(s, u), now, false);
        TR("      ebar_dl_execution_failed -> %s\n", rcname(rc));
        s->rel_req = 1;
      }
      break;
    }
    case EV_PHYSREL:
      TR("\n");
      s->phys = PH_REL;
      break;
    case EV_RELEV: {
      const ebar_dl_record *r = ebar_dl_query(c, sid(s, u));
      const int kind = relev_kind(w, u, s, r);
      s->rel_n++;
      if (live_phys(s->phys) || s->phys == PH_NONE || s->phys == PH_DEADCMD)
        s->phys = PH_REL; /* the DU has released the context before it reports it */
      if (kind == 1) { /* step-3 response */
        ebar_sc_exchange x = {.operation = s->op, .epoch = 1, .exchange = 3, .context = (uint64_t)u + 1, .step = 3};
        unsigned seen = s->scseen;
        bool ok = ebar_sc_accept(x, s->op, 1, s->scph, &seen);
        s->scseen = (uint8_t)seen;
        TR(" step-3 response: ebar_sc_accept -> %d\n", ok);
        if (ok)
          samecell_retired(w, s, u);
      } else if (kind == 2) {
        TR(" source DU Release Complete\n");
        (void)core_release(w, s, u);
      } else if (CF.b1 && !CF.f13fix && s->kind == K_XNR) {
        TR(" retirement Release Complete: the claim lists no instance, nothing is settled (19:21 snapshot)\n");
        s->rel_n = CF.dup; /* the evidence is spent */
        { const ebar_dl_record *rq = ebar_dl_query(c, sid(s, u));
          if (CF.b1 && s->kind == K_XNR && rq && rq->resource_held && !rq->resource_released) RP_BAD |= I_SETTLE; } /* SETTLE */
      } else {
        TR(" retirement Release Complete\n"); /* r_try_settle */
        (void)core_release(w, s, u);
        ebar_dl_result rc = ebar_dl_context_released(c, sid(s, u), now);
        TR("      ebar_dl_context_released -> %s\n", rcname(rc));
        { const ebar_dl_record *rq = ebar_dl_query(c, sid(s, u));
          if (CF.b1 && s->kind == K_XNR && rq && rq->resource_held && !rq->resource_released) RP_BAD |= I_SETTLE; } /* SETTLE */
        if (CF.b2) { /* r_try_settle (adapter :847) calls collect_completed() */
          size_t map[EBAR_DL_MAX], ncol = 0;
          ebar_dl_result crc = collect_checked(w, now, map, &ncol);
          TR("      r_try_settle: ebar_dl_collect_completed -> %s collected=%zu\n", rcname(crc), ncol);
        }
      }
      break;
    }
    case EV_CLEAR: { /* nr_ebar_dl_context_cleared */
      TR("\n");
      if (CF.b1) s->ctxclr = 1;
      ebar_dl_result rc = ebar_dl_invalidate(c, sid(s, u), now);
      TR("      ebar_dl_invalidate -> %s\n", rcname(rc));
      s->rel_req = 1;
      break;
    }
    case EV_OBOOK: { /* the ordinary gate */
      o->op = g->next_oop++;
      ebar_dl_result rc = DL_OK;
      if (CF.room) { /* ordinary_admit_checked (the adapter, make_room): read-only check, decision without a change */
        uint64_t nf0 = 0;
        rc = ebar_dl_ordinary_check(c, now, P.ordenv, &nf0);
        TR(" ebar_dl_ordinary_check -> %s;", rcname(rc));
        if (rc == DL_CAPACITY) { TR("\n"); rc = room(w, EBAR_ROOM_BOOKING, oid(o, a), 0, rc, false); }
      }
      if (rc == DL_OK) {
        rc = ebar_dl_ordinary_book(c, oid(o, a), now, P.ordenv, NULL);
        TR(" op%u ebar_dl_ordinary_book -> %s\n", o->op, rcname(rc));
        if (rc == DL_CAPACITY && CF.room) rc = room(w, EBAR_ROOM_BOOKING, oid(o, a), 0, rc, true);
      } else
        TR(" op%u refused\n", o->op);
      if (rc == DL_OK) {
        o->st = 1; o->phys = 1; o->start = (uint16_t)now; o->should_hold = 1; o->just = 1;
      } else
        o->st = 2;
      break;
    }
    case EV_OCANCEL: { /* the dispatch produced no handover */
      ebar_dl_result rc = ebar_dl_ordinary_cancel(c, oid(o, a), now);
      TR(" ebar_dl_ordinary_cancel -> %s\n", rcname(rc));
      if (rc == DL_OK)
        o->should_hold = 0;
      o->phys = 0; o->st = 3;
      break;
    }
    case EV_OPHYS:
      TR("\n");
      o->phys = 2;
      break;
    case EV_OREL: {
      o->rel_n++;
      o->phys = 2;
      ebar_dl_result rc = ebar_dl_ordinary_release(c, oid(o, a), now);
      o->should_hold = 0;
      TR(" ebar_dl_ordinary_release -> %s\n", rcname(rc));
      break;
    }
    case EV_MREQ: { /* a handover request not carried: relocation_admit */
      const int kk = armed_slot(w, a);
      const ebar_dl_record *r = kk >= 0 ? ebar_dl_query(c, sid(&g->u[a].s[kk], a)) : NULL;
      /* move_first (local=7); relocation_used blocks only without ride_allowed (local=7 has
       * it); a pending move; the record ARMED; the envelope before the due (removed by --mv-arm 1).  The other
       * conjuncts (identity reserved, qualified, route and epochs valid) are taken as true. */
      if (m->pending || !r || r->phase != DL_ARMED
          || (CF.mv_arm != 1 && now + P.ordenv > r->due)) {
        TR(" RELOCATION_REFUSED\n");
        m->n++;
        break;
      }
      /* ordinary_admit_checked(ue, false, relocating=true): the id takes ++ordinary_serial, the
       * read-only check, then (qualification pin skipped because relocating; identity taken as free) the booking */
      m->op = g->next_oop++;
      uint64_t nf = 0;
      ebar_dl_result rc = ebar_dl_ordinary_check(c, now, P.ordenv, &nf);
      TR(" ebar_dl_ordinary_check -> %s", rcname(rc));
      if (rc == DL_CAPACITY && CF.room) { /* ordinary_admit_checked (the adapter, relocating): decision without a change */
        TR("\n");
        rc = room(w, EBAR_ROOM_BOOKING, mid(m, a), (uint64_t)a + 1, rc, false);
      }
      if (rc == DL_OK) {
        rc = ebar_dl_ordinary_book(c, mid(m, a), now, P.ordenv, &nf);
        TR("; ebar_dl_ordinary_book -> %s", rcname(rc));
        if (rc == DL_CAPACITY && CF.room) { TR("\n"); rc = room(w, EBAR_ROOM_BOOKING, mid(m, a), (uint64_t)a + 1, rc, true); }
      }
      if (rc != DL_OK) { TR(" (move refused)\n"); m->n++; break; }
      /*: the committed end is checked against the due again; a booking past it is cancelled
       * (nr_ebar_dl_ordinary_ho_done(false)) */
      const ebar_dl_ordinary *bk = ebar_dl_ordinary_query(c, mid(m, a));
      if (CF.mv_arm != 1 && (!bk || bk->end > r->due)) {
        (void)ebar_dl_ordinary_cancel(c, mid(m, a), now);
        TR(" RELOCATION_REFUSED_ENVELOPE\n");
        m->n++;
        break;
      }
      TR(" RELOCATION_ADMITTED\n");
      m->booked = 1; m->in_ho = 1; m->phys = 1; m->rel_n = 0; m->should_hold = 1; m->just = 1; m->start = (uint16_t)now;
      m->pending = 1; m->released = 0; m->used = 1; m->n++;
      break;
    }
    case EV_MNOSTART: { /* the dispatch produced no handover: nr_ebar_dl_ordinary_ho_done(false) */
      ebar_dl_result rc = ebar_dl_ordinary_cancel(c, mid(m, a), now);
      TR(" ebar_dl_ordinary_cancel -> %s; RELOCATION_NOT_DISPATCHED\n", rcname(rc));
      if (rc == DL_OK) m->should_hold = 0;
      m->booked = 0; m->in_ho = 0; m->phys = 0; m->pending = 0; m->released = 0; m->used = 0;
      break;
    }
    case EV_MDONE: /* the UE completed the handover: it is now served by the target cell */
      TR("\n");
      m->in_ho = 0; m->cell ^= 1;
      break;
    case EV_MABANDON: /* the UE did not complete the handover and stays at the source */
      TR("\n");
      m->in_ho = 0;
      break;
    case EV_MREL: { /* release evidence of the move's booking (source, and target if not completed; changes 2/3) */
      m->rel_n++;
      m->phys = 2;
      ebar_dl_result rc = ebar_dl_ordinary_release(c, mid(m, a), now);
      m->should_hold = 0;
      const ebar_dl_ordinary *bk = ebar_dl_ordinary_query(c, mid(m, a));
      if (bk && bk->state == DL_ORD_RELEASED) m->released = 1; /* RELOCATION_SOURCE_RETIRED */
      TR(" ebar_dl_ordinary_release -> %s\n", rcname(rc));
      break;
    }
    case EV_XANS: { /* an answer of the target, naming its preparation */
      slot_t *xs = &g->u[u].s[k];
      const int idx = (a >> 4) & 1, fail = (a >> 5) & 1;
      if (idx >= xs->ans_n) break;
      const uint8_t p = xs->ans_pid[idx];
      if (idx == 0) xs->ans_pid[0] = xs->ans_pid[1];
      xs->ans_n--; xs->ans_pid[xs->ans_n] = 0;
      TR(" UE%d refresh%d: %s of preparation %u\n", u, k, fail ? "HANDOVER_PREPARATION_FAILURE" : "HANDOVER_REQUEST_ACK", p);
      /* another kind of handover context open for the UE (token zero): an F1 ride in flight, the UE's own move */
      const int other_ctx = (xs->kind == K_F1R && live_phys(xs->phys)) || g->u[u].m.in_ho;
      const int handled = CF.f2fix == 1 ? (p == xs->pid && xs->phys == PH_XPREP)
                        : CF.f2fix == 2 ? (xs->pid ? (p == xs->pid && xs->phys == PH_XPREP) : other_ctx)
                        : fail ? xs->phys == PH_XPREP : (xs->phys == PH_XPREP || xs->phys == PH_XSENT);
      if (!handled) { TR("      answer of an ended preparation: no state change\n"); break; }
      if (fail) { xn_rearm(w, xs, u, "preparation_failure"); break; }
      if (p != xs->rpid) xs->stale = 1; /* the command of a preparation the rule has ended */
      xs->phys = PH_XSENT; xs->use++; xs->pid = xs->rpid = 0;
      TR("      XN_COMMAND_DISPATCHED (the key derived for preparation %u)\n", p);
      break;
    }
    case EV_XREEST: { /* an RRC re-establishment accepted before the commit point */
      slot_t *xs = &g->u[u].s[k];
      const int loc = (a >> 4) & 3;
      static const char *ln[] = {"source cell", "other cell of the DU", "other DU", "fallback to RRC setup"};
      TR(" UE%d refresh%d at %s\n", u, k, ln[loc]);
      xs->rpid = 0; /* by the rule an ending */
      if (loc == 1 || loc == 2) { g->u[u].m.cell ^= 1; if (CF.reest) { g->u[u].m.rp = 1; g->u[u].m.rwait = 0; } else g->u[u].m.qcell = g->u[u].m.cell; }
      if (CF.f1fix || loc == 0) {
        xn_rearm(w, xs, u, "reestablishment_before_commit");
        if (loc == 3) { /* the UE object is replaced: its task ends (a failure before authorization) */
          const ebar_dl_record *rr = ebar_dl_query(c, sid(xs, u));
          if (rr && (rr->phase == DL_ARMED || rr->phase == DL_UNARMED)) {
            ebar_dl_result irc = ebar_dl_invalidate(c, sid(xs, u), now);
            TR("      context cleared: ebar_dl_invalidate -> %s\n", rcname(irc));
            xs->reinst = 0; xs->rel_req = 1;
          }
        }
      } else if (loc == 3) { /* present code: the context is cleared with the preparation open */
        ebar_dl_result irc = ebar_dl_invalidate(c, sid(xs, u), now);
        TR("      context cleared: ebar_dl_invalidate -> %s\n", rcname(irc));
        xs->pid = 0; xs->phys = PH_NONE; xs->rel_req = 1;
      } else
        TR("      present code: the preparation goes on\n");
      break;
    }
    case EV_N2FAIL: { /* an N2 handover trigger whose preparation fails; the UE stays */
      slot_t *xs = &g->u[u].s[k];
      ebar_dl_result irc = ebar_dl_invalidate(c, sid(xs, u), now);
      TR(" UE%d refresh%d: ebar_dl_invalidate -> %s; %s\n", u, k, rcname(irc),
         CF.f12fix ? "the material and its pair set stay" : "MATERIAL_ENDED (the pair set is dropped)");
      if (!CF.f12fix) xs->pairs = 0;
      xs->rel_req = 1;
      break;
    }
    case EV_NHOUT: { /* a test command takes the NH outside the account while the re-install is pending */
      slot_t *xs = &g->u[u].s[k];
      if (CF.f4fix || CF.b2) { TR(" UE%d NH_REFUSED_OUTSIDE_ACCOUNT\n", u); break; }
      xs->use++;
      TR(" UE%d the NH is taken and a key derived from it is sent outside the account\n", u);
      break;
    }
    case EV_PLAINHO: { /* a handover request of the UE while its re-install is pending */
      slot_t *xs = &g->u[u].s[k];
      if (CF.f4fix) { TR(" UE%d refused: a task that cannot carry it now\n", u); break; }
      xs->busy = 1;
      TR(" UE%d XN_HO_PLAIN: the UE is handed over without its task\n", u);
      break;
    }
    case EV_REOFFER: { /* a new offer on slot 0's material: its handle, bounds and pair set */
      slot_t *s0 = &g->u[u].s[0], *s1 = &g->u[u].s[1];
      const uint64_t d = now + due_off[(a >> 4) & 63], t0 = s0->t0;
      TR(" UE%d due=%llu (material of op%u, deadline %llu)\n", u, (unsigned long long)d, s0->op,
         (unsigned long long)(t0 + P.endp));
      size_t map[EBAR_DL_MAX], ncol = 0;
      ebar_dl_result rc = collect_checked(w, now, map, &ncol);
      s1->op = g->next_op++; s1->hdl = s0->hdl; s1->t0 = s0->t0; s1->pairs = s0->pairs; s1->gpairs = s0->gpairs;
      ebar_dl_task tk = {.id = sid(s1, u), .exposure = t0, .release = t0, .last_authorize = t0 + P.lasta,
                         .endpoint_deadline = t0 + P.endp, .issue_activation_budget = P.budget,
                         .occupancy = P.L, .jitter = P.J};
      rc = ebar_dl_register(c, &tk, now);
      TR("      ebar_dl_register op%u handle%u -> %s\n", s1->op, s1->hdl, rcname(rc));
      s1->st = ST_REF;
      if (rc == DL_OK) {
        ebar_dl_entry en[EBAR_DL_MAX];
        size_t ne = 0;
        for (size_t j = 0; j < c->count; j++) {
          const ebar_dl_record *v = &c->records[j];
          if (v->phase == DL_ARMED || v->phase == DL_RUNNING || v->task.id.operation == s1->op)
            en[ne++] = (ebar_dl_entry){v->task.id.operation, v->task.id.operation == s1->op ? d : v->due};
        }
        rc = ebar_dl_install(c, c->version, en, ne, now);
        TR("      ebar_dl_install -> %s\n", rcname(rc));
        if (rc == DL_OK) { s1->st = ST_ACC; g->u[u].m.qcell = g->u[u].m.cell; }
      }
      break;
    }
    case EV_REEST: { /* nr_ebar_dl_reestablished (adapter), from the handler at rrc_gNB.c */
      const int kk = armed_slot(w, a);
      if (kk < 0 && !CF.f5fix) { /* the present code: an UNARMED record is not requalified; the re-install meets
                                    the transient reason */
        for (int j = 0; j < CF.nr; j++) if (g->u[a].s[j].reinst) g->u[a].s[j].busy = 1;
        m->cell ^= 1; m->qcell = m->cell; m->rs_n++;
        TR(" REESTABLISHED_NOT_REQUALIFIED (record UNARMED)\n");
        break;
      }
      m->rp = 1; m->cell ^= 1; m->rwait = 0; m->rs_n++;
      if (kk >= 0) g->u[a].s[kk].rs_seen = 1;
      TR(" new DU context; REESTABLISH_REQUALIFY_PENDING\n");
      break;
    }
    case EV_RQOK: /* reestablish_refresh: qualification_check passes -> REESTABLISH_REQUALIFIED */
      m->rp = 0; m->qcell = m->cell;
      TR("\n");
      break;
    case EV_RQFAIL: { /* reestablish_refresh: a reason that does not clear: pending cleared, then invalidate */
      const int kk = armed_slot(w, a);
      m->rp = 0;
      if (kk >= 0) {
        ebar_dl_result rc = ebar_dl_invalidate(c, sid(&g->u[a].s[kk], a), now);
        TR(" ebar_dl_invalidate -> %s (result ignored)\n", rcname(rc));
        g->u[a].s[kk].rel_req = 1;
      } else
        TR("\n");
      break;
    }
    case EV_MQFAIL: { /* relocation_refresh: qualification_check fails -> ebar_dl_invalidate */
      const int kk = armed_slot(w, a);
      if (kk >= 0) {
        ebar_dl_result rc = ebar_dl_invalidate(c, sid(&g->u[a].s[kk], a), now);
        TR(" ebar_dl_invalidate -> %s\n", rcname(rc));
        g->u[a].s[kk].rel_req = 1;
        if (rc != DL_OK && CF.mq_fix) { TR("      relocation stays pending\n"); break; }
      } else
        TR("\n");
      m->pending = 0; m->booked = 0;
      break;
    }
  }
  if (GAP_TC) {
    int env_due = 0;
    for (uint64_t k = now; !GAP_FORCE && k < GAP_TC && !env_due; k += P.step) {
      g->now = (uint16_t)k;
      env_due = must_act_now(w);
    }
    g->now = (uint16_t)now;
    if (env_due)
      TR("        commit at the decision instant (a UE without faults must act before t=%llu)\n", (unsigned long long)GAP_TC);
    else {
      if (GAP_LATE) RP_BAD |= I_RPLATE;
      TR("        committed at t=%llu (%d unit(s) after the decision)%s\n", (unsigned long long)GAP_TC, CF.room_gap,
         GAP_LATE ? ": a re-planned start is not later than commit + guard" : "");
      g->now = (uint16_t)GAP_TC; g->ticked = 0;
      for (int v = 0; v < MAXO; v++) g->o[v].just = 0;
      for (int uu = 0; uu < MAXU; uu++) g->u[uu].m.just = 0;
      if (!LOG) { RS.gap_jumps++; RS.gap_late += GAP_LATE; }
    }
  }
  /* note terminal phases (for ABSORB and COMPLETE) */
  for (int uu = 0; uu < CF.nu; uu++)
    for (int kk = 0; kk < CF.nr; kk++) {
      slot_t *x = &g->u[uu].s[kk];
      if (x->st != ST_ACC || x->term)
        continue;
      const ebar_dl_record *r = ebar_dl_query(c, sid(x, uu));
      if (r && r->phase == DL_DONE) x->term = 1;
      if (r && r->phase == DL_FAILED) x->term = 2;
    }
  for (int uu = 0; CF.b2 && CF.f3fix && uu < CF.nu; uu++) /* a failure is reported before anything can collect it */
    for (int kk = 0; kk < CF.nr; kk++) {
      slot_t *x = &g->u[uu].s[kk];
      const ebar_dl_record *r = x->st == ST_ACC ? ebar_dl_query(c, sid(x, uu)) : NULL;
      if (r && r->phase == DL_FAILED) x->reported = 1;
    }
}

/* ------------------------------------------------------------------ invariants */
/* FEAS, as a specification: while the account is open, the worst-case occupancy of everything it has accepted
 * fits K - bg at every instant and C per start slot.  An ARMED reservation may start anywhere in [due, due+J] and
 * then holds for L; an authorized holding lasts until its reserved end, or without bound if its record failed with
 * the holding unresolved (isolation on); a booked ordinary handover holds until its end, or without bound after a
 * time-out (isolation on); a released holding keeps only its start slot. */
typedef struct { uint64_t lo, hi, sf, sl; } claim_t;
static int feas(const world_t *w)
{
  const ebar_dl_cell *c = &w->cell;
  claim_t v[64];
  int n = 0;
  const uint64_t INF = UINT64_MAX;
  for (size_t i = 0; i < c->count; i++) {
    const ebar_dl_record *r = &c->records[i];
    if (r->phase == DL_ARMED) {
      v[n++] = (claim_t){r->due, r->due + r->task.jitter + r->task.occupancy, r->due / c->slot,
                         (r->due + r->task.jitter) / c->slot};
    } else if (r->phase != DL_UNARMED && r->authorized_set) {
      claim_t x = {r->authorized, r->authorized, r->authorized / c->slot, r->authorized / c->slot};
      if (r->resource_held && !r->resource_released)
        x.hi = (r->phase == DL_FAILED && c->isolate_task_failure) ? INF : r->reserved_end;
      v[n++] = x;
    }
  }
  for (size_t i = 0; i < c->ord_count; i++) {
    const ebar_dl_ordinary *o = &c->ords[i];
    if (o->state == DL_ORD_FREE || o->state == DL_ORD_CANCELLED || o->carried)
      continue;
    claim_t x = {o->start, o->start, o->start / c->slot, o->start / c->slot};
    if (o->state == DL_ORD_BOOKED) x.hi = o->end;
    if (o->state == DL_ORD_TIMEOUT) x.hi = c->isolate_ordinary_overrun ? INF : o->end;
    v[n++] = x;
  }
  for (int i = 0; i < n; i++) {
    uint64_t cov = 0, st = 0;
    for (int j = 0; j < n; j++) {
      if (v[j].hi > v[j].lo && v[j].lo <= v[i].lo && v[i].lo < v[j].hi) cov++;
      if (v[j].sf <= v[i].sf && v[i].sf <= v[j].sl) st++;
    }
    if (v[i].hi > v[i].lo && cov > c->cap_k - c->bg) return 0;
    if (st > c->cap_c) return 0;
  }
  return 1;
}

static int now_gt(uint64_t a, uint64_t b) { return a > b; }

/* returns the violated invariant bit, or 0; `after_tick` enables G1; `final` the horizon checks */
static unsigned check(const world_t *w, int after_tick, int final)
{
  const ebar_dl_cell *c = &w->cell;
  const ghost_t *g = &w->g;
  unsigned bad = 0;
  int live = 0;
  int use_by_hdl[256] = {0};
  for (int u = 0; u < CF.nu; u++)
    for (int k = 0; k < CF.nr; k++) {
      const slot_t *s = &g->u[u].s[k];
      if (s->st == ST_NONE)
        continue;
      use_by_hdl[s->hdl] += s->use;
      const ebar_dl_record *r = ebar_dl_query(c, sid(s, u));
      const int L = live_phys(s->phys);
      live += L;
      const int held = r && r->resource_held && !r->resource_released;
      if (L && !held) bad |= I_SOUND;
      if (r && r->phase == DL_DONE && L) bad |= I_DONE;
      if (r && (r->resource_held && r->resource_released)) bad |= I_G3;
      if (r && r->resource_held && !r->authorized_set) bad |= I_G3;
      if ((int)s->should_hold != held) bad |= I_G3;
      if (s->term && r && (int)r->phase != (s->term == 1 ? DL_DONE : DL_FAILED)) bad |= I_ABSORB;
      if (s->pair_bad) bad |= I_PAIR;
      if (s->stale) bad |= I_STALE;
      if (s->lost) bad |= I_LOST;
      if (s->kind == K_XNR && s->use == 0 && r && r->phase == DL_FAILED && r->authorized_set && !c->broken && !s->ctxclr)
        bad |= I_PREC; /* a context clear (the UE object ends) is not an ending of the preparation */
      if (after_tick && s->st == ST_ACC && r && now_gt(g->now, r->task.endpoint_deadline)
          && !(r->security_confirmed || r->phase == DL_FAILED))
        bad |= I_G1;
      if (final && r && (r->phase == DL_ARMED || r->phase == DL_RUNNING)) bad |= I_TERM;
      if (final && CF.complete && !faulty_u(u) && s->st == ST_ACC && s->term != 1 && !(CF.reest && s->rs_seen)
          && !(CF.hold && u == 0 && k == 0))
        bad |= I_COMPLETE;
    }
  for (int h = 0; h < 256; h++)
    if (use_by_hdl[h] > 1) bad |= I_ONCE;
  for (int v = 0; v < CF.no; v++) {
    const ordg_t *o = &g->o[v];
    if (o->st == 0 || o->st == 2)
      continue;
    const ebar_dl_ordinary *x = ebar_dl_ordinary_query(c, oid(o, v));
    const int inflight = x && !x->carried && (x->state == DL_ORD_BOOKED || x->state == DL_ORD_TIMEOUT);
    if (o->phys == 1) {
      live++;
      if (!inflight) bad |= I_SOUND;
    }
    if ((int)o->should_hold != inflight) bad |= I_G3;
  }
  for (int u = 0; (CF.moves || CF.reest) && u < CF.nu; u++) { /* the UE's own move, the window */
    const moveg_t *m = &g->u[u].m;
    if (m->op) {
      const ebar_dl_ordinary *x = ebar_dl_ordinary_query(c, mid(m, u));
      const int inflight = x && !x->carried && (x->state == DL_ORD_BOOKED || x->state == DL_ORD_TIMEOUT);
      if (m->phys == 1) {
        live++;
        if (!inflight) bad |= I_SOUND;
      }
      if ((int)m->should_hold != inflight) bad |= I_G3;
    }
    int procs = m->in_ho;
    for (int k = 0; k < CF.nr; k++) procs += live_phys(g->u[u].s[k].phys);
    if (procs > 1) bad |= I_PERUE;
    if (m->qual_bad) bad |= I_QUAL;
    if (m->pend_bad) bad |= I_RPEND;
  }
  if ((uint64_t)live > c->cap_k - c->bg) bad |= I_CAP;
  if (!c->broken && !feas(w)) bad |= I_FEAS;
  return bad & CF.checks;
}

/* ------------------------------------------------------------------ state store */
typedef struct {
  uint64_t off;
  uint32_t parent;
  uint16_t len, ev;
} meta_t;
static uint8_t *arena;
static uint64_t arena_n, arena_cap;
static meta_t *meta;
static uint64_t nst, meta_cap;
static uint32_t *tab;
static uint64_t tab_cap;

static uint64_t hash_bytes(const uint8_t *p, size_t n)
{
  uint64_t h = 1469598103934665603ULL;
  for (size_t i = 0; i < n; i++) {
    h ^= p[i];
    h *= 1099511628211ULL;
  }
  h ^= h >> 29;
  h *= 0xbf58476d1ce4e5b9ULL;
  h ^= h >> 32;
  return h;
}
static void grow_tab(void)
{
  uint64_t nc = tab_cap ? tab_cap * 2 : (1u << 20);
  uint32_t *nt = malloc(nc * sizeof(uint32_t));
  if (!nt) { fprintf(stderr, "out of memory\n"); exit(3); }
  memset(nt, 0xff, nc * sizeof(uint32_t));
  for (uint64_t i = 0; i < nst; i++) {
    uint64_t h = hash_bytes(arena + meta[i].off, meta[i].len) & (nc - 1);
    while (nt[h] != UINT32_MAX) h = (h + 1) & (nc - 1);
    nt[h] = (uint32_t)i;
  }
  free(tab);
  tab = nt;
  tab_cap = nc;
}
/* inserts if new; returns 1 if new.  Exact: the bytes are compared on every hash match. */
static int insert(const buf_t *b, uint32_t parent, uint16_t ev)
{
  if ((nst + 1) * 2 > tab_cap) grow_tab();
  uint64_t h = hash_bytes(b->p, b->n) & (tab_cap - 1);
  while (tab[h] != UINT32_MAX) {
    const meta_t *m = &meta[tab[h]];
    if (m->len == b->n && !memcmp(arena + m->off, b->p, b->n)) return 0;
    h = (h + 1) & (tab_cap - 1);
  }
  if (nst + 1 > meta_cap) { /* only with OLD_STORE; otherwise meta is reserved at start for the whole bound */
#ifndef OLD_STORE
    return -1;
#endif
    meta_cap = meta_cap ? meta_cap * 2 : (1u << 20);
    meta = realloc(meta, meta_cap * sizeof(meta_t));
    if (!meta) { fprintf(stderr, "out of memory\n"); exit(3); }
  }
  if (arena_n + b->n > arena_cap) { /* grow by a quarter; a failed allocation ends the search as incomplete */
#ifndef OLD_STORE
    return -1;
#endif
    uint64_t nc = arena_cap ? arena_cap + arena_cap / 4 : (1u << 26);
    uint8_t *na = realloc(arena, nc);
    if (!na) return -1;
    arena = na;
    arena_cap = nc;
  }
  memcpy(arena + arena_n, b->p, b->n);
  meta[nst] = (meta_t){arena_n, parent, (uint16_t)b->n, ev};
  arena_n += b->n;
  tab[h] = (uint32_t)nst;
  nst++;
  return 1;
}

/* ------------------------------------------------------------------ setup, search, trace */
static void init_world(world_t *w)
{
  memset(w, 0, sizeof(*w));
  ebar_dl_result rc = ebar_dl_init(&w->cell, 1, P.slot, P.guard, 0, CF.C, CF.K, 0);
  if (rc != DL_OK) {
    fprintf(stderr, "ebar_dl_init -> %s\n", rcname(rc));
    exit(2);
  }
  /* the switches the adapter sets after ebar_dl_init */
  w->cell.isolate_task_failure = CF.iso;
  w->cell.isolate_ordinary_overrun = CF.iso;
  w->cell.resume_after_release = CF.resume && CF.iso;
  w->cell.retire_failed = CF.retire && CF.iso;
#ifdef EBAR_PARTB
  w->cell.collect_unauthorized_failed = CF.b2; /* OAI_EBAR_ARMED_FAILURE_FREE=1 */
#endif
  w->g.next_op = 1;
  w->g.next_oop = 1;
}

static void print_trace(uint32_t idx, uint16_t last_ev, FILE *f)
{
  uint16_t evs[4096];
  int n = 0;
  if (last_ev) evs[n++] = last_ev;
  for (uint32_t i = idx; i != 0 && n < 4096; i = meta[i].parent) evs[n++] = meta[i].ev;
  world_t w;
  init_world(&w);
  LOG = f;
  int shown = 0;
  for (int i = n - 1; i >= 0; i--) {
    if (EVT(evs[i]) == EV_ADV) { /* compact: print advances as one line */
      apply(&w, evs[i]);
      continue;
    }
    apply(&w, evs[i]);
    shown++;
  }
  LOG = NULL;
  fprintf(f, "trace length: %d transitions (%d not counting time advances)\n", n, shown);
}

/* ------------------------------------------------------------------ time-layered search (--layered 1)
 * The harness time `now` never decreases along a transition: ADVANCE adds one step, every other event keeps it.
 * A state whose time is t can therefore only be reached from states whose time is at most t, and the set of
 * reachable states is the union over t of the states of time t.  This search visits the same states as the
 * breadth-first search, one time value after the other: it closes the layer of time t under all events except
 * ADVANCE (exactly, with its own table), while the successors by ADVANCE go into the table of layer t+1; when
 * layer t is closed its states can never be reached again and its store is freed.  The store therefore holds two
 * layers at a time instead of every state.  The parent and event of every state are written to a file so that a
 * violation still gets its trace (a trace, not necessarily a shortest one, since the order is by time first).
 * The invariants are checked on every transition, as in the breadth-first search. */
typedef struct {
  uint8_t *arena;
  uint64_t an, acap, n, mcap, tcap;
  struct lmeta { uint64_t off, parent; uint16_t len, ev; } *m;
  uint32_t *tab;
} layer_t;
static void layer_open(layer_t *L, uint64_t bytes, uint64_t states)
{
  if (!L->arena) {
    L->acap = bytes; L->arena = reserve(bytes);
    L->mcap = states; L->m = reserve(states * sizeof(*L->m));
  }
  L->an = 0; L->n = 0;
  if (L->tab) free(L->tab);
  L->tcap = 1u << 16;
  L->tab = malloc(L->tcap * 4);
  memset(L->tab, 0xff, L->tcap * 4);
}
static void layer_release(layer_t *L) /* give the pages back; the reservation stays */
{
  madvise(L->arena, L->acap, MADV_DONTNEED);
  madvise(L->m, L->mcap * sizeof(*L->m), MADV_DONTNEED);
}
static void layer_grow(layer_t *L)
{
  uint64_t nc = L->tcap * 2;
  uint32_t *nt = malloc(nc * 4);
  if (!nt) { fprintf(stderr, "out of memory\n"); exit(3); }
  memset(nt, 0xff, nc * 4);
  for (uint64_t i = 0; i < L->n; i++) {
    uint64_t h = hash_bytes(L->arena + L->m[i].off, L->m[i].len) & (nc - 1);
    while (nt[h] != UINT32_MAX) h = (h + 1) & (nc - 1);
    nt[h] = (uint32_t)i;
  }
  free(L->tab); L->tab = nt; L->tcap = nc;
}
/* 1 new, 0 known, -1 store full */
static int layer_insert(layer_t *L, const buf_t *b, uint64_t parent, uint16_t ev)
{
  if ((L->n + 1) * 2 > L->tcap) layer_grow(L);
  uint64_t h = hash_bytes(b->p, b->n) & (L->tcap - 1);
  while (L->tab[h] != UINT32_MAX) {
    const struct lmeta *x = &L->m[L->tab[h]];
    if (x->len == b->n && !memcmp(L->arena + x->off, b->p, b->n)) return 0;
    h = (h + 1) & (L->tcap - 1);
  }
  if (L->n + 1 > L->mcap || L->an + b->n > L->acap) return -1;
  memcpy(L->arena + L->an, b->p, b->n);
  L->m[L->n] = (struct lmeta){L->an, parent, (uint16_t)b->n, ev};
  L->an += b->n;
  L->tab[h] = (uint32_t)L->n;
  L->n++;
  return 1;
}
/* mode 2: the successors by ADVANCE are not kept in memory but appended to a file (parent id, event, length, bytes);
 * when the current layer is closed its store is emptied and the file is read into it, with the same duplicate test,
 * so the next layer starts with exactly the states mode 1 would have put into its second table.  Only one layer is
 * in memory at a time. */
static int run_layered(const char *trace_file, double max_seconds, int mode)
{
  struct timespec t0, t1;
  clock_gettime(CLOCK_MONOTONIC, &t0);
  const uint64_t per_bytes = mode == 2 ? CF.max_bytes : CF.max_bytes / 2;
  const uint64_t per_states = mode == 2 ? CF.max_states : CF.max_states / 2;
  static layer_t A, Bl;
  layer_t *cur = &A, *nxt = &Bl;
  layer_open(cur, per_bytes, per_states);
  if (mode != 2) layer_open(nxt, per_bytes, per_states);
  char mpath[256], npath[256];
  snprintf(mpath, sizeof(mpath), "/tmp/explore_layers_%s_%d.bin", CF.label, (int)getpid());
  snprintf(npath, sizeof(npath), "/tmp/explore_next_%s_%d.bin", CF.label, (int)getpid());
  FILE *mf = fopen(mpath, "w+b"); /* global id -> (parent global id, event): 10 bytes per state */
  if (!mf) { perror("layer file"); exit(3); }
  FILE *nf = NULL;
  uint64_t next_written = 0;
  if (mode == 2) { nf = fopen(npath, "w+b"); if (!nf) { perror("next-layer file"); exit(3); } }
  static uint8_t sb[1 << 16];
  buf_t b = {sb, 0, sizeof(sb)};
  world_t w, x;
  init_world(&w);
  ser_world(&w, &b);
  layer_insert(cur, &b, 0, 0);
  uint64_t base = 0;          /* global id of the first state of the current layer */
  uint64_t total = 0, transitions = 0, finals = 0, maxlayer = 0, layers = 0, peak_bytes = 0;
  unsigned viol = 0;
  uint64_t viol_parent = 0;
  uint16_t viol_ev = 0;
  int complete_search = 1, stop_time = 0;
  uint16_t ev[512];
  static uint64_t layer_sizes[4096];
  for (;;) {
    /* close the current layer; successors by ADVANCE go to the next layer, whose ids start after this one's */
    for (uint64_t i = 0; i < cur->n && !viol && complete_search; i++) {
      if (max_seconds > 0 && (i & 0xfffff) == 0) {
        clock_gettime(CLOCK_MONOTONIC, &t1);
        if ((t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9 > max_seconds) { complete_search = 0; stop_time = 1; break; }
      }
      des_world(cur->arena + cur->m[i].off, &w);
#ifdef SELFCHECK
      { static uint8_t sb2[1 << 16]; buf_t b2 = {sb2, 0, sizeof(sb2)}; ser_world(&w, &b2);
        if (b2.n != cur->m[i].len || memcmp(b2.p, cur->arena + cur->m[i].off, b2.n)) { fprintf(stderr, "SELFCHECK failed\n"); exit(4); } }
#endif
      const int n = gen(&w, ev);
      if (n == 0) {
        if (w.g.now >= CF.H && w.g.ticked) {
          finals++; room_final_stats(&w);
          unsigned bad = check(&w, 1, 1);
          if (bad) { viol = bad; viol_parent = base + i; viol_ev = 0; }
        } else if (I_DEADLOCK & CF.checks) { viol = I_DEADLOCK; viol_parent = base + i; viol_ev = 0; }
        continue;
      }
      for (int j = 0; j < n; j++) {
        x = w;
        apply(&x, ev[j]);
        transitions++;
        unsigned bad = check(&x, EVT(ev[j]) == EV_TICK, 0) | (RP_BAD & CF.checks);
        if (bad) { viol = bad; viol_parent = base + i; viol_ev = ev[j]; break; }
        ser_world(&x, &b);
        /* parent ids of the next layer are global ids of this layer; resolved below when this layer is final */
        int r;
        if (EVT(ev[j]) == EV_ADV && mode == 2) {
          const uint64_t pid = base + i;
          const uint16_t len = (uint16_t)b.n, e = ev[j];
          fwrite(&pid, 8, 1, nf); fwrite(&e, 2, 1, nf); fwrite(&len, 2, 1, nf); fwrite(b.p, b.n, 1, nf);
          next_written++;
          r = 1;
        } else
          r = EVT(ev[j]) == EV_ADV ? layer_insert(nxt, &b, base + i, ev[j]) : layer_insert(cur, &b, base + i, ev[j]);
        if (r < 0) { complete_search = 0; break; }
      }
      const uint64_t bytes = mode == 2 ? cur->an + cur->n * (sizeof(struct lmeta) + 8)
                                       : cur->an + nxt->an + (cur->n + nxt->n) * (sizeof(struct lmeta) + 8);
      if (bytes > peak_bytes) peak_bytes = bytes;
    }
    /* write this layer's (parent, event) records, in local order = global order */
    for (uint64_t i = 0; i < cur->n; i++) { fwrite(&cur->m[i].parent, 8, 1, mf); fwrite(&cur->m[i].ev, 2, 1, mf); }
    total += cur->n;
    if (cur->n > maxlayer) maxlayer = cur->n;
    if (layers < 4096) layer_sizes[layers] = cur->n;
    layers++;
    if (mode == 2) {
      if (viol || !complete_search || next_written == 0) break;
      base += cur->n;
      layer_release(cur);
      layer_open(cur, per_bytes, per_states);
      fflush(nf);
      rewind(nf);
      static uint8_t rb[1 << 16];
      for (uint64_t k = 0; k < next_written; k++) {
        uint64_t pid; uint16_t e, len;
        if (fread(&pid, 8, 1, nf) != 1 || fread(&e, 2, 1, nf) != 1 || fread(&len, 2, 1, nf) != 1 || fread(rb, len, 1, nf) != 1) {
          fprintf(stderr, "next-layer file read error\n"); exit(3);
        }
        buf_t rbuf = {rb, len, sizeof(rb)};
        if (layer_insert(cur, &rbuf, pid, e) < 0) { complete_search = 0; break; }
      }
      if (!complete_search) break;
      fclose(nf);
      nf = fopen(npath, "w+b");
      if (!nf) { perror("next-layer file"); exit(3); }
      next_written = 0;
      continue;
    }
    if (viol || !complete_search || nxt->n == 0) break;
    base += cur->n;
    layer_t *tmp = cur; cur = nxt; nxt = tmp;
    layer_release(nxt);
    layer_open(nxt, per_bytes, per_states);
  }
  if (nf) { fclose(nf); remove(npath); }
  if (!viol && complete_search) total += 0;
  clock_gettime(CLOCK_MONOTONIC, &t1);
  const double secs = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
  char vs[128] = "none";
  if (viol) {
    vs[0] = 0;
    for (unsigned bit = 1; bit <= I_SETTLE; bit <<= 1)
      if (viol & bit) { if (vs[0]) strcat(vs, "+"); strcat(vs, inv_name(bit)); }
  }
  printf("RESULT label=%s profile=%s ues=%d refreshes=%d ord=%d K=%llu C=%llu fault=0x%x rides=%u dup=%d "
         "offer_max=%llu horizon=%llu dues=%d iso=%d resume=%d retire=%d complete=%d dupmat=%d moves=%d mv_max=%d mv_arm=%d checks=0x%x "
         "search=time_layered states=%llu transitions=%llu final_states=%llu layers=%llu largest_layer=%llu "
         "complete_search=%d violation=%s peak_store_bytes=%llu time_s=%.2f\n",
         CF.label, P.name, CF.nu, CF.nr, CF.no, (unsigned long long)CF.K, (unsigned long long)CF.C, CF.fault,
         CF.rides, CF.dup, (unsigned long long)CF.offer_max, (unsigned long long)CF.H, ndue, CF.iso, CF.resume,
         CF.retire, CF.complete, CF.dupmat, CF.moves, CF.mv_max, CF.mv_arm, CF.checks, (unsigned long long)total, (unsigned long long)transitions,
         (unsigned long long)finals, (unsigned long long)layers, (unsigned long long)maxlayer,
         complete_search && !viol ? 1 : 0, vs, (unsigned long long)peak_bytes, secs);
  print_room();
  printf("LAYERS label=%s stopped_by=%s", CF.label, viol ? "violation" : stop_time ? "time" : complete_search ? "none" : "store");
  for (uint64_t d = 0; d < layers && d < 4096; d++) printf("%s%llu", d ? "," : " ", (unsigned long long)layer_sizes[d]);
  printf("\n");
  if (viol) { /* follow the parents through the file, then replay from the initial state */
    uint16_t evs[8192];
    int n = 0;
    if (viol_ev) evs[n++] = viol_ev;
    fflush(mf);
    for (uint64_t id = viol_parent; id != 0 && n < 8192;) {
      uint64_t parent; uint16_t e;
      fseeko(mf, (off_t)(id * 10), SEEK_SET);
      if (fread(&parent, 8, 1, mf) != 1 || fread(&e, 2, 1, mf) != 1) break;
      evs[n++] = e;
      id = parent;
    }
    FILE *f = trace_file ? fopen(trace_file, "w") : stdout;
    if (!f) f = stdout;
    fprintf(f, "# %s: trace to a violation of %s (time-layered search)\n", CF.label, vs);
    world_t r;
    init_world(&r);
    LOG = f;
    for (int i = n - 1; i >= 0; i--) apply(&r, evs[i]);
    LOG = NULL;
    fprintf(f, "trace length: %d transitions\n", n);
    if (f != stdout) fclose(f);
  }
  fclose(mf);
  remove(mpath);
  return 0;
}

static void usage(void)
{
  fprintf(stderr,
          "explore --label L [--profile S|R] --ues N --refreshes R --ord O --K K --C C --fault MASK --rides MASK\n"
          "        --dup 1|2 --offer-max T [--horizon H] --iso 0|1 --resume 0|1 --retire 0|1 --complete 0|1\n"
          "        [--dupmat 1] [--dues n] [--checks MASK] [--max-states N] [--max-mb MB] [--trace FILE]\n"
          "        [--moves 1] [--mv-max N] [--mv-arm 0|1|2] [--layered 1|2] [--max-seconds S]\n"
          "        [--room 0|1] [--room-arm LABEL] [--room-margin M] [--due-list d1,d2,...]\n");
  exit(1);
}

int main(int argc, char **argv)
{
  P = PROF_S;
  CF = (config_t){.nu = 2, .nr = 1, .no = 0, .K = 1, .C = 2, .fault = 0, .rides = 1, .dup = 1, .offer_max = 2,
                  .H = 0, .iso = 1, .resume = 1, .retire = 1, .complete = 0, .checks = 0x3ffffff, .f1fix = 1, .f2fix = 1, .f3fix = 1, .f4fix = 1, .f5fix = 1, .f7fix = 1,
                  .f9fix = 1, .r2fix = 1, .f12fix = 1, .f13fix = 1, .mq_fix = 1, .rs_max = 1, .rwait_max = 1, .issue_check = -1,
                  .max_states = 200000000ULL, .max_bytes = 5000ULL << 20, .label = "-", .mv_max = 2};
  const char *trace_file = NULL, *dump_file = NULL;
  double max_seconds = 0; /* 0: no wall-clock limit */
  int layered = 0;        /* 1: time-layered search (see run_layered) */
  for (int i = 1; i < argc; i++) {
    const char *o = argv[i];
    if (i + 1 >= argc) usage();
    const char *v = argv[++i];
    if (!strcmp(o, "--label")) CF.label = v;
    else if (!strcmp(o, "--profile")) P = !strcmp(v, "R") ? PROF_R : PROF_S;
    else if (!strcmp(o, "--ues")) CF.nu = atoi(v);
    else if (!strcmp(o, "--refreshes")) CF.nr = atoi(v);
    else if (!strcmp(o, "--ord")) CF.no = atoi(v);
    else if (!strcmp(o, "--K")) CF.K = strtoull(v, 0, 0);
    else if (!strcmp(o, "--C")) CF.C = strtoull(v, 0, 0);
    else if (!strcmp(o, "--fault")) CF.fault = (unsigned)strtoul(v, 0, 0);
    else if (!strcmp(o, "--rides")) CF.rides = (unsigned)strtoul(v, 0, 0);
    else if (!strcmp(o, "--dup")) CF.dup = atoi(v);
    else if (!strcmp(o, "--offer-max")) CF.offer_max = strtoull(v, 0, 0);
    else if (!strcmp(o, "--horizon")) CF.H = strtoull(v, 0, 0);
    else if (!strcmp(o, "--iso")) CF.iso = atoi(v);
    else if (!strcmp(o, "--resume")) CF.resume = atoi(v);
    else if (!strcmp(o, "--retire")) CF.retire = atoi(v);
    else if (!strcmp(o, "--complete")) CF.complete = atoi(v);
    else if (!strcmp(o, "--dupmat")) CF.dupmat = atoi(v);
    else if (!strcmp(o, "--moves")) CF.moves = atoi(v);
    else if (!strcmp(o, "--mv-max")) CF.mv_max = atoi(v);
    else if (!strcmp(o, "--mv-arm")) CF.mv_arm = atoi(v);
    else if (!strcmp(o, "--room")) CF.room = atoi(v);
    else if (!strcmp(o, "--room-arm")) CF.room_arm = v;
    else if (!strcmp(o, "--room-gap")) CF.room_gap = atoi(v);
    else if (!strcmp(o, "--mq-fix")) CF.mq_fix = atoi(v);
    else if (!strcmp(o, "--reest")) CF.reest = atoi(v);
    else if (!strcmp(o, "--b1")) CF.b1 = atoi(v);
    else if (!strcmp(o, "--b1-arm")) CF.b1_arm = atoi(v);
    else if (!strcmp(o, "--b2")) CF.b2 = atoi(v);
    else if (!strcmp(o, "--reoffer")) CF.reoffer = atoi(v);
    else if (!strcmp(o, "--reoffer-arm")) CF.reoffer_arm = atoi(v);
    else if (!strcmp(o, "--hold")) CF.hold = atoi(v);
    else if (!strcmp(o, "--present")) { if (atoi(v)) CF.f1fix = CF.f2fix = CF.f3fix = CF.f4fix = CF.f5fix = CF.f7fix
                                                  = CF.f9fix = CF.r2fix = CF.f12fix = CF.f13fix = 0; }
    else if (!strcmp(o, "--f13-fix")) CF.f13fix = atoi(v);
    else if (!strcmp(o, "--f12-fix")) CF.f12fix = atoi(v);
    else if (!strcmp(o, "--f1-fix")) CF.f1fix = atoi(v);
    else if (!strcmp(o, "--f2-fix")) CF.f2fix = atoi(v);
    else if (!strcmp(o, "--f3-fix")) CF.f3fix = atoi(v);
    else if (!strcmp(o, "--f4-fix")) CF.f4fix = atoi(v);
    else if (!strcmp(o, "--f5-fix")) CF.f5fix = atoi(v);
    else if (!strcmp(o, "--f7-fix")) CF.f7fix = atoi(v);
    else if (!strcmp(o, "--f9-fix")) CF.f9fix = atoi(v);
    else if (!strcmp(o, "--r2-fix")) CF.r2fix = atoi(v);
    else if (!strcmp(o, "--late-tick")) CF.late_tick = atoi(v);
    else if (!strcmp(o, "--rs-max")) CF.rs_max = atoi(v);
    else if (!strcmp(o, "--rwait-max")) CF.rwait_max = atoi(v);
    else if (!strcmp(o, "--issue-check")) CF.issue_check = atoi(v);
    else if (!strcmp(o, "--re-noblock")) CF.re_noblock = atoi(v);
    else if (!strcmp(o, "--room-gapchk")) CF.room_gapchk = atoi(v);
    else if (!strcmp(o, "--room-margin")) { CF.room_margin = strtoull(v, 0, 0); CF.room_margin_set = 1; }
    else if (!strcmp(o, "--due-list")) CF.due_list = v;
    else if (!strcmp(o, "--dues")) CF.nodue = (unsigned)atoi(v);
    else if (!strcmp(o, "--checks")) CF.checks = (unsigned)strtoul(v, 0, 0);
    else if (!strcmp(o, "--max-states")) CF.max_states = strtoull(v, 0, 0);
    else if (!strcmp(o, "--max-mb")) CF.max_bytes = strtoull(v, 0, 0) << 20;
    else if (!strcmp(o, "--trace")) trace_file = v;
    else if (!strcmp(o, "--max-seconds")) max_seconds = strtod(v, 0);
    else if (!strcmp(o, "--dump")) dump_file = v;
    else if (!strcmp(o, "--layered")) layered = atoi(v);
    else usage();
  }
#ifndef OLD_STORE
  if (!layered)
  {
    arena_cap = CF.max_bytes + (1ULL << 30);          /* the bound is checked after each expansion: 1 GB margin */
    arena = reserve(arena_cap);
    meta_cap = CF.max_states + (1u << 20);
    meta = reserve(meta_cap * sizeof(meta_t));
  }
#endif
  if (CF.nu < 0 || CF.nu > MAXU || CF.nr < 1 || CF.nr > MAXR || CF.no < 0 || CF.no > MAXO) usage();
  /* due offsets: every multiple of the step in [guard+step, last_authorize-J] (install refuses the others) */
  ndue = 0;
  for (uint64_t d = P.step; d + P.J <= P.lasta && ndue < 64; d += P.step)
    if (d > P.guard) due_off[ndue++] = d;
  if (CF.nodue && CF.nodue < (unsigned)ndue) { /* spread a reduced set over the window, both ends included */
    uint64_t full[64];
    int nf = ndue;
    memcpy(full, due_off, sizeof(full));
    ndue = (int)CF.nodue;
    for (int i = 0; i < ndue; i++) due_off[i] = full[ndue == 1 ? 0 : (int)((uint64_t)i * (nf - 1) / (ndue - 1))];
  }
  if (CF.due_list) { /* explicit due offsets (each must be a legal offset of the profile) */
    ndue = 0;
    for (const char *q = CF.due_list; *q && ndue < 64;) {
      char *e2;
      const uint64_t d = strtoull(q, &e2, 10);
      if (e2 == q || d <= P.guard || d + P.J > P.lasta || d % P.step) usage();
      due_off[ndue++] = d;
      q = *e2 == ',' ? e2 + 1 : e2;
    }
  }
  if (CF.issue_check < 0) CF.issue_check = CF.reest; /* the backstop is modelled with the window */
#ifndef EBAR_PARTB
  if (CF.b1 || CF.b2) { fprintf(stderr, "--b1/--b2 need a build with -DEBAR_PARTB\n"); exit(2); }
#endif
  if (CF.reoffer && CF.nr != 2) usage();
  /* the CU's room_prm (the adapter) in the profile's unit */
  if (P.name[0] == 'S')
    RPRM = (ebar_room_params){.step = 1, .margin = 3, .envelope = P.ordenv, .min_after_exposure = 1,
                              .ord_ctx_tag = EBAR_ORD_CTX_TAG};
  else
    RPRM = (ebar_room_params){.step = 100, .margin = 800, .envelope = P.ordenv, .min_after_exposure = 40,
                              .ord_ctx_tag = EBAR_ORD_CTX_TAG};
  if (CF.room_margin_set) RPRM.margin = CF.room_margin;
  /* horizon: after the last deadline and after the latest reserved end (start at last_authorize, holding L) */
  if (!CF.H) {
    const uint64_t tail = (P.endp + 2 * P.step > P.lasta + P.L + P.step) ? P.endp + 2 * P.step : P.lasta + P.L + P.step;
    CF.H = CF.offer_max + (CF.nr - 1) * (P.endp + P.step) + tail;
  }
  if (CF.nr == 2 && !CF.H) usage();
  if (layered) return run_layered(trace_file, max_seconds, layered);

  struct timespec t0, t1;
  clock_gettime(CLOCK_MONOTONIC, &t0);
  static uint8_t sb[1 << 16];
  buf_t b = {sb, 0, sizeof(sb)};
  world_t w, x;
  init_world(&w);
  ser_world(&w, &b);
  insert(&b, 0, 0);
  uint64_t transitions = 0, finals = 0, maxdepth = 0;
  unsigned viol = 0;
  uint32_t viol_parent = 0;
  uint16_t viol_ev = 0;
  int complete_search = 1;
  uint16_t ev[512];
  /* depth bookkeeping: states are numbered in BFS order, so a depth boundary is a state index */
  uint64_t depth_end = 1, depth = 0;
  static uint64_t level_end[4096]; /* number of states stored up to and including each BFS level */
  level_end[0] = 1;
  int stop_time = 0;
  for (uint64_t i = 0; i < nst; i++) {
    if (i == depth_end) {
      depth++;
      depth_end = nst;
      if (depth < 4096) level_end[depth] = nst;
    }
    if (max_seconds > 0 && (i & 0xfffff) == 0) {
      clock_gettime(CLOCK_MONOTONIC, &t1);
      if ((t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9 > max_seconds) { complete_search = 0; stop_time = 1; break; }
    }
    des_world(arena + meta[i].off, &w);
#ifdef SELFCHECK
    { /* the serialization is a bijection on the states reached */
      static uint8_t sb2[1 << 16];
      buf_t b2 = {sb2, 0, sizeof(sb2)};
      ser_world(&w, &b2);
      if (b2.n != meta[i].len || memcmp(b2.p, arena + meta[i].off, b2.n)) { fprintf(stderr, "SELFCHECK failed\n"); exit(4); }
    }
#endif
    const int n = gen(&w, ev);
    if (n == 0) {
      if (w.g.now >= CF.H && w.g.ticked) {
        finals++; room_final_stats(&w);
        unsigned bad = check(&w, 1, 1);
        if (bad) { viol = bad; viol_parent = (uint32_t)i; viol_ev = 0; break; }
      } else {
        viol = I_DEADLOCK & CF.checks; viol_parent = (uint32_t)i; viol_ev = 0;
        if (viol) break;
      }
      continue;
    }
    for (int j = 0; j < n; j++) {
      x = w;
      apply(&x, ev[j]);
      transitions++;
      unsigned bad = check(&x, EVT(ev[j]) == EV_TICK, 0) | (RP_BAD & CF.checks);
      if (bad) { viol = bad; viol_parent = (uint32_t)i; viol_ev = ev[j]; break; }
      ser_world(&x, &b);
      if (insert(&b, (uint32_t)i, ev[j]) < 0) { complete_search = 0; break; }
    }
    if (viol || !complete_search) break;
    if (depth > maxdepth) maxdepth = depth;
    if (nst >= CF.max_states || arena_n + nst * (sizeof(meta_t) + 8) >= CF.max_bytes) { complete_search = 0; break; }
  }
  clock_gettime(CLOCK_MONOTONIC, &t1);
  const double secs = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
  char vs[128] = "none";
  if (viol) {
    vs[0] = 0;
    for (unsigned bit = 1; bit <= I_SETTLE; bit <<= 1)
      if (viol & bit) { if (vs[0]) strcat(vs, "+"); strcat(vs, inv_name(bit)); }
  }
  printf("RESULT label=%s profile=%s ues=%d refreshes=%d ord=%d K=%llu C=%llu fault=0x%x rides=%u dup=%d "
         "offer_max=%llu horizon=%llu dues=%d iso=%d resume=%d retire=%d complete=%d dupmat=%d moves=%d mv_max=%d mv_arm=%d checks=0x%x "
         "states=%llu transitions=%llu final_states=%llu depth=%llu complete_search=%d violation=%s "
         "bytes=%llu time_s=%.2f\n",
         CF.label, P.name, CF.nu, CF.nr, CF.no, (unsigned long long)CF.K, (unsigned long long)CF.C, CF.fault,
         CF.rides, CF.dup, (unsigned long long)CF.offer_max, (unsigned long long)CF.H, ndue, CF.iso, CF.resume,
         CF.retire, CF.complete, CF.dupmat, CF.moves, CF.mv_max, CF.mv_arm, CF.checks, (unsigned long long)nst, (unsigned long long)transitions,
         (unsigned long long)finals, (unsigned long long)maxdepth, complete_search && !viol ? 1 : 0, vs,
         (unsigned long long)arena_n, secs);
  print_room();
  /* states per BFS level (the last level listed may be incomplete when the search stopped) */
  printf("LEVELS label=%s stopped_by=%s", CF.label, viol ? "violation" : stop_time ? "time" : complete_search ? "none" : "store");
  for (uint64_t d = 1; d <= depth && d < 4096; d++) printf("%s%llu", d == 1 ? " " : ",", (unsigned long long)(level_end[d] - level_end[d - 1]));
  printf("\n");
  if (dump_file) { /* every stored state in BFS order: 2-byte length, then the serialized bytes */
    FILE *f = fopen(dump_file, "wb");
    for (uint64_t i = 0; f && i < nst; i++) { fwrite(&meta[i].len, 2, 1, f); fwrite(arena + meta[i].off, meta[i].len, 1, f); }
    if (f) fclose(f);
  }
  if (viol) {
    FILE *f = trace_file ? fopen(trace_file, "w") : stdout;
    if (!f) f = stdout;
    fprintf(f, "# %s: shortest trace to a violation of %s (breadth-first search)\n", CF.label, vs);
    print_trace(viol_parent, viol_ev, f);
    if (f != stdout) fclose(f);
  }
  return 0;
}
