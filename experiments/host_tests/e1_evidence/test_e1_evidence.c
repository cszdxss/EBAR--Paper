/* E1 evidence host test of nr_ebar_e1_evidence.{h,c}.  No OAI code.  Each case prints its name, the expected outcome and
 * PASS/FAIL; the program exits 1 if any check failed.
 *
 *   cc -std=c99 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined \
 *      -o test_e1_evidence test_e1_evidence.c nr_ebar_e1_evidence.c && ./test_e1_evidence [-v]
 */
#include "nr_ebar_e1_evidence.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#define MS UINT64_C(1000000)
#define T_E1 (500 * MS)
#define HOLD_MAX (10000 * MS)

enum { ASSOC = 10, ASSOC2 = 11, CU = 2, CU_C = 3, CU_D = 4 };
enum { OBJ_A = 101, OBJ_B = 102, OBJ_C = 103, OBJ_D = 104 };
enum { NONCE_A = 7, NONCE_B = 9, NONCE_C = 11, NONCE_D = 13 };
enum { OP1 = 1001, OP2 = 1002, OP5 = 1005 };

static e1ev_t M;
static int g_verbose;
static char g_ev[512][80];
static int g_nev;
static int g_case_fail, g_cases, g_cases_failed;

static void logfn(const e1ev_event_t *ev, void *arg)
{
  (void)arg;
  if (g_nev < 512)
    snprintf(g_ev[g_nev++], sizeof(g_ev[0]), "%s:%s", ev->name, ev->reason);
  if (g_verbose)
    printf("    EBAR_E1X4 event=%s t_ns=%" PRIu64 " ue=%u object=%" PRIu64 " ctx=%" PRIu64 " operation=%" PRIu64
           " generation=%u e1_assoc=%d assoc_epoch=%" PRIu64 " proc=%s outstanding=%u path=%s reason=%s ms=%.1f\n",
           ev->name, ev->t_ns, ev->cu, ev->object, ev->nonce, ev->op, ev->gen, (int)ev->assoc, ev->epoch, ev->proc,
           ev->outstanding, ev->path, ev->reason, ev->ms);
}

/* "NAME" matches any reason, "NAME:reason" matches exactly */
static int saw(const char *what)
{
  const size_t n = strlen(what);
  const int exact = strchr(what, ':') != NULL;
  for (int i = 0; i < g_nev; i++) {
    if (exact ? strcmp(g_ev[i], what) == 0 : (strncmp(g_ev[i], what, n) == 0 && g_ev[i][n] == ':'))
      return 1;
  }
  return 0;
}

#define CHECK(c)                                                         \
  do {                                                                   \
    if (!(c)) {                                                          \
      printf("    CHECK FAILED line %d: %s\n", __LINE__, #c);            \
      g_case_fail++;                                                     \
    }                                                                    \
  } while (0)

static void begin(const char *name, const char *expected)
{
  printf("CASE %s\n  expected: %s\n", name, expected);
  g_case_fail = 0;
  g_nev = 0;
  e1ev_init(&M, T_E1, HOLD_MAX, logfn, NULL);
  e1ev_assoc_up(&M, ASSOC, 0);
}

static void end(void)
{
  g_cases++;
  if (g_case_fail)
    g_cases_failed++;
  printf("  result: %s\n", g_case_fail ? "FAIL" : "PASS");
}

static unsigned acts(const e1ev_actions_t *a)
{
  unsigned x = 0;
  for (size_t i = 0; i < a->n; i++)
    x |= a->a[i].act;
  return x;
}

static const e1ev_action_t *act(const e1ev_actions_t *a, unsigned flag)
{
  for (size_t i = 0; i < a->n; i++)
    if (a->a[i].act & flag)
      return &a->a[i];
  return NULL;
}

static e1ev_actions_t A; /* reused; cleared by clr() */
static e1ev_actions_t *clr(void)
{
  memset(&A, 0, sizeof(A));
  return &A;
}

static const uint32_t D1 = 1u << 0, D2 = 1u << 1, D5 = 1u << 4;

static e1ev_verdict_t key(uint32_t cu, uint64_t obj, uint64_t nonce, uint64_t op, uint32_t gen, uint32_t active,
                          uint32_t req, uint32_t removed, uint64_t t)
{
  return e1ev_key_request(&M, cu, obj, ASSOC, nonce, op, gen, 2, E1EV_PATH_DEDICATED, active, req, removed, t, clr());
}

static void mod_resp(uint32_t cu, uint32_t modified, uint32_t failed, uint64_t t)
{
  e1ev_drb_result_t r = {.modified = modified, .failed = failed};
  e1ev_answer(&M, cu, E1EV_ANS_MOD_RESP, &r, t, clr());
}

static const e1ev_lc_t *lc(uint32_t cu)
{
  return e1ev_find(&M, cu);
}

/* ------------------------------------------------------------------------------------------------ cases */

static void c01_normal_answer(void)
{
  begin("C01 normal answer, then verified Complete",
        "request SEND; Response with DRB 1 modified -> item EVIDENCED; Complete -> CONFIRM; item destroyed");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(lc(CU)->qn == 1 && lc(CU)->item.state == E1EV_ITEM_PENDING);
  mod_resp(CU, D1, 0, 4 * MS);
  CHECK(A.n == 0 && lc(CU)->item.state == E1EV_ITEM_EVIDENCED && lc(CU)->qn == 0);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 180 * MS, clr()) == E1EV_CP_CONFIRM);
  CHECK(lc(CU)->item.state == E1EV_ITEM_NONE);
  CHECK(saw("UP_PENDING") && saw("UP_EVIDENCED") && saw("UP_COMPLETED"));
  end();
}

static void c02_complete_first(void)
{
  begin("C02 verified Complete before the answer",
        "Complete -> WAIT (no confirmation); Response -> action CONFIRM carrying xid 5, seq 77, nonce, op, gen");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 2 * MS, clr()) == E1EV_CP_WAIT);
  mod_resp(CU, D1, 0, 5 * MS);
  const e1ev_action_t *a = act(&A, E1EV_ACT_CONFIRM);
  CHECK(a && a->xid == 5 && a->seq == 77 && a->nonce == NONCE_A && a->op == OP1 && a->gen == 3 && a->object == OBJ_A);
  CHECK(lc(CU)->item.state == E1EV_ITEM_NONE);
  end();
}

static void c03_failure(void)
{
  begin("C03 Bearer Context Modification Failure",
        "item FAILED (failure_answer); actions RELEASE_BEARER+RETIRE; connection ENDED; Complete refused; "
        "no further key or modification request; the release is allowed and its answer matched");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  e1ev_answer(&M, CU, E1EV_ANS_MOD_FAIL, NULL, 3 * MS, clr());
  CHECK(acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE));
  CHECK(saw("UP_FAILED:failure_answer") && lc(CU)->state == E1EV_LC_ENDED);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 100 * MS, clr()) == E1EV_CP_REFUSE);
  CHECK(key(CU, OBJ_A, NONCE_A, OP2, 4, D1, D1, 0, 110 * MS) == E1EV_REFUSE);
  CHECK(!e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 111 * MS, clr()));
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 112 * MS, clr()));
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 113 * MS, clr());
  CHECK(lc(CU)->qn == 0 && A.n == 0);
  end();
}

static void c04_timeout(void)
{
  begin("C04 no answer until T_e1",
        "no action before T_e1; at T_e1: PROC_TIMEOUT, item FAILED (timeout), RELEASE_BEARER+RETIRE, connection ENDED; "
        "the late Response is stale (no confirmation); the release answer is matched");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  e1ev_tick(&M, T_E1 - 1, clr());
  CHECK(A.n == 0 && lc(CU)->qn == 1);
  e1ev_tick(&M, T_E1, clr());
  CHECK(acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE));
  CHECK(saw("PROC_TIMEOUT:timeout") && saw("UP_FAILED:timeout") && lc(CU)->state == E1EV_LC_ENDED);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, T_E1, clr())); /* caller sends the release */
  e1ev_answer(&M, CU, E1EV_ANS_MOD_RESP, &(e1ev_drb_result_t){.modified = D1}, T_E1 + 100 * MS, clr());
  CHECK(A.n == 0 && saw("ANSWER_STALE:kind_mismatch"));
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, T_E1 + 150 * MS, clr()) == E1EV_CP_REFUSE);
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, T_E1 + 160 * MS, clr());
  CHECK(lc(CU)->qn == 0);
  end();
}

static void c05_answer_without_request(void)
{
  begin("C05 answer when no request is outstanding",
        "ANSWER_STALE (no_outstanding), nothing changes, no action; also for an unknown number");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  mod_resp(CU, D1, 0, 4 * MS);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 10 * MS, clr()) == E1EV_CP_CONFIRM);
  const unsigned stale0 = M.count.stale;
  mod_resp(CU, D1, 0, 20 * MS);
  CHECK(A.n == 0 && M.count.stale == stale0 + 1 && lc(CU)->item.state == E1EV_ITEM_NONE);
  mod_resp(99, D1, 0, 21 * MS);
  CHECK(A.n == 0 && M.count.stale == stale0 + 2);
  end();
}

static void c06_second_request_while_outstanding(void)
{
  begin("C06 key change while another request is outstanding (L2)",
        "key request DEFERRED; the answer of the earlier request is not evidence (Complete -> WAIT) and releases "
        "SEND_DEFERRED; the re-sent key request is SEND; its answer -> CONFIRM");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 0, clr())); /* e.g. PDCP status, no key change */
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 1 * MS) == E1EV_DEFER);
  CHECK(lc(CU)->item.state == E1EV_ITEM_DEFERRED && lc(CU)->qn == 1);
  mod_resp(CU, D1, 0, 3 * MS);
  CHECK(acts(&A) == E1EV_ACT_SEND_DEFERRED && lc(CU)->item.state == E1EV_ITEM_DEFERRED);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 3 * MS + 1, clr()) == E1EV_CP_WAIT);
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 3 * MS + 2) == E1EV_SEND);
  CHECK(lc(CU)->item.cp_waiting); /* kept across the deferral */
  mod_resp(CU, D1, 0, 6 * MS);
  CHECK(acts(&A) == E1EV_ACT_CONFIRM);
  end();
}

static void c06b_later_operation_while_pending(void)
{
  begin("C06b a later operation while the earlier key request is outstanding",
        "earlier item FAILED (superseded); later DEFERRED; the earlier answer -> ANSWER_NO_ITEM and SEND_DEFERRED; "
        "Complete of the earlier operation refused");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(key(CU, OBJ_A, NONCE_A, OP2, 4, D1, D1, 0, 1 * MS) == E1EV_DEFER);
  CHECK(saw("UP_FAILED:superseded"));
  mod_resp(CU, D1, 0, 3 * MS);
  CHECK(saw("ANSWER_NO_ITEM:item_mismatch") && acts(&A) == E1EV_ACT_SEND_DEFERRED);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 4 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c07_release_then_number_reuse(void)
{
  begin("C07 UE context released with an item pending; new UE with the same number; answer for it (L1, L6, L8)",
        "release -> item FAILED (released); UE gone -> number HELD; old answers consumed without effect "
        "(ANSWER_NO_ITEM); Release Complete -> FREE_NUMBER; new UE object B with the same number: its own answer "
        "is evidence for B only; A's Complete refused, B's confirmed");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 10 * MS, clr()));
  CHECK(saw("UP_FAILED:released"));
  CHECK(!e1ev_ue_gone(&M, CU, OBJ_A, 11 * MS, clr()));
  CHECK(e1ev_number_held(&M, CU));
  mod_resp(CU, D1, 0, 12 * MS);
  CHECK(A.n == 0 && saw("ANSWER_NO_ITEM:no_item") && e1ev_number_held(&M, CU));
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 13 * MS, clr());
  const e1ev_action_t *f = act(&A, E1EV_ACT_FREE_NUMBER);
  CHECK(f && f->cu == CU && f->object == OBJ_A && !e1ev_number_held(&M, CU) && lc(CU) == NULL);
  CHECK(key(CU, OBJ_B, NONCE_B, OP5, 1, D1, D1, 0, 20 * MS) == E1EV_SEND);
  mod_resp(CU, D1, 0, 24 * MS);
  CHECK(lc(CU)->object == OBJ_B && lc(CU)->item.state == E1EV_ITEM_EVIDENCED);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 30 * MS, clr()) == E1EV_CP_REFUSE);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_B, NONCE_B, OP5, 1, 6, 88, 31 * MS, clr()) == E1EV_CP_CONFIRM);
  CHECK(M.count.l8_violation == 0);
  end();
}

static void c07b_number_reused_while_held(void)
{
  begin("C07b number given to a new UE while the old one still holds it (L8 violated by the caller)",
        "L8_VIOLATION logged; the old outstanding request stays at the head as foreign; B's key request DEFERRED; "
        "A's late answer is consumed without effect and releases B's request; B's Complete waits");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(!e1ev_ue_gone(&M, CU, OBJ_A, 1 * MS, clr()));
  CHECK(key(CU, OBJ_B, NONCE_B, OP5, 1, D1, D1, 0, 2 * MS) == E1EV_DEFER);
  CHECK(saw("L8_VIOLATION") && M.count.l8_violation == 1);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_B, NONCE_B, OP5, 1, 6, 88, 3 * MS, clr()) == E1EV_CP_WAIT);
  mod_resp(CU, D1, 0, 4 * MS); /* answer to A's request */
  CHECK(acts(&A) == E1EV_ACT_SEND_DEFERRED && lc(CU)->item.state == E1EV_ITEM_DEFERRED);
  end();
}

static void c08_association_loss(void)
{
  begin("C08 association loss and re-establishment (L5)",
        "pending item FAILED (association_lost), connection ENDED, held number of a gone UE FREED; late answer stale; "
        "new epoch after re-establishment; the old lifecycle refuses new requests; a new UE on the new epoch works");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  const uint64_t ep1 = lc(CU)->epoch;
  CHECK(e1ev_request(&M, CU_C, OBJ_C, ASSOC, E1EV_PROC_RELEASE, 1 * MS, clr()));
  CHECK(!e1ev_ue_gone(&M, CU_C, OBJ_C, 2 * MS, clr()));
  e1ev_assoc_lost(&M, ASSOC, 3 * MS, clr());
  CHECK(saw("UP_FAILED:association_lost") && lc(CU)->state == E1EV_LC_ENDED);
  const e1ev_action_t *f = act(&A, E1EV_ACT_FREE_NUMBER);
  CHECK(f && f->cu == CU_C && lc(CU_C) == NULL);
  mod_resp(CU, D1, 0, 4 * MS);
  CHECK(A.n == 0 && saw("ANSWER_STALE:no_outstanding"));
  const uint64_t ep2 = e1ev_assoc_up(&M, ASSOC, 50 * MS);
  CHECK(ep2 > ep1);
  CHECK(key(CU, OBJ_A, NONCE_A, OP2, 4, D1, D1, 0, 60 * MS) == E1EV_REFUSE);
  CHECK(key(CU_D, OBJ_D, NONCE_D, OP5, 1, D1, D1, 0, 70 * MS) == E1EV_SEND);
  CHECK(lc(CU_D)->epoch == ep2);
  mod_resp(CU_D, D1, 0, 74 * MS);
  CHECK(e1ev_cp_confirmed(&M, CU_D, OBJ_D, NONCE_D, OP5, 1, 1, 1, 80 * MS, clr()) == E1EV_CP_CONFIRM);
  end();
}

static void c09_later_refresh_same_lifecycle(void)
{
  begin("C09 a later refresh in the same lifecycle (L4)",
        "op1 completes; op2 evidenced; Complete for op1 refused (item_mismatch), op2 confirmed; "
        "evidence of op1 never completes op2");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  mod_resp(CU, D1, 0, 4 * MS);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 10 * MS, clr()) == E1EV_CP_CONFIRM);
  CHECK(key(CU, OBJ_A, NONCE_A, OP2, 4, D1, D1, 0, 1000 * MS) == E1EV_SEND);
  mod_resp(CU, D1, 0, 1004 * MS);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 1010 * MS, clr()) == E1EV_CP_REFUSE);
  CHECK(saw("CP_REFUSED:item_mismatch"));
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP2, 4, 6, 78, 1011 * MS, clr()) == E1EV_CP_CONFIRM);
  /* evidence of op1 left unconsumed, then op2 starts: op2 must wait for its own answer */
  CHECK(key(CU, OBJ_A, NONCE_A, OP1 + 10, 5, D1, D1, 0, 2000 * MS) == E1EV_SEND);
  mod_resp(CU, D1, 0, 2004 * MS);
  CHECK(lc(CU)->item.state == E1EV_ITEM_EVIDENCED);
  CHECK(key(CU, OBJ_A, NONCE_A, OP2 + 10, 6, D1, D1, 0, 2100 * MS) == E1EV_SEND);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP2 + 10, 6, 7, 79, 2101 * MS, clr()) == E1EV_CP_WAIT);
  end();
}

static void c10_answer_after_refresh_failed(void)
{
  begin("C10 answer after the refresh failed (L7)",
        "refresh_ended -> item FAILED (refresh_ended); the answer -> ANSWER_NO_ITEM, no confirmation; Complete refused; "
        "refresh_ended with another nonce does not touch an item");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  e1ev_refresh_ended(&M, CU, NONCE_B, OP1, 1 * MS, clr()); /* another lifecycle's record */
  CHECK(lc(CU)->item.state == E1EV_ITEM_PENDING);
  e1ev_refresh_ended(&M, CU, NONCE_A, OP1, 1400 * MS, clr());
  CHECK(saw("UP_FAILED:refresh_ended") && lc(CU)->item.state == E1EV_ITEM_NONE);
  mod_resp(CU, D1, 0, 1500 * MS);
  CHECK(A.n == 0 && saw("ANSWER_NO_ITEM:no_item"));
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 1501 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c11_partial_missing(void)
{
  begin("C11 partial result: a requested DRB missing from the modified list (L9)",
        "item FAILED (drb_not_modified); RELEASE_BEARER+RETIRE");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1 | D2, D1 | D2, 0, 0) == E1EV_SEND);
  mod_resp(CU, D1, 0, 4 * MS);
  CHECK(saw("UP_FAILED:drb_not_modified") && acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE));
  end();
}

static void c12_partial_failed(void)
{
  begin("C12 partial result: a requested DRB in a failed list (L9)",
        "item FAILED (drb_failed); RELEASE_BEARER+RETIRE");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1 | D2, D1 | D2, 0, 0) == E1EV_SEND);
  mod_resp(CU, D1 | D2, D2, 4 * MS);
  CHECK(saw("UP_FAILED:drb_failed") && acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE));
  end();
}

static void c13_unnamed_bearer_absent(void)
{
  begin("C13 a bearer not named in the request is absent from the answer (L9)",
        "DRB 2 removed by the request, DRB 1 re-established; Response lists DRB 1 (and an unrequested DRB 5) -> "
        "EVIDENCED, then CONFIRM");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1 | D2, D1, D2, 0) == E1EV_SEND);
  mod_resp(CU, D1 | D5, 0, 4 * MS);
  CHECK(lc(CU)->item.state == E1EV_ITEM_EVIDENCED && A.n == 0);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 10 * MS, clr()) == E1EV_CP_CONFIRM);
  end();
}

static void c14_coverage_failure(void)
{
  begin("C14 coverage check fails when the request is built (L9 part 3)",
        "REFUSE (not sent, nothing outstanding); item FAILED (coverage); RELEASE_BEARER+RETIRE; Complete refused");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1 | D2, D1, 0, 0) == E1EV_REFUSE);
  CHECK(saw("UP_FAILED:coverage") && lc(CU)->qn == 0);
  CHECK(acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE));
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 10 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c15_takeover(void)
{
  begin("C15 Xn take-over: confirmation on the local Release Complete; abort on no answer",
        "Release Complete -> TAKEOVER_CONFIRM with the saved generation and NCC; second UE: T_e1 without answer -> "
        "TAKEOVER_ABORT, no second release, no retirement");
  CHECK(e1ev_takeover_begin(&M, CU, OBJ_A, ASSOC, NONCE_A, OP1, 6, 3, 0, clr()));
  CHECK(lc(CU)->item.state == E1EV_ITEM_RELEASE_WAIT && lc(CU)->state == E1EV_LC_ENDED);
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 2 * MS, clr());
  const e1ev_action_t *t = act(&A, E1EV_ACT_TAKEOVER_CONFIRM);
  CHECK(t && t->gen == 6 && t->ncc == 3 && t->op == OP1 && t->nonce == NONCE_A);
  CHECK(e1ev_takeover_begin(&M, CU_C, OBJ_C, ASSOC, NONCE_C, OP2, 7, 4, 10 * MS, clr()));
  e1ev_tick(&M, 10 * MS + T_E1, clr());
  CHECK(acts(&A) == E1EV_ACT_TAKEOVER_ABORT);
  end();
}

static void c16_no_request_possible(void)
{
  begin("C16 key change without a request: no DRB / DRBs without CU-UP",
        "no DRB -> EVIDENCED (nothing on the user plane uses the keys), Complete confirmed; "
        "DRBs but no CU-UP -> FAILED (no_cuup), Complete refused");
  e1ev_key_no_request(&M, CU, OBJ_A, NONCE_A, OP1, 3, E1EV_PATH_DEDICATED, false, 0, clr());
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 10 * MS, clr()) == E1EV_CP_CONFIRM);
  e1ev_key_no_request(&M, CU_C, OBJ_C, NONCE_C, OP2, 3, E1EV_PATH_DEDICATED, true, 20 * MS, clr());
  CHECK(saw("UP_FAILED:no_cuup"));
  CHECK(e1ev_cp_confirmed(&M, CU_C, OBJ_C, NONCE_C, OP2, 3, 5, 77, 30 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c17_release_never_answered(void)
{
  begin("C17 UE gone, its release never answered (L8 bound)",
        "number HELD; at T_e1 the release times out (no second release, still held); at the hold bound FREE_NUMBER "
        "(hold_expired)");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 0, clr()));
  CHECK(!e1ev_ue_gone(&M, CU, OBJ_A, 1 * MS, clr()));
  e1ev_tick(&M, T_E1, clr());
  CHECK(A.n == 0 && e1ev_number_held(&M, CU));
  e1ev_tick(&M, 1 * MS + HOLD_MAX - 1, clr());
  CHECK(A.n == 0 && e1ev_number_held(&M, CU));
  e1ev_tick(&M, 1 * MS + HOLD_MAX, clr());
  CHECK(acts(&A) == E1EV_ACT_FREE_NUMBER && saw("NUMBER_FREED:hold_expired") && !e1ev_number_held(&M, CU));
  end();
}

static void c18_gone_with_modification_unanswered(void)
{
  begin("C18 UE gone with a modification unanswered (L3 + L8)",
        "number HELD; at T_e1 RELEASE_BEARER for the gone UE (no retirement); its Release Complete -> FREE_NUMBER");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 0, clr()));
  CHECK(!e1ev_ue_gone(&M, CU, OBJ_A, 1 * MS, clr()));
  e1ev_tick(&M, T_E1, clr());
  CHECK(acts(&A) == E1EV_ACT_RELEASE_BEARER);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, T_E1, clr()));
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, T_E1 + 2 * MS, clr());
  CHECK(acts(&A) == E1EV_ACT_FREE_NUMBER && !e1ev_number_held(&M, CU));
  end();
}

static void c19_kind_mismatch(void)
{
  begin("C19 answer of another procedure kind than the outstanding one",
        "ANSWER_STALE (kind_mismatch), the setup stays outstanding; the Setup Response is then matched");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_SETUP, 0, clr()));
  mod_resp(CU, D1, 0, 1 * MS);
  CHECK(saw("ANSWER_STALE:kind_mismatch") && lc(CU)->qn == 1);
  e1ev_answer(&M, CU, E1EV_ANS_SETUP_RESP, NULL, 2 * MS, clr());
  CHECK(lc(CU)->qn == 0);
  end();
}

/* ------------------------------------------------------------------------------------------------ further cases */

static void c20_ended_lifecycle_refuses_late_paths(void)
{
  begin("C20 after a failed key change, neither a take-over nor a key change without request is accepted (V3)",
        "Failure -> RELEASE_BEARER+RETIRE, connection ENDED; the release is recorded; take-over REFUSED "
        "(connection_ended), nothing queued, no action; the release answer gives no TAKEOVER_CONFIRM; key change "
        "without request REFUSED (connection_ended), no item; Complete refused");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  e1ev_answer(&M, CU, E1EV_ANS_MOD_FAIL, NULL, 3 * MS, clr());
  CHECK(acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE) && lc(CU)->state == E1EV_LC_ENDED);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 3 * MS, clr())); /* the glue sends the release */
  CHECK(!e1ev_takeover_begin(&M, CU, OBJ_A, ASSOC, NONCE_A, OP1, 6, 3, 10 * MS, clr()));
  CHECK(A.n == 0 && saw("TAKEOVER_REFUSED:connection_ended"));
  CHECK(lc(CU)->qn == 1 && lc(CU)->item.state == E1EV_ITEM_NONE);
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 12 * MS, clr());
  CHECK(A.n == 0 && lc(CU)->qn == 0);
  e1ev_key_no_request(&M, CU, OBJ_A, NONCE_A, OP1, 3, E1EV_PATH_DEDICATED, false, 20 * MS, clr());
  CHECK(saw("KEY_REQUEST_REFUSED:connection_ended") && lc(CU)->item.state == E1EV_ITEM_NONE);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 21 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c21_takeover_queue_full_keeps_item(void)
{
  begin("C21 take-over while E1EV_QMAX procedures are outstanding (V1)",
        "take-over REFUSED (queue_full) before anything changes: the pending key item is not superseded, keeps its "
        "serial, the lifecycle stays ACTIVE; the key request's answer is still its evidence");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  for (unsigned i = 1; i < E1EV_QMAX; i++)
    CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, i * MS, clr())); /* e.g. one PDCP status per DRB */
  CHECK(lc(CU)->qn == E1EV_QMAX);
  const uint64_t serial = lc(CU)->item.serial;
  CHECK(!e1ev_takeover_begin(&M, CU, OBJ_A, ASSOC, NONCE_A, OP1, 6, 3, 10 * MS, clr()));
  CHECK(A.n == 0 && saw("TAKEOVER_REFUSED:queue_full") && !saw("UP_FAILED:superseded"));
  CHECK(lc(CU)->state == E1EV_LC_ACTIVE && lc(CU)->item.state == E1EV_ITEM_PENDING && lc(CU)->item.serial == serial);
  mod_resp(CU, D1, 0, 12 * MS); /* answer to the key request at the head */
  CHECK(lc(CU)->item.state == E1EV_ITEM_EVIDENCED && lc(CU)->qn == E1EV_QMAX - 1);
  end();
}

static void c22_deferred_not_sent_when_due(void)
{
  begin("C22 deferred key change that is not sent when it is due (S1)",
        "key change DEFERRED behind a modification; that answer gives SEND_DEFERRED once; the caller does not send "
        "it (refresh no longer RUNNING) and an ordinary modification goes instead; its answer ends the item "
        "(UP_DEFERRED_NOT_SENT, UP_FAILED refresh_ended) instead of a second SEND_DEFERRED; Complete refused");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 0, clr()));
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 1 * MS) == E1EV_DEFER);
  mod_resp(CU, D1, 0, 3 * MS);
  CHECK(acts(&A) == E1EV_ACT_SEND_DEFERRED && lc(CU)->item.state == E1EV_ITEM_DEFERRED);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 4 * MS, clr())); /* the gate's ordinary branch */
  mod_resp(CU, D1, 0, 6 * MS);
  CHECK(A.n == 0 && saw("UP_DEFERRED_NOT_SENT:refresh_ended") && saw("UP_FAILED:refresh_ended"));
  CHECK(lc(CU)->item.state == E1EV_ITEM_NONE && lc(CU)->state == E1EV_LC_ACTIVE);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 7 * MS, clr()) == E1EV_CP_REFUSE);
  end();
}

static void c23_association_bound_at_first_request(void)
{
  begin("C23 a lifecycle opened without an association is bound by its first real request (V4)",
        "key change without request (no DRB) opens the lifecycle unbound (assoc 0, epoch 0) and is confirmed; the "
        "setup binds it (LC_BOUND, assoc and its current epoch); a request on another association is REFUSED "
        "(assoc_changed), the binding stays; the loss of the bound association ends the lifecycle and clears its "
        "queue; a later tick gives no action");
  e1ev_key_no_request(&M, CU, OBJ_A, NONCE_A, OP1, 3, E1EV_PATH_DEDICATED, false, 0, clr());
  CHECK(lc(CU)->assoc == 0 && lc(CU)->epoch == 0);
  CHECK(e1ev_cp_confirmed(&M, CU, OBJ_A, NONCE_A, OP1, 3, 5, 77, 1 * MS, clr()) == E1EV_CP_CONFIRM);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_SETUP, 10 * MS, clr()));
  CHECK(saw("LC_BOUND") && lc(CU)->assoc == ASSOC && lc(CU)->epoch != 0 && lc(CU)->epoch == e1ev_assoc_epoch(&M, ASSOC));
  CHECK(!e1ev_request(&M, CU, OBJ_A, ASSOC2, E1EV_PROC_MOD, 11 * MS, clr()));
  CHECK(saw("REQUEST_REFUSED:assoc_changed") && lc(CU)->assoc == ASSOC && lc(CU)->qn == 1);
  e1ev_assoc_lost(&M, ASSOC, 20 * MS, clr());
  CHECK(saw("LC_ENDED:association_lost") && lc(CU)->state == E1EV_LC_ENDED && lc(CU)->qn == 0);
  e1ev_tick(&M, 10 * MS + T_E1, clr());
  CHECK(A.n == 0);
  end();
}

static void c24_release_unanswered(void)
{
  begin("C24 a release (e.g. the AMF-commanded one) unanswered until T_e1 while the UE object still exists (V5)",
        "release recorded, connection ENDED; at T_e1 PROC_TIMEOUT and no action at all (no second release, no "
        "retirement); the late Release Complete is stale");
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_SETUP, 0, clr()));
  e1ev_answer(&M, CU, E1EV_ANS_SETUP_RESP, NULL, 2 * MS, clr());
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 10 * MS, clr()));
  CHECK(lc(CU)->state == E1EV_LC_ENDED && lc(CU)->qn == 1);
  e1ev_tick(&M, 10 * MS + T_E1, clr());
  CHECK(A.n == 0 && saw("PROC_TIMEOUT:timeout") && lc(CU)->qn == 0 && lc(CU)->state == E1EV_LC_ENDED);
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 15 * MS + T_E1, clr());
  CHECK(A.n == 0 && saw("ANSWER_STALE:no_outstanding"));
  end();
}

static void c25_ended_lifecycle_timeout_keeps_release(void)
{
  begin("C25 timeout of a modification on a lifecycle already ENDED by a failed key change (V5)",
        "Failure -> RELEASE_BEARER+RETIRE; the release is queued behind an overlapping modification; at that "
        "modification's T_e1 no action (no second release, no second retirement) and the release stays "
        "outstanding; UE gone -> number HELD; Release Complete -> FREE_NUMBER");
  CHECK(key(CU, OBJ_A, NONCE_A, OP1, 3, D1, D1, 0, 0) == E1EV_SEND);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_MOD, 1 * MS, clr())); /* e.g. PDCP status, overlapping */
  e1ev_answer(&M, CU, E1EV_ANS_MOD_FAIL, NULL, 3 * MS, clr());
  CHECK(acts(&A) == (E1EV_ACT_RELEASE_BEARER | E1EV_ACT_RETIRE) && lc(CU)->state == E1EV_LC_ENDED);
  CHECK(e1ev_request(&M, CU, OBJ_A, ASSOC, E1EV_PROC_RELEASE, 3 * MS, clr())); /* the glue sends the release */
  CHECK(lc(CU)->qn == 2);
  e1ev_tick(&M, 1 * MS + T_E1, clr());
  CHECK(A.n == 0 && saw("PROC_TIMEOUT:timeout") && lc(CU)->qn == 1 && lc(CU)->q[0].kind == E1EV_PROC_RELEASE);
  CHECK(!e1ev_ue_gone(&M, CU, OBJ_A, 2 * MS + T_E1, clr()) && e1ev_number_held(&M, CU));
  e1ev_answer(&M, CU, E1EV_ANS_RELEASE_CPLT, NULL, 3 * MS + T_E1, clr());
  const e1ev_action_t *f = act(&A, E1EV_ACT_FREE_NUMBER);
  CHECK(f && f->cu == CU && !e1ev_number_held(&M, CU) && lc(CU) == NULL);
  end();
}

int main(int argc, char **argv)
{
  g_verbose = argc > 1 && strcmp(argv[1], "-v") == 0;
  c01_normal_answer();
  c02_complete_first();
  c03_failure();
  c04_timeout();
  c05_answer_without_request();
  c06_second_request_while_outstanding();
  c06b_later_operation_while_pending();
  c07_release_then_number_reuse();
  c07b_number_reused_while_held();
  c08_association_loss();
  c09_later_refresh_same_lifecycle();
  c10_answer_after_refresh_failed();
  c11_partial_missing();
  c12_partial_failed();
  c13_unnamed_bearer_absent();
  c14_coverage_failure();
  c15_takeover();
  c16_no_request_possible();
  c17_release_never_answered();
  c18_gone_with_modification_unanswered();
  c19_kind_mismatch();
  c20_ended_lifecycle_refuses_late_paths();
  c21_takeover_queue_full_keeps_item();
  c22_deferred_not_sent_when_due();
  c23_association_bound_at_first_request();
  c24_release_unanswered();
  c25_ended_lifecycle_timeout_keeps_release();
  printf("SUMMARY cases=%d failed=%d\n", g_cases, g_cases_failed);
  return g_cases_failed ? 1 : 0;
}
