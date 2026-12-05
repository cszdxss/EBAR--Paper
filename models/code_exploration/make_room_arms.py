#!/usr/bin/env python3
"""Removal arms of re-planning: copies of nr_ebar_room.c, each edited in one place.

Usage: python3 make_room_arms.py SRC_DIR OUT_DIR
  SRC_DIR holds nr_ebar_room.c as build.sh copies it from the patched tree.
  Writes OUT_DIR/<arm>/nr_ebar_room.c for every arm and OUT_DIR/arms_room.json with each arm's change and diff.
Each edit is anchored on text that must occur exactly once."""
import difflib, json, sys
from pathlib import Path

ARMS = {
    "RA1": ("the committed family is not rechecked: no joint check (ebar_dl_install of the whole family) in any "
            "trial, so P and the new starts are committed after P alone is admitted",
            [("""  if (n) {
    rc = ebar_dl_install(cp, cp->version, entries, n, now);
    if (rc != DL_OK) return rc;
  }
  return DL_OK;""", """  (void)entries; (void)n; /* RA1: no joint check of the family */
  return DL_OK;""")]),
    "RA1f": ("only the final check of step 5 is dropped: the committed copy is built by P and the new starts "
             "without the joint check (the trials of step 4 keep it)",
             [("""  ebar_dl_cell family;
  if (build_family(cell, &family, proc, p, now, prm->envelope, placed, np, rep) != DL_OK) {
    rep->outcome = EBAR_ROOM_FINAL_REFUSED; return original;
  }""", """  ebar_dl_cell family = *cell; /* RA1f: the final family is not checked */
  (void)build_family;
  for (size_t i = 0; i < np; i++) { ebar_dl_record *r = room_record(&family, placed[i].operation); if (r) r->due = placed[i].new_due; }
  if ((proc == EBAR_ROOM_TAKEOVER ? ebar_dl_authorize(&family, p, true, now)
                                  : ebar_dl_ordinary_book(&family, p, now, prm->envelope, NULL)) != DL_OK) {
    rep->outcome = EBAR_ROOM_FINAL_REFUSED; return original;
  }""")]),
    "RA2": ("a reservation of the minimal set is dropped from the family (left UNARMED) instead of re-planned",
            [("""  rep->set_size = nm;
""", """  rep->set_size = nm;
  { /* RA2: the minimal set is dropped from the family instead of re-planned */
    size_t na2 = 0;
    for (size_t i = 0; i < nm; i++) aside[na2++] = others[m_idx[i]].op;
    ebar_dl_cell drop;
    if (trial(cell, &drop, proc, p, now, prm->envelope, aside, na2, NULL, 0, rep) != DL_OK) {
      rep->outcome = EBAR_ROOM_NO_START; return original;
    }
    rep->outcome = EBAR_ROOM_ADMITTED; rep->nmoves = 0;
    if (commit) *cell = drop;
    return DL_OK;
  }
""")]),
    "RA3": ("a new start may lie beyond the task's latest start: the window's upper end is the deadline plus ten "
            "steps instead of last_authorize - jitter",
            [("""    const uint64_t whi = t->last_authorize - t->jitter;                  /* latest start */""",
              """    const uint64_t whi = room_sat_add(t->endpoint_deadline, 10 * prm->step); /* RA3: beyond the latest start */""")]),
    "RA4": ("a reservation about to start (planned start not later than now + guard) may be in the set to re-plan: the "
            "condition of step 1 is dropped (the trial's own check of the current start is kept)",
            [("""    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context || r->due <= hz) continue;""",
              """    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context) continue; /* RA4 */""")]),
    "RA4b": ("a reservation about to start may be moved by the module: the condition of step 1 and the trial's check of the "
             "current start are both dropped (the core's own refusal DL_FROZEN stays)",
             [("""    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context || r->due <= hz) continue;""",
               """    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context) continue; /* RA4b */"""),
              ("""    if (!r || r->phase != DL_ARMED || !r->due_set || r->due <= hz || mv[i].new_due <= hz) return DL_FROZEN;""",
               """    if (!r || r->phase != DL_ARMED || !r->due_set || mv[i].new_due <= hz) return DL_FROZEN; /* RA4b */""")]),
    "RA5": ("the requesting UE's own reservation may be re-planned: the context condition of step 1 is dropped",
            [("""    if (r->phase != DL_ARMED || !r->due_set || r->task.id.context == ue_context || r->due <= hz) continue;""",
              """    if (r->phase != DL_ARMED || !r->due_set || r->due <= hz) continue; /* RA5 */""")]),
}


def main():
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    base = (src_dir / "nr_ebar_room.c").read_text()
    meta = {}
    for arm, (what, edits) in ARMS.items():
        txt = base
        for old, new in edits:
            n = txt.count(old)
            if n != 1:
                raise SystemExit(f"{arm}: anchor occurs {n} times: {old[:70]!r}")
            txt = txt.replace(old, new)
        d = out_dir / arm
        d.mkdir(parents=True, exist_ok=True)
        (d / "nr_ebar_room.c").write_text(txt)
        diff = "".join(difflib.unified_diff(base.splitlines(True), txt.splitlines(True),
                                            "a/nr_ebar_room.c", "b/nr_ebar_room.c"))
        meta[arm] = {"change": what, "diff": diff}
    (out_dir / "arms_room.json").write_text(json.dumps(meta, indent=1))
    print(" ".join(meta))


if __name__ == "__main__":
    main()
