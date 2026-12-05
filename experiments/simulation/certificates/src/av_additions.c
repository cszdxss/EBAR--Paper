
/* ---- additions of the release-certificate simulation (src/av_additions.c) ------------
 * Appended after the held-out bridge text (bridge.c || MR additions || MR-flex additions)
 * and the reopening/K pure-query additions.  Nothing above this line is changed.
 * The functions below are used only by the availability executor (Run_av.py) in study
 * mode; the self-check path never calls them.  They call the functions of the account
 * code (ebar_dl_context_released, ebar_dl_collect_completed with the retire_failed
 * option) or only read the cell.
 */
void model_av_set_retire(void *p,int on){((model*)p)->c.retire_failed=on?true:false;}
int model_av_retire(void *p){return ((model*)p)->c.retire_failed?1:0;}
/* 1 when the core still counts this record's holding (resource held, not released) */
int model_av_held(void *p,uint64_t u,uint64_t op){
  const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op));
  return r?(r->resource_held && !r->resource_released):0;
}
int model_av_quarantined(void *p,uint64_t u,uint64_t op){
  const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op));
  return r?(r->holding_quarantined && r->resource_held && !r->resource_released):0;
}
int model_av_due_set(void *p,uint64_t u,uint64_t op){
  const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op));
  return r?(r->due_set?1:0):-1;
}
int model_av_ctx_released(void *p,uint64_t u,uint64_t op,uint64_t now){
  return ebar_dl_context_released(&((model*)p)->c,id(u,op),now);
}
/* owner-thread maintenance, as the adapter would run it; returns records collected or -rc */
int64_t model_av_collect(void *p,uint64_t now){
  model *m=p;size_t map[EBAR_DL_MAX],n=0;
  int rc=ebar_dl_collect_completed(&m->c,now,map,&n);
  return rc==DL_OK?(int64_t)n:-(int64_t)rc;
}
uint64_t model_av_count(void *p){return ((model*)p)->c.count;}
uint64_t model_av_ord_count(void *p){return ((model*)p)->c.ord_count;}
uint64_t model_av_collected_records(void *p){return ((model*)p)->c.collected_records;}
uint64_t model_av_ord_reclaimed(void *p){return ((model*)p)->c.ord_reclaimed;}
uint64_t model_av_max_records(void){return EBAR_DL_MAX;}
uint64_t model_av_max_ords(void){return EBAR_DL_ORD_MAX;}
/* FAILED records (any, installed or not) still in the table */
uint64_t model_av_failed_any(void *p){
  const ebar_dl_cell *c=&((model*)p)->c;uint64_t n=0;
  for(size_t i=0;i<c->count;i++)if(c->records[i].phase==DL_FAILED)n++;
  return n;
}
