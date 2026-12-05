"""Write the account code and adapter that the benchmark compiles, from the tree in EBAR_OAI.

Every variant name the benchmark asks for is served by the unchanged files of the tree.
Usage: oai_core.py materialize <name> <dest_dir> | check
"""
import filecmp
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

NR = 'openair2/RRC/NR/'
FINAL = Path(__file__).resolve().parents[3] / 'src' / 'oai' / 'tree'
CORE = [NR + 'nr_ebar_deadline.c', NR + 'nr_ebar_deadline.h']
ADAPTER = [NR + 'nr_ebar_deadline_oai.c', NR + 'nr_ebar_deadline_oai.h']
REQUESTED_FILES = {'core': CORE, 'core_and_adapter': CORE + ADAPTER}


def oai_src():
    p = Path(os.environ.get('EBAR_OAI', str(FINAL))).resolve()
    if not (p / NR / 'nr_ebar_deadline.c').is_file():
        sys.exit(f'EBAR_OAI_SRC={p} does not contain {NR}nr_ebar_deadline.c')
    return p



def materialize(name, dest, extra=(), flat=True):
    if name not in REQUESTED_FILES:
        sys.exit(f'unknown variant {name}')
    src = oai_src()
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)

    def out_path(rel):
        return dest / (Path(rel).name if flat else rel[len(NR):])

    info = dict(variant='evaluated sources', requested_variant=name, oai_src=str(src), files={})
    for rel in REQUESTED_FILES[name]:
        out_path(rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, out_path(rel))
        info['files'][rel] = 'evaluated sources'
    for e in extra:
        rel = NR + e
        out_path(rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / rel, out_path(rel))
        info['files'][rel] = 'unchanged'
    (dest / 'VARIANT.json').write_text(json.dumps(info, indent=2) + '\n')
    return dest


def main(argv):
    if len(argv) == 3 and argv[0] == 'materialize':
        print(materialize(argv[1], argv[2]))
    elif argv == ['check']:
        with tempfile.TemporaryDirectory() as t:
            for name in ['core', 'core_and_adapter']:
                materialize(name, Path(t) / name)
                print(f'{name}: ok')
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
