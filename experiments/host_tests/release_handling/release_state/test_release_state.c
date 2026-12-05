/* Host test of the release table (nr_ebar_release_state.h) and the claim registry (nr_ebar_r_claims.c).
 *
 * Part U: the release table alone.
 * Part C: claim certification with the table's functions, each next to the function without the table that it
 *         replaces, so every row shows the no-table rule and the table rule on the same inputs.
 * Part S: scenarios with a DU model that removes a context by DU UE id alone, answers an unknown id with a Complete
 *         and may give a freed id to a new context.  The CU senders are modelled by direct calls: without the table
 *         every command is sent, with the table the table is asked first.  These rows test the rule, not the
 *         production functions.
 *
 * Exit status 0 when every table expectation holds and every no-table row shows the misattribution it is written
 * to show (a Complete of one command certifying another object's claim).
 */
#include <stdio.h>
#include <string.h>
#include "nr_ebar_release_state.h"
#include "nr_ebar_r_claims.h"

/* begin without expiry of outstanding commands (max_age_ns = 0) */
#define BEGIN(t, obj, cu, assoc, ep, exp, du, snd, cont, ck, now, ser) \
  ebar_rs_begin(t, obj, cu, assoc, ep, exp, du, snd, cont, ck, now, 0, ser)

static int fails, checks;
#define CHECK(cond, name) \
  do { \
    checks++; \
    if (!(cond)) { fails++; printf("  FAIL  %s\n", name); } else printf("  ok    %s\n", name); \
  } while (0)

/* ------------------------------------------------------------------ DU model */
#define DU_MAX 8
typedef struct { bool used; uint32_t du_ue_id; int ghost; } du_ctx; /* ghost: which real context this is */
typedef struct { du_ctx c[DU_MAX]; int removed_wrong; int echoes; } du_model;
static void du_add(du_model *d, uint32_t id, int ghost)
{
  for (int i = 0; i < DU_MAX; i++)
    if (!d->c[i].used) { d->c[i] = (du_ctx){true, id, ghost}; return; }
}
static bool du_has(const du_model *d, int ghost)
{
  for (int i = 0; i < DU_MAX; i++)
    if (d->c[i].used && d->c[i].ghost == ghost) return true;
  return false;
}
/* A Release Command naming `id`, sent for the context `meant`.  Returns the ghost removed, or 0 for an echo. */
static int du_command(du_model *d, uint32_t id, int meant)
{
  for (int i = 0; i < DU_MAX; i++)
    if (d->c[i].used && d->c[i].du_ue_id == id) {
      const int g = d->c[i].ghost;
      d->c[i].used = false;
      if (g != meant) d->removed_wrong++;
      return g;
    }
  d->echoes++;
  return 0;
}

/* ------------------------------------------------------------------ part U */
static void part_u(void)
{
  printf("Part U: release table\n");
  ebar_rs_table t; ebar_rs_init(&t);
  uint64_t s1 = 0, s2 = 0, s3 = 0;
  const uint64_t A = 11, B = 12;
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 100, 4, false, 0, 1000, &s1) == EBAR_RS_SEND && s1 != 0, "U1 first command is sent");
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 100, 6, true, 0, 1001, &s2) == EBAR_RS_ALREADY_COMMANDED && s2 == s1,
        "U2 same object, same context, command outstanding: not sent, names the outstanding command");
  CHECK(BEGIN(&t, B, 1, 5, 70, 0, 100, 6, true, 0, 1002, &s2) == EBAR_RS_WIRE_BUSY && s2 == s1,
        "U3 another object while a command is outstanding: not sent");
  CHECK(BEGIN(&t, 0, 1, 5, 70, 0, 100, 2, true, 0, 1003, &s2) == EBAR_RS_WIRE_BUSY,
        "U4 no object (unknown CU UE number) while a command is outstanding: not sent");
  ebar_rs_entry e;
  CHECK(ebar_rs_complete(&t, 5, 70, 100, 2000, &e) && e.serial == s1 && e.object == A && e.sender == 4,
        "U5 Complete is matched to the command it answers");
  CHECK(!ebar_rs_complete(&t, 5, 70, 100, 2001, &e), "U6 second Complete for the wire key (echo or duplicate) matches nothing");
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 100, 6, true, 0, 2002, &s2) == EBAR_RS_ALREADY_RELEASED && s2 == s1,
        "U7 same object after its Complete: not sent, names the completed command");
  CHECK(BEGIN(&t, B, 2, 5, 70, 0, 100, 6, true, 0, 2003, &s2) == EBAR_RS_SEND && s2 != s1,
        "U8 another object after the Complete (the DU gave the id to its context): sent");
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 100, 4, false, 0, 2004, &s3) == EBAR_RS_WIRE_BUSY,
        "U9 the earlier object asks again while the new holder's command is outstanding: not sent");
  CHECK(ebar_rs_complete(&t, 5, 70, 100, 2005, &e) && e.object == B, "U10 the Complete is the new holder's");
  /* transport refusal */
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 101, 4, false, 0, 3000, &s1) == EBAR_RS_SEND, "U11 command for another context");
  CHECK(ebar_rs_unsent(&t, s1) && !ebar_rs_unsent(&t, s1), "U12 transport refused: entry removed once");
  CHECK(!ebar_rs_complete(&t, 5, 70, 101, 3001, &e), "U13 a Complete for a command that never left RRC matches nothing");
  CHECK(BEGIN(&t, A, 1, 5, 70, 0, 101, 4, false, 0, 3002, &s2) == EBAR_RS_SEND && s2 != s1,
        "U14 the context can be commanded later; serials are not reused");
  /* epochs */
  CHECK(ebar_rs_count(&t, EBAR_RS_COMMANDED) == 1, "U15 one command outstanding before the association closes");
  CHECK(BEGIN(&t, A, 1, 5, 0, 0, 102, 4, false, 0, 4000, &s3) == EBAR_RS_STALE_EPOCH && s3 == 0,
        "U16 association closed: nothing is sent");
  CHECK(ebar_rs_count(&t, EBAR_RS_COMMANDED) == 0 && ebar_rs_count(&t, EBAR_RS_ORPHANED) == 1,
        "U17 the outstanding command of the closed association is orphaned, not completed, and no longer holds a slot against eviction");
  CHECK(BEGIN(&t, A, 1, 5, 71, 70, 102, 4, false, 0, 4001, &s3) == EBAR_RS_STALE_EPOCH,
        "U18 instance recorded on an ended epoch: nothing is sent on the new epoch");
  CHECK(BEGIN(&t, B, 2, 5, 71, 0, 101, 6, true, 0, 4002, &s3) == EBAR_RS_SEND,
        "U19 same association id and DU UE id on a new epoch is a new context: sent");
  CHECK(ebar_rs_complete(&t, 5, 71, 101, 4003, &e) && e.serial == s3 && e.object == B,
        "U20 a Complete on the new epoch answers the new epoch's command only");
  /* an association id that is never used again: the lost-connection call orphans its commands */
  {
    ebar_rs_table c; ebar_rs_init(&c); uint64_t s = 0;
    BEGIN(&c, A, 1, 9, 30, 0, 500, 6, true, 0, 10, &s);
    BEGIN(&c, B, 2, 9, 30, 0, 501, 6, true, 0, 11, &s);
    CHECK(ebar_rs_assoc_epoch(&c, 9, 0, 20) == 2 && ebar_rs_count(&c, EBAR_RS_COMMANDED) == 0,
          "U20b lost connection: both outstanding commands of the association are orphaned");
  }
  /* expiry of an outstanding command (queued, then dropped before transmission) */
  {
    ebar_rs_table x; ebar_rs_init(&x); uint64_t a1 = 0, a2 = 0, b1 = 0; ebar_rs_entry ce;
    const uint64_t AGE = 2000;
    CHECK(ebar_rs_begin(&x, A, 1, 5, 70, 0, 100, 4, false, 0, 1000, AGE, &a1) == EBAR_RS_SEND, "X1 command recorded");
    CHECK(ebar_rs_begin(&x, A, 1, 5, 70, 0, 100, 6, true, 0, 2999, AGE, &a2) == EBAR_RS_ALREADY_COMMANDED,
          "X2 within the age bound the context is not commanded again");
    CHECK(ebar_rs_peek(&x, A, 5, 70, 0, 100, 3001, AGE, NULL) == EBAR_RS_SEND, "X3 past the bound a command may be sent again");
    CHECK(ebar_rs_begin(&x, A, 1, 5, 70, 0, 100, 6, true, 0, 3001, AGE, &a2) == EBAR_RS_SEND && a2 == a1,
          "X4 the same object sends again under the same serial");
    CHECK(ebar_rs_begin(&x, A, 1, 5, 70, 0, 100, 6, true, 0, 3002, AGE, &a2) == EBAR_RS_ALREADY_COMMANDED,
          "X5 and the bound starts again");
    CHECK(ebar_rs_complete(&x, 5, 70, 100, 3100, &ce) && ce.serial == a1, "X6 the Complete is matched to that serial");
    ebar_rs_begin(&x, A, 1, 5, 70, 0, 101, 4, false, 0, 1000, AGE, &a1);
    CHECK(ebar_rs_begin(&x, B, 2, 5, 70, 0, 101, 6, true, 0, 2500, AGE, &b1) == EBAR_RS_WIRE_BUSY,
          "X7 another object within the bound: not sent");
    CHECK(ebar_rs_begin(&x, B, 2, 5, 70, 0, 101, 6, true, 0, 3500, AGE, &b1) == EBAR_RS_SEND && b1 != a1
            && ebar_rs_count(&x, EBAR_RS_ORPHANED) == 1,
          "X8 another object past the bound: a new command; the unanswered one is orphaned, never completed");
    CHECK(ebar_rs_complete(&x, 5, 70, 101, 3600, &ce) && ce.serial == b1 && ce.object == B,
          "X9 the Complete answers the new command, not the orphaned one");
  }
  /* a new context that carries the id of a released one */
  {
    ebar_rs_table n; ebar_rs_init(&n); uint64_t s = 0; ebar_rs_entry ce;
    BEGIN(&n, A, 1, 5, 70, 0, 100, 7, false, 0, 10, &s);
    ebar_rs_complete(&n, 5, 70, 100, 20, &ce);
    CHECK(BEGIN(&n, A, 1, 5, 70, 0, 100, 6, true, 0, 30, &s) == EBAR_RS_ALREADY_RELEASED,
          "L1 without news of a new context, the released context is not commanded again");
    CHECK(ebar_rs_context_learned(&n, 5, 70, 100) == 1, "L2 the CU learns a new context with the same id: the record of the old one is removed");
    CHECK(BEGIN(&n, A, 1, 5, 70, 0, 100, 6, true, 0, 40, &s) == EBAR_RS_SEND,
          "L3 the same UE object's new context with a reused DU UE id is commanded");
    CHECK(ebar_rs_context_learned(&n, 5, 70, 100) == 0 && ebar_rs_count(&n, EBAR_RS_COMMANDED) == 1,
          "L4 an outstanding command is never removed by that call");
  }
  /* capacity */
  ebar_rs_table f; ebar_rs_init(&f);
  bool all = true;
  for (uint32_t i = 0; i < EBAR_RS_MAX; i++) all = all && BEGIN(&f, 100 + i, i, 5, 70, 0, 1000 + i, 6, true, 0, i, &s1) == EBAR_RS_SEND;
  CHECK(all, "U21 the table takes EBAR_RS_MAX outstanding commands");
  CHECK(BEGIN(&f, 9999, 1, 5, 70, 0, 5000, 6, true, 0, 9000, &s1) == EBAR_RS_FULL, "U22 full of outstanding commands: refused");
  CHECK(ebar_rs_complete(&f, 5, 70, 1000 + 7, 9001, &e), "U23 one command completes");
  CHECK(BEGIN(&f, 9999, 1, 5, 70, 0, 5000, 6, true, 0, 9002, &s1) == EBAR_RS_SEND, "U24 a completed entry is replaced; outstanding ones are kept");
  CHECK(ebar_rs_count(&f, EBAR_RS_COMMANDED) == EBAR_RS_MAX, "U25 no outstanding command was evicted");
  ebar_rs_table z; memset(&z, 0, sizeof(z));
  CHECK(BEGIN(&z, A, 1, 5, 70, 0, 100, 4, false, 0, 1, &s1) == EBAR_RS_SEND && s1 != 0, "U26 a zero-initialised table never issues serial 0");
}

/* ------------------------------------------------------------------ part C */
static ebar_dl_id rec(uint64_t ctx, uint64_t op) { return (ebar_dl_id){.session = 1, .context = ctx, .handle = 1, .operation = op}; }

static void part_c(void)
{
  printf("Part C: claim certification (no-table rule vs table rule on the same inputs)\n");
  /* R5: object A's claim instance was commanded, the command was dropped; A is gone; the CU UE number 3 and the
   * tuple (5, epoch 70, 100) are reused by object B, whose own release completes. */
  {
    ebar_r_claim_table o; ebar_r_claims_init(&o);
    int a = ebar_r_claim_open(&o, rec(1001, 1), 3);
    ebar_r_claim_add_instance(&o, a, 5, 70, 9, 3, 100);
    ebar_r_claims_release_sent(&o, 3, 5, 100);                   /* without the table: set whatever the transport answered */
    CHECK(ebar_r_claims_crel(&o, 3, 5, 70, 100) == a, "R5 no-table: A's claim is certified by B's Complete (defect reproduced)");

    ebar_r_claim_table n; ebar_r_claims_init(&n);
    ebar_rs_table t; ebar_rs_init(&t);
    uint64_t sa = 0, sb = 0; ebar_rs_entry e;
    a = ebar_r_claim_open(&n, rec(1001, 1), 3);
    ebar_r_claim_add_instance(&n, a, 5, 70, 9, 3, 100);
    BEGIN(&t, 11, 3, 5, 70, 70, 100, 4, false, 0, 10, &sa);
    ebar_rs_unsent(&t, sa);                                      /* dropped: instance not marked */
    BEGIN(&t, 12, 3, 5, 70, 0, 100, 6, true, 0, 20, &sb); /* B's own release */
    const bool m = ebar_rs_complete(&t, 5, 70, 100, 30, &e);
    CHECK(m && ebar_r_claims_crel_serial(&n, e.serial, 5, 70, 100) == -1 && !ebar_r_claim_all_certified(&n, a),
          "R5 table: B's Complete certifies nothing of A");
  }
  /* R6: A and B hold claims with the same number and tuple; B retires. */
  {
    ebar_r_claim_table o; ebar_r_claims_init(&o);
    int a = ebar_r_claim_open(&o, rec(1001, 1), 3), b = ebar_r_claim_open(&o, rec(1002, 2), 3);
    ebar_r_claim_add_instance(&o, a, 5, 70, 9, 3, 100);
    ebar_r_claim_add_instance(&o, b, 5, 70, 9, 3, 100);
    ebar_r_claims_release_sent(&o, 3, 5, 100);
    CHECK(ebar_r_claim_at(&o, a)->inst[0].release_sent, "R6 no-table: B's retirement marks A's instance (defect reproduced)");

    ebar_r_claim_table n; ebar_r_claims_init(&n);
    a = ebar_r_claim_open(&n, rec(1001, 1), 3); b = ebar_r_claim_open(&n, rec(1002, 2), 3);
    ebar_r_claim_add_instance(&n, a, 5, 70, 9, 3, 100);
    ebar_r_claim_add_instance(&n, b, 5, 70, 9, 3, 100);
    ebar_r_claim_instance_commanded(&n, b, 0, 77);
    CHECK(!ebar_r_claim_at(&n, a)->inst[0].release_sent && ebar_r_claim_at(&n, b)->inst[0].release_sent,
          "R6 table: only B's instance is marked");
    CHECK(ebar_r_claims_crel_serial(&n, 77, 5, 70, 100) == b && !ebar_r_claim_all_certified(&n, a) && ebar_r_claim_all_certified(&n, b),
          "R6 table: the Complete of B's command certifies B's instance only");
    CHECK(ebar_r_claims_crel_serial(&n, 77, 5, 70, 100) == -1, "R6 table: repeated evidence certifies once");
  }
  /* R7: the transport refuses the retirement command. */
  {
    ebar_r_claim_table n; ebar_r_claims_init(&n);
    ebar_rs_table t; ebar_rs_init(&t);
    uint64_t s = 0; ebar_rs_entry e;
    int a = ebar_r_claim_open(&n, rec(1001, 1), 3);
    ebar_r_claim_add_instance(&n, a, 5, 70, 9, 3, 100);
    BEGIN(&t, 11, 3, 5, 70, 70, 100, 4, false, 0, 10, &s);
    ebar_rs_unsent(&t, s);
    CHECK(!ebar_r_claim_at(&n, a)->inst[0].release_sent, "R7 table: a dropped command does not mark the instance");
    CHECK(BEGIN(&t, 11, 3, 5, 70, 70, 100, 7, false, 55, 20, &s) == EBAR_RS_SEND && ebar_r_claim_instance_commanded(&n, a, 0, s),
          "R7 table: a later real command of the same object marks it");
    CHECK(ebar_rs_complete(&t, 5, 70, 100, 30, &e) && ebar_r_claims_crel_serial(&n, e.serial, 5, 70, 100) == a && ebar_r_claim_all_certified(&n, a),
          "R7 table: its Complete certifies the instance");
  }
  /* certify from a recorded Complete; wrong tuple or epoch certifies nothing */
  {
    ebar_r_claim_table n; ebar_r_claims_init(&n);
    int a = ebar_r_claim_open(&n, rec(1001, 1), 3);
    ebar_r_claim_add_instance(&n, a, 5, 70, 9, 3, 100);
    ebar_r_claim_add_instance(&n, a, 6, 80, 10, 3, 200);
    ebar_r_claim_instance_commanded(&n, a, 0, 5);
    CHECK(ebar_r_claims_crel_serial(&n, 5, 5, 71, 100) == -1, "C1 a Complete on another epoch certifies nothing");
    CHECK(ebar_r_claims_crel_serial(&n, 5, 5, 70, 101) == -1, "C2 a Complete naming another DU UE id certifies nothing");
    CHECK(ebar_r_claims_crel_serial(&n, 6, 5, 70, 100) == -1, "C3 a Complete answering another command certifies nothing");
    CHECK(ebar_r_claims_crel_serial(&n, 5, 5, 70, 100) == a && !ebar_r_claim_all_certified(&n, a), "C4 one instance certified, claim not ready");
    CHECK(ebar_r_claim_instance_certify_recorded(&n, a, 1, 9) && ebar_r_claim_all_certified(&n, a), "C5 second instance certified from a recorded Complete");
    CHECK(!ebar_r_claim_instance_certify_recorded(&n, a, 1, 9) && !ebar_r_claim_instance_commanded(&n, a, 1, 9), "C6 a certified instance is not changed again");
    CHECK(!ebar_r_claim_instance_commanded(&n, a, 0, 0) && !ebar_r_claim_instance_certify_recorded(&n, a, 5, 9), "C7 serial 0 and bad index refused");
  }
}

/* ------------------------------------------------------------------ part S */
/* One UE object X (CU number 3) with DU context ghost 1 at (assoc 5, epoch 70, DU UE id 100). */
typedef struct { du_model du; ebar_rs_table t; bool table; int commands; } world;
static void world_init(world *w, bool table) { memset(w, 0, sizeof(*w)); ebar_rs_init(&w->t); w->table = table; }
/* CU sender: returns true if a command was sent; *removed gets the ghost the DU removed (0 = echo). */
static bool cu_send(world *w, uint64_t object, uint32_t du_id, int meant, int sender, uint64_t now, int *removed, uint64_t *serial)
{
  uint64_t s = 0;
  if (w->table && BEGIN(&w->t, object, 3, 5, 70, 0, du_id, (uint8_t)sender, sender == 6, 0, now, &s) != EBAR_RS_SEND) {
    if (serial) *serial = s;
    return false;
  }
  if (serial) *serial = s;
  w->commands++;
  const int g = du_command(&w->du, du_id, meant);
  if (removed) *removed = g;
  return true;
}

static void scenario(bool table)
{
  const char *tag = table ? "table" : "no-table";
  char name[160];
  /* R1/T1: same-cell failure.  Retirement command (S4), then the AMF's command (S6) before the first Complete. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    cu_send(&w, 11, 100, 1, 4, 10, NULL, NULL);
    cu_send(&w, 11, 100, 1, 6, 11, NULL, NULL);
    snprintf(name, sizeof name, "R1 %s: commands to the context = %d (%s)", tag, w.commands, table ? "one" : "two, defect reproduced");
    CHECK(w.commands == (table ? 1 : 2), name);
  }
  /* R2: the first Complete arrives before the AMF's command. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    ebar_rs_entry e; uint64_t s = 0;
    cu_send(&w, 11, 100, 1, 4, 10, NULL, NULL);
    if (table) ebar_rs_complete(&w.t, 5, 70, 100, 12, &e);
    const bool sent = cu_send(&w, 11, 100, 1, 6, 13, NULL, &s);
    snprintf(name, sizeof name, "R2 %s: second command %s", tag, table ? "not sent, release finished from the recorded Complete" : "sent, answered by an echo (defect reproduced)");
    CHECK(table ? (!sent && w.commands == 1 && w.du.echoes == 0) : (sent && w.commands == 2 && w.du.echoes == 1), name);
  }
  /* R3: as R2, and the DU gives id 100 to a new UE (ghost 2, another UE object) before the AMF's command. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    ebar_rs_entry e;
    cu_send(&w, 11, 100, 1, 4, 10, NULL, NULL);
    if (table) ebar_rs_complete(&w.t, 5, 70, 100, 12, &e);
    du_add(&w.du, 100, 2);
    cu_send(&w, 11, 100, 1, 6, 13, NULL, NULL);
    snprintf(name, sizeof name, "R3 %s: the new UE's DU context %s", tag, table ? "is untouched" : "is removed by the second command (defect reproduced)");
    CHECK(table ? (du_has(&w.du, 2) && w.du.removed_wrong == 0) : (!du_has(&w.du, 2) && w.du.removed_wrong == 1), name);
  }
  /* R4/T3: two AMF commands for one UE object. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    cu_send(&w, 11, 100, 1, 6, 10, NULL, NULL);
    cu_send(&w, 11, 100, 1, 6, 11, NULL, NULL);
    snprintf(name, sizeof name, "R4 %s: commands = %d", tag, w.commands);
    CHECK(w.commands == (table ? 1 : 2), name);
  }
  /* T6: retirement command for X; X's UE object is removed; the DU's own Release Request for the context crossed
   * the command and now arrives for an unknown CU UE number (sender S2, no object). */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    cu_send(&w, 11, 100, 1, 4, 10, NULL, NULL);
    du_add(&w.du, 100, 2); /* the DU has reused the id by the time the second command would arrive */
    cu_send(&w, 0, 100, 1, 2, 11, NULL, NULL);
    snprintf(name, sizeof name, "T6 %s: %s", tag, table ? "no command for the crossed Release Request" : "second command removes the id's new holder (defect reproduced)");
    CHECK(table ? (w.commands == 1 && w.du.removed_wrong == 0) : (w.commands == 2 && w.du.removed_wrong == 1), name);
  }
  /* K: a UE object's own, single release is unchanged. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    int removed = -1; ebar_rs_entry e;
    const bool sent = cu_send(&w, 11, 100, 1, 6, 10, &removed, NULL);
    const bool matched = table ? ebar_rs_complete(&w.t, 5, 70, 100, 11, &e) : true;
    snprintf(name, sizeof name, "K1 %s: a single release is sent, removes its own context, and its Complete is matched", tag);
    CHECK(sent && removed == 1 && matched && w.du.removed_wrong == 0 && w.du.echoes == 0, name);
  }
  /* K: after X's release completed, a NEW object that got the same DU UE id is released normally. */
  {
    world w; world_init(&w, table); du_add(&w.du, 100, 1);
    int removed = -1; ebar_rs_entry e;
    cu_send(&w, 11, 100, 1, 6, 10, NULL, NULL);
    if (table) ebar_rs_complete(&w.t, 5, 70, 100, 11, &e);
    du_add(&w.du, 100, 2);
    const bool sent = cu_send(&w, 12, 100, 2, 6, 20, &removed, NULL);
    snprintf(name, sizeof name, "K2 %s: a new object holding a reused DU UE id is released by its own command", tag);
    CHECK(sent && removed == 2 && w.du.removed_wrong == 0, name);
  }
}

/* ------------------------------------------------------------------ part O: one UE object, two senders
 * Without a common identity the retirement (S4) names the UE object by a value derived from its nonce, the
 * AMF-commanded release (S6) by the object identity.  With the retirement command outstanding, S6 is then refused
 * as "another object's command is outstanding", and the Complete of S4 is not applied to the UE: the UE stays.
 * The table resolves both to the same identity.  `retire_obj` is the identity the retirement uses. */
static void part_o(uint64_t ue_obj, uint64_t retire_obj, const char *tag, bool expect_stuck)
{
  char name[200];
  ebar_rs_table t; ebar_rs_init(&t);
  uint64_t s = 0; ebar_rs_entry e;
  BEGIN(&t, retire_obj, 3, 5, 70, 70, 100, 4, false, 0, 10, &s);            /* retirement command leaves RRC */
  const ebar_rs_verdict v = ebar_rs_peek(&t, ue_obj, 5, 70, 0, 100, 13, 0, NULL); /* AMF command 3 ms later */
  const bool s6_sent = (v == EBAR_RS_SEND);
  const bool waits = (v == EBAR_RS_ALREADY_COMMANDED);
  const bool matched = ebar_rs_complete(&t, 5, 70, 100, 200, &e);            /* the DU answers the retirement command */
  const bool ue_removed = matched && e.object == ue_obj;                     /* the handler's rule */
  const bool stuck = !s6_sent && !ue_removed;
  snprintf(name, sizeof name, "O1 %s: AMF release with the retirement command outstanding: %s", tag,
           expect_stuck ? "refused as another object's, Complete not applied, UE never removed (defect reproduced)"
                        : "not sent again, the outstanding Complete removes the UE");
  CHECK(expect_stuck ? (stuck && v == EBAR_RS_WIRE_BUSY) : (waits && ue_removed && !s6_sent), name);
}

int main(void)
{
  part_u();
  part_c();
  printf("Part S: scenarios, senders modelled, no-table rule (no table)\n");
  scenario(false);
  printf("Part S: scenarios, senders modelled, table rule (table)\n");
  scenario(true);
  printf("Part O: one UE object named by two senders\n");
  part_o(1, (UINT64_C(1) << 63) | 7, "object named differently by the two senders", true);
  part_o(1, 1, "one identity for both senders", false);
  printf("\nchecks=%d failed=%d\n", checks, fails);
  return fails ? 1 : 0;
}
