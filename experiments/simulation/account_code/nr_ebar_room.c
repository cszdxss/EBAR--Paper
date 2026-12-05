































#include "nr_ebar_room.h"
#include <string.h>

static uint64_t room_sat_add(uint64_t a, uint64_t b) { return a > UINT64_MAX - b ? UINT64_MAX : a + b; }

static ebar_dl_record *room_record(ebar_dl_cell *c, uint64_t op)
{
  for (size_t j = 0; j < c->count; j++)
    if (c->records[j].task.id.operation == op) return &c->records[j];
  return NULL;
}

bool ebar_room_exec_from_cell(void *arg, const ebar_dl_cell *c, uint64_t ctx, uint64_t *start)
{
  const ebar_room_params *prm = arg;
  const uint64_t tag = prm ? prm->ord_ctx_tag : 0;
  bool found = false; uint64_t s = 0;
  for (size_t j = 0; j < c->count; j++) {
    const ebar_dl_record *r = &c->records[j];
    if (r->task.id.context != ctx || !r->authorized_set || !r->resource_held || r->resource_released) continue;
    if (!found || r->authorized > s) s = r->authorized;
    found = true;
  }
  for (size_t j = 0; j < c->ord_count; j++) {
    const ebar_dl_ordinary *o = &c->ords[j];
    if (o->id.context != (ctx | tag) || o->carried) continue;
    if (o->state != DL_ORD_BOOKED && o->state != DL_ORD_TIMEOUT) continue;
    if (!found || o->start > s) s = o->start;
    found = true;
  }
  if (found && start) *start = s;
  return found;
}




static ebar_dl_result trial(const ebar_dl_cell *cell, ebar_dl_cell *cp, ebar_room_proc proc, ebar_dl_id p,
                            uint64_t now, uint64_t envelope,
                            const uint64_t *aside, size_t naside,
                            const ebar_room_move *mv, size_t nm, ebar_room_report *rep)
{
  *cp = *cell;
  if (rep) rep->tries++;
  const uint64_t hz = room_sat_add(now, cp->guard);
  for (size_t i = 0; i < naside; i++) {
    ebar_dl_record *r = room_record(cp, aside[i]);
    if (!r || r->phase != DL_ARMED) return DL_BAD_PLAN;
    r->phase = DL_UNARMED;
  }
  for (size_t i = 0; i < nm; i++) {
    ebar_dl_record *r = room_record(cp, mv[i].operation);
    if (!r || r->phase != DL_ARMED || !r->due_set || r->due <= hz || mv[i].new_due <= hz) return DL_FROZEN;
    r->due = mv[i].new_due;
  }
  ebar_dl_result rc = proc == EBAR_ROOM_TAKEOVER ? ebar_dl_authorize(cp, p, true, now)
                                                 : ebar_dl_ordinary_book(cp, p, now, envelope, NULL);
  if (rep) rep->p_rc = rc;
  if (rc != DL_OK) return rc;
  ebar_dl_entry entries[EBAR_DL_MAX]; size_t n = 0;
  for (size_t j = 0; j < cp->count; j++) {
    const ebar_dl_record *r = &cp->records[j];
    if (r->phase == DL_ARMED || r->phase == DL_RUNNING) entries[n++] = (ebar_dl_entry){r->task.id.operation, r->due};
  }
  if (n) {
    rc = ebar_dl_install(cp, cp->version, entries, n, now);
    if (rc != DL_OK) return rc;
  }
  return DL_OK;
}



static ebar_dl_result probe_family(const ebar_dl_cell *cell, ebar_room_proc proc, ebar_dl_id p, uint64_t now,
                                   uint64_t envelope, const uint64_t *aside, size_t naside,
                                   const ebar_room_move *mv, size_t nm, ebar_room_report *rep)
{
  ebar_dl_cell probe;
  return trial(cell, &probe, proc, p, now, envelope, aside, naside, mv, nm, rep);
}


static ebar_dl_result build_family(const ebar_dl_cell *cell, ebar_dl_cell *out, ebar_room_proc proc, ebar_dl_id p,
                                   uint64_t now, uint64_t envelope, const ebar_room_move *mv, size_t nm,
                                   ebar_room_report *rep)
{
  return trial(cell, out, proc, p, now, envelope, NULL, 0, mv, nm, rep);
}





typedef struct { uint64_t due, step, wlo, whi, lo, top, d; int side; } room_gen;

static bool gen_next(room_gen *g, uint64_t *c)
{
  const uint64_t up_lim = g->whi < g->top ? g->whi : g->top;
  const uint64_t dn_lim = g->wlo > g->lo ? g->wlo : g->lo;
  for (;;) {
    if (g->side == 0) {
      g->d = room_sat_add(g->d, g->step); g->side = 1;
      const bool up_more = g->due <= up_lim && g->d <= up_lim - g->due;
      const bool dn_more = g->due >= g->d && g->due - g->d >= dn_lim;
      if (!up_more && !dn_more) return false;
      if (up_more) {
        const uint64_t v = g->due + g->d;
        if (v >= g->lo) { *c = v; return true; }
      }
    } else {
      g->side = 0;
      if (g->due >= g->d) {
        const uint64_t v = g->due - g->d;
        if (v >= dn_lim && v <= g->top) { *c = v; return true; }
      }
    }
  }
}

size_t ebar_room_candidates(uint64_t due, uint64_t step, uint64_t lo_window, uint64_t hi_window,
                            uint64_t lo, uint64_t top, uint64_t *out, size_t max)
{
  if (!step) return 0;
  room_gen g = {due, step, lo_window, hi_window, lo, top, 0, 0};
  size_t n = 0; uint64_t c;
  while (n < max && gen_next(&g, &c)) out[n++] = c;
  return n;
}

const char *ebar_room_outcome_name(ebar_room_outcome o)
{
  switch (o) {
    case EBAR_ROOM_ADMITTED: return "admitted";
    case EBAR_ROOM_NOT_BY_RESERVATIONS: return "not_by_reservations";
    case EBAR_ROOM_NO_START: return "no_start";
    case EBAR_ROOM_FINAL_REFUSED: return "final_refused";
    case EBAR_ROOM_COMMIT_REFUSED: return "commit_refused";
    default: return "bad_args";
  }
}

typedef struct { uint64_t op, due, ctx; } room_other;

ebar_dl_result ebar_room_admit(ebar_dl_cell *cell, ebar_room_proc proc, ebar_dl_id p, uint64_t ue_context,
                               uint64_t now, ebar_dl_result original, const ebar_room_params *prm, bool commit,
                               const ebar_room_hooks *hooks, ebar_room_report *rep)
{
  ebar_room_report local;
  if (!rep) rep = &local;
  memset(rep, 0, sizeof(*rep));
  rep->outcome = EBAR_ROOM_BAD_ARGS;

  if (!cell || !prm || !prm->step || original != DL_CAPACITY
      || (proc != EBAR_ROOM_TAKEOVER && proc != EBAR_ROOM_BOOKING)) return original;
  ebar_room_exec_fn exec = hooks && hooks->exec ? hooks->exec : ebar_room_exec_from_cell;
  void *arg = hooks && hooks->exec ? hooks->exec_arg : (void *)prm;
  const uint64_t hz = room_sat_add(now, cell->guard);


  room_other others[EBAR_DL_MAX]; size_t no = 0;
  for (size_t j = 0; j < cell->count; j++) {
    const ebar_dl_record *r = &cell->records[j];
    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context || r->due <= hz) continue;
    if (hooks && hooks->movable && !hooks->movable(hooks->movable_arg, cell, r)) continue;
    room_other o = {r->task.id.operation, r->due, r->task.id.context};
    size_t k = no++;
    while (k && (others[k - 1].due > o.due || (others[k - 1].due == o.due && others[k - 1].op > o.op))) {
      others[k] = others[k - 1]; k--;
    }
    others[k] = o;
  }
  rep->candidates_considered = no;
  rep->outcome = EBAR_ROOM_NOT_BY_RESERVATIONS;
  if (!no) return original;


  uint64_t aside[EBAR_DL_MAX];
  for (size_t i = 0; i < no; i++) aside[i] = others[i].op;
  if (probe_family(cell, proc, p, now, prm->envelope, aside, no, NULL, 0, rep) != DL_OK) return original;


  bool in_m[EBAR_DL_MAX];
  for (size_t i = 0; i < no; i++) in_m[i] = true;
  for (size_t i = 0; i < no; i++) {
    size_t na = 0;
    for (size_t k = 0; k < no; k++) if (in_m[k] && k != i) aside[na++] = others[k].op;
    if (probe_family(cell, proc, p, now, prm->envelope, aside, na, NULL, 0, rep) == DL_OK) in_m[i] = false;
  }
  size_t m_idx[EBAR_DL_MAX]; size_t nm = 0;
  for (size_t i = 0; i < no; i++) if (in_m[i]) m_idx[nm++] = i;
  rep->set_size = nm;


  ebar_room_move placed[EBAR_DL_MAX]; size_t np = 0;
  for (size_t i = 0; i < nm; i++) {
    const room_other *v = &others[m_idx[i]];
    const ebar_dl_record *r = NULL;
    for (size_t j = 0; j < cell->count; j++)
      if (cell->records[j].task.id.operation == v->op) { r = &cell->records[j]; break; }
    if (!r) { rep->outcome = EBAR_ROOM_NO_START; return original; }
    const ebar_dl_task *t = &r->task;
    uint64_t lo = room_sat_add(hz, 1);
    uint64_t xs;
    if (exec(arg, cell, v->ctx, &xs)) {
      const uint64_t after = room_sat_add(room_sat_add(xs, prm->envelope), cell->guard);
      if (after > lo) lo = after;
    }
    if (t->last_authorize < t->jitter) { rep->outcome = EBAR_ROOM_NO_START; return original; }
    const uint64_t whi = t->last_authorize - t->jitter;
    uint64_t wlo = room_sat_add(t->exposure, prm->min_after_exposure);
    if (t->release > wlo) wlo = t->release;
    uint64_t top = whi >= prm->margin ? whi - prm->margin : 0;
    if (v->due > top) top = v->due;
    size_t na = 0;
    for (size_t k = i + 1; k < nm; k++) aside[na++] = others[m_idx[k]].op;
    room_gen g = {v->due, prm->step, wlo, whi, lo, top, 0, 0};
    uint64_t c; bool got = false;
    while (gen_next(&g, &c)) {
      placed[np] = (ebar_room_move){v->op, v->ctx, v->due, c};
      if (probe_family(cell, proc, p, now, prm->envelope, aside, na, placed, np + 1, rep) == DL_OK) { got = true; break; }
    }
    if (!got) { rep->outcome = EBAR_ROOM_NO_START; return original; }
    np++;
  }


  ebar_dl_cell family;
  if (build_family(cell, &family, proc, p, now, prm->envelope, placed, np, rep) != DL_OK) {
    rep->outcome = EBAR_ROOM_FINAL_REFUSED; return original;
  }
  rep->outcome = EBAR_ROOM_ADMITTED;
  rep->nmoves = np;
  memcpy(rep->moves, placed, np * sizeof(placed[0]));
  if (commit) {
    if (hooks && hooks->precommit && hooks->precommit(hooks->precommit_arg, cell, &family, rep) != DL_OK) {
      rep->outcome = EBAR_ROOM_COMMIT_REFUSED; return original;
    }
    *cell = family;
  }
  return DL_OK;
}
