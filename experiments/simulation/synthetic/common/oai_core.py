"""Write the account code that a simulation compiles.

The simulations compile the account code of the evaluated build (nr_ebar_deadline.c/.h), kept with
its comments removed in ../../account_code/.  Each build copies the two files into its own build
directory, so that a build can change the copy (certificates/ sets the table sizes) without touching
../../account_code/.

Usage:
  python3 oai_core.py materialize <dest_dir>
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ACCOUNT = HERE.parents[1] / 'account_code'
FILES = ('nr_ebar_deadline.c', 'nr_ebar_deadline.h')
ROOM = ('nr_ebar_room.c', 'nr_ebar_room.h')     # re-planning of reservations, beside the account code


def materialize(dest):
    """Copy the two files of the account code, and nr_ebar_room.c/.h if present, to dest."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        shutil.copyfile(ACCOUNT / f, dest / f)
    copy_room(ACCOUNT, dest)
    return dest


def copy_room(src, dest):
    """nr_ebar_room.c/.h go with every copy of the account code (the bridge compiles them in when they are there)."""
    for f in ROOM:
        if (Path(src) / f).exists():
            shutil.copyfile(Path(src) / f, Path(dest) / f)


def main(argv):
    if len(argv) == 2 and argv[0] == 'materialize':
        print(materialize(argv[1]))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
