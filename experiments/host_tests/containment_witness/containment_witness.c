/* Per-UE containment witness on the production core.
 *
 * Includes the tree's adapter test host for its setup helpers
 * (boot/ue_add/arm/for_ue/cell/timer). The core is nr_ebar_deadline.c of
 * the tree: ebar_dl_invalidate() on a committed record honours
 * isolate_task_failure (quarantine + version bump) instead of an
 * unconditional break_hard.
 *
 * Scenario: two UEs, each an independent accepted dedicated fallback, K=2.
 * UE1's fallback is authorized (RUNNING, resource_held = committed), then
 * UE1 leaves / its context is cleared -> ebar_dl_invalidate(id1). UE0 then
 * runs to completion.
 *   isolation off  -> account break_hard, UE0 cannot complete (the default path).
 *   isolation on   -> account not broken, UE1 recorded FAILED+quarantined, UE0 completes.
 */
#define main prior_adapter_main
#include "tests/adapter/test_nr_ebar_deadline_oai.c"
#undef main

#define WMS 1000000ULL

static void key(int i){U(i)->test_path_switch.phase=NR_TEST_PATH_SWITCH_ACTIVATED;nr_ebar_dl_sent(U(i)->rrc_ue_id,2,9,true);nr_ebar_dl_complete(U(i),2,9);}
static void sc_end(int i){U(i)->ebar_samecell.phase=4;nr_ebar_dl_samecell_retired(U(i));U(i)->ebar_samecell.phase=0;}

static unsigned wchecks=0, wfails=0;
#define WCHECK(c,msg) do{wchecks++; if(!(c)){wfails++; printf("  FAIL: %s\n", msg);} }while(0)

static int run_case(int isolate)
{
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE", isolate?"1":"0", 1);
  setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN", isolate?"1":"0", 1);
  vclock_ns = 900*WMS;
  boot("2","2","0");                 /* CAP_C=2, CAP_K=2, BG=0 */
  carrier = EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc = 0;
  ue_add(0,11); ue_add(1,22);
  uint64_t o = vclock_ns;
  arm(0, o+2000*WMS, 1);             /* UE0: far-future dedicated fallback */
  arm(1, o+900*WMS, 1);              /* UE1: dedicated fallback due at +900 */
  ebar_dl_id id0 = for_ue(U(0))->id, id1 = for_ue(U(1))->id;

  advance(900*WMS); nr_ebar_dl_timer(7);   /* UE1 fallback executes at due */
  const ebar_dl_record *r1 = ebar_dl_query(&cell, id1);
  int committed = r1 && r1->phase==DL_RUNNING && r1->resource_held && !r1->security_confirmed;
  int broken_before = cell.broken;

  ebar_dl_result rc = ebar_dl_invalidate(&cell, id1, vclock_ns); /* UE1 leaves while committed */
  int broken_after = cell.broken;

  advance(o+2000*WMS - vclock_ns); nr_ebar_dl_timer(7);          /* UE0 reaches its due */
  const ebar_dl_record *r0 = ebar_dl_query(&cell, id0);
  int ue0_running = r0 && r0->phase==DL_RUNNING;
  if(ue0_running){ advance(200*WMS); key(0); advance(20*WMS); sc_end(0); r0 = ebar_dl_query(&cell, id0); }
  int ue0_done = r0 && r0->phase==DL_DONE;
  const ebar_dl_record *r1b = ebar_dl_query(&cell, id1);

  printf("CASE isolate=%d committed=%d invalidate_rc=%d broken_before=%d broken_after=%d "
         "ue0_running=%d ue0_done=%d r1_phase=%d r1_resource_held=%d r1_quarantined=%d\n",
         isolate, committed, (int)rc, broken_before, broken_after,
         ue0_running, ue0_done,
         (int)(r1b?r1b->phase:-1), (int)(r1b?r1b->resource_held:0), (int)(r1b?r1b->holding_quarantined:0));

  WCHECK(committed, "UE1 reached committed (RUNNING, held, unconfirmed) before invalidate");
  WCHECK(!broken_before, "account healthy before invalidate");
  if(isolate){
    WCHECK(!broken_after, "ON: invalidating one committed task does NOT break the account");
    WCHECK(ue0_done, "ON: the OTHER UE's activation still completes (per-UE containment)");
    WCHECK(r1b && r1b->phase==DL_FAILED, "ON: the leaving task is recorded FAILED");
    WCHECK(r1b && r1b->holding_quarantined, "ON: its unresolved holding is quarantined, not silently cancelled");
  } else {
    WCHECK(broken_after, "OFF: isolation off, the committed invalidation hard-stops the account");
    WCHECK(!ue0_done, "OFF: the other UE cannot complete on the stopped account");
  }
  return broken_after;
}

int main(void)
{
  verbose = false;
  printf("== per-UE containment witness ==\n");
  int off = run_case(0);
  int on  = run_case(1);
  int pass = (off==1) && (on==0) && (wfails==0);
  printf("WITNESS checks=%u failures=%u OFF_broke=%d ON_broke=%d pass=%d\n",
         wchecks, wfails, off, on, pass);
  return pass ? 0 : 1;
}
