"""Shared set-up of the corridor scenario.

Uses the trace bench of ../traces (schemes, runner, WC-SB) and the account code of ../account_code.  Builds go to
$COORD_BUILD (default /tmp/ebar_corridor_build).
"""
import os, re, shutil, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
SIM = HERE.parent                                        # experiments/simulation
os.environ.setdefault("COORD_BUILD", "/tmp/ebar_corridor_build")
sys.path.insert(0, str(SIM / "traces" / "bench"))
sys.path.insert(0, str(SIM / "traces" / "comparison" / "scripts"))
import schemes as S          # noqa: E402
import run_study as RS       # noqa: E402
import wc_sb_run as WSB      # noqa: E402

H, E = S.H, S.E
ARCH = SIM / "traces" / "comparison" / "data" / "archives"
WCSB_DIR = SIM / "traces" / "comparison" / "data" / "wc_sb"
COMPARISON = SIM / "traces" / "comparison" / "results" / "comparison.json"
RESULTS = HERE / "results"
TEST = [str(s) for s in H.TEST_SEEDS]


def load_archive(rg, which="archives"):
    import gzip, json
    d = {"archives": ARCH, "wc_sb": WCSB_DIR}[which]
    with gzip.open(d / f"{rg}.json.gz", "rt") as f:
        return json.load(f)


def big_account():
    """The account code of ../account_code with EBAR_DL_MAX 32 -> 128 and EBAR_DL_ORD_MAX 8 -> 32, written to the
    build directory; a group of up to 48 UEs holds more open refreshes and bookings than 32 records and 8 bookings."""
    d = H.BUILD / "account_code_big"; d.mkdir(parents=True, exist_ok=True)
    src = SIM / "account_code"
    shutil.copyfile(src / "nr_ebar_deadline.c", d / "nr_ebar_deadline.c")
    h = (src / "nr_ebar_deadline.h").read_text()
    h, n1 = re.subn(r"#define EBAR_DL_MAX 32", "#define EBAR_DL_MAX 128", h)
    h, n2 = re.subn(r"#define EBAR_DL_ORD_MAX 8", "#define EBAR_DL_ORD_MAX 32", h)
    assert n1 == 1 and n2 == 1
    (d / "nr_ebar_deadline.h").write_text(h)
    return d


def build_custom(tag, account_dir=None, D=3100):
    """Bridge = the synthetic executor's bridge.c + the MR, MR-flex and candidate-due additions, with reopening after
    release (as every result of ../traces), latest authorization now + D - 500 and deadline now + D (as schemes.build),
    compiled against the account code in `account_dir` (default ../account_code).  Output in $COORD_BUILD/<tag>/."""
    account_dir = Path(account_dir) if account_dir else SIM / "account_code"
    b = H.BUILD / tag; b.mkdir(parents=True, exist_ok=True)
    for f in ("nr_ebar_deadline.c", "nr_ebar_deadline.h"):
        shutil.copyfile(account_dir / f, b / f)
    for f in ("nr_ebar_room.c", "nr_ebar_room.h"):           # re-planning of reservations, beside the account code
        if (SIM / "account_code" / f).exists():
            shutil.copyfile(SIM / "account_code" / f, b / f)
    src = (H.EXEC / "bridge.c").read_text() + (H.MRS / "bridge_mr_additions.c").read_text() + \
        (H.MRF / "bridge_mrflex_additions.c").read_text() + (H.HERE / "bridge_coord_additions.c").read_text()
    iso = "m->c.isolate_task_failure=true;"
    src = src.replace(iso, iso + "\n  m->c.resume_after_release=true;")
    assert src.count("m->c.resume_after_release=true;") == 2
    if D != 3100:
        src, n1 = re.subn(r"now\s*\+\s*2600", f"now+{D - 500}", src)
        src, n2 = re.subn(r"now\s*\+\s*3100", f"now+{D}", src)
        assert n1 == 2 and n2 == 2, (n1, n2)
    (b / "bridge.c").write_text(src)
    so = b / f"bridge_D{D}.so"
    q = subprocess.run(["gcc", "-std=c11", "-O2", "-shared", "-fPIC", "-I", str(b), str(b / "bridge.c"),
                        str(b / "nr_ebar_deadline.c"), "-o", str(so)], text=True, capture_output=True)
    assert not q.returncode, q.stderr
    return str(so)


def comparable(m):
    return {k: v for k, v in m.items() if k != "viol"}
