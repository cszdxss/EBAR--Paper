
/* ---- additions for candidate due times, appended after bridge.c, the MR additions and the
 * MR-flex additions.  Nothing above is changed.  The functions call only the public API of the core on copies of
 * the cell and commit a copy with one assignment, as model_mrf_admit does.  Emulation only.
 *
 * model_install_search: admission of a new refresh with a list of candidate dues, tried in the given order.  The
 * task is registered once; for each candidate the production joint installation (every ARMED/RUNNING record at
 * its current due, the new task at the candidate) is evaluated on a copy; the first feasible copy is committed.
 * If no candidate is feasible the task is invalidated, as model_install does after a refusal.
 * Returns the chosen due, or 0. */
static int coord_first_rc = -1; static uint64_t coord_tried = 0;
int model_coord_first_rc(void *p) { (void)p; return coord_first_rc; }
uint64_t model_coord_tried(void *p) { (void)p; return coord_tried; }
uint64_t model_install_search(void *p, uint64_t u, uint64_t op, uint64_t now, const uint64_t *cand, uint64_t ncand) {
  model *m = p; size_t map[EBAR_DL_MAX], n = 0;
  coord_first_rc = -1; coord_tried = 0;
  ebar_dl_collect_completed(&m->c, now, map, &n);
  ebar_dl_task t = {.id = id(u, op), .exposure = now, .release = now,
    .last_authorize = now + 2600, .endpoint_deadline = now + 3100,
    .issue_activation_budget = 500, .occupancy = 800, .jitter = 20};
  int rc = ebar_dl_register(&m->c, &t, now);
  if (rc != DL_OK) { coord_first_rc = rc; return 0; }
  for (uint64_t i = 0; i < ncand; i++) {
    ebar_dl_entry entries[EBAR_DL_MAX]; n = 0;
    for (size_t j = 0; j < m->c.count; j++) {
      ebar_dl_record *r = &m->c.records[j];
      if (r->phase == DL_ARMED || r->phase == DL_RUNNING || r->task.id.operation == op)
        entries[n++] = (ebar_dl_entry){r->task.id.operation, r->task.id.operation == op ? cand[i] : r->due};
    }
    ebar_dl_cell candidate = m->c;
    rc = ebar_dl_install(&candidate, m->c.version, entries, n, now);
    coord_tried++;
    if (coord_first_rc < 0) coord_first_rc = rc;
    if (rc == DL_OK) { m->c = candidate; return cand[i]; }
  }
  ebar_dl_invalidate(&m->c, t.id, now);
  return 0;
}
/* Read-only probes used for the loss accounting. */
uint64_t model_coord_armed(void *p) {
  model *m = p; uint64_t n = 0;
  for (size_t j = 0; j < m->c.count; j++) if (m->c.records[j].phase == DL_ARMED) n++;
  return n;
}
uint64_t model_coord_running(void *p) {
  model *m = p; uint64_t n = 0;
  for (size_t j = 0; j < m->c.count; j++) if (m->c.records[j].phase == DL_RUNNING) n++;
  return n;
}
