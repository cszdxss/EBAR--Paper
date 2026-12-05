
/* ---- mr_holdout additions (appended to the held-out bridge.c bytes) ----------
 * Nothing above this line is changed.  These functions only query the account code
 * or call its public API; the account code is ../../account_code.
 */
#include <string.h>
static bool mr_same(ebar_dl_id a, ebar_dl_id b)
{ return a.session==b.session && a.context==b.context && a.handle==b.handle && a.operation==b.operation; }
/* Same cell as model_new, but with an explicit guard.  Used only by the differential
 * test, whose reference (the OAI adapter) initializes guard = 10 ms (slot 450 ms). */
void *model_new_g(unsigned cap,unsigned starts,unsigned guard) {
  model *m=calloc(1,sizeof(*m));
  if(ebar_dl_init(&m->c,1,450,guard,0,starts,cap,0)!=DL_OK)abort();
  m->c.collect_unauthorized_failed=true;   /* as in the evaluated build (OAI_EBAR_ARMED_FAILURE_FREE=1) */
  m->c.isolate_ordinary_overrun=true;
  m->c.isolate_task_failure=true;
  return m;
}
uint64_t model_due(void *p,uint64_t u,uint64_t op)
{ const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op)); return (r&&r->due_set)?r->due:0; }
int model_ord_state(void *p,uint64_t u,uint64_t op)
{ const ebar_dl_ordinary *o=ebar_dl_ordinary_query(&((model*)p)->c,id(u,op)); return o?(int)o->state:-1; }
static uint64_t mr_iterations;
uint64_t model_mr_last_iterations(void *p){(void)p;return mr_iterations;}
/* Transcription of the adapter's relocation_refresh() search
 * (nr_ebar_deadline_oai.c of the OpenAirInterface adapter, "Try earlier execution using
 * only current claims and the existing install API"): candidate dues from
 * now+2*guard upward in 1-unit (1 ms) steps, strictly below the old due; each
 * candidate re-installs every ARMED/RUNNING record with only this task's due changed,
 * on a copy of the cell; the first candidate the core accepts is committed after a
 * watchdog on the real cell and a version check.  Returns the new due, or 0 when the
 * old due is kept.  In this virtual clock no time elapses inside the loop, so the
 * adapter's CPU budget (guard/2 of wall time) never ends the loop early; the number
 * of candidates examined is reported by model_mr_last_iterations(). */
uint64_t model_mr_search(void *p,uint64_t u,uint64_t op,uint64_t now) {
  model *m=p;ebar_dl_cell *cell=&m->c;const ebar_dl_id me=id(u,op);
  mr_iterations=0;
  const ebar_dl_record *r=ebar_dl_query(cell,me);
  if(!r || r->phase!=DL_ARMED)return 0;
  const uint64_t begun=now,old_due=r->due;
  if(UINT64_MAX-begun<2*cell->guard || old_due<=begun+2*cell->guard)return 0;
  for(uint64_t due=begun+2*cell->guard;due<old_due;due+=1) {
    const uint64_t sampled=now;
    mr_iterations++;
    ebar_dl_entry entries[EBAR_DL_MAX];size_t n=0;
    for(size_t i=0;i<cell->count;i++) {
      const ebar_dl_record *v=&cell->records[i];
      if(v->phase==DL_ARMED || v->phase==DL_RUNNING)
        entries[n++]=(ebar_dl_entry){v->task.id.operation,mr_same(v->task.id,me)?due:v->due};
    }
    ebar_dl_cell candidate=*cell;
    if(ebar_dl_install(&candidate,cell->version,entries,n,sampled)!=DL_OK)continue;
    const uint64_t commit=now;
    if(commit<sampled || due<=commit+cell->guard)break;
    if(ebar_dl_watchdog(cell,commit)!=DL_OK || cell->version+1!=candidate.version)break;
    candidate.last_clock=commit;*cell=candidate;
    return due;
  }
  return 0;
}
