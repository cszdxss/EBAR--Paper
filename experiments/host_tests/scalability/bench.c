/* bench.c: EBAR resource-account scalability microbenchmark.
 *
 * Links against the unmodified nr_ebar_deadline.c of the tree.  The only
 * difference between builds is EBAR_DL_MAX / EBAR_DL_ORD_MAX in a sed-patched
 * copy of nr_ebar_deadline.h (see run_scalability.sh).  Single thread.  Every
 * timed call's return code is checked and a wrong code aborts the run, so no
 * timing comes from a refused or short-circuited call.
 *
 *   bench --check                      correctness sweep (2 reps per point) + capacity edges
 *   bench --bench [--budget S] [--minreps K] [--maxreps K] [--maxn K] [--patterns DSRQ]
 *
 * Output: one JSON object per line on stdout.
 *
 * Patterns (adapter profile: slot 450 ms, guard 10 ms, J 20 ms, L 800 ms, envelope 800 ms):
 *   D dense    C=K=m+2: all reservations and all in-flight bookings overlap one instant
 *   S sparse   C=K=1  : reservations 900 ms apart, bookings are released tombstones
 *   R chain    C=m+2, K=1: back-to-back reservations; an ordinary request is refused
 *              and the next-free hint walks every blocking end point
 *   Q chain    same chain at the shipped C=K=1
 * n obligation records, o = n/4 ordinary bookings, m = n + o live claims.
 */
#define _GNU_SOURCE
#include "nr_ebar_deadline.h"
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define MS UINT64_C(1000000)
#define SLOT (450*MS)
#define GUARD (10*MS)
#define JIT (20*MS)
#define HOLD (800*MS)
#define ENV (800*MS)
#define TBASE (20*SLOT)                 /* 9 s, slot aligned */
#define HORIZON (UINT64_C(4000000)*MS)  /* 4000 s: never reached */

static double budget_s=1.0;
static unsigned min_reps=21,max_reps=50000,max_n=0;
static int check_mode;
static const char *patterns="DSRQ";
static unsigned long checks_done;

static void fatal(const char *what,long got,long want)
{
  fprintf(stderr,"FATAL N=%d %s: got %ld want %ld\n",EBAR_DL_MAX,what,got,want);
  exit(2);
}
#define EXPECT(expr,want,what) do{ long g_=(long)(expr); if(g_!=(long)(want)) fatal(what,g_,(long)(want)); checks_done++; }while(0)

static inline uint64_t tnow(void)
{
  struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
  return (uint64_t)t.tv_sec*UINT64_C(1000000000)+(uint64_t)t.tv_nsec;
}
/* Measured under WSL2: the kernel clocksource is hyperv_clocksource_tsc_page, so
 * CLOCK_MONOTONIC advances in 100 ns steps, too coarse for sub-microsecond calls.
 * Samples are therefore taken with RDTSCP (+LFENCE) on the pinned CPU and converted to
 * ns with a factor calibrated against CLOCK_MONOTONIC over 300 ms, at start and at end. */
#include <x86intrin.h>
static double ns_per_tick=1.0;
static inline uint64_t ticks(void){ unsigned aux; uint64_t t=__rdtscp(&aux); _mm_lfence(); return t; }
static double calibrate(uint64_t window_ns)
{
  const uint64_t n0=tnow(),c0=ticks();
  uint64_t n1;do n1=tnow(); while(n1-n0<window_ns);
  const uint64_t c1=ticks();
  return (double)(n1-n0)/(double)(c1-c0);
}
static inline double t2ns(uint64_t dt){ return (double)dt*ns_per_tick; }
static ebar_dl_id rec_id(unsigned i){ return (ebar_dl_id){1,(uint64_t)i+1,100000u+(uint64_t)i,(uint64_t)i+1}; }
static ebar_dl_id ord_id(unsigned j){ return (ebar_dl_id){1,(UINT64_C(1)<<62)|((uint64_t)j+1),500000u+(uint64_t)j,(uint64_t)j+1}; }
static ebar_dl_task rec_task(unsigned i)
{
  return (ebar_dl_task){.id=rec_id(i),.exposure=0,.release=0,.last_authorize=HORIZON,
    .endpoint_deadline=HORIZON+500*MS,.issue_activation_budget=500*MS,.occupancy=HOLD,.jitter=JIT};
}
static const char *pat_name(char p)
{ return p=='D'?"dense":p=='S'?"sparse":p=='R'?"refusal_chain":"refusal_chain_c1"; }

typedef struct {
  char pat; unsigned n,o;
  uint64_t capc,capk,now0;
  uint64_t *due;
  unsigned moved; uint64_t move_a,move_b;
  uint64_t fire_one_t,fire_all_t,expect_next;
} scen;

static void build(ebar_dl_cell *c,scen *s,char pat,unsigned n)
{
  memset(s,0,sizeof *s);
  s->pat=pat;s->n=n;s->o=n/4;s->due=calloc(n,sizeof(uint64_t));
  const uint64_t m=(uint64_t)n+s->o;
  if(pat=='D'){s->capc=s->capk=m+2;}
  else if(pat=='R'){s->capc=m+2;s->capk=1;}
  else {s->capc=s->capk=1;}
  EXPECT(ebar_dl_init(c,1,SLOT,GUARD,0,s->capc,s->capk,0),DL_OK,"init");
  uint64_t t=TBASE;
  if(pat=='D') {
    for(unsigned j=0;j<s->o;j++)EXPECT(ebar_dl_ordinary_book(c,ord_id(j),t,ENV,NULL),DL_OK,"dense book");
  } else {
    for(unsigned j=0;j<s->o;j++) {
      const uint64_t tj=TBASE+(uint64_t)j*900*MS;
      EXPECT(ebar_dl_ordinary_book(c,ord_id(j),tj,ENV,NULL),DL_OK,"tombstone book");
      EXPECT(ebar_dl_ordinary_release(c,ord_id(j),tj+100*MS),DL_OK,"tombstone release");
    }
    t=TBASE+(uint64_t)s->o*900*MS;
  }
  for(unsigned i=0;i<n;i++){ebar_dl_task k=rec_task(i);EXPECT(ebar_dl_register(c,&k,t),DL_OK,"register");}
  for(unsigned i=0;i<n;i++) {
    if(pat=='D')s->due[i]=i==0?t+200*MS:t+400*MS;
    else if(pat=='S')s->due[i]=t+1000*MS+(uint64_t)i*900*MS;
    else s->due[i]=t+500*MS+(uint64_t)i*820*MS;
  }
  if(pat=='D'){s->now0=t+100*MS;s->fire_one_t=t+221*MS;s->fire_all_t=t+421*MS;}
  else if(pat=='S'){s->now0=t;s->fire_one_t=s->due[0]+JIT+1;}
  else {s->now0=t;s->expect_next=t+500*MS+(uint64_t)n*820*MS;}
  ebar_dl_entry *e=malloc(sizeof(*e)*n);
  for(unsigned i=0;i<n;i++)e[i]=(ebar_dl_entry){rec_id(i).operation,s->due[i]};
  EXPECT(ebar_dl_install(c,c->version,e,n,t),DL_OK,"setup install");
  free(e);
  s->moved=n-1;s->move_a=s->due[n-1];s->move_b=s->move_a+(pat=='D'?MS:900*MS);
  EXPECT(c->count,n,"setup count");EXPECT(c->ord_count,s->o,"setup ord_count");EXPECT(c->broken,0,"setup broken");
}

typedef struct {
  ebar_dl_cell *c,*tmpl; const scen *s;
  ebar_dl_entry *ea,*eb; int flip;
  uint64_t got_next;
} ctx;
typedef long (*opfn)(ctx *);
typedef void (*prepfn)(ctx *);

static ebar_dl_cell g_live;   /* the adapter's `static ebar_dl_cell cell` */

static long op_install(ctx *x)
{
  const ebar_dl_entry *e=x->flip?x->eb:x->ea;
  long rc=ebar_dl_install(x->c,x->c->version,e,x->s->n,x->s->now0);
  if(rc==DL_OK)x->flip^=1;
  return rc;
}
/* Replicates the shape of nr_ebar_dl_message() in nr_ebar_deadline_oai.c: build the
 * complete plan from the live records, install on a copy of the cell, run the watchdog on
 * the live cell, check the version, assign the copy back.  Qualification/identity/logging
 * are left out (they are not part of the account). */
static __attribute__((noinline)) long op_install_adapter(ctx *x)
{
  const scen *s=x->s;const uint64_t due=x->flip?s->move_a:s->move_b;
  const uint64_t moved_op=rec_id(s->moved).operation;
  ebar_dl_entry entries[EBAR_DL_MAX];size_t n=0;
  for(size_t i=0;i<g_live.count;i++) {
    const ebar_dl_record *r=&g_live.records[i];
    if(r->phase==DL_ARMED || r->phase==DL_RUNNING)
      entries[n++]=(ebar_dl_entry){r->task.id.operation,r->task.id.operation==moved_op?due:r->due};
  }
  ebar_dl_cell candidate=g_live;
  long rc=ebar_dl_install(&candidate,g_live.version,entries,n,s->now0);
  if(rc==DL_OK) {
    if(ebar_dl_watchdog(&g_live,s->now0)!=DL_OK)rc=DL_BROKEN;
    else if(g_live.version+1!=candidate.version)rc=DL_BAD_VERSION;
    else {candidate.last_clock=s->now0;g_live=candidate;x->flip^=1;}
  }
  return rc;
}
static long op_can_authorize(ctx *x){ return ebar_dl_can_authorize(x->c,rec_id(0),true,x->s->now0); }
static long op_ord_check(ctx *x){ return ebar_dl_ordinary_check(x->c,x->s->now0,ENV,&x->got_next); }
static long op_watchdog(ctx *x){ return ebar_dl_watchdog(x->c,x->s->now0); }
static long op_fire_one(ctx *x){ return ebar_dl_watchdog(x->c,x->s->fire_one_t); }
static long op_fire_all(ctx *x){ return ebar_dl_watchdog(x->c,x->s->fire_all_t); }
static void prep_restore(ctx *x){ memcpy(x->c,x->tmpl,sizeof *x->c); }

static int cmp_u64(const void *a,const void *b)
{ uint64_t x=*(const uint64_t *)a,y=*(const uint64_t *)b; return x<y?-1:x>y; }
/* Default: a call of at most 0.5 ms gets 1,000 warm-up calls and 20,000 timed calls; a longer call gets 3 warm-up
 * calls and as many timed calls as fit in 2 s, at least 21.  --budget/--minreps/--maxreps (the short mode of
 * run_scalability.sh) replace this by a time budget per case. */
static int budget_set;
#define LONG_CALL_NS 500000u
static unsigned reps_for(uint64_t est)
{
  if(check_mode)return 2;
  if(!budget_set){ if(est<=LONG_CALL_NS)return 20000; double r=2e9/(double)est; return r<21?21:(unsigned)r; }
  double r=budget_s*1e9/(double)(est?est:1);
  if(r<min_reps)r=min_reps;
  if(r>max_reps)r=max_reps;
  return (unsigned)r;
}
static unsigned warm_for(uint64_t est)
{
  if(check_mode)return 0;
  if(!budget_set)return est<=LONG_CALL_NS?1000:3;
  return est<100000?100:est<10000000?3:0;
}
/* v[] holds TSC tick deltas; converted to ns here. */
static void report(const char *op,const scen *s,uint64_t *v,unsigned r,long rc)
{
  qsort(v,r,sizeof *v,cmp_u64);
  double med=(r&1)?t2ns(v[r/2]):(t2ns(v[r/2-1])+t2ns(v[r/2]))/2.0;
  unsigned k99=(99*r+99)/100;if(k99<1)k99=1;if(k99>r)k99=r;
  double sum=0;for(unsigned i=0;i<r;i++)sum+=t2ns(v[i]);
  printf("{\"kind\":\"timing\",\"N\":%d,\"ord_max\":%d,\"claim_max\":%d,\"pattern\":\"%s\",\"op\":\"%s\","
         "\"n\":%u,\"o\":%u,\"m\":%u,\"cap_c\":%" PRIu64 ",\"cap_k\":%" PRIu64 ",\"reps\":%u,"
         "\"median_ns\":%.1f,\"p99_ns\":%.1f,\"min_ns\":%.1f,\"mean_ns\":%.1f,\"max_ns\":%.1f,\"rc\":%ld}\n",
         EBAR_DL_MAX,EBAR_DL_ORD_MAX,EBAR_DL_CLAIM_MAX,pat_name(s->pat),op,s->n,s->o,s->n+s->o,
         s->capc,s->capk,r,med,t2ns(v[k99-1]),t2ns(v[0]),sum/r,t2ns(v[r-1]),rc);
  fflush(stdout);
}
static void measure(const char *op,ctx *x,prepfn prep,opfn fn,long want,int check_next)
{
  if(prep)prep(x);
  uint64_t a=tnow();long rc=fn(x);uint64_t b=tnow();
  if(rc!=want)fatal(op,rc,want);
  if(check_next && x->got_next!=x->s->expect_next)fatal("next_free hint",(long)(x->got_next/MS),(long)(x->s->expect_next/MS));
  uint64_t est=b-a;
  for(int k=0;k<2 && !check_mode;k++){ if(prep)prep(x); a=tnow();rc=fn(x);b=tnow(); if(rc!=want)fatal(op,rc,want); if(b-a<est)est=b-a; }
  for(unsigned w=warm_for(est);w;w--){if(prep)prep(x);rc=fn(x);if(rc!=want)fatal(op,rc,want);}
  const unsigned r=reps_for(est);
  uint64_t *v=malloc(sizeof(uint64_t)*r);
  for(unsigned k=0;k<r;k++) {
    if(prep)prep(x);
    a=ticks();rc=fn(x);b=ticks();
    if(rc!=want)fatal(op,rc,want);
    if(check_next && x->got_next!=x->s->expect_next)fatal("next_free hint",(long)(x->got_next/MS),(long)(x->s->expect_next/MS));
    v[k]=b-a;
  }
  checks_done+=r;
  report(op,x->s,v,r,want);
  free(v);
}
/* ebar_dl_authorize (opportunistic, commits, runs its watchdog) and
 * ebar_dl_rollback_opportunity (restores the reservation: the replacement admission
 * check) strictly alternate, each timed on its own. */
static void measure_pair(ctx *x)
{
  const ebar_dl_id id=rec_id(0);const uint64_t now=x->s->now0;
  uint64_t a=tnow();long rc=ebar_dl_authorize(x->c,id,true,now);uint64_t b=tnow();
  EXPECT(rc,DL_OK,"authorize est");const uint64_t e1=b-a;
  a=tnow();rc=ebar_dl_rollback_opportunity(x->c,id,now);b=tnow();
  EXPECT(rc,DL_OK,"rollback est");const uint64_t e2=b-a;
  for(unsigned w=warm_for(e1+e2);w;w--) {
    EXPECT(ebar_dl_authorize(x->c,id,true,now),DL_OK,"authorize warm");
    EXPECT(ebar_dl_rollback_opportunity(x->c,id,now),DL_OK,"rollback warm");
  }
  const unsigned r=reps_for(e1+e2);
  uint64_t *v1=malloc(sizeof(uint64_t)*r),*v2=malloc(sizeof(uint64_t)*r);
  for(unsigned k=0;k<r;k++) {
    a=ticks();rc=ebar_dl_authorize(x->c,id,true,now);b=ticks();
    if(rc!=DL_OK)fatal("authorize_commit",rc,DL_OK);
    v1[k]=b-a;
    a=ticks();rc=ebar_dl_rollback_opportunity(x->c,id,now);b=ticks();
    if(rc!=DL_OK)fatal("rollback_replace",rc,DL_OK);
    v2[k]=b-a;
  }
  checks_done+=2*r;
  EXPECT(ebar_dl_query(x->c,id)->phase,DL_ARMED,"pair ends ARMED");
  report("authorize_commit",x->s,v1,r,DL_OK);
  report("rollback_replace",x->s,v2,r,DL_OK);
  free(v1);free(v2);
}

static void run_scenario(char pat,unsigned n)
{
  ebar_dl_cell *c=malloc(sizeof *c),*base=malloc(sizeof *c),*tmpl=malloc(sizeof *c);
  scen s;build(base,&s,pat,n);
  ctx x={.c=c,.tmpl=tmpl,.s=&s};
  if(pat=='D' || pat=='S') {
    x.ea=malloc(sizeof(ebar_dl_entry)*n);x.eb=malloc(sizeof(ebar_dl_entry)*n);
    for(unsigned i=0;i<n;i++) {
      const uint64_t op=rec_id(i).operation;
      x.ea[i]=(ebar_dl_entry){op,i==s.moved?s.move_b:s.due[i]};
      x.eb[i]=(ebar_dl_entry){op,i==s.moved?s.move_a:s.due[i]};
    }
    memcpy(c,base,sizeof *c);x.flip=0;measure("install_refresh",&x,NULL,op_install,DL_OK,0);
    g_live=*base;x.flip=0;measure("install_refresh_adapter_shape",&x,NULL,op_install_adapter,DL_OK,0);
    memcpy(c,base,sizeof *c);measure("can_authorize",&x,NULL,op_can_authorize,DL_OK,0);
    memcpy(c,base,sizeof *c);EXPECT(c->version,base->version,"copy");measure_pair(&x);
    memcpy(c,base,sizeof *c);measure("ordinary_check_accept",&x,NULL,op_ord_check,DL_OK,0);
    memcpy(c,base,sizeof *c);measure("watchdog_quiet",&x,NULL,op_watchdog,DL_OK,0);
    EXPECT(c->broken,0,"quiet watchdog kept cell");
    memcpy(tmpl,base,sizeof *c);tmpl->isolate_task_failure=true;
    measure("watchdog_fire_one_isolated",&x,prep_restore,op_fire_one,DL_OK,0);
    EXPECT(c->records[0].phase,DL_FAILED,"fire_one failed record 0");EXPECT(c->broken,0,"fire_one not broken");
    if(n>1)EXPECT(c->records[1].phase,DL_ARMED,"fire_one left record 1");
    if(pat=='D') {
      measure("watchdog_fire_all_isolated",&x,prep_restore,op_fire_all,DL_OK,0);
      for(unsigned i=0;i<n;i++)EXPECT(c->records[i].phase,DL_FAILED,"fire_all failed every record");
      EXPECT(c->broken,0,"fire_all not broken");
    }
    free(x.ea);free(x.eb);
  } else {
    memcpy(c,base,sizeof *c);
    measure(pat=='R'?"ordinary_check_refuse_hint":"ordinary_check_refuse_hint_c1",&x,NULL,op_ord_check,DL_CAPACITY,1);
  }
  free(s.due);free(c);free(base);free(tmpl);
}

/* Correctness at the table boundaries of this build. */
static void check_edges(void)
{
  ebar_dl_cell *c=malloc(sizeof *c);
  const uint64_t big=EBAR_DL_MAX+EBAR_DL_ORD_MAX+2;
  /* (1) record table exactly full, one more refused, a plan naming all N accepted */
  EXPECT(ebar_dl_init(c,1,SLOT,GUARD,0,big,big,0),DL_OK,"edge init");
  for(unsigned i=0;i<EBAR_DL_MAX;i++){ebar_dl_task k=rec_task(i);EXPECT(ebar_dl_register(c,&k,TBASE),DL_OK,"edge register");}
  {ebar_dl_task k=rec_task(EBAR_DL_MAX);EXPECT(ebar_dl_register(c,&k,TBASE),DL_CAPACITY,"edge register N+1");}
  ebar_dl_entry *e=malloc(sizeof(*e)*EBAR_DL_MAX);
  for(unsigned i=0;i<EBAR_DL_MAX;i++)e[i]=(ebar_dl_entry){rec_id(i).operation,TBASE+400*MS};
  EXPECT(ebar_dl_install(c,c->version,e,EBAR_DL_MAX,TBASE),DL_OK,"edge install N");
  /* (2) ordinary table exactly full (all in flight, nothing reclaimable), one more refused */
  for(unsigned j=0;j<EBAR_DL_ORD_MAX;j++)EXPECT(ebar_dl_ordinary_book(c,ord_id(j),TBASE,ENV,NULL),DL_OK,"edge book");
  EXPECT(ebar_dl_ordinary_book(c,ord_id(EBAR_DL_ORD_MAX),TBASE,ENV,NULL),DL_CAPACITY,"edge book ORD+1");
  EXPECT(c->ord_count,EBAR_DL_ORD_MAX,"edge ord_count");
  /* (3) every gate over a family of exactly EBAR_DL_CLAIM_MAX claims */
  uint64_t nx=0;
  EXPECT(ebar_dl_ordinary_check(c,TBASE+100*MS,ENV,&nx),DL_OK,"edge full-family ordinary check");
  EXPECT(ebar_dl_can_authorize(c,rec_id(0),true,TBASE+100*MS),DL_OK,"edge full-family can_authorize");
  EXPECT(ebar_dl_inflight(c,TBASE+500*MS),EBAR_DL_MAX+EBAR_DL_ORD_MAX,"edge inflight");
  e[0].due=TBASE+401*MS;
  EXPECT(ebar_dl_install(c,c->version,e,EBAR_DL_MAX,TBASE+100*MS),DL_OK,"edge full-family install");
  EXPECT(ebar_dl_authorize(c,rec_id(0),true,TBASE+100*MS),DL_OK,"edge full-family authorize");
  EXPECT(ebar_dl_rollback_opportunity(c,rec_id(0),TBASE+100*MS),DL_OK,"edge full-family rollback");
  EXPECT(ebar_dl_watchdog(c,TBASE+100*MS),DL_OK,"edge full-family watchdog");
  /* (4) reclamation of an enlarged ordinary table (shipped caps C=K=1) */
  EXPECT(ebar_dl_init(c,1,SLOT,GUARD,0,1,1,0),DL_OK,"reclaim init");
  for(unsigned j=0;j<EBAR_DL_ORD_MAX;j++) {
    const uint64_t tj=TBASE+(uint64_t)j*900*MS;
    EXPECT(ebar_dl_ordinary_book(c,ord_id(j),tj,ENV,NULL),DL_OK,"reclaim book");
    EXPECT(ebar_dl_ordinary_release(c,ord_id(j),tj+100*MS),DL_OK,"reclaim release");
  }
  EXPECT(ebar_dl_ordinary_book(c,ord_id(EBAR_DL_ORD_MAX),TBASE+(uint64_t)EBAR_DL_ORD_MAX*900*MS,ENV,NULL),DL_OK,"reclaim book ORD+1");
  EXPECT(c->ord_reclaimed,EBAR_DL_ORD_MAX,"reclaim count");EXPECT(c->ord_count,1,"reclaim ord_count");
  /* (5) FAILED records are never collected: with task isolation on, N overruns leave the
   * cell running but the record table permanently full (the "32 FAILED records" case). */
  EXPECT(ebar_dl_init(c,1,SLOT,GUARD,0,big,big,0),DL_OK,"failed init");
  c->isolate_task_failure=true;
  for(unsigned i=0;i<EBAR_DL_MAX;i++){ebar_dl_task k=rec_task(i);EXPECT(ebar_dl_register(c,&k,TBASE),DL_OK,"failed register");}
  for(unsigned i=0;i<EBAR_DL_MAX;i++)e[i]=(ebar_dl_entry){rec_id(i).operation,TBASE+200*MS};
  EXPECT(ebar_dl_install(c,c->version,e,EBAR_DL_MAX,TBASE),DL_OK,"failed install");
  EXPECT(ebar_dl_watchdog(c,TBASE+221*MS),DL_OK,"failed watchdog (isolated)");
  unsigned failed=0;for(unsigned i=0;i<c->count;i++)failed+=c->records[i].phase==DL_FAILED;
  EXPECT(failed,EBAR_DL_MAX,"failed count");EXPECT(c->broken,0,"failed cell still running");
  size_t map[EBAR_DL_MAX],collected=99;
  EXPECT(ebar_dl_collect_completed(c,TBASE+3600000*MS,map,&collected),DL_OK,"failed collect");
  EXPECT(collected,0,"failed records not collectable");
  {ebar_dl_task k=rec_task(EBAR_DL_MAX);EXPECT(ebar_dl_register(c,&k,TBASE+3600000*MS),DL_CAPACITY,"table blocked by FAILED records");}
  /* (6) isolation off (shipped default): the first overrun fail-stops the whole cell */
  EXPECT(ebar_dl_init(c,1,SLOT,GUARD,0,big,big,0),DL_OK,"stop init");
  {ebar_dl_task k=rec_task(0);EXPECT(ebar_dl_register(c,&k,TBASE),DL_OK,"stop register");}
  e[0]=(ebar_dl_entry){rec_id(0).operation,TBASE+200*MS};
  EXPECT(ebar_dl_install(c,c->version,e,1,TBASE),DL_OK,"stop install");
  EXPECT(ebar_dl_watchdog(c,TBASE+221*MS),DL_BROKEN,"stop watchdog");
  {ebar_dl_task k=rec_task(1);EXPECT(ebar_dl_register(c,&k,TBASE+222*MS),DL_BROKEN,"stop register after");}

  /* (7) Root cause of the unit-test abort at N >= 64 (test_nr_ebar_deadline.c:542,
   * ordinary_reclaim_tests case (2)), replayed with the test's own fixture values:
   * ord_cell(0,ORD,ORD,1) = init(slot 1, guard 2, now 5, C = K = ORD); bookings at
   * 10+i for 100; then a probe booking at the hard-coded instant 20.  Once ORD > 11 the
   * last booking is later than 20, so the probe is a clock regression, which the core
   * answers with DL_BAD_TIME and a fail-stop, not DL_CAPACITY.  The same probe at the first
   * non-regressing instant 10+ORD answers DL_CAPACITY, as the test intends. */
  /* A second fixture limit: every booking holds [10+i, 110+i), so once ORD > 100 the
   * booking made at instant 110 finds booking 0 past its envelope; the watchdog inside
   * ebar_dl_ordinary_book times it out and fail-stops the cell (DL_BROKEN), which is
   * the failure the unit test reports at line 540 for ORD >= 128. */
  const ebar_dl_id probe={1,99,999+500,999};
  long rc20=-1,rclater=-1,loop_fail_i=-1,loop_fail_rc=0;
  {
    ebar_dl_cell *d=malloc(sizeof *d),*d2=malloc(sizeof *d);
    EXPECT(ebar_dl_init(d,1,1,2,5,EBAR_DL_ORD_MAX,EBAR_DL_ORD_MAX,0),DL_OK,"fixture init");
    for(unsigned i=0;i<EBAR_DL_ORD_MAX;i++) {
      const long rc=ebar_dl_ordinary_book(d,(ebar_dl_id){1,7+i,900+i+500,900+i},10+i,100,NULL);
      if(rc!=DL_OK){loop_fail_i=i;loop_fail_rc=rc;break;}
    }
    if(EBAR_DL_ORD_MAX<=100) EXPECT(loop_fail_i,-1,"fixture booking loop completes");
    else {EXPECT(loop_fail_i,100,"fixture booking loop fails at i=100");EXPECT(loop_fail_rc,DL_BROKEN,"fixture loop rc");}
    if(loop_fail_i<0) {
      memcpy(d2,d,sizeof *d);
      rc20=ebar_dl_ordinary_book(d,probe,20,100,NULL);
      EXPECT(rc20,(10+EBAR_DL_ORD_MAX-1>20)?DL_BAD_TIME:DL_CAPACITY,"fixture probe at 20");
      EXPECT(d->broken,(10+EBAR_DL_ORD_MAX-1>20),"fixture probe breaks cell iff clock regresses");
      rclater=ebar_dl_ordinary_book(d2,probe,10+EBAR_DL_ORD_MAX,100,NULL);
      EXPECT(rclater,DL_CAPACITY,"fixture probe at 10+ORD");
      EXPECT(d2->ord_reclaimed,0,"fixture no reclaim");EXPECT(d2->ord_count,EBAR_DL_ORD_MAX,"fixture ord_count");
    }
    free(d);free(d2);
  }
  /* (8)+(9) ordinary_reclaim_tests cases (3) and (4) with the instants scaled to the table:
   * slot S = 10*ORD+100 keeps all ORD retired bookings in slot 0 (the test's premise).
   * (3) a request inside slot 0 is refused and reclaims nothing; the same request in
   *     slot 1 is admitted and reclaims all ORD slots.
   * (4) a REGISTERED (UNARMED) record does not hold the reclamation floor down. */
  {
    const uint64_t S=10*(uint64_t)EBAR_DL_ORD_MAX+100;
    for(int with_record=0;with_record<2;with_record++) {
      ebar_dl_cell *d=malloc(sizeof *d),*same=malloc(sizeof *d),*next=malloc(sizeof *d);
      EXPECT(ebar_dl_init(d,1,S,2,5,EBAR_DL_ORD_MAX,EBAR_DL_ORD_MAX,0),DL_OK,"scaled init");
      if(with_record){ebar_dl_task k=rec_task(0);EXPECT(ebar_dl_register(d,&k,5),DL_OK,"scaled register");}
      for(unsigned i=0;i<EBAR_DL_ORD_MAX;i++) {
        const ebar_dl_id id={1,7+i,900+i+500,900+i};
        EXPECT(ebar_dl_ordinary_book(d,id,10+i,20,NULL),DL_OK,"scaled book");
        EXPECT(ebar_dl_ordinary_release(d,id,10+i),DL_OK,"scaled release");
      }
      memcpy(same,d,sizeof *d);memcpy(next,d,sizeof *d);
      if(!with_record) {
        EXPECT(ebar_dl_ordinary_book(same,probe,10+EBAR_DL_ORD_MAX,20,NULL),DL_CAPACITY,"scaled same-slot refused");
        EXPECT(same->ord_reclaimed,0,"scaled same-slot reclaims nothing");
      } else EXPECT(d->records[0].phase,DL_UNARMED,"scaled record unarmed");
      EXPECT(ebar_dl_ordinary_book(next,probe,S+50,20,NULL),DL_OK,"scaled next-slot admitted");
      EXPECT(next->ord_reclaimed,EBAR_DL_ORD_MAX,"scaled next-slot reclaims all");
      if(!with_record)EXPECT(next->ord_count,1,"scaled next-slot ord_count");
      free(d);free(same);free(next);
    }
  }
  printf("{\"kind\":\"edges\",\"N\":%d,\"ord_max\":%d,\"claim_max\":%d,\"record_table_full_refuses\":true,"
         "\"ordinary_table_full_refuses\":true,\"full_family_gates_ok\":true,\"reclaim_ok\":true,"
         "\"failed_records_fill_table_under_isolation\":true,\"isolation_off_first_overrun_breaks_cell\":true,"
         "\"unit_fixture_booking_loop_first_failure_i\":%ld,\"unit_fixture_booking_loop_rc\":%ld,"
         "\"unit_fixture_probe_at_20_rc\":%ld,\"unit_fixture_probe_at_10_plus_ord_rc\":%ld,"
         "\"reclaim_cases_3_4_scaled_ok\":true}\n",
         EBAR_DL_MAX,EBAR_DL_ORD_MAX,EBAR_DL_CLAIM_MAX,loop_fail_i,loop_fail_rc,rc20,rclater);
  free(e);free(c);
}

static void timer_overhead(const char *when,double cal)
{
  enum{R=20001};static uint64_t v[R],w[R];
  for(unsigned k=0;k<R;k++){uint64_t a=ticks(),b=ticks();v[k]=b-a;}
  for(unsigned k=0;k<R;k++){uint64_t a=tnow(),b=tnow();w[k]=b-a;}
  qsort(v,R,sizeof *v,cmp_u64);qsort(w,R,sizeof *w,cmp_u64);
  uint64_t step=UINT64_MAX;for(unsigned k=0;k<R;k++)if(w[k] && w[k]<step)step=w[k];
  printf("{\"kind\":\"timer\",\"N\":%d,\"when\":\"%s\",\"clock\":\"RDTSCP+LFENCE\",\"ns_per_tick\":%.9f,\"tsc_mhz\":%.3f,"
         "\"empty_pair_median_ns\":%.1f,\"empty_pair_p99_ns\":%.1f,"
         "\"clock_monotonic_empty_pair_median_ns\":%" PRIu64 ",\"clock_monotonic_smallest_nonzero_step_ns\":%" PRIu64 "}\n",
         EBAR_DL_MAX,when,cal,1e3/cal,t2ns(v[R/2]),t2ns(v[(99*R+99)/100-1]),w[R/2],step);
}

int main(int argc,char **argv)
{
  int bench=0;
  for(int i=1;i<argc;i++) {
    if(!strcmp(argv[i],"--check"))check_mode=1;
    else if(!strcmp(argv[i],"--bench"))bench=1;
    else if(!strcmp(argv[i],"--budget") && i+1<argc){budget_s=atof(argv[++i]);budget_set=1;}
    else if(!strcmp(argv[i],"--minreps") && i+1<argc){min_reps=(unsigned)atoi(argv[++i]);budget_set=1;}
    else if(!strcmp(argv[i],"--maxreps") && i+1<argc){max_reps=(unsigned)atoi(argv[++i]);budget_set=1;}
    else if(!strcmp(argv[i],"--maxn") && i+1<argc)max_n=(unsigned)atoi(argv[++i]);
    else if(!strcmp(argv[i],"--patterns") && i+1<argc)patterns=argv[++i];
    else {fprintf(stderr,"usage: bench --check | --bench [--budget S] [--minreps K] [--maxreps K] [--maxn K] [--patterns DSRQ]\n");return 64;}
  }
  if(check_mode==bench){fprintf(stderr,"choose exactly one of --check / --bench\n");return 64;}
  printf("{\"kind\":\"sizes\",\"N\":%d,\"ord_max\":%d,\"claim_max\":%d,\"sizeof_cell\":%zu,\"sizeof_record\":%zu,"
         "\"sizeof_ordinary\":%zu,\"sizeof_entry\":%zu,\"sizeof_claim_private\":40}\n",
         EBAR_DL_MAX,EBAR_DL_ORD_MAX,EBAR_DL_CLAIM_MAX,sizeof(ebar_dl_cell),sizeof(ebar_dl_record),
         sizeof(ebar_dl_ordinary),sizeof(ebar_dl_entry));
  ns_per_tick=calibrate(check_mode?20000000u:300000000u);
  if(bench)timer_overhead("start",ns_per_tick);
  if(check_mode)check_edges();
  for(const char *p=patterns;*p;p++)
    for(unsigned n=1;n<=EBAR_DL_MAX && (!max_n || n<=max_n);n*=2)
      run_scenario(*p,n);
  if(bench){const double end=calibrate(300000000u);timer_overhead("end",end);}
  printf("{\"kind\":\"done\",\"N\":%d,\"mode\":\"%s\",\"checks\":%lu}\n",EBAR_DL_MAX,check_mode?"check":"bench",checks_done);
  return 0;
}
