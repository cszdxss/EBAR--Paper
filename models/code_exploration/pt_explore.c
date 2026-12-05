/* Exhaustive exploration of the handover target-context rule (the target context is held from the UE Context Setup
 * Request on).
 *
 * One ordinary handover booking of UE object A (CU UE id 1) holds a permit of the account core (nr_ebar_deadline.c:
 * ebar_dl_ordinary_book / _release / the watchdog's time-out).  Its source context is DU UE id 1 on F1 association 1;
 * its target is on association 2 (gNB-DU id 2), DU UE id 1 once the target DU has answered.  Driven unmodified:
 *   nr_ebar_release_state.h  release table: ebar_rs_begin / _unsent / _complete / _context_learned / _assoc_epoch;
 *                            target table: ebar_pt_put_pending / _find_pending / _learn / _has_room / _put / _find /
 *                            _drop;
 *   nr_ebar_deadline.c       the booking, its release and its time-out.
 * Transcribed from openair2/RRC/NR/nr_ebar_deadline_oai.c, function by function:
 *   pt_record, pt_procedure_of, nr_ebar_dl_ho_target_learned (called from rrc_gNB.c),
 *   nr_ebar_dl_ho_target_setup_sent (called from rrc_gNB.c), pt_dispatch_refused (used by
 *   nr_ebar_dl_f1_begin), pt_ue_of, pt_target_is, pt_handover_pursued, pt_command_release,
 *   nr_ebar_dl_ho_setup_answer (called from rrc_gNB.c before the lookup by CU UE id), pt_has_older,
 *   pt_epoch_ended (from nr_ebar_r_reset_ack), pt_completed_ho, pt_release_deferred, pt_on_complete,
 *   pt_defer; the Release Complete path of nr_ebar_dl_release_complete_captured and the
 *   handover-completion path of nr_ebar_dl_release_sent_cookie (S7 in the trace output: the Release Command to the
 *   source after the handover).  The release table is on (OAI_EBAR_R_RELEASE_STATE=1, as in every image).
 *   Simplifications: rs_held_by_other_object() is taken as false: no other UE object holds the target's
 *   DU context in this scenario; the F1 cookie registry is one flag consumed once; the claim path (a failed record
 *   executed by a handover: pt_holds_claim, pt_join_claim, the claim table nr_ebar_r_claims.c) is not driven.
 *
 * Inputs, in every order: the Setup Request sent (PENDING); the target DU creating the context; its answer delivered
 * at any time or never: after the booking timed out, after the source's Complete, after A gave up the handover,
 * after A is gone, after the CU UE id went to another UE object C; a handover dispatch of the holder of CU UE id 1
 * toward association 2 (refused or not by pt_dispatch_refused); the transport refusing the late release command;
 * handover completion (S7); the source's Release Command (failure path) and its tracked Complete; A's own Release
 * Command for the target after it learned the context; the target DU's Complete for each command it received; the
 * end of association 2's epoch (while PENDING or KNOWN) and the full-Reset acknowledgement on the new association
 * (pt_epoch_ended); the end of association 1's epoch; time (booking envelope 3, watchdog every step).
 * DU model: a DU answers each command once and each request once, looks contexts up by DU UE id only, and loses
 * everything of an association whose epoch ended.
 *
 * Checked after every transition:
 *   PT1  the permit returns only after the source's tracked Complete and, unless the handover completed or no
 *        request was ever sent, after a Complete matched for A's command of the target context or after the
 *        full-Reset acknowledgement that ends the target's epoch; never while the setup is unanswered on its epoch;
 *   PT2  a completed handover needs the source only (once completed and the source's Complete arrived, returned);
 *   PT3  (a) an answer that the adapter passes on to OAI goes to UE object A, the one that dispatched the request;
 *        (b) no handover dispatch of CU UE id 1 toward association 2 is accepted while the request is unanswered on
 *        the current epoch.
 * At the horizon (PT4): every final state in which the permit is held is put into a class (see classify()); a held
 * state in no class is reported.
 *
 * Usage: pt_explore MAXAGE [HT [NOPENDING [SKIP3]]]   NOPENDING=1: the target recorded only on its answer, no entry at the request
 * (the removal row); SKIP3=1: PT3 not checked (to find the shortest PT1 trace of that row).
 */
#include "nr_ebar_deadline.h"
#include "nr_ebar_release_state.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static uint64_t MAXAGE;
static int HT = 5, NOPENDING, SKIP3;
enum { SDU = 1, TDU = 1, OBJ_A = 11, OBJ_C = 13, CU1 = 1, GNBDU2 = 2, ENV = 3 };
static const ebar_dl_id BOOK = {1, 50, 200, 1};

typedef struct __attribute__((packed)) {
  uint8_t now, ep1, ep2, ep1_ended, ep2_ended, reset_ack, reset_ep; /* reset_ep: epoch of association 2 at the acknowledgement */
  uint8_t holder;      /* UE object holding CU UE id 1: 0 none, 1 = A, 2 = C */
  uint8_t a_ho;        /* A still has its handover toward association 2 */
  uint8_t bind_active, cookie_live;
  uint8_t req, req_ep, du_created, ans_deliv, ans_to;   /* request; DU created; answer delivered; passed to (1 A, 2 C, 3 taken) */
  uint8_t a_knows;     /* A learned the target's DU UE id */
  uint8_t ho_done;
  uint8_t src_cmd, src_tx, src_ep, src_deliv;
  uint8_t tcmd, tcmd_tx, tcmd_ep, tcmd_deliv, tcmd_matched; /* a Release Command for the target context (A's or the
                                                              * late one) and the DU's Complete for it */
  uint8_t late_cmd, late_refused;
  uint8_t dispatches, bad_dispatch, bad_pass;
} ghost_t;
typedef struct {
  ebar_dl_cell cell;
  ebar_rs_table rs;
  ebar_pt_table pt;
  ghost_t g;
} world_t;

/* ------------------------------------------------------------ serialization: every field that can change */
typedef struct { uint8_t *p; size_t n, cap; } buf_t;
static void put(buf_t *b, const void *x, size_t n) { if (b->n + n > b->cap) exit(2); memcpy(b->p + b->n, x, n); b->n += n; }
#define PUT(b, v) do { __typeof__(v) _t = (v); put((b), &_t, sizeof(_t)); } while (0)
typedef struct { const uint8_t *p; size_t i; } rd_t;
#define GET(r, v) do { memcpy(&(v), (r)->p + (r)->i, sizeof(v)); (r)->i += sizeof(v); } while (0)
static world_t INIT;
/* The cell holds no records and one booking; its other fields are those of ebar_dl_init and stay constant except
 * the ones serialized here (the time-out changes version, broken flags and the booking). */
static void ser(const world_t *w, buf_t *b)
{
  const ebar_dl_cell *c = &w->cell;
  b->n = 0;
  if (c->count) exit(5);
  PUT(b, c->version); PUT(b, c->last_clock); PUT(b, (uint8_t)c->broken); PUT(b, (uint8_t)c->capacity_stop_only);
  PUT(b, c->resume_count); PUT(b, c->last_resume); PUT(b, c->ord_count);
  for (size_t i = 0; i < c->ord_count; i++) {
    const ebar_dl_ordinary *o = &c->ords[i];
    PUT(b, o->id); PUT(b, o->start); PUT(b, o->end); PUT(b, o->released); PUT(b, (uint8_t)o->state);
    PUT(b, (uint8_t)o->carried); PUT(b, (uint8_t)o->late);
  }
  PUT(b, w->rs.next_serial);
  for (int i = 0; i < EBAR_RS_MAX; i++) {
    const ebar_rs_entry *e = &w->rs.e[i];
    if (!e->used) continue;
    PUT(b, (uint16_t)i); PUT(b, e->serial); PUT(b, e->object); PUT(b, e->assoc); PUT(b, e->epoch); PUT(b, e->du_ue_id);
    PUT(b, e->cu_ue_id); PUT(b, (uint8_t)e->phase); PUT(b, e->sender); PUT(b, (uint8_t)e->rrc_container);
    PUT(b, e->cookie); PUT(b, e->t_cmd_ns); PUT(b, e->t_end_ns);
  }
  PUT(b, (uint16_t)0xffff);
  for (int i = 0; i < EBAR_PT_MAX; i++) {
    const ebar_pt_entry *e = &w->pt.e[i];
    if (!e->used) continue;
    PUT(b, (uint16_t)i); PUT(b, (uint8_t)e->du_known); PUT(b, (uint8_t)e->released); PUT(b, (uint8_t)e->deferred);
    PUT(b, (uint8_t)e->in_claim); PUT(b, e->session); PUT(b, e->context); PUT(b, e->handle); PUT(b, e->operation);
    PUT(b, e->cu_ue_id); PUT(b, e->object); PUT(b, e->assoc); PUT(b, e->epoch); PUT(b, e->gnb_du_id);
    PUT(b, e->du_ue_id); PUT(b, e->t_ns);
  }
  PUT(b, (uint16_t)0xffff);
  put(b, &w->g, sizeof(w->g));
}
static void des(const uint8_t *p, world_t *w)
{
  *w = INIT;
  memset(&w->rs, 0, sizeof(w->rs));
  memset(&w->pt, 0, sizeof(w->pt));
  memset(w->cell.ords, 0, sizeof(w->cell.ords));
  ebar_dl_cell *c = &w->cell;
  rd_t r = {p, 0};
  uint8_t u8;
  GET(&r, c->version); GET(&r, c->last_clock); GET(&r, u8); c->broken = u8; GET(&r, u8); c->capacity_stop_only = u8;
  GET(&r, c->resume_count); GET(&r, c->last_resume); GET(&r, c->ord_count);
  for (size_t i = 0; i < c->ord_count; i++) {
    ebar_dl_ordinary *o = &c->ords[i];
    GET(&r, o->id); GET(&r, o->start); GET(&r, o->end); GET(&r, o->released); GET(&r, u8); o->state = u8;
    GET(&r, u8); o->carried = u8; GET(&r, u8); o->late = u8;
  }
  GET(&r, w->rs.next_serial);
  for (;;) {
    uint16_t i;
    GET(&r, i);
    if (i == 0xffff) break;
    ebar_rs_entry *e = &w->rs.e[i];
    e->used = true;
    GET(&r, e->serial); GET(&r, e->object); GET(&r, e->assoc); GET(&r, e->epoch); GET(&r, e->du_ue_id);
    GET(&r, e->cu_ue_id); GET(&r, u8); e->phase = u8; GET(&r, e->sender); GET(&r, u8); e->rrc_container = u8;
    GET(&r, e->cookie); GET(&r, e->t_cmd_ns); GET(&r, e->t_end_ns);
  }
  for (;;) {
    uint16_t i;
    GET(&r, i);
    if (i == 0xffff) break;
    ebar_pt_entry *e = &w->pt.e[i];
    e->used = true;
    GET(&r, u8); e->du_known = u8; GET(&r, u8); e->released = u8; GET(&r, u8); e->deferred = u8;
    GET(&r, u8); e->in_claim = u8; GET(&r, e->session); GET(&r, e->context); GET(&r, e->handle); GET(&r, e->operation);
    GET(&r, e->cu_ue_id); GET(&r, e->object); GET(&r, e->assoc); GET(&r, e->epoch); GET(&r, e->gnb_du_id);
    GET(&r, e->du_ue_id); GET(&r, e->t_ns);
  }
  memcpy(&w->g, r.p + r.i, sizeof(w->g));
}

/* ------------------------------------------------------------ adapter functions, transcribed */
static FILE *LOG;
#define TR(...) do { if (LOG) fprintf(LOG, __VA_ARGS__); } while (0)
static uint64_t ep_of(const world_t *w, int32_t assoc) { return assoc == 1 ? w->g.ep1 : w->g.ep2; }
static int permit_returned(const world_t *w)
{
  const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&w->cell, BOOK);
  return o && o->state == DL_ORD_RELEASED;
}
static ebar_pt_entry *pt_of(world_t *w) { return ebar_pt_find(&w->pt, BOOK.session, BOOK.context, BOOK.handle, BOOK.operation); }
static void release_recorded(world_t *w)
{
  ebar_dl_result rc = ebar_dl_ordinary_release(&w->cell, BOOK, w->g.now);
  TR("      ebar_dl_ordinary_release -> %d (permit returned)\n", rc);
}
static void pt_release_deferred(world_t *w, ebar_pt_entry *e) /* pt_release_deferred */
{
  if (!e->deferred) return;
  e->deferred = false;
  release_recorded(w);
  ebar_pt_drop(e);
}
/* pt_procedure_of: the UE object holding the number is A, A has its handover, the booking's binding is
 * active (the live F1 entry of the source exists until the source's Complete consumed it). */
static int a_procedure(const world_t *w) { return w->g.holder == 1 && w->g.a_ho && w->g.bind_active; }
static void pt_record(world_t *w, uint32_t du) /* pt_record */
{
  ebar_pt_entry *e = pt_of(w);
  if (e && e->assoc == 2 && e->epoch == w->g.ep2) {
    if (!e->du_known) { ebar_pt_learn(e, du, w->g.now); TR("      pt_record: ebar_pt_learn\n"); }
    return;
  }
  e = ebar_pt_put(&w->pt, BOOK.session, BOOK.context, BOOK.handle, BOOK.operation, CU1, OBJ_A, 2, w->g.ep2, GNBDU2, du,
                  w->g.now);
  TR("      pt_record: ebar_pt_put -> %s\n", e ? "recorded" : "table full");
}
static int pt_handover_pursued(const world_t *w) /* booking branch */
{
  const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&w->cell, BOOK);
  if (!o || o->state != DL_ORD_BOOKED) return 0;
  return w->g.holder == 1 && w->g.a_ho; /* pt_target_is(pt_ue_of(e), e->assoc) */
}
static int command(world_t *w, uint64_t object, int32_t assoc, uint32_t du, uint8_t sender, bool refuse, uint64_t *serial)
{
  ebar_rs_verdict v = ebar_rs_begin(&w->rs, object, CU1, assoc, ep_of(w, assoc), ep_of(w, assoc), du, sender, false, 0,
                                    w->g.now, MAXAGE, serial);
  TR("      ebar_rs_begin(object %llu, assoc %d, du %u) -> %s\n", (unsigned long long)object, assoc, du,
     ebar_rs_verdict_name(v));
  if (v == EBAR_RS_SEND && refuse) {
    (void)ebar_rs_unsent(&w->rs, *serial);
    TR("      transport refuses: ebar_rs_unsent\n");
    return -1;
  }
  return (int)v;
}
static void pt_command_release(world_t *w, ebar_pt_entry *e, bool refuse) /* release table on */
{
  uint64_t ser = 0;
  w->g.late_cmd = 1;
  const int v = command(w, e->object, e->assoc, e->du_ue_id, 4, refuse, &ser);
  if (v < 0) { w->g.late_refused = 1; TR("      TARGET_RELEASE_DROPPED\n"); return; }
  if (v != EBAR_RS_SEND && v != EBAR_RS_ALREADY_COMMANDED) { TR("      TARGET_RELEASE_WITHHELD\n"); return; }
  if (v == EBAR_RS_SEND) { w->g.tcmd = 1; w->g.tcmd_tx = 1; w->g.tcmd_ep = w->g.ep2; }
  TR("      TARGET_RELEASE_COMMANDED\n");
}
/* nr_ebar_dl_ho_setup_answer; returns true when the answer is taken (not passed on to OAI) */
static bool ho_setup_answer(world_t *w, bool refuse)
{
  ebar_pt_entry *e = ebar_pt_find_pending(&w->pt, 2, w->g.ep2, CU1);
  if (!e) return false;
  ebar_pt_learn(e, TDU, w->g.now);
  if (pt_handover_pursued(w)) { TR("      TARGET_CONTEXT_RECORDED (pursued: passed on)\n"); return false; }
  TR("      TARGET_SETUP_ANSWER_LATE\n");
  (void)ebar_rs_context_learned(&w->rs, 2, w->g.ep2, TDU);
  pt_command_release(w, e, refuse);
  return true;
}
static void pt_on_complete(world_t *w, bool matched, uint64_t object, int32_t assoc, uint32_t du)
{
  const uint64_t ep = ep_of(w, assoc);
  if (!ep) return;
  for (size_t i = 0; i < EBAR_PT_MAX; i++) {
    ebar_pt_entry *e = &w->pt.e[i];
    if (!e->used || !e->du_known || e->released || e->assoc != assoc || e->epoch != ep || e->du_ue_id != du) continue;
    if (!(matched && object == e->object)) continue;
    e->released = true;
    TR("      target context released (pt_on_complete)\n");
    pt_release_deferred(w, e);
  }
}
static void pt_epoch_ended(world_t *w, uint64_t gnb_du_id, uint64_t epoch)
{
  for (size_t i = 0; i < EBAR_PT_MAX; i++) {
    ebar_pt_entry *e = &w->pt.e[i];
    if (!e->used || e->released || !gnb_du_id || e->gnb_du_id != gnb_du_id || e->epoch >= epoch) continue;
    e->released = true;
    TR("      target context released (association_epoch_ended)\n");
    pt_release_deferred(w, e);
  }
}
static bool pt_defer(world_t *w)
{
  ebar_pt_entry *e = pt_of(w);
  if (!e) return false;
  if (e->released) { ebar_pt_drop(e); return false; }
  e->deferred = true;
  TR("      ordinary release deferred (pt_defer)\n");
  return true;
}
static void release_complete(world_t *w, int32_t assoc, uint32_t du, bool tracked) /* nr_ebar_dl_release_complete_captured */
{
  ebar_rs_entry last = {0};
  const bool valid = ebar_rs_complete(&w->rs, assoc, ep_of(w, assoc), du, w->g.now, &last);
  TR("      ebar_rs_complete -> matched=%d object=%llu\n", valid, (unsigned long long)last.object);
  /* a Complete matched for A on the epoch of the target context (a command on a later epoch names another context) */
  if (valid && assoc == 2 && last.object == OBJ_A && w->g.ep2 == w->g.req_ep) w->g.tcmd_matched = 1;
  pt_on_complete(w, valid, valid ? last.object : 0, assoc, du);
  if (!tracked || !w->g.cookie_live) return;
  w->g.cookie_live = 0;
  const bool wait = pt_defer(w);
  if (!wait) release_recorded(w);
  w->g.bind_active = 0;
}

/* ------------------------------------------------------------ events */
enum { E_TICK = 1, E_REQ, E_DUCREATE, E_ANSWER, E_GIVEUP, E_AGONE, E_CTAKES, E_DISPATCH, E_HODONE, E_SRCCMD, E_SRCCPL,
       E_TCMD, E_TCPL, E_EP1, E_EP2, E_RESETACK };
static const char *en[] = {"?", "ADVANCE", "SETUP_REQUEST_SENT", "TARGET_DU_CREATES_CONTEXT", "SETUP_RESPONSE_DELIVERED",
                           "A_GIVES_UP_HANDOVER", "UE_OBJECT_A_GONE", "CU_UE_ID_1_TO_OBJECT_C",
                           "HANDOVER_DISPATCH(holder of CU UE id 1, toward assoc 2)", "HANDOVER_COMPLETED(S7)",
                           "SOURCE_RELEASE_COMMAND", "SOURCE_RELEASE_COMPLETE", "A_TARGET_RELEASE_COMMAND",
                           "TARGET_RELEASE_COMPLETE", "EPOCH_END_ASSOC1", "EPOCH_END_ASSOC2",
                           "FULL_RESET_ACK_ON_NEW_ASSOC2"};
#define EV(t, a) (((uint32_t)(t) << 8) | (uint32_t)(a))
static int gen(const world_t *w, uint32_t *ev)
{
  const ghost_t *g = &w->g;
  int n = 0;
  if (g->now < HT) ev[n++] = EV(E_TICK, 0);
  /* the Setup Request is the first message of the handover: sent before the source is commanded */
  if (!g->req && g->holder == 1 && g->a_ho && !g->ho_done && !g->src_cmd) ev[n++] = EV(E_REQ, 0);
  if (g->req && !g->du_created && g->req_ep == g->ep2) ev[n++] = EV(E_DUCREATE, 0);
  if (g->du_created && !g->ans_deliv && g->req_ep == g->ep2) { ev[n++] = EV(E_ANSWER, 0); ev[n++] = EV(E_ANSWER, 1); }
  if (g->holder == 1 && g->a_ho && !g->ho_done) ev[n++] = EV(E_GIVEUP, 0);
  if (g->holder == 1) ev[n++] = EV(E_AGONE, 0);
  if (g->holder == 0) ev[n++] = EV(E_CTAKES, 0);
  if (g->holder && g->dispatches < 1) ev[n++] = EV(E_DISPATCH, 0);
  if (g->holder == 1 && g->a_ho && g->a_knows && !g->ho_done && !g->src_cmd) ev[n++] = EV(E_HODONE, 0);
  if (!g->src_cmd && !g->ho_done) { ev[n++] = EV(E_SRCCMD, 0); ev[n++] = EV(E_SRCCMD, 1); }
  if (g->src_tx && !g->src_deliv && g->src_ep == g->ep1) ev[n++] = EV(E_SRCCPL, 0);
  if (g->holder == 1 && g->a_knows && !g->a_ho && !g->ho_done && !g->tcmd) { ev[n++] = EV(E_TCMD, 0); ev[n++] = EV(E_TCMD, 1); }
  if (g->tcmd_tx && !g->tcmd_deliv && g->tcmd_ep == g->ep2) ev[n++] = EV(E_TCPL, 0);
  if (!g->ep1_ended) ev[n++] = EV(E_EP1, 0);
  if (!g->ep2_ended) ev[n++] = EV(E_EP2, 0);
  if (g->ep2_ended && !g->reset_ack) ev[n++] = EV(E_RESETACK, 0);
  return n;
}
static void apply(world_t *w, uint32_t e)
{
  ghost_t *g = &w->g;
  const int t = (int)(e >> 8), a = (int)(e & 0xff);
  TR("t=%u %s%s\n", g->now, en[t], a ? " [transport refuses the release command]" : "");
  switch (t) {
    case E_TICK: g->now++; break;
    case E_REQ: /* rrc_gNB.c:6692 -> nr_ebar_dl_ho_target_setup_sent */
      g->req = 1; g->req_ep = g->ep2;
      if (!NOPENDING && a_procedure(w)) {
        ebar_pt_entry *x = ebar_pt_put_pending(&w->pt, BOOK.session, BOOK.context, BOOK.handle, BOOK.operation, CU1,
                                               OBJ_A, 2, g->ep2, GNBDU2, g->now);
        TR("      ebar_pt_put_pending -> %s\n", x ? "TARGET_SETUP_PENDING" : "table full");
      }
      break;
    case E_DUCREATE: g->du_created = 1; break;
    case E_ANSWER: { /* rrc_gNB.c:4420 then, if passed on, the lookup by CU UE id and rrc_gNB.c:4473 */
      g->ans_deliv = 1;
      if (ho_setup_answer(w, a)) { g->ans_to = 3; break; }
      g->ans_to = g->holder ? g->holder : 3;
      if (g->holder != 1) {
        if (g->holder == 2) g->bad_pass = 1; /* reaches UE object C, which did not dispatch the request */
        TR("      passed on to %s\n", g->holder == 2 ? "UE object C" : "no UE object (dropped by OAI)");
        break;
      }
      g->a_knows = 1;
      (void)ebar_rs_context_learned(&w->rs, 2, g->ep2, TDU);
      if (a_procedure(w)) pt_record(w, TDU); /* nr_ebar_dl_ho_target_learned via pt_procedure_of */
      break;
    }
    case E_GIVEUP: g->a_ho = 0; break;
    case E_AGONE: g->holder = 0; g->a_ho = 0; break;
    case E_CTAKES: g->holder = 2; break;
    case E_DISPATCH: { /* nr_ebar_dl_f1_begin / issue_route */
      g->dispatches++;
      const bool refused = ebar_pt_find_pending(&w->pt, 2, g->ep2, CU1) != NULL;
      TR("      pt_dispatch_refused -> %d\n", refused);
      const int pending_now = g->req && !g->ans_deliv && g->req_ep == g->ep2;
      if (!refused && pending_now) g->bad_dispatch = 1;
      break;
    }
    case E_HODONE: { /* nr_ebar_dl_release_sent_cookie: pt_completed_ho, then the S7 command to the source */
      g->ho_done = 1;
      ebar_pt_entry *x = pt_of(w);
      if (x) { ebar_pt_drop(x); TR("      target kept: ebar_pt_drop\n"); }
      g->src_cmd = 1;
      uint64_t s = 0;
      if (command(w, OBJ_A, 1, SDU, 7, false, &s) == EBAR_RS_SEND) { g->src_tx = 1; g->src_ep = g->ep1; }
      break;
    }
    case E_SRCCMD: {
      g->src_cmd = 1;
      uint64_t s = 0;
      if (command(w, OBJ_A, 1, SDU, 8, a, &s) == EBAR_RS_SEND) { g->src_tx = 1; g->src_ep = g->ep1; }
      break;
    }
    case E_SRCCPL: g->src_deliv = 1; release_complete(w, 1, SDU, true); break;
    case E_TCMD: {
      g->tcmd = 1;
      uint64_t s = 0;
      const int v = command(w, OBJ_A, 2, TDU, 8, a, &s);
      if (v == EBAR_RS_SEND) { g->tcmd_tx = 1; g->tcmd_ep = g->ep2; }
      break;
    }
    case E_TCPL: g->tcmd_deliv = 1; release_complete(w, 2, TDU, false); break;
    case E_EP1: g->ep1_ended = 1; g->ep1++; (void)ebar_rs_assoc_epoch(&w->rs, 1, g->ep1, g->now); break;
    case E_EP2: g->ep2_ended = 1; g->ep2++; (void)ebar_rs_assoc_epoch(&w->rs, 2, g->ep2, g->now); break;
    case E_RESETACK: g->reset_ack = 1; g->reset_ep = g->ep2; pt_epoch_ended(w, GNBDU2, g->ep2); break;
  }
  (void)ebar_dl_watchdog(&w->cell, g->now);
}
static const char *check(const world_t *w)
{
  const ghost_t *g = &w->g;
  const int ret = permit_returned(w);
  /* the acknowledgement ends only the epochs older than the new association's */
  const int epoch_released = g->reset_ack && g->req_ep < g->reset_ep;
  const int target_released = g->tcmd_matched || epoch_released;
  if (ret && !g->src_deliv) return "PT1_PERMIT_WITHOUT_SOURCE_COMPLETE";
  if (ret && g->req && !g->ho_done && !target_released) return "PT1_PERMIT_WITHOUT_TARGET_RELEASE";
  if (ret && g->req && !g->ans_deliv && g->req_ep == g->ep2) return "PT1_PERMIT_WHILE_SETUP_UNANSWERED";
  if (g->ho_done && g->src_deliv && !ret) return "PT2_COMPLETED_HANDOVER_KEPT_PERMIT";
  if (!SKIP3 && g->bad_pass) return "PT3_ANSWER_PASSED_TO_ANOTHER_UE_OBJECT";
  if (!SKIP3 && g->bad_dispatch) return "PT3_DISPATCH_ACCEPTED_WHILE_PENDING";
  return NULL;
}
/* PT4 classes of a final state with the permit held */
enum { K_SOURCE, K_SETUP, K_REFUSED, K_NOCMD, K_NOCPL, K_OTHER, K_N };
static const char *kname[] = {"source_complete_missing", "setup_unanswered_no_reset_ack",
                              "late_release_refused_no_reset_ack", "target_release_not_commanded_no_reset_ack",
                              "target_release_not_completed_on_its_epoch_no_reset_ack", "OTHER"};
static int classify(const world_t *w)
{
  const ghost_t *g = &w->g;
  if (!g->src_deliv) return K_SOURCE;
  const int epoch_released = g->reset_ack && g->req_ep < g->reset_ep;
  if (g->req && !g->ans_deliv && !epoch_released) return K_SETUP;
  if (g->req && !g->ho_done && !g->tcmd_matched && !epoch_released) {
    if (g->late_refused) return K_REFUSED;
    if (!g->tcmd_tx) return K_NOCMD;
    return K_NOCPL;
  }
  return K_OTHER;
}

/* ------------------------------------------------------------ search */
typedef struct { uint64_t off; uint32_t parent, ev; uint16_t len; } meta_t;
static uint8_t *arena; static uint64_t an, acap;
static meta_t *meta; static uint64_t nst, mcap;
static uint32_t *tab; static uint64_t tcap;
static uint64_t hb(const uint8_t *p, size_t n) { uint64_t h = 1469598103934665603ULL; for (size_t i = 0; i < n; i++) { h ^= p[i]; h *= 1099511628211ULL; } return h ^ (h >> 31); }
static void grow(void)
{
  uint64_t nc = tcap ? tcap * 2 : (1u << 16);
  uint32_t *nt = malloc(nc * 4); if (!nt) exit(3); memset(nt, 0xff, nc * 4);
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
  if (!meta || !arena) exit(3);
  memcpy(arena + an, b->p, b->n);
  meta[nst] = (meta_t){an, parent, ev, (uint16_t)b->n};
  an += b->n; tab[h] = (uint32_t)nst; nst++;
  return 1;
}
static void init(world_t *w)
{
  memset(w, 0, sizeof(*w));
  if (ebar_dl_init(&w->cell, 1, 1, 1, 0, 2, 1, 0) != DL_OK) exit(4);
  w->cell.isolate_task_failure = w->cell.isolate_ordinary_overrun = w->cell.resume_after_release = true;
  if (ebar_dl_ordinary_book(&w->cell, BOOK, 0, ENV, NULL) != DL_OK) exit(4); /* the ordinary gate, ordinary_admit_checked() */
  ebar_rs_init(&w->rs);
  ebar_pt_init(&w->pt);
  w->g.ep1 = w->g.ep2 = 1; w->g.holder = 1; w->g.a_ho = 1; w->g.bind_active = 1; w->g.cookie_live = 1;
}
static void print_path(uint32_t idx, uint32_t last)
{
  uint32_t evs[256]; int k = 0;
  if (last) evs[k++] = last;
  for (uint32_t i = idx; i != 0 && k < 256; i = meta[i].parent) evs[k++] = meta[i].ev;
  world_t w = INIT; LOG = stdout;
  for (int i = k - 1; i >= 0; i--) apply(&w, evs[i]);
  LOG = NULL;
}
int main(int argc, char **argv)
{
  if (argc < 2) { fprintf(stderr, "usage: pt_explore MAXAGE [HT [NOPENDING]]\n"); return 1; }
  MAXAGE = strtoull(argv[1], 0, 0); if (argc > 2) HT = atoi(argv[2]); if (argc > 3) NOPENDING = atoi(argv[3]);
  if (argc > 4) SKIP3 = atoi(argv[4]);
  struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
  static uint8_t sb[1 << 16]; buf_t b = {sb, 0, sizeof(sb)};
  static world_t w, x;
  init(&INIT); w = INIT; ser(&w, &b); insert(&b, 0, 0);
  uint64_t trans = 0, finals = 0, returned = 0, held[K_N] = {0};
  uint32_t example[K_N] = {0};
  const char *viol = NULL; uint32_t vp = 0, ve = 0;
  static uint32_t ev[64];
  for (uint64_t i = 0; i < nst && !viol; i++) {
    des(arena + meta[i].off, &w);
    const int n = gen(&w, ev);
    int only_tick = 1;
    for (int j = 0; j < n; j++) if ((ev[j] >> 8) != E_TICK) only_tick = 0;
    (void)only_tick;
    if (w.g.now >= HT) { /* every state at the horizon is a final state (later events change nothing in time) */
      finals++;
      if (permit_returned(&w)) returned++;
      else { const int k = classify(&w); held[k]++; if (!example[k]) example[k] = (uint32_t)i; }
    }
    for (int j = 0; j < n; j++) {
      x = w; apply(&x, ev[j]); trans++;
      if ((viol = check(&x))) { vp = (uint32_t)i; ve = ev[j]; break; }
      ser(&x, &b); insert(&b, (uint32_t)i, ev[j]);
    }
  }
  clock_gettime(CLOCK_MONOTONIC, &t1);
  printf("RESULT pt maxage=%llu horizon=%d nopending=%d pt3_checked=%d complete_search=%d states=%llu transitions=%llu "
         "violation=%s horizon_states=%llu permit_returned=%llu",
         (unsigned long long)MAXAGE, HT, NOPENDING, !SKIP3, viol ? 0 : 1, (unsigned long long)nst, (unsigned long long)trans,
         viol ? viol : "none", (unsigned long long)finals, (unsigned long long)returned);
  for (int k = 0; k < K_N; k++) printf(" held_%s=%llu", kname[k], (unsigned long long)held[k]);
  printf(" time_s=%.2f\n", (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9);
  if (viol) {
    printf("# shortest trace (breadth-first) to %s\n", viol);
    print_path(vp, ve);
  } else
    for (int k = 0; k < K_N; k++)
      if (example[k]) {
        printf("# example of a held final state, class %s\n", kname[k]);
        print_path(example[k], 0);
        des(arena + meta[example[k]].off, &w);
        const ebar_dl_ordinary *o = ebar_dl_ordinary_query(&w.cell, BOOK);
        printf("#   booking state %d, source Complete %d, request %d, answer %d, handover completed %d, target "
               "Complete matched %d, reset ack %d\n", o ? (int)o->state : -1, w.g.src_deliv, w.g.req, w.g.ans_deliv,
               w.g.ho_done, w.g.tcmd_matched, w.g.reset_ack);
      }
  return 0;
}
