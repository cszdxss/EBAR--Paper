/* Exhaustive exploration of the release-state table nr_ebar_release_state.h.
 *
 * One F1 association (1) whose epoch changes (loss and re-establishment, or closed), two DU UE identifiers (1, 2)
 * that the DU may give to a new context after releasing the old one, two UE objects (A = 11, B = 12) and the
 * "no object" case (0, a command for an unknown CU UE number).  The explorer plays the CU callers (every call of
 * ebar_rs_begin with every object, identifier and expected epoch, the transport refusing the command, the release
 * of the wire key when a new DU context is learned) and the DU (it answers each command it received with one
 * Release Complete, in order per identifier, may answer twice, and sends unsolicited Release Completes for an
 * identifier without a command).  Breadth-first search, exact state storage, bounded by the number of commands,
 * epoch changes and new DU contexts, and by time (max age 0 or 2 units).
 *
 * Properties, checked on every transition:
 *   RS1  a match of ebar_rs_complete() never certifies a live DU context: the Complete is the DU's answer to a
 *        command for the current context of that identifier on the current epoch, or that context has already been
 *        released.  (A duplicate or unsolicited Complete may match a later command for an already released context;
 *        the count of such matches is reported.)
 *   RS2  a live DU context with an outstanding command is not commanded again (ebar_rs_begin answers SEND), unless
 *        the age floor declared that command not transmitted (max age > 0 and older than it);
 *   RS3  ALREADY_RELEASED is answered only for a DU context (the current context of that identifier on the current
 *        epoch) that a command of some object has released, as answered by the DU's Release Complete;
 *   RS4  the DU's answer to a command of one object never completes an entry opened for another object (checked
 *        with OBJCHECK; the count of such completions is reported in every run).
 *
 * Usage: rs_explore MAXAGE [MAXCMDS]
 */
#include "nr_ebar_release_state.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define HT 5
static uint64_t MAXAGE;
static int MAXCMD;
static int DUPS; /* 1: the DU may repeat a Release Complete at any later time (not possible on one SCTP association) */
static uint64_t MAXST;
static int ORDER = 1;
static int OBJCHECK; /* 1: stop at the first match that completes an entry opened for another object */
static uint64_t OBJ_MISMATCH;
static int COMPLETE = 1;

typedef struct __attribute__((packed)) {
  uint8_t used, epoch, du, inc, object, answered_n;
  uint16_t serial;
  uint8_t tcmd;
} dcmd_t; /* a command the DU received (transmitted) */
typedef struct __attribute__((packed)) {
  uint8_t now, cur_epoch, last_epoch, open, epoch_changes, learned, cmds;
  uint8_t inc[3];
  uint8_t released_by[3]; /* object whose command released the current incarnation of the identifier (255 none) */
  dcmd_t d[8];
  uint8_t echo_n;
  uint8_t matched_nonanswer; /* matches of a duplicate or unsolicited Complete (recorded, see RS1) */
} ghost_t;
typedef struct {
  ebar_rs_table t;
  ghost_t g;
} world_t;

typedef struct { uint8_t *p; size_t n, cap; } buf_t;
static void put(buf_t *b, const void *x, size_t n) { if (b->n + n > b->cap) exit(2); memcpy(b->p + b->n, x, n); b->n += n; }
#define PUT(b, v) do { __typeof__(v) _t = (v); put((b), &_t, sizeof(_t)); } while (0)
typedef struct { const uint8_t *p; size_t i; } rd_t;
#define GET(r, v) do { memcpy(&(v), (r)->p + (r)->i, sizeof(v)); (r)->i += sizeof(v); } while (0)
/* every field of every used entry, with its index (the slot choice of ebar_rs_begin depends on positions) */
static void ser(const world_t *w, buf_t *b)
{
  b->n = 0;
  PUT(b, w->t.next_serial);
  for (int i = 0; i < EBAR_RS_MAX; i++) {
    const ebar_rs_entry *e = &w->t.e[i];
    if (!e->used) continue;
    PUT(b, (uint16_t)i); PUT(b, e->serial); PUT(b, e->object); PUT(b, e->assoc); PUT(b, e->epoch); PUT(b, e->du_ue_id);
    PUT(b, e->cu_ue_id); PUT(b, (uint8_t)e->phase); PUT(b, e->sender); PUT(b, (uint8_t)e->rrc_container); PUT(b, e->cookie);
    PUT(b, e->t_cmd_ns); PUT(b, e->t_end_ns);
  }
  PUT(b, (uint16_t)0xffff);
  put(b, &w->g, sizeof(w->g));
}
static void des(const uint8_t *p, world_t *w)
{
  memset(w, 0, sizeof(*w));
  rd_t r = {p, 0};
  GET(&r, w->t.next_serial);
  for (;;) {
    uint16_t i; uint8_t u8;
    GET(&r, i);
    if (i == 0xffff) break;
    ebar_rs_entry *e = &w->t.e[i];
    e->used = true;
    GET(&r, e->serial); GET(&r, e->object); GET(&r, e->assoc); GET(&r, e->epoch); GET(&r, e->du_ue_id);
    GET(&r, e->cu_ue_id); GET(&r, u8); e->phase = u8; GET(&r, e->sender); GET(&r, u8); e->rrc_container = u8; GET(&r, e->cookie);
    GET(&r, e->t_cmd_ns); GET(&r, e->t_end_ns);
  }
  memcpy(&w->g, r.p + r.i, sizeof(w->g));
}

enum { E_TICK = 1, E_BEGIN, E_BEGIN_REFUSED, E_COMPLETE, E_DUPCOMPLETE, E_ECHO, E_LEARN, E_EPOCH, E_CLOSE };
static const char *en[] = {"?", "ADVANCE", "BEGIN(sent)", "BEGIN(transport refuses)", "DU_RELEASE_COMPLETE",
                           "DU_DUPLICATE_COMPLETE", "DU_UNSOLICITED_COMPLETE", "NEW_DU_CONTEXT", "ASSOC_NEW_EPOCH",
                           "ASSOC_CLOSED"};
#define EV(t, a) (((uint32_t)(t) << 16) | (uint32_t)(a))
static const char *VIOL;
static FILE *LOG;
static uint64_t NONANSWER_MATCHES;

static uint64_t epoch_now(const ghost_t *g) { return g->open ? g->cur_epoch : 0; }

static int gen(const world_t *w, uint32_t *ev)
{
  const ghost_t *g = &w->g;
  int n = 0;
  if (g->now < HT) ev[n++] = EV(E_TICK, 0);
  if (g->cmds < MAXCMD)
    for (int obj = 0; obj < 3; obj++)
      for (int du = 1; du <= 2; du++)
        for (int ex = 0; ex < 3; ex++) { /* expected epoch: 0 (the context holding the id now), current, previous */
          if (ex == 2 && g->cur_epoch < 2) continue;
          const int a = obj | (du << 2) | (ex << 4);
          ev[n++] = EV(E_BEGIN, a);
          ev[n++] = EV(E_BEGIN_REFUSED, a);
        }
  for (int i = 0; i < 8; i++) {
    const dcmd_t *c = &g->d[i];
    if (!c->used || !g->open || c->epoch != g->cur_epoch) continue;
    /* the DU answers the oldest unanswered command of an identifier first */
    int older = 0;
    for (int j = 0; j < i; j++)
      if (g->d[j].used && g->d[j].du == c->du && g->d[j].epoch == c->epoch && g->d[j].answered_n == 0) older = 1;
    /* ORDER 1: the DU's answers for one identifier arrive in command order; ORDER 0: any delay (an answer may be
     * overtaken by later answers and by other UEs' messages) */
    if (c->answered_n == 0 && (!older || !ORDER)) ev[n++] = EV(E_COMPLETE, i);
    if (c->answered_n == 1 && DUPS) ev[n++] = EV(E_DUPCOMPLETE, i);
  }
  if (g->open && g->echo_n < 2)
    for (int du = 1; du <= 2; du++) {
      int pending = 0;
      for (int i = 0; i < 8; i++)
        if (g->d[i].used && g->d[i].du == du && g->d[i].epoch == g->cur_epoch && g->d[i].answered_n == 0) pending = 1;
      if (!pending) ev[n++] = EV(E_ECHO, du);
    }
  if (g->open && g->learned < 2)
    for (int du = 1; du <= 2; du++) {
      int pending = 0;
      for (int i = 0; i < 8; i++)
        if (g->d[i].used && g->d[i].du == du && g->d[i].epoch == g->cur_epoch && g->d[i].answered_n == 0) pending = 1;
      if (!pending) ev[n++] = EV(E_LEARN, du); /* the DU gives the id to a new context only after releasing the old */
    }
  if (g->epoch_changes < 2) { ev[n++] = EV(E_EPOCH, 0); if (g->open) ev[n++] = EV(E_CLOSE, 0); }
  return n;
}

static void apply(world_t *w, uint32_t e)
{
  ghost_t *g = &w->g;
  ebar_rs_table *t = &w->t;
  const int ty = (int)(e >> 16), a = (int)(e & 0xffff);
  const uint64_t now = g->now;
  if (LOG) fprintf(LOG, "t=%u %-26s", g->now, en[ty]);
  switch (ty) {
    case E_TICK: g->now++; if (LOG) fprintf(LOG, "\n"); break;
    case E_BEGIN:
    case E_BEGIN_REFUSED: {
      const int obj = a & 3, du = (a >> 2) & 3, ex = (a >> 4) & 3;
      const uint64_t object = obj ? 10 + obj : 0;
      const uint64_t expected = ex == 0 ? 0 : ex == 1 ? g->cur_epoch : (uint64_t)(g->cur_epoch - 1);
      /* RS2: is a transmitted command for this DU context outstanding and younger than the floor? */
      int outstanding_young = 0;
      for (int i = 0; i < 8; i++) {
        const dcmd_t *c = &g->d[i];
        if (c->used && c->du == du && c->epoch == g->cur_epoch && c->inc == g->inc[du] && c->answered_n == 0 && g->open)
          if (!(MAXAGE && now > c->tcmd && now - c->tcmd > MAXAGE)) outstanding_young = 1;
      }
      uint64_t serial = 0;
      g->cmds++;
      ebar_rs_verdict v = ebar_rs_begin(t, object, (uint32_t)object, 1, epoch_now(g), expected, (uint32_t)du, 1, false, 0, now,
                                        MAXAGE, &serial);
      if (LOG) fprintf(LOG, " object=%llu du=%d expected_epoch=%llu -> %s serial=%llu\n", (unsigned long long)object, du,
                       (unsigned long long)expected, ebar_rs_verdict_name(v), (unsigned long long)serial);
      if (v == EBAR_RS_SEND && outstanding_young && g->released_by[du] == 255) VIOL = "RS2_COMMANDED_AGAIN_WHILE_OUTSTANDING";
      if (v == EBAR_RS_ALREADY_RELEASED && (object == 0 || g->released_by[du] == 255))
        VIOL = "RS3_ALREADY_RELEASED_WITHOUT_ANSWERED_COMMAND";
      if (v == EBAR_RS_SEND) {
        if (ty == E_BEGIN_REFUSED) {
          (void)ebar_rs_unsent(t, serial);
          if (LOG) fprintf(LOG, "      ebar_rs_unsent\n");
        } else {
          int k = -1;
          for (int i = 0; i < 8; i++) if (!g->d[i].used) { k = i; break; }
          if (k >= 0) g->d[k] = (dcmd_t){1, g->cur_epoch, (uint8_t)du, g->inc[du], (uint8_t)object, 0, (uint16_t)serial, (uint8_t)now};
        }
      }
      break;
    }
    case E_COMPLETE:
    case E_DUPCOMPLETE:
    case E_ECHO: {
      const int du = ty == E_ECHO ? a : g->d[a].du;
      ebar_rs_entry out = {0};
      /* which command, if any, does this Complete answer? */
      int answers = -1;
      if (ty == E_COMPLETE) answers = a;
      const bool m = ebar_rs_complete(t, 1, epoch_now(g), (uint32_t)du, now, &out);
      if (LOG) fprintf(LOG, " du=%d -> matched=%d serial=%llu object=%llu\n", du, m, (unsigned long long)out.serial,
                       (unsigned long long)out.object);
      if (ty == E_ECHO) g->echo_n++;
      if (ty != E_ECHO) g->d[a].answered_n++;
      if (ty == E_COMPLETE) g->released_by[du] = g->d[a].object ? g->d[a].object : 254; /* the DU released it */
      /* RS1: a match certifies the release of the DU context the matched command names, which is the current
       * context of the identifier on this epoch.  That is true if this Complete is the DU's answer to a command
       * for the current context, or if the current context has already been released.  A Complete that is not the
       * answer to any command (duplicate, unsolicited) may match only in the second case. */
      if (m) {
        const int genuine = answers >= 0 && g->d[a].inc == g->inc[du];
        const int already = g->released_by[du] != 255;
        if (!genuine && !already) VIOL = "RS1_CERTIFIED_A_LIVE_CONTEXT";
        if (!genuine && answers < 0 && ty == E_ECHO && !already) VIOL = "RS1_CERTIFIED_A_LIVE_CONTEXT";
      }
      if (m && answers < 0) { g->matched_nonanswer = 1; NONANSWER_MATCHES++; }
      /* RS4: the DU's answer to a command of object X completes an entry opened for another object */
      if (m && answers >= 0 && out.object != g->d[a].object) {
        OBJ_MISMATCH++;
        if (OBJCHECK) VIOL = "RS4_COMPLETE_SETTLES_ANOTHER_OBJECTS_ENTRY";
      }
      break;
    }
    case E_LEARN:
      g->learned++; g->inc[a]++; g->released_by[a] = 255;
      if (LOG) fprintf(LOG, " du=%d\n", a);
      (void)ebar_rs_context_learned(t, 1, epoch_now(g), (uint32_t)a);
      break;
    case E_EPOCH:
    case E_CLOSE:
      g->epoch_changes++;
      if (ty == E_EPOCH) { g->cur_epoch = ++g->last_epoch; g->open = 1; } else g->open = 0;
      g->inc[1]++; g->inc[2]++; g->released_by[1] = g->released_by[2] = 255; /* a new association has new contexts */
      if (LOG) fprintf(LOG, " epoch_now=%llu\n", (unsigned long long)epoch_now(g));
      (void)ebar_rs_assoc_epoch(t, 1, epoch_now(g), now);
      break;
  }
}

typedef struct { uint64_t off; uint32_t parent, ev; uint16_t len; } meta_t;
static uint8_t *arena; static uint64_t an, acap;
static meta_t *meta; static uint64_t nst, mcap;
static uint32_t *tab; static uint64_t tcap;
static uint64_t hb(const uint8_t *p, size_t n) { uint64_t h = 1469598103934665603ULL; for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h ^ (h >> 31); }
static void grow(void)
{
  uint64_t nc = tcap ? tcap * 2 : (1u << 16);
  uint32_t *nt = malloc(nc * 4); memset(nt, 0xff, nc * 4);
  for (uint64_t i = 0; i < nst; i++) { uint64_t h = hb(arena + meta[i].off, meta[i].len) & (nc - 1); while (nt[h] != UINT32_MAX) h = (h + 1) & (nc - 1); nt[h] = (uint32_t)i; }
  free(tab); tab = nt; tcap = nc;
}
static int insert(const buf_t *b, uint32_t parent, uint32_t ev)
{
  if ((nst + 1) * 2 > tcap) grow();
  uint64_t h = hb(b->p, b->n) & (tcap - 1);
  while (tab[h] != UINT32_MAX) { const meta_t *x = &meta[tab[h]]; if (x->len == b->n && !memcmp(arena + x->off, b->p, b->n)) return 0; h = (h + 1) & (tcap - 1); }
  if (nst + 1 > mcap) { mcap = mcap ? mcap * 2 : 65536; meta = realloc(meta, mcap * sizeof(meta_t)); }
  if (an + b->n > acap) { acap = acap ? acap * 2 : (1u << 24); arena = realloc(arena, acap); }
  if (!meta || !arena) { fprintf(stderr, "oom\n"); exit(3); }
  memcpy(arena + an, b->p, b->n);
  meta[nst] = (meta_t){an, parent, ev, (uint16_t)b->n};
  an += b->n; tab[h] = (uint32_t)nst; nst++;
  return 1;
}
static void init(world_t *w)
{
  memset(w, 0, sizeof(*w));
  ebar_rs_init(&w->t);
  w->g.cur_epoch = w->g.last_epoch = 1; w->g.open = 1;
  w->g.released_by[1] = w->g.released_by[2] = 255;
}
int main(int argc, char **argv)
{
  if (argc < 2) { fprintf(stderr, "usage: rs_explore MAXAGE [MAXCMDS]\n"); return 1; }
  MAXAGE = strtoull(argv[1], 0, 0);
  MAXCMD = argc > 2 ? atoi(argv[2]) : 4;
  DUPS = argc > 3 ? atoi(argv[3]) : 1;
  MAXST = argc > 4 ? strtoull(argv[4], 0, 0) : 30000000ULL;
  ORDER = argc > 5 ? atoi(argv[5]) : 1;
  OBJCHECK = argc > 6 ? atoi(argv[6]) : 0;
  struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
  static uint8_t sb[1 << 16]; buf_t b = {sb, 0, sizeof(sb)};
  static world_t w, x;
  init(&w); ser(&w, &b); insert(&b, 0, 0);
  uint64_t trans = 0; uint32_t vp = 0, ve = 0;
  static uint32_t ev[512];
  for (uint64_t i = 0; i < nst && !VIOL; i++) {
    des(arena + meta[i].off, &w);
    const int n = gen(&w, ev);
    for (int j = 0; j < n; j++) {
      x = w; apply(&x, ev[j]); trans++;
      if (VIOL) { vp = (uint32_t)i; ve = ev[j]; break; }
      ser(&x, &b); insert(&b, (uint32_t)i, ev[j]);
    }
    if (nst >= MAXST) { COMPLETE = 0; break; }
  }
  clock_gettime(CLOCK_MONOTONIC, &t1);
  printf("RESULT rs maxage=%llu maxcmds=%d dups=%d ordered=%d objcheck=%d complete_search=%d states=%llu transitions=%llu "
         "violation=%s transitions_where_a_duplicate_or_unsolicited_complete_matched=%llu "
         "transitions_where_an_answer_completed_another_objects_entry=%llu time_s=%.2f\n", (unsigned long long)MAXAGE,
         MAXCMD, DUPS, ORDER, OBJCHECK, COMPLETE && !VIOL, (unsigned long long)nst, (unsigned long long)trans,
         VIOL ? VIOL : "none", (unsigned long long)NONANSWER_MATCHES, (unsigned long long)OBJ_MISMATCH,
         (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9);
  if (VIOL) {
    const char *v = VIOL;
    uint32_t evs[256]; int k = 0; evs[k++] = ve;
    for (uint32_t i = vp; i != 0 && k < 256; i = meta[i].parent) evs[k++] = meta[i].ev;
    init(&w); LOG = stdout; VIOL = NULL;
    printf("# shortest trace (breadth-first) to %s\n", v);
    for (int i = k - 1; i >= 0; i--) apply(&w, evs[i]);
  }
  return 0;
}
