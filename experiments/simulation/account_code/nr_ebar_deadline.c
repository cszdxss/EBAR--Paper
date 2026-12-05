#include "nr_ebar_deadline.h"
#include <limits.h>
#include <string.h>


static void break_hard(ebar_dl_cell *c)
{ c->broken=true; c->capacity_stop_only=false; }
static void break_capacity(ebar_dl_cell *c)
{ if(!c->broken)c->capacity_stop_only=true; c->broken=true; }

static bool add_ok(uint64_t a, uint64_t b) { return b <= UINT64_MAX-a; }
static uint64_t sat_add(uint64_t a, uint64_t b) { return add_ok(a,b) ? a+b : UINT64_MAX; }
static bool same_id(ebar_dl_id a, ebar_dl_id b)
{ return a.session==b.session && a.context==b.context && a.handle==b.handle && a.operation==b.operation; }
static bool valid_id(ebar_dl_id a)
{ return a.session && a.context && a.handle && a.operation; }
static bool same_task(const ebar_dl_task *a, const ebar_dl_task *b)
{
  return same_id(a->id,b->id) && a->exposure==b->exposure && a->release==b->release
    && a->last_authorize==b->last_authorize && a->endpoint_deadline==b->endpoint_deadline
    && a->issue_activation_budget==b->issue_activation_budget && a->occupancy==b->occupancy && a->jitter==b->jitter;
}
static ebar_dl_record *record(ebar_dl_cell *c, ebar_dl_id id)
{
  for (size_t i=0;i<c->count;i++) if (same_id(c->records[i].task.id,id)) return &c->records[i];
  return NULL;
}
const ebar_dl_record *ebar_dl_query(const ebar_dl_cell *c, ebar_dl_id id)
{
  if (!c) return NULL;
  for (size_t i=0;i<c->count;i++) if (same_id(c->records[i].task.id,id)) return &c->records[i];
  return NULL;
}













static ebar_dl_result clock_check(ebar_dl_cell *c,uint64_t now)
{
  if (!c || !c->session) return DL_BAD_ID;
  if (now<c->last_clock) { break_hard(c); return DL_BAD_TIME; }
  c->last_clock=now;
  return DL_OK;
}
static bool overlap(uint64_t a,uint64_t b,uint64_t x,uint64_t y) { return a<y && x<b; }
static bool pending(const ebar_dl_record *r) { return r->phase==DL_ARMED || r->phase==DL_RUNNING; }













static bool is_reserved_phase(const ebar_dl_record *s)
{ return s->phase==DL_UNARMED || s->phase==DL_ARMED; }
static uint64_t occupancy_start(const ebar_dl_record *s, uint64_t due)
{ return is_reserved_phase(s) ? due : s->authorized; }
static uint64_t occupancy_end(const ebar_dl_record *s, uint64_t due)
{
  if (is_reserved_phase(s)) return sat_add(sat_add(due,s->task.jitter),s->task.occupancy);
  return s->resource_released ? s->released : s->reserved_end;
}




static uint64_t start_first(const ebar_dl_record *s, uint64_t due)
{ return is_reserved_phase(s) ? due : s->authorized; }
static uint64_t start_last(const ebar_dl_record *s, uint64_t due)
{ return is_reserved_phase(s) ? sat_add(due,s->task.jitter) : s->authorized; }






















typedef struct { uint64_t lo, hi, sf, sl; bool cand; } ebar_dl_claim;

static bool claim_of(const ebar_dl_cell *c,const ebar_dl_record *s,bool in_plan,
                     uint64_t due,bool cand,ebar_dl_claim *o)
{
  if (is_reserved_phase(s)) {


    if (s->phase==DL_UNARMED && !in_plan) return false;
    o->lo=occupancy_start(s,due); o->hi=occupancy_end(s,due);
  } else {



    if (!s->authorized_set) return false;
    o->lo=occupancy_start(s,due);
    o->hi=s->resource_released ? o->lo : occupancy_end(s,due);
  }
  if(c->isolate_task_failure && s->phase==DL_FAILED && s->authorized_set) {
    if(s->holding_quarantined && s->resource_held && !s->resource_released)
      o->hi=UINT64_MAX;
    else if(!s->resource_held) o->hi=o->lo;
  }
  o->sf=start_first(s,due)/c->slot;
  o->sl=start_last(s,due)/c->slot;
  o->cand=cand;
  return true;
}


















static uint64_t cover_at(const ebar_dl_claim *v,size_t n,uint64_t t,bool *anchored)
{
  uint64_t cnt=0;*anchored=false;
  for (size_t j=0;j<n;j++)
    if (v[j].hi>v[j].lo && v[j].lo<=t && t<v[j].hi) { cnt++; if (v[j].cand) *anchored=true; }
  return cnt;
}
static uint64_t starts_at(const ebar_dl_claim *v,size_t n,uint64_t k,bool *anchored)
{
  uint64_t cnt=0;*anchored=false;
  for (size_t j=0;j<n;j++)
    if (v[j].sf<=k && k<=v[j].sl) { cnt++; if (v[j].cand) *anchored=true; }
  return cnt;
}




static uint64_t pairwise_overlap_count(const ebar_dl_claim *v,size_t n,size_t i)
{
  uint64_t cnt=0;
  for (size_t j=0;j<n;j++) {
    if (j==i) continue;










    if (v[j].hi<=v[j].lo) continue;
    if (overlap(v[i].lo,v[i].hi,v[j].lo,v[j].hi)) cnt++;
  }
  return cnt;
}
static uint64_t pairwise_start_count(const ebar_dl_claim *v,size_t n,size_t i)
{
  uint64_t cnt=0;
  for (size_t j=0;j<n;j++) {
    if (j==i) continue;
    if (v[i].sf<=v[j].sl && v[j].sf<=v[i].sl) cnt++;
  }
  return cnt;
}




static ebar_dl_result caps_check(const ebar_dl_cell *c,const ebar_dl_claim *v,size_t n)
{
  if (c->cap_mode==EBAR_DL_CAP_PAIRWISE) {
    for (size_t i=0;i<n;i++) if (v[i].cand) {
      if (pairwise_start_count(v,n,i)+1>c->cap_c) return DL_CAPACITY;







      if (v[i].hi>v[i].lo && pairwise_overlap_count(v,n,i)+1>c->cap_k-c->bg) return DL_CAPACITY;
    }
    return DL_OK;
  }
  for (size_t i=0;i<n;i++) {
    bool anchored=false;
    uint64_t s=starts_at(v,n,v[i].sf,&anchored);
    if (anchored && s>c->cap_c) return DL_CAPACITY;
  }
  for (size_t i=0;i<n;i++) {
    if (v[i].hi<=v[i].lo) continue;
    bool anchored=false;
    uint64_t k=cover_at(v,n,v[i].lo,&anchored);

    if (anchored && k>c->cap_k-c->bg) return DL_CAPACITY;
  }
  return DL_OK;
}
void ebar_dl_set_cap_mode(ebar_dl_cell *c,ebar_dl_cap_mode m)
{ if (c) c->cap_mode=m; }























static bool ord_in_flight(const ebar_dl_ordinary *o)
{ return !o->carried && (o->state==DL_ORD_BOOKED || o->state==DL_ORD_TIMEOUT); }
static bool ord_claim_of(const ebar_dl_cell *c,const ebar_dl_ordinary *o,bool cand,ebar_dl_claim *out)
{
  if (o->state==DL_ORD_FREE || o->state==DL_ORD_CANCELLED || o->carried) return false;
  out->lo=o->start;
  out->hi=ord_in_flight(o) ? o->end : o->start;
  if(c->isolate_ordinary_overrun && o->state==DL_ORD_TIMEOUT)
    out->hi=UINT64_MAX;
  out->sf=out->sl=o->start/c->slot;
  out->cand=cand;
  return true;
}




static bool ord_claims(const ebar_dl_cell *c,ebar_dl_claim *v,size_t *nv)
{
  for (size_t i=0;i<c->ord_count;i++) {
    ebar_dl_claim cl;
    if (!ord_claim_of(c,&c->ords[i],false,&cl)) continue;
    if (*nv>=EBAR_DL_CLAIM_MAX) return false;
    v[(*nv)++]=cl;
  }
  return true;
}
static uint64_t ord_holders(const ebar_dl_cell *c)
{
  uint64_t n=0;
  for (size_t i=0;i<c->ord_count;i++) if (ord_in_flight(&c->ords[i])) n++;
  return n;
}
static ebar_dl_ordinary *ord_record(ebar_dl_cell *c,ebar_dl_id id)
{
  for (size_t i=0;i<c->ord_count;i++) if (same_id(c->ords[i].id,id)) return &c->ords[i];
  return NULL;
}
















































static bool ord_reclaimed_id(const ebar_dl_cell *c,ebar_dl_id id)
{ return c->ord_reclaimed_op && id.operation<=c->ord_reclaimed_op; }
static uint64_t ord_floor_slot(const ebar_dl_cell *c,uint64_t now)
{
  uint64_t f=now/c->slot;
  for (size_t i=0;i<c->count;i++) {
    const ebar_dl_record *r=&c->records[i];
    if (!pending(r)) continue;
    const uint64_t s=start_first(r,r->due)/c->slot;
    if (s<f) f=s;
  }
  return f;
}




static size_t ord_reclaim(ebar_dl_cell *c,uint64_t now)
{
  const uint64_t floor_slot=ord_floor_slot(c,now);
  size_t w=0,freed=0;
  for (size_t i=0;i<c->ord_count;i++) {
    const ebar_dl_ordinary *o=&c->ords[i];
    const bool no_claim=o->carried || o->state==DL_ORD_CANCELLED;
    const bool slot_dead=o->state==DL_ORD_RELEASED && o->start/c->slot<floor_slot;
    if (no_claim || slot_dead) {
      if (o->id.operation>c->ord_reclaimed_op) c->ord_reclaimed_op=o->id.operation;
      freed++;
      continue;
    }
    if (w!=i) c->ords[w]=c->ords[i];
    w++;
  }
  c->ord_count=w;c->ord_reclaimed+=freed;
  return freed;
}

ebar_dl_result ebar_dl_collect_completed(ebar_dl_cell *c,uint64_t now,
                                       size_t map[EBAR_DL_MAX],size_t *collected)
{
  if(!c || !map || !collected)return DL_BAD_ID;
  *collected=0;
  for(size_t i=0;i<EBAR_DL_MAX;i++)map[i]=i<c->count?i:SIZE_MAX;
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;


  const uint64_t floor_slot=ord_floor_slot(c,now);
  size_t w=0;
  for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *r=&c->records[i];
    const bool completed=r->phase==DL_DONE && r->security_confirmed
      && r->resource_released && !r->resource_held && r->authorized_set
      && r->authorized/c->slot<floor_slot;




    const bool never_committed=!r->due_set && !r->authorized_set
      && !r->security_confirmed && !r->resource_released && !r->resource_held;
    const bool withdrawn=never_committed && r->phase==DL_FAILED;
    const bool expired=never_committed && r->phase==DL_UNARMED
      && now>r->task.last_authorize;








    const bool retired_failed=c->retire_failed && r->phase==DL_FAILED
      && r->resource_released && !r->resource_held && r->context_released
      && r->authorized_set && r->authorized/c->slot<floor_slot;

    const bool unauthorized_failed=c->collect_unauthorized_failed && r->phase==DL_FAILED && !r->authorized_set
      && !r->resource_held && !r->resource_released && !r->security_confirmed;
#ifdef EBAR_PARTB_TEST_ARMS

    extern bool ebar_partb_arm_collect_holding;
    const bool test_arm=ebar_partb_arm_collect_holding && c->collect_unauthorized_failed && r->phase==DL_FAILED;
#else
    const bool test_arm=false;
#endif
    const bool safe=completed || withdrawn || expired || retired_failed || unauthorized_failed || test_arm;
    if(safe) {
      if(r->task.id.operation>c->collected_operation)c->collected_operation=r->task.id.operation;
      map[i]=SIZE_MAX;(*collected)++;
    } else {
      map[i]=w;if(w!=i)c->records[w]=c->records[i];w++;
    }
  }
  memset(c->records+w,0,(c->count-w)*sizeof(c->records[0]));
  c->count=w;c->collected_records+=*collected;
  return DL_OK;
}







ebar_dl_result ebar_dl_context_released(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;
  if(r->phase!=DL_FAILED)return DL_BAD_PLAN;
  r->context_released=true;
  return DL_OK;
}

ebar_dl_result ebar_dl_init(ebar_dl_cell *c,uint64_t session,uint64_t slot,uint64_t guard,
                            uint64_t now,uint64_t cap_c,uint64_t cap_k,uint64_t bg)
{
  if (!c || !session || !slot || !guard) return DL_BAD_ID;




  if (!cap_c || !cap_k || bg>=cap_k) return DL_BAD_ID;
  memset(c,0,sizeof(*c)); c->session=session;c->slot=slot;c->guard=guard;c->last_clock=now;
  c->cap_c=cap_c;c->cap_k=cap_k;c->bg=bg;c->cap_mode=EBAR_DL_CAP_EXACT;
#ifdef EBAR_R_FORCE_RETIRE






  c->retire_failed=true;
#endif
  return DL_OK;
}
ebar_dl_result ebar_dl_register(ebar_dl_cell *c,const ebar_dl_task *t,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  if(!t || !valid_id(t->id) || t->id.session!=c->session)return DL_BAD_ID;
  for(size_t i=0;i<c->count;i++) {
    ebar_dl_record *r=&c->records[i];
    if(same_id(r->task.id,t->id)) return same_task(&r->task,t)?DL_DUPLICATE:DL_BAD_ID;
    if(r->task.id.operation==t->id.operation || r->task.id.handle==t->id.handle)return DL_BAD_ID;

    if(r->task.id.context==t->id.context && (r->phase!=DL_DONE || r->resource_held))return DL_BUSY;
  }
  if(t->id.operation<=c->collected_operation)return DL_BAD_ID;
  if(!t->occupancy || !t->issue_activation_budget || t->exposure>now || t->release<t->exposure
     || t->release>t->last_authorize || t->last_authorize<=now || t->occupancy<t->jitter
     || !add_ok(t->last_authorize,t->issue_activation_budget)
     || t->last_authorize+t->issue_activation_budget>t->endpoint_deadline)return DL_BAD_TIME;
  if(c->count==EBAR_DL_MAX)return DL_CAPACITY;
  c->records[c->count++]=(ebar_dl_record){.task=*t,.phase=DL_UNARMED};return DL_OK;
}












ebar_dl_result ebar_dl_install(ebar_dl_cell *c,uint64_t expected,const ebar_dl_entry *entries,size_t n,uint64_t now)
{








  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;







  if(c->broken)return DL_BROKEN;
  if(expected!=c->version || c->version==UINT64_MAX)return DL_BAD_VERSION;
  if(!entries || !n || n>EBAR_DL_MAX || !add_ok(now,c->guard))return DL_BAD_PLAN;

  uint64_t due[EBAR_DL_MAX]={0};bool selected[EBAR_DL_MAX]={false};
  for(size_t k=0;k<n;k++) {
    size_t i=0;while(i<c->count && c->records[i].task.id.operation!=entries[k].operation)i++;
    if(i==c->count || selected[i])return DL_BAD_PLAN;
    selected[i]=true;due[i]=entries[k].due;
  }
  rc=ebar_dl_watchdog(c,now);if(rc!=DL_OK)return rc;
  if(expected!=c->version)return DL_BAD_VERSION;
  for(size_t i=0;i<c->count;i++)if(selected[i]) {
    const ebar_dl_record *r=&c->records[i];const ebar_dl_task *t=&r->task;
    if(r->phase==DL_DONE || r->phase==DL_FAILED)return DL_BAD_PLAN;
    uint64_t d=due[i];


    bool moved=(!r->due_set || d!=r->due);
    if((r->phase==DL_RUNNING || (r->phase==DL_ARMED && r->due_set && r->due<=now+c->guard)) && moved)return DL_FROZEN;





    if(r->phase!=DL_RUNNING && moved && d<now)return DL_BAD_TIME;


    if(r->phase!=DL_RUNNING && moved && d<=now+c->guard)return DL_FROZEN;
    if(r->phase!=DL_RUNNING && (d<t->release || !add_ok(d,t->jitter) || d+t->jitter>t->last_authorize
        || !add_ok(d+t->jitter,t->occupancy)))return DL_BAD_TIME;
  }
  for(size_t i=0;i<c->count;i++)if(pending(&c->records[i]) && !selected[i])return DL_BAD_PLAN;









  {
    ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};size_t nv=0;
    for(size_t i=0;i<c->count;i++) {
      ebar_dl_claim cl;
      const ebar_dl_record *s=&c->records[i];
      if(claim_of(c,s,selected[i],selected[i]?due[i]:s->due,selected[i],&cl))v[nv++]=cl;
    }




    if(!ord_claims(c,v,&nv))return DL_CAPACITY;
    rc=caps_check(c,v,nv);if(rc!=DL_OK)return rc;
  }
  for(size_t i=0;i<c->count;i++)if(selected[i]) {
    ebar_dl_record *r=&c->records[i];r->due=due[i];r->due_set=true;
    if(r->phase==DL_UNARMED)r->phase=DL_ARMED;
  }
  c->version++;return DL_OK;
}




static bool quarantine_preserves_all_claims(const ebar_dl_cell *c)
{
  ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};
  size_t nv=0;
  for(size_t i=0;i<c->count;i++) {
    ebar_dl_claim cl;
    if(claim_of(c,&c->records[i],false,c->records[i].due,true,&cl)) {
      if(nv>=EBAR_DL_CLAIM_MAX)return false;
      v[nv++]=cl;
    }
  }
  if(!ord_claims(c,v,&nv))return false;
  for(size_t i=0;i<nv;i++)v[i].cand=true;
  return caps_check(c,v,nv)==DL_OK;
}






static void resume_on_release(ebar_dl_cell *c,uint64_t now)
{
  if(!c->resume_after_release || !c->broken || !c->capacity_stop_only
     || !c->isolate_task_failure || !c->isolate_ordinary_overrun)return;
  if(c->version==UINT64_MAX || c->resume_count==UINT64_MAX){break_hard(c);return;}
  if(!quarantine_preserves_all_claims(c))return;
  c->version++;c->resume_count++;c->last_resume=now;
  c->capacity_stop_only=false;c->broken=false;
}




static void task_failure(ebar_dl_cell *c,ebar_dl_record *r)
{
  r->phase=DL_FAILED;
  if(!c->isolate_task_failure){break_hard(c);return;}
  if(r->resource_held && !r->resource_released)r->holding_quarantined=true;
  if(c->version==UINT64_MAX)break_hard(c);else c->version++;
  if(!quarantine_preserves_all_claims(c))break_capacity(c);
}

ebar_dl_result ebar_dl_watchdog(ebar_dl_cell *c,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  for(size_t i=0;i<c->count;i++) {
    ebar_dl_record *r=&c->records[i];



    if((r->phase==DL_RUNNING && ((!r->security_confirmed && now>r->task.endpoint_deadline)
                                  || (r->resource_held && now>=r->reserved_end)))
       || (r->phase==DL_ARMED && now>r->due+r->task.jitter)) {
      task_failure(c,r);
    }
  }







  for(size_t i=0;i<c->ord_count;i++) {
    ebar_dl_ordinary *o=&c->ords[i];
    if(o->state==DL_ORD_BOOKED && !o->carried && now>=o->end) {
      o->state=DL_ORD_TIMEOUT;
      if(!c->isolate_ordinary_overrun) break_hard(c);
      else {

        if(c->version==UINT64_MAX)break_hard(c);
        else c->version++;
        if(!quarantine_preserves_all_claims(c))break_capacity(c);
      }
    }
  }
  return c->broken?DL_BROKEN:DL_OK;
}






static ebar_dl_result authorize_check(const ebar_dl_cell *c,const ebar_dl_record *r,
                                      bool opportunity,uint64_t now,uint64_t *end_out)
{
  if(r->phase==DL_RUNNING || r->phase==DL_DONE)return DL_DUPLICATE;
  if(r->phase!=DL_ARMED)return DL_BAD_PLAN;
  if(now<r->task.release || (!opportunity && now<r->due))return DL_NOT_DUE;









  if(now>r->task.last_authorize || !add_ok(now,r->task.occupancy))return DL_BAD_TIME;





  uint64_t end=now+r->task.occupancy;
  if(end_out)*end_out=end;
  ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};size_t nv=0;uint64_t holders=0;
  v[nv].lo=now;v[nv].hi=end;v[nv].sf=v[nv].sl=now/c->slot;v[nv].cand=true;nv++;




  if(!ord_claims(c,v,&nv))return DL_CAPACITY;
  holders+=ord_holders(c);
  for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *s=&c->records[i];if(s==r)continue;


    bool holds=s->resource_held && !s->resource_released;
    if(holds)holders++;
    ebar_dl_claim cl;
    if(!claim_of(c,s,false,s->due,false,&cl)) {




      if(!holds)continue;
      cl.lo=now;cl.hi=sat_add(now,1);cl.sf=cl.sl=now/c->slot;cl.cand=false;
    } else if(holds && !(cl.lo<=now && now<cl.hi)) {




      if(cl.lo>now)cl.lo=now;
      if(cl.hi<sat_add(now,1))cl.hi=sat_add(now,1);
    }
    v[nv++]=cl;
  }





  if(holders>=c->cap_k)return DL_BUSY;
  return caps_check(c,v,nv);
}
ebar_dl_result ebar_dl_authorize(ebar_dl_cell *c,ebar_dl_id id,bool opportunity,uint64_t now)
{


  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;
  rc=ebar_dl_watchdog(c,now);if(rc!=DL_OK)return rc;
  uint64_t end=0;
  rc=authorize_check(c,r,opportunity,now,&end);if(rc!=DL_OK)return rc;
  r->phase=DL_RUNNING;r->authorized=now;r->authorized_set=true;
  r->reserved_end=end;r->resource_held=true;r->opportunity=opportunity;
  return DL_OK;
}
ebar_dl_result ebar_dl_can_authorize(const ebar_dl_cell *c,ebar_dl_id id,bool opportunity,uint64_t now)
{















  if(!c)return DL_BAD_ID;
  if(now<c->last_clock)return DL_BAD_TIME;
  if(c->broken)return DL_BROKEN;
  const ebar_dl_record *r=NULL;
  for(size_t i=0;i<c->count;i++)if(same_id(c->records[i].task.id,id)){r=&c->records[i];break;}
  if(!r)return DL_BAD_ID;
  return authorize_check(c,r,opportunity,now,NULL);
}
























static ebar_dl_result confirm_book(ebar_dl_cell *c,ebar_dl_record *r,uint64_t now)
{
  if(r->security_confirmed)return DL_DUPLICATE;
  if(r->phase!=DL_RUNNING)return DL_BAD_PLAN;
  if(now>r->task.endpoint_deadline){task_failure(c,r);return DL_BAD_TIME;}
  r->security_confirmed=true;r->confirmed=now;
  if(r->resource_released)r->phase=DL_DONE;
  return DL_OK;
}
ebar_dl_result ebar_dl_confirm(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  const bool broken=c->broken;
  ebar_dl_record *r=record(c,id);
  if(!r)return broken?DL_BROKEN:DL_BAD_ID;
  rc=confirm_book(c,r,now);
  return broken?DL_BROKEN:rc;
}
static ebar_dl_result release_book(ebar_dl_cell *c,ebar_dl_record *r,uint64_t now)
{
  if(r->resource_released)return DL_DUPLICATE;



  if(!r->resource_held)return DL_BAD_PLAN;
  r->resource_held=false;r->resource_released=true;r->released=now;











  if(now>=r->reserved_end){task_failure(c,r);return DL_BAD_TIME;}
  if(r->phase==DL_RUNNING && r->security_confirmed)r->phase=DL_DONE;
  return DL_OK;
}
ebar_dl_result ebar_dl_release(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->isolate_task_failure)(void)ebar_dl_watchdog(c,now);
  const bool broken=c->broken;
  ebar_dl_record *r=record(c,id);
  if(!r)return broken?DL_BROKEN:DL_BAD_ID;
  const bool was_held=r->resource_held && !r->resource_released;
  rc=release_book(c,r,now);
  if(was_held && r->resource_released)resume_on_release(c,now);
  return broken && c->broken?DL_BROKEN:rc;
}



const ebar_dl_ordinary *ebar_dl_ordinary_query(const ebar_dl_cell *c,ebar_dl_id id)
{
  if(!c)return NULL;
  for(size_t i=0;i<c->ord_count;i++)if(same_id(c->ords[i].id,id))return &c->ords[i];
  return NULL;
}
const ebar_dl_ordinary *ebar_dl_ordinary_live(const ebar_dl_cell *c,uint64_t context)
{
  if(!c)return NULL;
  for(size_t i=0;i<c->ord_count;i++){
    const ebar_dl_ordinary *o=&c->ords[i];
    if(o->id.context==context && ord_in_flight(o))return o;
  }
  return NULL;
}
uint64_t ebar_dl_inflight(const ebar_dl_cell *c,uint64_t now)
{
  if(!c)return 0;
  ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};size_t nv=0;
  for(size_t i=0;i<c->count;i++){
    ebar_dl_claim cl;
    if(claim_of(c,&c->records[i],false,c->records[i].due,false,&cl))v[nv++]=cl;
  }
  (void)ord_claims(c,v,&nv);
  bool anchored=false;
  return cover_at(v,nv,now,&anchored)+c->bg;
}







static ebar_dl_result ord_feasible_at(const ebar_dl_cell *c,uint64_t start,uint64_t envelope)
{
  if(!add_ok(start,envelope))return DL_BAD_TIME;
  ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};size_t nv=0;uint64_t holders=0;
  v[nv].lo=start;v[nv].hi=start+envelope;v[nv].sf=v[nv].sl=start/c->slot;v[nv].cand=true;nv++;
  for(size_t i=0;i<c->count;i++){
    const ebar_dl_record *s=&c->records[i];
    if(s->resource_held && !s->resource_released)holders++;
    ebar_dl_claim cl;
    if(nv>=EBAR_DL_CLAIM_MAX)return DL_CAPACITY;
    if(claim_of(c,s,false,s->due,false,&cl))v[nv++]=cl;
  }
  if(!ord_claims(c,v,&nv))return DL_CAPACITY;
  holders+=ord_holders(c);
  if(holders>=c->cap_k)return DL_BUSY;
  return caps_check(c,v,nv);
}







static uint64_t ord_next_free(const ebar_dl_cell *c,uint64_t now,uint64_t envelope)
{
  uint64_t cand[EBAR_DL_CLAIM_MAX];size_t n=0;
  for(size_t i=0;i<c->count && n<EBAR_DL_CLAIM_MAX;i++){
    ebar_dl_claim cl;
    if(!claim_of(c,&c->records[i],false,c->records[i].due,false,&cl))continue;
    if(cl.hi>cl.lo && cl.hi>now)cand[n++]=cl.hi;
  }
  for(size_t i=0;i<c->ord_count && n<EBAR_DL_CLAIM_MAX;i++){
    ebar_dl_claim cl;
    if(!ord_claim_of(c,&c->ords[i],false,&cl))continue;
    if(cl.hi>cl.lo && cl.hi>now)cand[n++]=cl.hi;
  }
  for(size_t i=1;i<n;i++){uint64_t x=cand[i];size_t j=i;while(j&&cand[j-1]>x){cand[j]=cand[j-1];j--;}cand[j]=x;}
  for(size_t i=0;i<n;i++){
    if(i && cand[i]==cand[i-1])continue;
    if(ord_feasible_at(c,cand[i],envelope)==DL_OK)return cand[i];
  }
  return 0;
}
ebar_dl_result ebar_dl_ordinary_check(const ebar_dl_cell *c,uint64_t now,uint64_t envelope,uint64_t *next_free)
{
  if(next_free)*next_free=0;
  if(!c || !c->session)return DL_BAD_ID;
  if(now<c->last_clock)return DL_BAD_TIME;
  if(c->broken)return DL_BROKEN;
  if(!envelope)return DL_BAD_TIME;
  ebar_dl_result rc=ord_feasible_at(c,now,envelope);
  if(rc!=DL_OK && next_free)*next_free=ord_next_free(c,now,envelope);
  return rc;
}
ebar_dl_result ebar_dl_ordinary_book(ebar_dl_cell *c,ebar_dl_id id,uint64_t now,
                                     uint64_t envelope,uint64_t *next_free)
{
  if(next_free)*next_free=0;

  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  if(!valid_id(id) || id.session!=c->session)return DL_BAD_ID;
  if(!envelope || !add_ok(now,envelope))return DL_BAD_TIME;
  if(c->version==UINT64_MAX)return DL_BAD_VERSION;
  if(ord_record(c,id))return DL_DUPLICATE;



  if(ord_reclaimed_id(c,id))return DL_DUPLICATE;



  for(size_t i=0;i<c->ord_count;i++)
    if(c->ords[i].id.context==id.context && ord_in_flight(&c->ords[i]))return DL_BUSY;
  rc=ebar_dl_watchdog(c,now);if(rc!=DL_OK)return rc;
  if(c->isolate_task_failure)for(size_t i=0;i<c->count;i++)
    if(c->records[i].phase==DL_FAILED && c->records[i].due_set && c->records[i].task.id.context==id.context)
      return DL_BUSY;

  if(c->version==UINT64_MAX)return DL_BAD_VERSION;




  if(c->ord_count==EBAR_DL_ORD_MAX)ord_reclaim(c,now);
  if(c->ord_count==EBAR_DL_ORD_MAX)return DL_CAPACITY;
  rc=ord_feasible_at(c,now,envelope);
  if(rc!=DL_OK){if(next_free)*next_free=ord_next_free(c,now,envelope);return rc;}
  c->ords[c->ord_count++]=(ebar_dl_ordinary){.id=id,.start=now,.end=now+envelope,
                                             .state=DL_ORD_BOOKED};



  c->version++;
  return DL_OK;
}
static ebar_dl_result ord_release_book(ebar_dl_cell *c,ebar_dl_ordinary *o,uint64_t now)
{
  if(o->carried)return DL_DUPLICATE;
  if(o->state==DL_ORD_RELEASED)return DL_DUPLICATE;
  if(o->state!=DL_ORD_BOOKED && o->state!=DL_ORD_TIMEOUT)return DL_BAD_PLAN;
  const bool late=(now>=o->end);
  o->released=now;o->late=late;o->state=DL_ORD_RELEASED;
  if(late){
    if(!c->isolate_ordinary_overrun)break_hard(c);
    return DL_BAD_TIME;
  }
  return DL_OK;
}
ebar_dl_result ebar_dl_ordinary_release(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;





  if(c->isolate_ordinary_overrun)(void)ebar_dl_watchdog(c,now);
  const bool broken=c->broken;
  ebar_dl_ordinary *o=ord_record(c,id);



  if(!o)return broken?DL_BROKEN:(ord_reclaimed_id(c,id)?DL_DUPLICATE:DL_BAD_ID);
  const bool was_held=ord_in_flight(o);
  rc=ord_release_book(c,o,now);
  if(was_held && o->state==DL_ORD_RELEASED)resume_on_release(c,now);
  return broken && c->broken?DL_BROKEN:rc;
}
ebar_dl_result ebar_dl_ordinary_cancel(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_ordinary *o=ord_record(c,id);
  if(!o)return ord_reclaimed_id(c,id)?DL_DUPLICATE:DL_BAD_ID;
  if(o->carried || o->state!=DL_ORD_BOOKED)return DL_BAD_PLAN;



  o->state=DL_ORD_CANCELLED;o->released=now;
  return DL_OK;
}
ebar_dl_result ebar_dl_ordinary_absorb(ebar_dl_cell *c,ebar_dl_id ordinary,
                                       ebar_dl_id obligation,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_ordinary *o=ord_record(c,ordinary);
  if(!o)return ord_reclaimed_id(c,ordinary)?DL_DUPLICATE:DL_BAD_ID;
  if(o->carried)return DL_DUPLICATE;
  if(o->state!=DL_ORD_BOOKED)return DL_BAD_PLAN;
  const ebar_dl_record *r=ebar_dl_query(c,obligation);




  if(!r || r->phase!=DL_RUNNING || !r->resource_held || r->resource_released)return DL_BAD_PLAN;
  if(r->task.id.context!=o->id.context)return DL_BAD_ID;
  o->carried=true;
  return DL_OK;
}
ebar_dl_result ebar_dl_execution_failed(ebar_dl_cell *c,ebar_dl_id id,uint64_t now,bool never_dispatched)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;
  if(r->phase==DL_DONE || r->phase==DL_FAILED)return DL_DUPLICATE;
  if(r->phase!=DL_RUNNING)return DL_BAD_PLAN;
  if(never_dispatched && (r->security_confirmed || r->resource_released))return DL_BAD_PLAN;



  if(never_dispatched)r->resource_held=false;
  task_failure(c,r);
  return DL_OK;
}

ebar_dl_result ebar_dl_invalidate(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;
  if(r->phase==DL_DONE || r->phase==DL_FAILED)return DL_DUPLICATE;
  bool was_committed=pending(r);r->phase=DL_FAILED;





  if(was_committed){
    if(!c->isolate_task_failure){break_hard(c);}
    else {
      if(r->resource_held && !r->resource_released)r->holding_quarantined=true;
      if(c->version==UINT64_MAX)break_hard(c);else c->version++;
      if(!quarantine_preserves_all_claims(c))break_capacity(c);
    }
  }
  return DL_OK;
}





























































































































































































static ebar_dl_result rollback_check(const ebar_dl_cell *c,const ebar_dl_record *r)
{



  ebar_dl_claim v[EBAR_DL_CLAIM_MAX]={{0,0,0,0,false}};size_t nv=0;
  for(size_t i=0;i<c->count;i++) {
    const ebar_dl_record *s=&c->records[i];
    ebar_dl_claim cl;
    if(s==r) {




      cl.lo=r->due;
      cl.hi=sat_add(sat_add(r->due,r->task.jitter),r->task.occupancy);
      cl.sf=r->due/c->slot;
      cl.sl=sat_add(r->due,r->task.jitter)/c->slot;
      cl.cand=true;
      v[nv++]=cl;
      continue;
    }
    if(claim_of(c,s,false,s->due,false,&cl))v[nv++]=cl;
  }




  if(!ord_claims(c,v,&nv))return DL_CAPACITY;
  return caps_check(c,v,nv);
}

ebar_dl_result ebar_dl_rollback_opportunity(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;



  rc=ebar_dl_watchdog(c,now);if(rc!=DL_OK)return rc;
  if(r->phase!=DL_RUNNING)return DL_BAD_PLAN;
  if(!r->opportunity)return DL_BAD_PLAN;
  if(r->security_confirmed || r->resource_released)return DL_BAD_PLAN;



  if(!r->due_set)return DL_BAD_PLAN;




























  if(!(sat_add(now,c->guard)<r->due))return DL_BAD_TIME;



  rc=rollback_check(c,r);if(rc!=DL_OK)return rc;
  r->phase=DL_ARMED;
  r->resource_held=false;
  r->reserved_end=0;
  r->authorized=0;r->authorized_set=false;
  r->opportunity=false;





  c->version++;
  return DL_OK;
}



ebar_dl_result ebar_dl_rollback_unarm(ebar_dl_cell *c,ebar_dl_id id,uint64_t now)
{
  ebar_dl_result rc=clock_check(c,now);if(rc!=DL_OK)return rc;
  if(c->broken)return DL_BROKEN;
  ebar_dl_record *r=record(c,id);if(!r)return DL_BAD_ID;
  rc=ebar_dl_watchdog(c,now);if(rc!=DL_OK)return rc;
  if(r->phase!=DL_RUNNING)return DL_BAD_PLAN;
  if(!r->opportunity)return DL_BAD_PLAN;
  if(r->security_confirmed || r->resource_released)return DL_BAD_PLAN;
  if(!r->due_set)return DL_BAD_PLAN;
  if(c->version==UINT64_MAX)return DL_BAD_VERSION;
  r->phase=DL_UNARMED;
  r->resource_held=false;
  r->reserved_end=0;
  r->authorized=0;r->authorized_set=false;
  r->opportunity=false;
  c->version++;
  return DL_OK;
}

