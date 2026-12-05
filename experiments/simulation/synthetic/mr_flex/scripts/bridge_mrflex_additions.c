
/* ---- MR-flex additions -------------------------------------------------------
 * Appended after the held-out bridge.c bytes and the MR study's bridge_mr_additions.c
 * bytes; nothing above this line is changed.  These functions only call the public API
 * of the held-out production core (ebar_dl_query / ebar_dl_install / ebar_dl_ordinary_book)
 * on copies of the cell, and commit a copy with one structure assignment.
 *
 * Emulation only.  Production has no MR-flex: the adapter's relocation_admit() refuses a
 * movement whose 800 ms envelope does not end by the task's current due
 * (nr_ebar_deadline_oai.c, `now+EBAR_ORD_ENVELOPE>r->due`).  MR-flex drops that
 * rule and instead requires that a dedicated refresh can still be placed after the
 * movement envelope.
 *
 * Admission (model_mrf_admit), as specified in study_plan.json:
 *   task ARMED (checked here; "not yet relocated" and "destination eligible" are checked
 *   by the executor), and there is a due' with
 *        now + envelope + 2*guard <= due' <= d - B_svc - J
 *   (d = endpoint_deadline, B_svc = issue_activation_budget, J = jitter of this task)
 *   such that the complete claim family is feasible under the production core's check.
 *   The family is every record and every ordinary booking, the movement's ordinary claim
 *   [now, now+envelope) and this task's replacement reservation at due', without this
 *   task's old reservation.  Candidates are tried in 1 ms steps from the earliest upward; the first
 *   feasible one is taken.
 *
 * How "feasible under the production core's check" is evaluated, per candidate, on a
 * fresh copy of the cell:
 *   (1) ebar_dl_install() with every ARMED/RUNNING record at its current due except this
 *       task at due' (the same entry construction as model_mr_search and the adapter's
 *       relocation_refresh).  This replaces this task's own reservation and nothing else,
 *       and checks the complete family (records + existing ordinary bookings) at every
 *       point anchored by a pending record;
 *   (2) ebar_dl_ordinary_book(now, envelope) on the same copy, i.e. the production joint
 *       check of the movement against the complete family that now holds the replacement
 *       reservation and no longer holds the old one (every point the movement covers,
 *       the per-slot start credit, and the physical-holder DL_BUSY gate).
 *   Points covered neither by a pending record nor by the movement are covered only by
 *   claims neither step changes.  Only when both steps return DL_OK is the copy, with
 *   the replaced reservation and the movement booking, committed to the cell in one
 *   assignment (atomic in this single-threaded model).  Any refusal leaves the cell
 *   untouched.  Returns due', or 0 when no candidate is feasible ("flex_no_plan").
 *
 * The requalification after arrival is not done here: the executor calls the MR study's
 * unchanged model_mr_search(), whose search is bounded above by the task's current due,
 * which after an MR-flex admission is due'.
 */
static uint64_t mrf_iterations, mrf_install_ok;
static int mrf_first_install_rc = -1, mrf_last_book_rc = -1;
uint64_t model_mrf_last_iterations(void *p) { (void)p; return mrf_iterations; }
uint64_t model_mrf_last_install_ok(void *p) { (void)p; return mrf_install_ok; }
int model_mrf_first_install_rc(void *p) { (void)p; return mrf_first_install_rc; }
int model_mrf_last_book_rc(void *p) { (void)p; return mrf_last_book_rc; }
uint64_t model_mrf_version(void *p) { return ((model*)p)->c.version; }
uint64_t model_mrf_count(void *p) { return ((model*)p)->c.count; }
uint64_t model_mrf_ord_count(void *p) { return ((model*)p)->c.ord_count; }

uint64_t model_mrf_admit(void *p, uint64_t u, uint64_t op, uint64_t ord_op, uint64_t now, uint64_t envelope) {
  model *m = p; ebar_dl_cell *cell = &m->c; const ebar_dl_id me = id(u, op);
  mrf_iterations = 0; mrf_install_ok = 0; mrf_first_install_rc = -1; mrf_last_book_rc = -1;
  const ebar_dl_record *r = ebar_dl_query(cell, me);
  if (!r || r->phase != DL_ARMED) return 0;
  const ebar_dl_task *t = &r->task;
  if (envelope > UINT64_MAX / 4 || cell->guard > UINT64_MAX / 4 || UINT64_MAX - now < envelope + 2 * cell->guard) return 0;
  if (t->endpoint_deadline < t->issue_activation_budget + t->jitter) return 0;
  const uint64_t lo = now + envelope + 2 * cell->guard;
  const uint64_t hi = t->endpoint_deadline - t->issue_activation_budget - t->jitter;
  for (uint64_t due = lo; due <= hi; due += 1) {
    mrf_iterations++;
    ebar_dl_entry entries[EBAR_DL_MAX]; size_t n = 0;
    for (size_t i = 0; i < cell->count; i++) {
      const ebar_dl_record *v = &cell->records[i];
      if (v->phase == DL_ARMED || v->phase == DL_RUNNING)
        entries[n++] = (ebar_dl_entry){v->task.id.operation, mr_same(v->task.id, me) ? due : v->due};
    }
    ebar_dl_cell candidate = *cell;
    int rc = ebar_dl_install(&candidate, cell->version, entries, n, now);
    if (mrf_iterations == 1) mrf_first_install_rc = rc;
    if (rc != DL_OK) continue;
    mrf_install_ok++;
    rc = ebar_dl_ordinary_book(&candidate, id(u, ord_op), now, envelope, NULL);
    mrf_last_book_rc = rc;
    if (rc != DL_OK) continue;
    *cell = candidate;          /* replacement reservation + movement booking, together */
    return due;
  }
  return 0;
}

/* Diagnostic only, never changes the cell: would the MR rule (envelope ends by the
 * current due; movement booked with this task's reservation kept) have admitted this
 * movement at `now`?  Evaluated with the production booking on a throw-away copy. */
int model_mrf_mr_rule_probe(void *p, uint64_t u, uint64_t op, uint64_t ord_op, uint64_t now, uint64_t envelope) {
  model *m = p; const ebar_dl_record *r = ebar_dl_query(&m->c, id(u, op));
  if (!r || r->phase != DL_ARMED || UINT64_MAX - now < envelope || now + envelope > r->due) return 0;
  ebar_dl_cell copy = m->c;
  return ebar_dl_ordinary_book(&copy, id(u, ord_op), now, envelope, NULL) == DL_OK;
}
