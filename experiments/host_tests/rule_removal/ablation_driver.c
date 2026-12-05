/* Rule-removal driver: counts the violations of the model's rules that appear when a rule is
 * removed from the core. Compiled three times against a core copy with #ifdef
 * hooks: baseline (no macro), ABLATE_A1 (no full-set recheck), ABLATE_A3
 * (release-at-confirm). Reuses the adapter test host's setup helpers, like the
 * containment witness. A1 and A3 (rules R1 and R3) live in the pure core; R2
 * (purpose capture) is an adapter/protocol rule in the response handler and is
 * tested by mutation in ../response_tags, not here. */
#define main prior_adapter_main
#include "tests/adapter/test_nr_ebar_deadline_oai.c"
#undef main
#define WMS 1000000ULL

static void key(int i){U(i)->test_path_switch.phase=NR_TEST_PATH_SWITCH_ACTIVATED;nr_ebar_dl_sent(U(i)->rrc_ue_id,2,9,true);nr_ebar_dl_complete(U(i),2,9);}

static int held_running(void){
  int n=0;
  for(size_t i=0;i<cell.count;i++){
    const ebar_dl_record *r=&cell.records[i];
    if(r->phase==DL_RUNNING && r->resource_held && !r->resource_released) n++;
  }
  return n;
}

/* A1: two tasks, K=1, whose authorized occupancy intervals overlap. The full-set
 * recheck refuses the second (only one physical holder allowed). Without it,
 * both authorize -> two simultaneous holders at K=1 (an unaccounted overlap). */
static int test_A1(void){
  /* Replacement path, rule R1. Two tasks with non-overlapping fallback
   * dues install feasibly at K=1. UE1's fallback is authorized and holds
   * [500,1300). Then UE0 consumes a movement at 900, i.e. authorizes [900,1700),
   * which overlaps UE1's live holding at K=1. The full-set recheck refuses
   * it; ABLATE_A1 (candidate-only) commits it -> two holders at K=1. */
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE","1",1);setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN","1",1);
  vclock_ns=900*WMS; boot("2","1","0"); /* C=2, K=1 */
  carrier=EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc=0;
  ue_add(0,11); ue_add(1,22); source_du[1]=78;
  uint64_t o=vclock_ns;
  arm(1,o+500*WMS,1);                             /* UE1 fallback due 500 -> [500,1300), installs OK (disjoint) */
  arm(0,o+1700*WMS,3);                            /* UE0 fallback due 1700, bit1=ride allowed */
  advance(500*WMS); nr_ebar_dl_timer(7);          /* UE1 authorizes, holds [500,1300) */
  advance(400*WMS);                               /* now = 900 */
  nr_HO_F1_trigger_target(&g_rrc,11,300);         /* UE0 consumes a movement at 900 -> authorize [900,1700) */
  int holders=held_running();
  printf("A1 holders_at_K1=%d (baseline expect 1; ablated=2 is the violation)\n",holders);
  return holders>1;                                /* 1 = violation present */
}

/* A3: authorize a task (holds), confirm its key without a real release. Completion-
 * aware reclamation keeps the holding (confirm != release), so a second
 * overlapping task is refused at K=1. Release-at-confirm deletes the holding at
 * confirmation while the resource is physically still out -> the second task
 * authorizes over an unaccounted, physically-live holding. */
static int test_A3(void){
  setenv("OAI_EBAR_DL_ISOLATE_TASK_FAILURE","1",1);setenv("OAI_EBAR_DL_ISOLATE_ORDINARY_OVERRUN","1",1);
  vclock_ns=900*WMS; boot("2","1","0");
  carrier=EBAR_DL_CARRIER_SAMECELL_FALLBACK; sc_rc=0;
  ue_add(0,11); ue_add(1,22);
  uint64_t o=vclock_ns;
  arm(0,o+900*WMS,1);
  advance(900*WMS); nr_ebar_dl_timer(7);          /* UE0 authorizes, holds */
  key(0);                                          /* confirm key; no sc_end -> no real release */
  ebar_dl_id id0=for_ue(U(0))->id;
  const ebar_dl_record *r0=ebar_dl_query(&cell,id0);
  int u0_still_physically_out = r0 && !r0->resource_released; /* baseline: true; A3: false (deleted at confirm) */
  arm(1,o+1000*WMS,1);
  advance(100*WMS); nr_ebar_dl_timer(7);          /* UE1 authorization attempt */
  ebar_dl_id id1=for_ue(U(1))->id;
  const ebar_dl_record *r1=ebar_dl_query(&cell,id1);
  int u1_authorized = r1 && r1->phase==DL_RUNNING && r1->resource_held;
  /* Violation = UE1 authorized while UE0's holding was released only by confirm
   * (not by real release). In the ablated build UE0.resource_released is set at
   * confirm, so u0_still_physically_out is false and u1 authorized. */
  int violation = u1_authorized && !u0_still_physically_out;
  printf("A3 u1_authorized=%d u0_released_at_confirm=%d (violation=%d)\n",u1_authorized,!u0_still_physically_out,violation);
  return violation;
}

int main(void){
  verbose=false;
  int a1=test_A1();
  int a3=test_A3();
#if defined(ABLATE_A1)
  const char *variant="ABLATE_A1";
#elif defined(ABLATE_A3)
  const char *variant="ABLATE_A3";
#else
  const char *variant="baseline";
#endif
  printf("VARIANT %s A1_violation=%d A3_violation=%d\n",variant,a1,a3);
  return 0;
}
