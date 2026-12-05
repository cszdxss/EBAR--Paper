/* Exhaustive exploration of the E1 evidence module nr_ebar_e1_evidence.c.
 *
 * The explorer drives the unmodified module through every interleaving of the inputs below, for one CU UE number
 * (2) and one E1 association (10), up to a time horizon, with breadth-first search and exact state storage.  It
 * plays the glue nr_ebar_e1x4_glue.c (e1x4_apply(): RELEASE_BEARER sends a release at once, SEND_DEFERRED lets the
 * key request be sent again, CONFIRM is the account confirmation) and the CU-UP.
 *
 * Inputs: a setup and a modification without key change before or after the key request; the key request of
 * refresh A (DRBs 1..nb active, re-establishment of exactly those requested; optionally also a request with the
 * wrong coverage); the CU-UP's answers in order: for a modification every Response with every Modified list and
 * every Failed list over DRBs 1..nb and the unrequested DRB 5, or a Failure; for a setup Response or Failure; for a
 * release the Release Complete; duplicates of answers already given; the verified Complete (right generation, wrong
 * generation, twice); the account ending the refresh; loss of the association (before or after any request) and
 * its return; the Xn take-over of refresh A; the removal of the UE object and refresh B of a new UE object under
 * the same number; time (supervision T_e1 = 2, hold bound 4).
 *
 * Properties, checked on every transition:
 *   P1  a refresh is confirmed (UP_COMPLETED) only if the CU-UP's own answer to that refresh's key request listed
 *       every requested DRB as modified and none as failed;
 *   P2  the decision on a refresh is taken once: no second confirmation, no confirmation after its failure, no
 *       failure after its confirmation;
 *   P3  loss of the association is never success or release evidence: the transition that reports the loss gives
 *       no CONFIRM and no TAKEOVER_CONFIRM, and a take-over is confirmed only on the CU-UP's Release Complete of the
 *       take-over's own release;
 *
 * Usage: e1_explore NB DUPSCOPE [MAXSTATES]   NB = 1..3 DRBs; DUPSCOPE 0 none, 1 duplicates of the key request's
 * answer only, 2 duplicates of any answer.
 */
#include "nr_ebar_e1_evidence.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { CU = 2, ASSOC = 10, OBJ_A = 101, OBJ_B = 102, NONCE_A = 7, NONCE_B = 9, OP_A = 1001, OP_B = 1002, GEN = 3 };
#define T_E1 2
#define HOLD 4
#define HT 5
static int NB, DUPSCOPE;
static uint32_t ACTIVE, UNIVERSE;

/* ---------------------------------------------------------------- harness state */
typedef struct __attribute__((packed)) {
  uint8_t kind;  /* e1ev_proc_kind_t */
  uint8_t tag;   /* 0 other, 1 key request of A, 2 key request of B, 3 take-over release */
} cuup_req_t;
typedef struct __attribute__((packed)) {
  uint8_t kind, tag, dup_left;
  uint8_t mod, fail;
} given_t;
typedef struct __attribute__((packed)) {
  uint8_t now, up, lost, reup;
  uint8_t setup_n, mod_n, keyA_n, keyA_allowed, cov_used, cp_n, cpbad_n, ended, gone, tk, bkey;
  uint8_t qn;
  cuup_req_t q[8];
  uint8_t gn;
  given_t given[6];
  uint8_t goodA, goodB, tk_good;   /* a genuine good answer to the current key request / take-over release */
  uint8_t decA, decB;              /* 0 open, 1 confirmed, 2 failed */
  uint8_t confirmsA, confirmsB, tk_dec;
} ghost_t;
typedef struct {
  e1ev_t m;
  ghost_t g;
} world_t;

/* ---------------------------------------------------------------- serialization (field by field) */
typedef struct { uint8_t *p; size_t n, cap; } buf_t;
static void put(buf_t *b, const void *x, size_t n)
{
  if (b->n + n > b->cap) { fprintf(stderr, "buffer\n"); exit(2); }
  memcpy(b->p + b->n, x, n);
  b->n += n;
}
#define PUT(b, v) do { __typeof__(v) _t = (v); put((b), &_t, sizeof(_t)); } while (0)
typedef struct { const uint8_t *p; size_t i; } rd_t;
#define GET(r, v) do { memcpy(&(v), (r)->p + (r)->i, sizeof(v)); (r)->i += sizeof(v); } while (0)

/* The counters m->count.* are only ever incremented (nr_ebar_e1_evidence.c:260-810) and never read by the module,
 * so they are not part of the state; t_e1_ns, hold_max_ns and the log callback are constant.  Queue entries at
 * index >= qn are not read before being written. */
static void ser(const world_t *w, buf_t *b)
{
  const e1ev_t *m = &w->m;
  b->n = 0;
  for (int i = 0; i < E1EV_MAX_ASSOC; i++) { PUT(b, m->as[i].assoc); PUT(b, m->as[i].epoch); PUT(b, (uint8_t)m->as[i].up); }
  PUT(b, m->epoch_counter); PUT(b, m->serial_counter);
  for (int i = 0; i < E1EV_MAX_LC; i++) {
    const e1ev_lc_t *l = &m->lc[i];
    if (l->state == E1EV_LC_FREE) continue;
    PUT(b, (uint8_t)i); PUT(b, (uint8_t)l->state); PUT(b, l->cu); PUT(b, l->object); PUT(b, l->assoc); PUT(b, l->epoch);
    PUT(b, (uint8_t)l->qn);
    for (unsigned j = 0; j < l->qn; j++) {
      PUT(b, (uint8_t)l->q[j].kind); PUT(b, (uint8_t)l->q[j].key); PUT(b, l->q[j].serial); PUT(b, l->q[j].t_sent);
      PUT(b, l->q[j].epoch);
    }
    const e1ev_item_t *it = &l->item;
    PUT(b, (uint8_t)it->state); PUT(b, (uint8_t)it->path); PUT(b, it->nonce); PUT(b, it->op); PUT(b, it->gen);
    PUT(b, it->ncc); PUT(b, it->serial); PUT(b, it->drb_requested); PUT(b, it->t_req); PUT(b, (uint8_t)it->cp_waiting);
    PUT(b, (uint8_t)it->due); PUT(b, it->xid); PUT(b, (uint64_t)it->seq);
    PUT(b, (uint8_t)l->number_held); PUT(b, l->t_gone); PUT(b, (uint8_t)l->end_reason);
  }
  PUT(b, (uint8_t)0xff);
  put(b, &w->g, sizeof(w->g));
}
static void des(const uint8_t *p, world_t *w, e1ev_log_fn fn)
{
  memset(w, 0, sizeof(*w));
  e1ev_init(&w->m, T_E1, HOLD, fn, NULL);
  e1ev_t *m = &w->m;
  rd_t r = {p, 0};
  uint8_t u8;
  for (int i = 0; i < E1EV_MAX_ASSOC; i++) { GET(&r, m->as[i].assoc); GET(&r, m->as[i].epoch); GET(&r, u8); m->as[i].up = u8; }
  GET(&r, m->epoch_counter); GET(&r, m->serial_counter);
  for (;;) {
    uint8_t i;
    GET(&r, i);
    if (i == 0xff) break;
    e1ev_lc_t *l = &m->lc[i];
    GET(&r, u8); l->state = u8; GET(&r, l->cu); GET(&r, l->object); GET(&r, l->assoc); GET(&r, l->epoch);
    GET(&r, u8); l->qn = u8;
    for (unsigned j = 0; j < l->qn; j++) {
      GET(&r, u8); l->q[j].kind = u8; GET(&r, u8); l->q[j].key = u8; GET(&r, l->q[j].serial); GET(&r, l->q[j].t_sent);
      GET(&r, l->q[j].epoch);
    }
    e1ev_item_t *it = &l->item;
    uint64_t seq;
    GET(&r, u8); it->state = u8; GET(&r, u8); it->path = u8; GET(&r, it->nonce); GET(&r, it->op); GET(&r, it->gen);
    GET(&r, it->ncc); GET(&r, it->serial); GET(&r, it->drb_requested); GET(&r, it->t_req); GET(&r, u8); it->cp_waiting = u8;
    GET(&r, u8); it->due = u8; GET(&r, it->xid); GET(&r, seq); it->seq = (unsigned long)seq;
    GET(&r, u8); l->number_held = u8; GET(&r, l->t_gone); GET(&r, u8); l->end_reason = u8;
  }
  memcpy(&w->g, r.p + r.i, sizeof(w->g));
}

/* ---------------------------------------------------------------- decisions seen through the log */
static int ev_completed_A, ev_completed_B, ev_failed_A, ev_failed_B;
static FILE *LOG;
static void logfn(const e1ev_event_t *ev, void *arg)
{
  (void)arg;
  if (!strcmp(ev->name, "UP_COMPLETED")) { if (ev->nonce == NONCE_A) ev_completed_A++; if (ev->nonce == NONCE_B) ev_completed_B++; }
  if (!strcmp(ev->name, "UP_FAILED")) { if (ev->nonce == NONCE_A) ev_failed_A++; if (ev->nonce == NONCE_B) ev_failed_B++; }
  if (LOG) fprintf(LOG, "      log %s reason=%s nonce=%llu\n", ev->name, ev->reason, (unsigned long long)ev->nonce);
}

/* ---------------------------------------------------------------- events */
enum { E_TICK = 1, E_ADV, E_SETUP, E_MOD, E_KEYA, E_KEYA_COV, E_ANS, E_DUP, E_CP, E_CPBAD, E_ENDED, E_LOST, E_UP,
       E_TAKEOVER, E_GONE, E_KEYB };
static const char *en[] = {"?", "TICK", "ADVANCE", "SETUP_REQUEST", "MOD_REQUEST(no key)", "KEY_REQUEST_A",
                           "KEY_REQUEST_A(wrong coverage)", "CUUP_ANSWER", "DUPLICATE_ANSWER", "COMPLETE_VERIFIED",
                           "COMPLETE_WRONG_GENERATION", "REFRESH_ENDED", "ASSOC_LOST", "ASSOC_UP", "XN_TAKEOVER_BEGIN",
                           "UE_OBJECT_GONE", "KEY_REQUEST_B(new UE object, same number)"};
#define EV(t, a) (((uint32_t)(t) << 16) | (uint32_t)(a))

static unsigned VIOL;
static const char *VIOLNAME;
static void viol(const char *n) { if (!VIOL) VIOLNAME = n; VIOL = 1; }

static void cuup_push(world_t *w, e1ev_proc_kind_t kind, uint8_t tag)
{
  if (!w->g.up || w->g.qn >= 8) return; /* a request sent on a lost association never reaches the CU-UP */
  w->g.q[w->g.qn++] = (cuup_req_t){(uint8_t)kind, tag};
}
/* e1x4_apply(), nr_ebar_e1x4_glue.c:170 */
static void glue(world_t *w, const e1ev_actions_t *a, int depth)
{
  for (size_t i = 0; i < a->n; i++) {
    const e1ev_action_t *x = &a->a[i];
    if (LOG) fprintf(LOG, "      action 0x%x cu=%u object=%llu\n", x->act, x->cu, (unsigned long long)x->object);
    if (x->act & E1EV_ACT_RELEASE_BEARER) {
      e1ev_actions_t more = {0};
      if (e1ev_request(&w->m, x->cu, x->object, x->assoc, E1EV_PROC_RELEASE, w->g.now, &more))
        cuup_push(w, E1EV_PROC_RELEASE, 0);
      if (depth < 3) glue(w, &more, depth + 1);
    }
    if (x->act & E1EV_ACT_CONFIRM) {
      if (x->nonce == NONCE_A) w->g.confirmsA++;
      if (x->nonce == NONCE_B) w->g.confirmsB++;
    }
    if (x->act & E1EV_ACT_SEND_DEFERRED) {
      /* nr_ebar_e1x4_glue.c:205: sent at once while the refresh runs, otherwise the item is ended */
      e1ev_actions_t more = {0};
      const int isA = x->nonce == NONCE_A;
      if (isA && !w->g.ended) {
        e1ev_verdict_t v = e1ev_key_request(&w->m, CU, OBJ_A, ASSOC, NONCE_A, OP_A, GEN, 2, E1EV_PATH_DEDICATED, ACTIVE,
                                            ACTIVE, 0, w->g.now, &more);
        if (LOG) fprintf(LOG, "      deferred key request sent -> verdict %d\n", v);
        if (v == E1EV_SEND) { w->g.goodA = 0; cuup_push(w, E1EV_PROC_MOD, 1); }
      } else if (!isA) {
        e1ev_verdict_t v = e1ev_key_request(&w->m, CU, OBJ_B, ASSOC, NONCE_B, OP_B, GEN, 2, E1EV_PATH_DEDICATED, ACTIVE,
                                            ACTIVE, 0, w->g.now, &more);
        if (v == E1EV_SEND) { w->g.goodB = 0; cuup_push(w, E1EV_PROC_MOD, 2); }
      } else
        e1ev_refresh_ended(&w->m, x->cu, x->nonce, x->op, w->g.now, &more);
      if (depth < 3) glue(w, &more, depth + 1);
    }
    if (x->act & E1EV_ACT_TAKEOVER_CONFIRM) {
      if (!w->g.tk_good) viol("P3_TAKEOVER_CONFIRM_WITHOUT_RELEASE_COMPLETE");
      if (w->g.tk_dec) viol("P2_TAKEOVER_DECIDED_TWICE");
      w->g.tk_dec = 1;
    }
    if (x->act & E1EV_ACT_TAKEOVER_ABORT) {
      if (w->g.tk_dec == 1) viol("P2_TAKEOVER_ABORT_AFTER_CONFIRM");
      if (!w->g.tk_dec) w->g.tk_dec = 2;
    }
  }
}

static int gen(const world_t *w, uint32_t *ev)
{
  const ghost_t *g = &w->g;
  int n = 0;
  if (g->now >= HT) return 0;
  ev[n++] = EV(E_TICK, 0);
  ev[n++] = EV(E_ADV, 0);
  if (!g->gone) {
    if (!g->setup_n) ev[n++] = EV(E_SETUP, 0);
    if (!g->mod_n) ev[n++] = EV(E_MOD, 0);
    /* refresh A is carried either by a key request (dedicated or F1 path) or by the Xn take-over, not both */
    if (!g->tk && g->keyA_n == 0) ev[n++] = EV(E_KEYA, 0);
    if (!g->tk && g->keyA_n == 0 && !g->cov_used && NB > 1) ev[n++] = EV(E_KEYA_COV, 0);
    if (g->cp_n < 2) ev[n++] = EV(E_CP, 0);
    if (!g->cpbad_n) ev[n++] = EV(E_CPBAD, 0);
    if (!g->ended && (g->keyA_n || g->tk)) ev[n++] = EV(E_ENDED, 0);
    if (!g->tk && g->keyA_n == 0) ev[n++] = EV(E_TAKEOVER, 0);
    ev[n++] = EV(E_GONE, 0);
  } else if (!g->bkey)
    ev[n++] = EV(E_KEYB, 0);
  if (g->up && !g->lost) ev[n++] = EV(E_LOST, 0);
  if (!g->up && !g->reup) ev[n++] = EV(E_UP, 0);
  if (g->qn && g->up) {
    const cuup_req_t *h = &g->q[0];
    if (h->kind == E1EV_PROC_SETUP) { ev[n++] = EV(E_ANS, (E1EV_ANS_SETUP_RESP << 12)); ev[n++] = EV(E_ANS, (E1EV_ANS_SETUP_FAIL << 12)); }
    if (h->kind == E1EV_PROC_RELEASE) ev[n++] = EV(E_ANS, (E1EV_ANS_RELEASE_CPLT << 12));
    if (h->kind == E1EV_PROC_MOD) {
      ev[n++] = EV(E_ANS, (E1EV_ANS_MOD_FAIL << 12));
      if (h->tag == 1 || h->tag == 2) {
        for (uint32_t mo = 0; mo < 16; mo++)
          for (uint32_t fa = 0; fa < 16; fa++) {
            /* bits 0-2 of mo/fa are DRBs 1-3, bit 3 is the unrequested DRB 5; only DRBs that exist are listed */
            const uint32_t M = ((mo & 7) | ((mo & 8) ? 16 : 0)), F = ((fa & 7) | ((fa & 8) ? 16 : 0));
            if ((M & ~UNIVERSE) || (F & ~UNIVERSE)) continue;
            ev[n++] = EV(E_ANS, (E1EV_ANS_MOD_RESP << 12) | (mo << 4) | fa);
          }
      } else { /* a modification without key change: all active DRBs modified, or nothing listed */
        ev[n++] = EV(E_ANS, (E1EV_ANS_MOD_RESP << 12) | (7 << 4));
        ev[n++] = EV(E_ANS, (E1EV_ANS_MOD_RESP << 12));
      }
    }
  }
  if (g->up)
    for (int i = 0; i < g->gn; i++)
      if (g->given[i].dup_left && (DUPSCOPE == 2 || (DUPSCOPE == 1 && g->given[i].tag == 1)))
        ev[n++] = EV(E_DUP, i);
  return n;
}

static uint32_t mask_of(unsigned x) { return ((x & 7) | ((x & 8) ? 16 : 0)) & UNIVERSE; }

static void apply(world_t *w, uint32_t e)
{
  ghost_t *g = &w->g;
  e1ev_t *m = &w->m;
  const uint64_t now = g->now;
  const int t = (int)(e >> 16), a = (int)(e & 0xffff);
  e1ev_actions_t acts = {0};
  if (LOG) fprintf(LOG, "t=%u %s", g->now, en[t]);
  const int cA0 = ev_completed_A, cB0 = ev_completed_B, fA0 = ev_failed_A, fB0 = ev_failed_B;
  switch (t) {
    case E_TICK: if (LOG) fprintf(LOG, "\n"); e1ev_tick(m, now, &acts); break;
    case E_ADV: if (LOG) fprintf(LOG, "\n"); g->now++; break;
    case E_SETUP:
      g->setup_n++;
      if (LOG) fprintf(LOG, "\n");
      if (e1ev_request(m, CU, OBJ_A, ASSOC, E1EV_PROC_SETUP, now, &acts)) cuup_push(w, E1EV_PROC_SETUP, 0);
      break;
    case E_MOD:
      g->mod_n++;
      if (LOG) fprintf(LOG, "\n");
      if (e1ev_request(m, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, now, &acts)) cuup_push(w, E1EV_PROC_MOD, 0);
      break;
    case E_KEYA:
    case E_KEYA_COV: {
      g->keyA_n++; g->keyA_allowed = 0;
      if (t == E_KEYA_COV) g->cov_used = 1;
      const uint32_t req = t == E_KEYA ? ACTIVE : (ACTIVE & ~1u);
      e1ev_verdict_t v = e1ev_key_request(m, CU, OBJ_A, ASSOC, NONCE_A, OP_A, GEN, 2, E1EV_PATH_DEDICATED, ACTIVE, req, 0, now, &acts);
      if (LOG) fprintf(LOG, " requested=0x%x -> verdict %d\n", req, v);
      if (v == E1EV_SEND) { g->goodA = 0; cuup_push(w, E1EV_PROC_MOD, 1); }
      break;
    }
    case E_KEYB: {
      g->bkey = 1;
      e1ev_verdict_t v = e1ev_key_request(m, CU, OBJ_B, ASSOC, NONCE_B, OP_B, GEN, 2, E1EV_PATH_DEDICATED, ACTIVE, ACTIVE, 0, now, &acts);
      if (LOG) fprintf(LOG, " -> verdict %d\n", v);
      if (v == E1EV_SEND) { g->goodB = 0; cuup_push(w, E1EV_PROC_MOD, 2); }
      break;
    }
    case E_ANS: {
      const cuup_req_t h = g->q[0];
      memmove(&g->q[0], &g->q[1], (size_t)(g->qn - 1) * sizeof(g->q[0]));
      g->qn--;
      const e1ev_answer_kind_t k = (e1ev_answer_kind_t)(a >> 12);
      const uint32_t M = mask_of((a >> 4) & 15), F = mask_of(a & 15);
      e1ev_drb_result_t res = {.modified = M, .failed = F};
      if (LOG) fprintf(LOG, " kind=%d modified=0x%x failed=0x%x (answers request tag %d)\n", k, M, F, h.tag);
      const int good = k == E1EV_ANS_MOD_RESP && (ACTIVE & ~M) == 0 && (ACTIVE & F) == 0;
      if (h.tag == 1 && good) g->goodA = 1;
      if (h.tag == 2 && good) g->goodB = 1;
      if (h.tag == 3 && k == E1EV_ANS_RELEASE_CPLT) g->tk_good = 1;
      /* answers that may be delivered again are remembered (only those the duplicate scope allows) */
      /* The module reads the lists only as drb_requested & failed and drb_requested & ~modified, and every request
       * here asks for a subset of DRBs 1..nb, so the unrequested DRB 5 (bit 3) of a remembered answer is dropped. */
      /* Moreover a request reaches the CU-UP only with drb_requested == ACTIVE (the wrong-coverage request is refused
       * before it is sent), so the module's reaction depends only on the class of the lists: failed hits ACTIVE
       * (drb_failed), else a requested DRB not modified (drb_not_modified), else full evidence.  A remembered answer
       * is stored as the representative of its class. */
      if (g->gn < 6 && (DUPSCOPE == 2 || (DUPSCOPE == 1 && h.tag == 1))) {
        uint8_t mo = (uint8_t)((a >> 4) & 7), fa = (uint8_t)(a & 7);
        if (fa & ACTIVE) { mo = 0; fa = 1; }
        else if (ACTIVE & ~(uint32_t)mo) { mo = 0; fa = 0; }
        else { mo = (uint8_t)ACTIVE; fa = 0; }
        g->given[g->gn++] = (given_t){(uint8_t)k, h.tag, 1, mo, fa};
      }
      e1ev_answer(m, CU, k, k == E1EV_ANS_MOD_RESP ? &res : NULL, now, &acts);
      break;
    }
    case E_DUP: {
      given_t *x = &g->given[a];
      x->dup_left = 0;
      e1ev_drb_result_t res = {.modified = mask_of(x->mod), .failed = mask_of(x->fail)};
      if (LOG) fprintf(LOG, " of answer %d kind=%d tag=%d\n", a, x->kind, x->tag);
      e1ev_answer(m, CU, (e1ev_answer_kind_t)x->kind, x->kind == E1EV_ANS_MOD_RESP ? &res : NULL, now, &acts);
      break;
    }
    case E_CP:
    case E_CPBAD: {
      if (t == E_CP) g->cp_n++; else g->cpbad_n++;
      e1ev_cp_verdict_t v = e1ev_cp_confirmed(m, CU, OBJ_A, NONCE_A, OP_A, t == E_CP ? GEN : GEN + 1, 5, 77, now, &acts);
      if (LOG) fprintf(LOG, " -> %d\n", v);
      if (v == E1EV_CP_CONFIRM) g->confirmsA++;
      break;
    }
    case E_ENDED: g->ended = 1; if (LOG) fprintf(LOG, "\n"); e1ev_refresh_ended(m, CU, NONCE_A, OP_A, now, &acts); break;
    case E_LOST: {
      g->lost = 1; g->up = 0; g->qn = 0; /* nothing outstanding on the lost association is answered */
      g->gn = 0;                       /* and nothing given on it is delivered again */
      if (LOG) fprintf(LOG, "\n");
      e1ev_assoc_lost(m, ASSOC, now, &acts);
      for (size_t i = 0; i < acts.n; i++)
        if (acts.a[i].act & (E1EV_ACT_CONFIRM | E1EV_ACT_TAKEOVER_CONFIRM)) viol("P3_LOSS_TAKEN_AS_SUCCESS");
      break;
    }
    case E_UP: g->reup = 1; g->up = 1; if (LOG) fprintf(LOG, "\n"); (void)e1ev_assoc_up(m, ASSOC, now); break;
    case E_TAKEOVER:
      g->tk = 1;
      if (LOG) fprintf(LOG, "\n");
      if (e1ev_takeover_begin(m, CU, OBJ_A, ASSOC, NONCE_A, OP_A, GEN, 2, now, &acts)) { g->tk_good = 0; cuup_push(w, E1EV_PROC_RELEASE, 3); }
      break;
    case E_GONE: g->gone = 1; if (LOG) fprintf(LOG, "\n"); (void)e1ev_ue_gone(m, CU, OBJ_A, now, &acts); break;
  }
  glue(w, &acts, 0);
  /* decisions of this transition */
  const int cA = ev_completed_A - cA0, cB = ev_completed_B - cB0, fA = ev_failed_A - fA0, fB = ev_failed_B - fB0;
  if (cA) {
    if (!g->goodA) viol("P1_CONFIRMED_WITHOUT_FULL_EVIDENCE_A");
    if (g->decA) viol(g->decA == 1 ? "P2_CONFIRMED_TWICE_A" : "P2_CONFIRMED_AFTER_FAILURE_A");
    if (t == E_LOST) viol("P3_LOSS_TAKEN_AS_SUCCESS");
    g->decA = 1;
  }
  if (fA) {
    if (g->decA == 1) viol("P2_FAILED_AFTER_CONFIRMATION_A");
    if (!g->decA) g->decA = 2;
  }
  if (cB) {
    if (!g->goodB) viol("P1_CONFIRMED_WITHOUT_FULL_EVIDENCE_B");
    if (g->decB) viol("P2_DECIDED_TWICE_B");
    g->decB = 1;
  }
  if (fB) {
    if (g->decB == 1) viol("P2_FAILED_AFTER_CONFIRMATION_B");
    if (!g->decB) g->decB = 2;
  }
  if (g->confirmsA > 1 || g->confirmsB > 1) viol("P2_CONFIRMATION_CALL_TWICE");
}

/* ---------------------------------------------------------------- search */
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
  e1ev_init(&w->m, T_E1, HOLD, logfn, NULL);
  (void)e1ev_assoc_up(&w->m, ASSOC, 0);
  w->g.up = 1;
}

int main(int argc, char **argv)
{
  if (argc < 3) { fprintf(stderr, "usage: e1_explore NB DUPSCOPE [MAXSTATES]\n"); return 1; }
  NB = atoi(argv[1]); DUPSCOPE = atoi(argv[2]);
  const uint64_t maxst = argc > 3 ? strtoull(argv[3], 0, 0) : 60000000ULL;
  ACTIVE = (1u << NB) - 1; UNIVERSE = ACTIVE | 16u;
  struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
  static uint8_t sb[1 << 16]; buf_t b = {sb, 0, sizeof(sb)};
  static world_t w, x;
  init(&w); ser(&w, &b); insert(&b, 0, 0);
  uint64_t trans = 0; uint32_t vp = 0, ve = 0;
  static uint32_t ev[2048];
  int complete = 1;
  for (uint64_t i = 0; i < nst && !VIOL; i++) {
    des(arena + meta[i].off, &w, logfn);
    const int n = gen(&w, ev);
    for (int j = 0; j < n; j++) {
      x = w;
      apply(&x, ev[j]);
      trans++;
      if (VIOL) { vp = (uint32_t)i; ve = ev[j]; break; }
      ser(&x, &b);
      insert(&b, (uint32_t)i, ev[j]);
    }
    if (nst >= maxst) { complete = 0; break; }
  }
  clock_gettime(CLOCK_MONOTONIC, &t1);
  printf("RESULT e1 nb=%d dupscope=%d states=%llu transitions=%llu complete_search=%d violation=%s time_s=%.2f\n", NB, DUPSCOPE,
         (unsigned long long)nst, (unsigned long long)trans, complete && !VIOL, VIOL ? VIOLNAME : "none",
         (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9);
  if (VIOL) {
    uint32_t evs[256]; int k = 0;
    evs[k++] = ve;
    for (uint32_t i = vp; i != 0 && k < 256; i = meta[i].parent) evs[k++] = meta[i].ev;
    init(&w); LOG = stdout; VIOL = 0;
    printf("# shortest trace (breadth-first)\n");
    for (int i = k - 1; i >= 0; i--) apply(&w, evs[i]);
    printf("# violated: %s\n", VIOL ? VIOLNAME : "?");
  }
  return 0;
}
