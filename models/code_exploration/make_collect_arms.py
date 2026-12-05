#!/usr/bin/env python3
"""Removal arms of the account core's collection clause and of the re-arm's admission check: copies of
nr_ebar_deadline.c, each edited in one place.

Usage: python3 make_collect_arms.py SRC_DIR OUT_DIR
  SRC_DIR holds nr_ebar_deadline.c as build.sh copies it from the patched tree.  Writes
  OUT_DIR/<arm>/nr_ebar_deadline.c and OUT_DIR/arms_collect.json.
The arm COLtest is not an edit: it is the core compiled with -DEBAR_PARTB_TEST_ARMS (the core's own test arm, which
reduces the clause to phase == FAILED)."""
import difflib, json, sys
from pathlib import Path

CLAUSE = """    const bool unauthorized_failed=c->collect_unauthorized_failed && r->phase==DL_FAILED && !r->authorized_set
      && !r->resource_held && !r->resource_released && !r->security_confirmed;"""


def clause(**drop):
    conds = ["c->collect_unauthorized_failed", "r->phase==DL_FAILED", "!r->authorized_set", "!r->resource_held",
             "!r->resource_released", "!r->security_confirmed"]
    keep = [x for x in conds if x not in drop.values()]
    return "    const bool unauthorized_failed=" + " && ".join(keep) + "; /* arm */"


ARMS = {
    "COLauth": ("collection clause without `!authorized_set` (an authorized FAILED record that holds nothing is "
                "collected)", [(CLAUSE, clause(a="!r->authorized_set"))]),
    "COLheld": ("collection clause without `!resource_held` (a FAILED record that still holds is collected)",
                [(CLAUSE, clause(a="!r->resource_held"))]),
    "COLrel": ("collection clause without `!resource_released`", [(CLAUSE, clause(a="!r->resource_released"))]),
    "COLconf": ("collection clause without `!security_confirmed`", [(CLAUSE, clause(a="!r->security_confirmed"))]),
    "REARMnoadm": ("re-arm: ebar_dl_rollback_opportunity without its joint feasibility check (the kept start "
                   "re-armed without admission)", [("  rc=rollback_check(c,r);if(rc!=DL_OK)return rc;",
                                                    "  (void)rollback_check; /* arm: no admission check at the re-arm */")]),
}


def main():
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    base = (src_dir / "nr_ebar_deadline.c").read_text()
    meta = {"COLtest": {"change": "core compiled with -DEBAR_PARTB_TEST_ARMS: the clause reduced to phase == FAILED",
                        "diff": ""}}
    for arm, (what, edits) in ARMS.items():
        txt = base
        for old, new in edits:
            n = txt.count(old)
            if n != 1:
                raise SystemExit(f"{arm}: anchor occurs {n} times: {old[:70]!r}")
            txt = txt.replace(old, new)
        d = out_dir / arm
        d.mkdir(parents=True, exist_ok=True)
        (d / "nr_ebar_deadline.c").write_text(txt)
        diff = "".join(difflib.unified_diff(base.splitlines(True), txt.splitlines(True),
                                            "a/nr_ebar_deadline.c", "b/nr_ebar_deadline.c"))
        meta[arm] = {"change": what, "diff": diff}
    (out_dir / "arms_collect.json").write_text(json.dumps(meta, indent=1))
    print(" ".join(meta))


if __name__ == "__main__":
    main()
