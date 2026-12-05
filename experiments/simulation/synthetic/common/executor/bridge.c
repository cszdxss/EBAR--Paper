#include "nr_ebar_deadline.h"
#include <stdlib.h>
#include <stdint.h>
typedef struct { ebar_dl_cell c; } model;
static ebar_dl_id id(uint64_t u,uint64_t op) { return (ebar_dl_id){1,u,op,op}; }
void *model_new(unsigned cap,unsigned starts) {
  model *m=calloc(1,sizeof(*m));
  if(ebar_dl_init(&m->c,1,450,20,0,starts,cap,0)!=DL_OK)abort();
  m->c.collect_unauthorized_failed=true;   /* as in the evaluated build (OAI_EBAR_ARMED_FAILURE_FREE=1) */
  m->c.isolate_ordinary_overrun=true;
  m->c.isolate_task_failure=true;
  return m;
}
void model_free(void *p){free(p);}
int model_install(void *p,uint64_t u,uint64_t op,uint64_t now,uint64_t due) {
  model *m=p;size_t map[EBAR_DL_MAX],n=0;unsigned removed=0;
  (void)removed;ebar_dl_collect_completed(&m->c,now,map,&n);
  ebar_dl_task t={.id=id(u,op),.exposure=now,.release=now,
    .last_authorize=now+2600,.endpoint_deadline=now+3100,
    .issue_activation_budget=500,.occupancy=800,.jitter=20};
  int rc=ebar_dl_register(&m->c,&t,now);if(rc!=DL_OK)return rc;
  ebar_dl_entry entries[EBAR_DL_MAX];n=0;
  for(size_t i=0;i<m->c.count;i++) {
    ebar_dl_record *r=&m->c.records[i];
    if(r->phase==DL_ARMED || r->phase==DL_RUNNING || r->task.id.operation==op)
      entries[n++]=(ebar_dl_entry){r->task.id.operation,r->task.id.operation==op?due:r->due};
  }
  rc=ebar_dl_install(&m->c,m->c.version,entries,n,now);
  if(rc!=DL_OK)ebar_dl_invalidate(&m->c,t.id,now); /* never admitted */
  return rc;
}
int model_authorize(void *p,uint64_t u,uint64_t op,uint64_t now,int ride)
{return ebar_dl_authorize(&((model*)p)->c,id(u,op),ride,now);}
int model_confirm(void *p,uint64_t u,uint64_t op,uint64_t now)
{return ebar_dl_confirm(&((model*)p)->c,id(u,op),now);}
int model_release(void *p,uint64_t u,uint64_t op,uint64_t now)
{return ebar_dl_release(&((model*)p)->c,id(u,op),now);}
int model_book(void *p,uint64_t u,uint64_t op,uint64_t now)
{return ebar_dl_ordinary_book(&((model*)p)->c,id(u,op),now,800,NULL);}
int model_ord_release(void *p,uint64_t u,uint64_t op,uint64_t now)
{return ebar_dl_ordinary_release(&((model*)p)->c,id(u,op),now);}
int model_watchdog(void *p,uint64_t now){return ebar_dl_watchdog(&((model*)p)->c,now);}
int model_phase(void *p,uint64_t u,uint64_t op) {
 const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op));return r?r->phase:-1;
}
unsigned model_inflight(void *p,uint64_t now){return ebar_dl_inflight(&((model*)p)->c,now);}
int model_broken(void *p){return ((model*)p)->c.broken;}

int model_confirmed(void *p,uint64_t u,uint64_t op){const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op));return r?r->security_confirmed:0;}

/* ---- re-planning of other UEs' reservations (nr_ebar_room.c beside the account code), compiled into this
 * bridge when the build directory holds it.  model_room_admit is called by the runners only after the
 * account answered DL_CAPACITY to P (ride: the takeover of u's accepted refresh op; else the ordinary booking op of
 * 800 ms); it returns the number of re-planned reservations (operation, old and new planned start in the arrays) when
 * P is admitted, 0 when P stays refused (nothing changed), -1 when the module is not compiled in. */
#if defined(__has_include)
#if __has_include("nr_ebar_room.h")
#include "nr_ebar_room.h"
#include "nr_ebar_room.c"
#define MODEL_ROOM_LINKED 1
#endif
#endif
int model_room_admit(void *p,uint64_t u,uint64_t op,int ride,uint64_t now,uint64_t *ops,uint64_t *old,uint64_t *nw,uint64_t max)
{
#ifdef MODEL_ROOM_LINKED
  /* parameters: step 100, margin 800, envelope 800 (= model_book), first start exposure + 40,
   * ord_ctx_tag 0 (model_book books under id(u,op): context u, the context of u's refresh records); default hooks */
  model *m=p; const ebar_room_params prm={100,800,800,40,0}; ebar_room_report rep;
  ebar_dl_result rc=ebar_room_admit(&m->c,ride?EBAR_ROOM_TAKEOVER:EBAR_ROOM_BOOKING,id(u,op),u,now,DL_CAPACITY,&prm,true,NULL,&rep);
  if(rc!=DL_OK)return 0;
  if(rep.nmoves==0||rep.nmoves>max)abort();   /* an admission always re-plans at least one reservation */
  for(size_t i=0;i<rep.nmoves;i++){ops[i]=rep.moves[i].operation;old[i]=rep.moves[i].old_due;nw[i]=rep.moves[i].new_due;}
  return (int)rep.nmoves;
#else
  (void)p;(void)u;(void)op;(void)ride;(void)now;(void)ops;(void)old;(void)nw;(void)max;return -1;
#endif
}
