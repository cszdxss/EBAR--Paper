
/* ---- reopening/K study additions: read-only queries------------------------------
 * Appended after the held-out bridge text (bridge.c || MR additions || MR-flex
 * additions, the same text as the MR-flex / sensitivity studies' bridge).  Nothing above
 * this line is changed.  Every function below only reads the cell (no core call that
 * mutates, no clock advance, no watchdog); no decision of the core, the bridge or the
 * executor reads them.  They exist so the executor can report reopenings, the stop reason
 * and the holders / FAILED-record census.
 *
 * Built with -DRK_NO_REOPEN_QUERIES (arm ref_K2), the four reopening queries report 0
 * instead of reading resume_count, last_resume, capacity_stop_only and resume_after_release.
 */
uint64_t model_rk_resume_count(void *p) {
#ifdef RK_NO_REOPEN_QUERIES
  (void)p; return 0;
#else
  return ((model*)p)->c.resume_count;
#endif
}
uint64_t model_rk_last_resume(void *p) {
#ifdef RK_NO_REOPEN_QUERIES
  (void)p; return 0;
#else
  return ((model*)p)->c.last_resume;
#endif
}
int model_rk_capacity_stop_only(void *p) {
#ifdef RK_NO_REOPEN_QUERIES
  (void)p; return 0;
#else
  return ((model*)p)->c.capacity_stop_only ? 1 : 0;
#endif
}
int model_rk_resume_enabled(void *p) {
#ifdef RK_NO_REOPEN_QUERIES
  (void)p; return 0;
#else
  return ((model*)p)->c.resume_after_release ? 1 : 0;
#endif
}
uint64_t model_rk_cap_k(void *p) { return ((model*)p)->c.cap_k; }
uint64_t model_rk_cap_c(void *p) { return ((model*)p)->c.cap_c; }
/* 2 * isolate_task_failure + isolate_ordinary_overrun */
int model_rk_isolation(void *p) {
  const ebar_dl_cell *c = &((model*)p)->c;
  return (c->isolate_task_failure ? 2 : 0) + (c->isolate_ordinary_overrun ? 1 : 0);
}
/* Physical holders as authorize_check / ord_feasible_at count them: records holding a
 * resource not yet released, plus ordinary bookings in flight (BOOKED or TIMEOUT, not carried). */
uint64_t model_rk_holders(void *p) {
  const ebar_dl_cell *c = &((model*)p)->c; uint64_t n = 0;
  for (size_t i = 0; i < c->count; i++)
    if (c->records[i].resource_held && !c->records[i].resource_released) n++;
  for (size_t i = 0; i < c->ord_count; i++) {
    const ebar_dl_ordinary *o = &c->ords[i];
    if (!o->carried && (o->state == DL_ORD_BOOKED || o->state == DL_ORD_TIMEOUT)) n++;
  }
  return n;
}
/* FAILED records that were installed (due_set): never collected, they refuse every later
 * registration of their UE context (DL_BUSY) and, with task isolation, every ordinary booking. */
uint64_t model_rk_failed_records(void *p) {
  const ebar_dl_cell *c = &((model*)p)->c; uint64_t n = 0;
  for (size_t i = 0; i < c->count; i++)
    if (c->records[i].phase == DL_FAILED && c->records[i].due_set) n++;
  return n;
}
/* Quarantined holdings still unresolved (claim extended to UINT64_MAX). */
uint64_t model_rk_quarantined(void *p) {
  const ebar_dl_cell *c = &((model*)p)->c; uint64_t n = 0;
  for (size_t i = 0; i < c->count; i++) {
    const ebar_dl_record *r = &c->records[i];
    if (r->phase == DL_FAILED && r->holding_quarantined && r->resource_held && !r->resource_released) n++;
  }
  for (size_t i = 0; i < c->ord_count; i++)
    if (!c->ords[i].carried && c->ords[i].state == DL_ORD_TIMEOUT) n++;
  return n;
}
