/* ---- replay of recorded handover sequences: the UE leaves the CU.  Appended to the bridge text of the replay's own
 * build; nothing above is changed.  An ARMED (or UNARMED) refresh of a UE that leaves is invalidated, as the CU adapter
 * invalidates a task that can no longer be executed, and its context is reported released.  With the bench's
 * isolate_task_failure an invalidated ARMED record releases its reservation and does not stop the account.
 * Returns DL_OK, or -2 if the record is not waiting (started, done or failed: nothing to do), -1 if it is unknown. */
int model_leave(void *p, uint64_t u, uint64_t op, uint64_t now)
{
  model *m = p;
  const ebar_dl_record *r = ebar_dl_query(&m->c, id(u, op));
  if (!r) return -1;
  if (r->phase != DL_ARMED && r->phase != DL_UNARMED) return -2;
  int rc = ebar_dl_invalidate(&m->c, id(u, op), now);
  if (rc != DL_OK) return rc;
  return ebar_dl_context_released(&m->c, id(u, op), now);
}
