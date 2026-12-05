# Writes the must-fail control ctrl_<name>_no_pair_check.ocv of each model keysec_<name>.ocv that has
# refused preparations (oracle Oprep): the control is the model without the pair test of the refresh
# oracle, so the adversary may ask Oprep for the pair (PCI, ARFCN) of the key that is sent. The leading
# comment of the model is replaced by a short header; the code is otherwise unchanged.
#   python3 gen_no_pair_check.py [SRC_DIR [OUT_DIR]]
# SRC_DIR holds the models and defaults to the directory of this script; OUT_DIR receives the controls
# and defaults to SRC_DIR.
import pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
OUT = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else SRC

# The pair test: "find up <= Np suchthat defined(pci_P[up], arfcn_P[up]) && ... then yield else"
PAIR_TEST = re.compile(r"^\s*find up\d? <= Np suchthat defined\(pci_P\d?\[up\d?\], arfcn_P\d?\[up\d?\]\).*"
                       r"then yield else.*\n", re.M)

HEADER = """(* Must-fail control for %s.ocv: identical except that the refresh oracle does not compare its
   pair (PCI, ARFCN) with the pairs of earlier Oprep calls, so the adversary can obtain through Oprep
   the key for the cell parameters of the key that is sent.
   Expected: CryptoVerif cannot prove the secrecy queries. *)
"""


def drop_leading_comments(t):
    """Remove the comment blocks at the top of the file (comments nest in CryptoVerif)."""
    while True:
        s = t.lstrip()
        if not s.startswith("(*"):
            return s
        i, depth = 0, 0
        while True:
            if s.startswith("(*", i):
                depth += 1; i += 2
            elif s.startswith("*)", i):
                depth -= 1; i += 2
                if depth == 0:
                    break
            else:
                i += 1
        t = s[i:]


n = 0
for p in sorted(SRC.glob("keysec_*.ocv")):
    src = p.read_text(encoding="utf-8")
    if "Oprep" not in src:
        continue
    body, k = PAIR_TEST.subn("", src)
    assert k == (2 if "Orefresh2(" in src else 1), p.name
    name = "ctrl_%s_no_pair_check.ocv" % p.stem[len("keysec_"):]
    (OUT / name).write_text(HEADER % p.stem + "\n" + drop_leading_comments(body), encoding="utf-8", newline="\n")
    n += 1
    print("wrote", name)
print(n, "controls")
