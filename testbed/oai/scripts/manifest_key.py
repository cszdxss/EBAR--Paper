#!/usr/bin/env python3
"""Identity of a planned run (scenario, label and driver options), used by the campaign script to skip runs already made.

    manifest_key.py status MANIFEST SCENARIO LABEL [OPTIONS]    prints the status of the latest matching entry;
                                                                 exit code 1 when there is none
    manifest_key.py check PLAN [PLAN ...]                        exit code 1 when two lines of the plans have one identity
"""
import json
import sys


def norm(options):
    return " ".join(str(options or "").split())


def key(scenario, label, options=""):
    return (scenario, label, norm(options))


def entries(path):
    out = []
    try:
        with open(path, encoding="utf-8") as fh:
            for x in fh:
                if x.strip():
                    out.append(json.loads(x))
    except FileNotFoundError:
        pass
    return out


def plan_lines(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for n, x in enumerate(fh, 1):
            if x.strip():
                f = x.rstrip("\n").split("\t")
                out.append((n, f[0], f[1], norm(f[2] if len(f) > 2 else "")))
    return out


if __name__ == "__main__":
    if sys.argv[1] == "status":
        man, scen, label = sys.argv[2:5]
        k = key(scen, label, sys.argv[5] if len(sys.argv) > 5 else "")
        hit = [m for m in entries(man) if key(m.get("scenario"), m.get("label"), m.get("options")) == k]
        if not hit:
            sys.exit(1)
        print(hit[-1].get("status"))
    elif sys.argv[1] == "check":
        seen = {}; bad = 0
        for p in sys.argv[2:]:
            for n, s, l, o in plan_lines(p):
                if (s, l, o) in seen:
                    print(f"same identity twice: {p}:{n} and {seen[(s, l, o)]}: {s} {l} {o}"); bad = 1
                seen[(s, l, o)] = f"{p}:{n}"
        print(len(seen), "identities"); sys.exit(bad)
