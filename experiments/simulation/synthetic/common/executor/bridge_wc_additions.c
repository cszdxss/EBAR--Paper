/* ---- queries used by mode WC when a request moves the UE first (appended to the held-out bridge.c by
 * holdout/ and waiting_grid/); query functions only, the same two as in mr_holdout/scripts/bridge_mr_additions.c */
uint64_t model_due(void *p,uint64_t u,uint64_t op)
{ const ebar_dl_record *r=ebar_dl_query(&((model*)p)->c,id(u,op)); return (r&&r->due_set)?r->due:0; }
int model_ord_state(void *p,uint64_t u,uint64_t op)
{ const ebar_dl_ordinary *o=ebar_dl_ordinary_query(&((model*)p)->c,id(u,op)); return o?(int)o->state:-1; }
