#!/usr/bin/env python3
"""IPsec guard of one run, on the docker host (docker CLI only). SA parameters and the result fields: ../SCENARIOS.md.

usage: ipsec_guard.py TAG OUTDIR

run_one.sh starts it before the driver and stops it with the file OUTDIR/STOP (or SIGTERM) after the driver.

  * On each start of an endpoint container (docker events) it starts a helper container in the endpoint's network
    namespace (EBAR_IPSEC_IMAGE, default nicolaka/netshoot:v0.14; NET_ADMIN) and installs there two ESP transport-mode
    SAs and two policies (selector proto 132) for every SCTP pair of the endpoint.
  * It writes the endpoint's ready file only when the endpoint's SAs are in place, the capture is listening, and the
    peers it connects to (AMF for N2, target CU-CP for Xn, its CU-CP for E1 and F1) have theirs. The AMF only answers
    and is not gated. A restarted endpoint (e.g. the DU of RESET) gets fresh SAs, replaced at its peers too.
  * Each CU-CP's helper runs tcpdump -i eth0 'ip proto 132 or ip proto 50'. Every pair has a CU-CP at one end and the
    CU-CP is released before its peers, so the capture sees every SCTP packet; only its summary is kept.
  * At the end, the ESP counters (ip -s xfrm state, key lines dropped inside the helper), /proc/net/xfrm_stat, the
    capture summary and the result go to OUTDIR/ipsec.json. The helpers keep the namespaces alive after the
    driver's teardown, so the counters can still be read.

Keys are random per run, pair and direction, exist only in this process and reach `ip -batch -` on stdin; long hex
strings are removed from ip's error text.
"""
import json
import os
import queue
import re
import secrets
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

IMG = os.environ.get("EBAR_IPSEC_IMAGE", "nicolaka/netshoot:v0.14")
NET = "ebarxn-live-net"
PFX = "ebarp-"
READY = "/tmp/ebar_ipsec_ready"
REPLAY_WINDOW = 64
AEAD = "rfc4106(gcm(aes))"
ICV_BITS = 128

IP = {
    "ebarxn-amf": "192.168.75.132",
    "ebarxn-target-cucp": "192.168.75.180", "ebarxn-target-cuup": "192.168.75.181",
    "ebarxn-target-du": "192.168.75.182", "ebarxn-target-du2": "192.168.75.183", "ebarxn-target-du3": "192.168.75.184",
    "ebarxn-source-cucp": "192.168.75.150", "ebarxn-source-cuup": "192.168.75.151", "ebarxn-source-du": "192.168.75.171",
}
# (interface, a, b): a is the responder side where it matters for release (see DEPS)
PAIRS = [
    ("N2", "ebarxn-target-cucp", "ebarxn-amf"),
    ("N2", "ebarxn-source-cucp", "ebarxn-amf"),
    ("Xn", "ebarxn-source-cucp", "ebarxn-target-cucp"),
    ("E1", "ebarxn-target-cucp", "ebarxn-target-cuup"),
    ("E1", "ebarxn-source-cucp", "ebarxn-source-cuup"),
    ("F1-C", "ebarxn-target-cucp", "ebarxn-target-du"),
    ("F1-C", "ebarxn-target-cucp", "ebarxn-target-du2"),
    ("F1-C", "ebarxn-target-cucp", "ebarxn-target-du3"),
    ("F1-C", "ebarxn-source-cucp", "ebarxn-source-du"),
]
# gated endpoint -> the peers it initiates SCTP associations towards (they must be protected before it runs)
DEPS = {
    "ebarxn-target-cucp": ["ebarxn-amf"],
    "ebarxn-source-cucp": ["ebarxn-amf", "ebarxn-target-cucp"],
    "ebarxn-target-cuup": ["ebarxn-target-cucp"],
    "ebarxn-source-cuup": ["ebarxn-source-cucp"],
    "ebarxn-target-du": ["ebarxn-target-cucp"],
    "ebarxn-target-du2": ["ebarxn-target-cucp"],
    "ebarxn-target-du3": ["ebarxn-target-cucp"],
    "ebarxn-source-du": ["ebarxn-source-cucp"],
}
CAPTURE_NS = ("ebarxn-target-cucp", "ebarxn-source-cucp")
# a kill of any of these is the driver's teardown (only the target DU is killed inside a run, in RESET): stop the
# captures while their interfaces still exist, so that tcpdump reports its statistics.  The capture's stop time and
# what stopped it are in the events; the summary records whether it ran until the teardown.
CAPTURE_STOPPERS = tuple(c for c in IP if c != "ebarxn-target-du")
# the target CU-UP's kill is not taken as the teardown either; the teardown kills it together with the others, and
# their kill stops the captures.
CAPTURE_STOPPERS = tuple(c for c in CAPTURE_STOPPERS if c != "ebarxn-target-cuup")

HEX = re.compile(r"0x[0-9a-fA-F]{12,}|[0-9a-fA-F]{24,}")
T0 = time.monotonic()


def ms():
    return round((time.monotonic() - T0) * 1000, 1)


def red(s):
    return HEX.sub("<redacted>", s or "")[-400:]


def run(argv, inp=None, timeout=60):
    try:
        q = subprocess.run(argv, input=inp, text=True, capture_output=True, timeout=timeout)
        return q.returncode, q.stdout, q.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


class Pair:
    def __init__(self, idx, iface, a, b):
        self.idx, self.iface, self.a, self.b = idx, iface, a, b
        self.reqid = 100 + idx
        self.gen = 0
        self.sa = None                     # {'ab': {'spi', 'key'}, 'ba': {...}}; keys never leave this object
        self.history = []                  # [{'gen', 'spi_ab', 'spi_ba'}]

    @property
    def name(self):
        return f"{self.iface} {self.a[7:]}<->{self.b[7:]}"

    def other(self, c):
        return self.b if c == self.a else self.a


class Guard:
    def __init__(self, tag, outdir):
        self.tag, self.out = tag, Path(outdir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.pairs = [Pair(i, *p) for i, p in enumerate(PAIRS)]
        self.spis = set()
        self.events = []
        self.errors = []
        self.helpers = []                  # {'container', 'helper', 'netns', 'gen', 'start_ms', ...}
        self.cur = {}                      # container -> current helper record (configured namespace)
        self.installed = {}                # (container, pair idx) -> generation installed in its current namespace
        self.running = {}                  # container -> bool
        self.released = {}                 # container -> netns id released
        self.cap_started = False
        self.cap_ready_ms = None
        self.cap_stopped_ms = None
        self.first_release_ms = None
        self.q = queue.Queue()
        self.stop = False

    # ------------------------------------------------------------------ bookkeeping
    def log(self, ev, **kw):
        rec = {"ms": ms(), "event": ev, **kw}
        self.events.append(rec)
        print(json.dumps(rec), flush=True)

    def err(self, what, detail=""):
        self.errors.append({"ms": ms(), "what": what, "detail": red(detail)})
        print(json.dumps({"ms": ms(), "error": what, "detail": red(detail)}), flush=True)

    def new_spi(self):
        while True:
            s = 0x1000 + secrets.randbelow(0x7FFFF000)
            if s not in self.spis:
                self.spis.add(s)
                return s

    def new_material(self, p):
        p.gen += 1
        p.sa = {d: {"spi": self.new_spi(), "key": "0x" + secrets.token_hex(20)} for d in ("ab", "ba")}
        p.history.append({"gen": p.gen, "spi_ab": f"0x{p.sa['ab']['spi']:08x}", "spi_ba": f"0x{p.sa['ba']['spi']:08x}"})

    def pairs_of(self, c):
        return [p for p in self.pairs if c in (p.a, p.b)]

    # ------------------------------------------------------------------ ip -batch text (contains keys: stdin only)
    @staticmethod
    def _dirs(p):
        A, B = IP[p.a], IP[p.b]
        return (("ab", A, B), ("ba", B, A))

    def state_add(self, p):
        return [f"xfrm state add src {s} dst {t} proto esp spi 0x{p.sa[d]['spi']:08x} reqid {p.reqid} mode transport "
                f"replay-window {REPLAY_WINDOW} aead {AEAD} {p.sa[d]['key']} {ICV_BITS} sel src {s}/32 dst {t}/32 proto 132"
                for d, s, t in self._dirs(p)]

    @staticmethod
    def state_del(p, old):
        return [f"xfrm state delete src {s} dst {t} proto esp spi 0x{old[d]['spi']:08x}" for d, s, t in Guard._dirs(p)]

    @staticmethod
    def policy_add(p, c):
        me, peer = IP[c], IP[p.other(c)]
        return [f"xfrm policy add src {me}/32 dst {peer}/32 proto 132 dir out tmpl src {me} dst {peer} proto esp reqid {p.reqid} mode transport",
                f"xfrm policy add src {peer}/32 dst {me}/32 proto 132 dir in tmpl src {peer} dst {me} proto esp reqid {p.reqid} mode transport"]

    def batch(self, helper, lines):
        rc, o, e = run(["docker", "exec", "-i", helper, "ip", "-batch", "-"], inp="\n".join(lines) + "\n", timeout=30)
        return rc, red(o + e)

    # ------------------------------------------------------------------ reading a namespace (key lines dropped inside the helper)
    def read_ns(self, helper):
        rc, o, e = run(["docker", "exec", helper, "sh", "-c",
                        "ip -s xfrm state | grep -vE '^[[:space:]]*(aead|enc|auth|comp|auth-trunc) '; echo ===POL; "
                        "ip xfrm policy | grep -c '^src'; echo ===STAT; cat /proc/net/xfrm_stat"], timeout=30)
        if rc != 0:
            return {"error": red(e)}
        st, rest = o.split("===POL", 1)
        pol, stat = rest.split("===STAT", 1)
        sas = []
        cur = None
        lines = st.splitlines()
        for i, ln in enumerate(lines):
            m = re.match(r"^src (\S+) dst (\S+)", ln)
            if m:
                cur = {"src": m.group(1), "dst": m.group(2)}
                sas.append(cur)
                continue
            if cur is None:
                continue
            m = re.search(r"proto esp spi (0x[0-9a-f]+)\(\d+\) reqid (\d+)\S* mode (\w+)", ln)
            if m:
                cur.update(spi=m.group(1), reqid=int(m.group(2)), mode=m.group(3))
            m = re.search(r"replay_window (\d+)", ln)
            if m:
                cur["replay_window"] = int(m.group(1))
            m = re.search(r"seq 0x([0-9a-f]+), oseq-hi 0x[0-9a-f]+, oseq 0x([0-9a-f]+)", ln)
            if m:
                cur["in_seq"] = int(m.group(1), 16); cur["out_seq"] = int(m.group(2), 16)
            if "lifetime current:" in ln and i + 1 < len(lines):
                m = re.search(r"(\d+)\(bytes\), (\d+)\(packets\)", lines[i + 1])
                if m:
                    cur["bytes"] = int(m.group(1)); cur["packets"] = int(m.group(2))
            m = re.search(r"replay-window \d+ replay (\d+) failed (\d+)", ln)
            if m and "stats" in (lines[i - 1] if i else ""):
                cur["replay_errors"] = int(m.group(1)); cur["integrity_failed"] = int(m.group(2))
            if re.match(r"^\s*sel src", ln):
                cur["selector"] = ln.strip()
        statd = {}
        for ln in stat.splitlines():
            parts = ln.split()
            if len(parts) == 2 and parts[1].isdigit():
                statd[parts[0]] = int(parts[1])
        return {"sas": sas, "policies": int(pol.strip() or 0), "xfrm_stat": statd}

    # ------------------------------------------------------------------ capture
    def start_capture(self, hrec):
        """tcpdump inside the namespace of a CU-CP (its helper); True when it is listening."""
        h = hrec["helper"]
        rc, o, e = run(["docker", "exec", "-d", h, "sh", "-c",
                        "exec tcpdump -n -l -q -B 4096 -s 96 -i eth0 'ip proto 132 or ip proto 50' > /tmp/cap.txt 2> /tmp/cap.err"],
                       timeout=30)
        if rc != 0:
            self.err(f"capture in {hrec['container']} not started", e); return False
        end = time.monotonic() + 20
        while time.monotonic() < end:
            rc, o, e = run(["docker", "exec", h, "cat", "/tmp/cap.err"], timeout=20)
            if "listening on eth0" in o:
                hrec["capture"] = {"listening_ms": ms()}
                self.cap_started = True
                if self.cap_ready_ms is None:
                    self.cap_ready_ms = ms()
                self.log("capture_listening", container=hrec["container"])
                return True
            time.sleep(0.1)
        self.err(f"capture in {hrec['container']} not listening within 20 s"); return False

    def stop_capture(self, why):
        if not self.cap_started or self.cap_stopped_ms is not None:
            return
        for h in self.helpers:
            if "capture" in h and "stopped_ms" not in h["capture"]:
                run(["docker", "exec", h["helper"], "sh", "-c", "pkill -INT tcpdump; sleep 0.5"], timeout=20)
                h["capture"]["stopped_ms"] = ms()
        self.cap_stopped_ms = ms()
        self.cap_stop_why = why
        self.log("capture_stopped", why=why)

    def capture_summary(self):
        points = []
        for h in self.helpers:
            if "capture" not in h:
                continue
            rc, o, e = run(["docker", "exec", h["helper"], "sh", "-c", "cat /tmp/cap.txt; echo ===ERR; cat /tmp/cap.err"], timeout=60)
            p = self.parse_capture(o)
            p.update(container=h["container"], helper_generation=h["gen"], **h["capture"],
                     listening_before_release=(h.get("released_ms") is not None and h["capture"]["listening_ms"] <= h["released_ms"]))
            points.append(p)
        if not points:
            return None
        merged = {"filter": "ip proto 132 or ip proto 50", "where": "eth0 inside the namespace of each CU-CP",
                  "points": points,
                  "listening_before_first_release": all(p["listening_before_release"] for p in points)
                  and len({p["container"] for p in points}) == len(CAPTURE_NS),
                  "packets_captured": sum(p["packets_captured"] or 0 for p in points),
                  "dropped_by_kernel": (None if any(p["dropped_by_kernel"] is None for p in points)
                                        else sum(p["dropped_by_kernel"] for p in points)),
                  "esp_total": sum(p["esp_total"] for p in points),
                  "plain_sctp_total": sum(p["plain_sctp_total"] for p in points),
                  "unclassified_lines": sum(p["unclassified_lines"] for p in points)}
        esp, plain = {}, {}
        for p in points:                    # the Xn pair is seen at both CU-CPs: per direction, the larger count
            for k, n in p["esp_by_direction"].items():
                esp[k] = max(esp.get(k, 0), n)
            for k, n in p["plain_sctp_by_direction"].items():
                plain[k] = max(plain.get(k, 0), n)
        merged["esp_by_direction"] = esp
        merged["plain_sctp_by_direction"] = plain
        return merged

    def parse_capture(self, text):
        esp = {}; plain = {}; other = 0; spis = {}
        ip2c = {v: k for k, v in IP.items()}
        for ln in text.splitlines():
            m = re.search(r" IP (\d+\.\d+\.\d+\.\d+) > (\d+\.\d+\.\d+\.\d+): ESP\(spi=(0x[0-9a-f]+),", ln)
            if m:
                k = (m.group(1), m.group(2)); esp[k] = esp.get(k, 0) + 1
                spis.setdefault(k, set()).add(m.group(3))
                continue
            m = re.search(r" IP (\d+\.\d+\.\d+\.\d+)(?:\.\d+)? > (\d+\.\d+\.\d+\.\d+)(?:\.\d+)?: (sctp|ip-proto-132)", ln)
            if m:
                k = (m.group(1), m.group(2)); plain[k] = plain.get(k, 0) + 1
                continue
            if re.match(r"^\d\d:\d\d:\d\d\.\d+ ", ln):
                other += 1
        g = lambda pat: (int(re.search(pat, text).group(1)) if re.search(pat, text) else None)
        return {
            "packets_captured": g(r"(\d+) packets? captured"), "received_by_filter": g(r"(\d+) packets? received by filter"),
            "dropped_by_kernel": g(r"(\d+) packets? dropped by kernel"),
            "esp_total": sum(esp.values()), "plain_sctp_total": sum(plain.values()), "unclassified_lines": other,
            "esp_by_direction": {f"{a}>{b}": n for (a, b), n in sorted(esp.items())},
            "esp_spis_by_direction": {f"{a}>{b}": sorted(s) for (a, b), s in sorted(spis.items())},
            "plain_sctp_by_direction": {f"{a}>{b} ({ip2c.get(a, '?')[7:]}>{ip2c.get(b, '?')[7:]})": n for (a, b), n in sorted(plain.items())},
        }

    # ------------------------------------------------------------------ endpoint start
    def on_start(self, c):
        self.running[c] = True
        t_start = ms()
        gen = sum(1 for h in self.helpers if h["container"] == c) + 1
        helper = f"{PFX}h-{c[7:]}-{gen}"
        run(["docker", "rm", "-f", helper], timeout=30)
        rc, o, e = run(["docker", "run", "-d", "--name", helper, "--network", f"container:{c}", "--cap-add", "NET_ADMIN",
                        "--cap-add", "NET_RAW", IMG, "sleep", "infinity"], timeout=60)
        if rc != 0:
            self.err(f"helper for {c} not started", e); return
        rc, ns, e = run(["docker", "exec", helper, "readlink", "/proc/self/ns/net"], timeout=20)
        ns = ns.strip()
        hrec = {"container": c, "helper": helper, "netns": ns, "gen": gen, "start_ms": t_start}
        self.helpers.append(hrec)
        if c in DEPS:
            rc, nsc, e = run(["docker", "exec", c, "readlink", "/proc/self/ns/net"], timeout=20)
            if nsc.strip() != ns or not ns:
                self.err(f"helper of {c} is not in its namespace", f"{ns} vs {nsc.strip()}"); return
        if c in CAPTURE_NS and not self.start_capture(hrec):
            return                             # not configured: neither it nor any of its peers is released
        restart = c in self.cur
        mine, peers = [], {}
        for p in self.pairs_of(c):
            if p.sa is None:
                self.new_material(p)
            elif restart:
                old = {d: dict(v) for d, v in p.sa.items()}
                self.new_material(p)
                peer = p.other(c)
                if peer in self.cur and self.running.get(peer):
                    peers.setdefault(peer, {"lines": [], "pairs": []})
                    peers[peer]["lines"] += self.state_del(p, old) + self.state_add(p)
                    peers[peer]["pairs"].append(p)
            mine += self.state_add(p) + self.policy_add(p, c)
        rc, msg = self.batch(helper, mine)
        if rc != 0:
            self.err(f"SA install in {c} failed", msg); return
        rc, cnt, e = run(["docker", "exec", helper, "sh", "-c", "echo $(ip xfrm state | grep -c '^src') $(ip xfrm policy | grep -c '^src')"], timeout=20)
        want = 2 * len(self.pairs_of(c))
        if cnt.split() != [str(want), str(want)]:
            self.err(f"SA count in {c} not as installed", f"{cnt.strip()} want {want} {want}"); return
        for peer, u in peers.items():          # restart: replace the peer's states of these pairs (counters first)
            ph = self.cur[peer]
            ph.setdefault("before_rekey", []).append({"ms": ms(), "read": self.read_ns(ph["helper"])})
            rc, msg = self.batch(ph["helper"], u["lines"])
            if rc != 0:
                self.err(f"rekey of {peer} failed", msg); continue
            for p in u["pairs"]:
                self.installed[(peer, p.idx)] = p.gen
            self.log("peer_rekeyed", container=peer, pairs=[p.name for p in u["pairs"]])
        self.cur[c] = hrec
        for p in self.pairs_of(c):
            self.installed[(c, p.idx)] = p.gen
        hrec["sa_installed_ms"] = ms()
        self.log("sa_installed", container=c, helper=helper, netns=ns, pairs=len(self.pairs_of(c)), restart=restart,
                 ms_after_start=round(ms() - t_start, 1))

    def try_release(self):
        for c, deps in DEPS.items():
            h = self.cur.get(c)
            if not h or not self.running.get(c) or self.released.get(c) == h["netns"]:
                continue
            ok = True
            for d in deps:
                p = next(p for p in self.pairs_of(c) if p.other(c) == d)
                if d not in self.cur or not self.running.get(d) or self.installed.get((d, p.idx)) != p.gen \
                        or self.installed.get((c, p.idx)) != p.gen:
                    ok = False
                    break
            if not ok:
                continue
            rc, o, e = run(["docker", "exec", "-i", c, "sh", "-c", f"cat > {READY}.tmp && mv {READY}.tmp {READY}"],
                           inp=h["netns"], timeout=20)
            if rc != 0:
                self.err(f"release of {c} failed", e); continue
            self.released[c] = h["netns"]
            h["released_ms"] = ms()
            if self.first_release_ms is None:
                self.first_release_ms = h["released_ms"]
            self.log("released", container=c, netns=h["netns"], ms_after_start=round(ms() - h["start_ms"], 1))

    # ------------------------------------------------------------------ events
    def reader(self, proc):
        for ln in proc.stdout:
            try:
                self.q.put(json.loads(ln))
            except Exception:
                pass

    def loop(self):
        proc = subprocess.Popen(["docker", "events", "--format", "{{json .}}", "--filter", "type=container",
                                 "--filter", "type=network"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        threading.Thread(target=self.reader, args=(proc,), daemon=True).start()
        time.sleep(0.7)
        (self.out / "READY").write_text("ready\n")
        self.log("guard_ready", image=IMG)
        stopfile = self.out / "STOP"
        while not self.stop and not stopfile.exists():
            try:
                ev = self.q.get(timeout=0.2)
            except queue.Empty:
                self.try_release()
                continue
            typ = ev.get("Type"); act = ev.get("Action") or ev.get("status") or ""
            name = ((ev.get("Actor") or {}).get("Attributes") or {}).get("name", "")
            if typ == "network" and name == NET:
                if act == "create":
                    self.log("network_create")
                elif act == "destroy":
                    self.stop_capture("network destroyed")
            elif typ == "container" and name in IP:
                if act == "start":
                    self.log("start", container=name); self.on_start(name)
                elif act in ("die", "kill"):
                    if act == "die":
                        self.running[name] = False
                    self.log(act, container=name)
                    # teardown (compose kill) sends kill events; DUs also exit on their own in RESET when UE1 (their
                    # RFsim server) is restarted, so a DU's die is not the end of the run.  A CU-CP's die ends its capture.
                    if (act == "kill" and name in CAPTURE_STOPPERS) or (act == "die" and name in CAPTURE_NS):
                        self.stop_capture(f"{act} {name}")
            self.try_release()
        try:
            proc.terminate()
        except Exception:
            pass

    # ------------------------------------------------------------------ end of the run
    def finish(self):
        self.stop_capture("end of run")
        cap = self.capture_summary() if self.cap_started else None
        ns_rec = []
        reads = {}
        for h in self.helpers:
            r = self.read_ns(h["helper"])
            reads[h["helper"]] = r
            ns_rec.append({"container": h["container"], "helper_generation": h["gen"], "netns": h["netns"],
                           "start_ms": h["start_ms"], "sa_installed_ms": h.get("sa_installed_ms"),
                           "released_ms": h.get("released_ms"),
                           "gated": h["container"] in DEPS,
                           "policies": r.get("policies"), "states": len(r.get("sas", [])),
                           "xfrm_stat_nonzero": {k: v for k, v in (r.get("xfrm_stat") or {}).items() if v},
                           "xfrm_stat_selected": {k: (r.get("xfrm_stat") or {}).get(k) for k in
                                                  ("XfrmInNoStates", "XfrmInStateSeqError", "XfrmInStateProtoError", "XfrmInTmplMismatch",
                                                   "XfrmInNoPols", "XfrmInPolBlock", "XfrmOutNoStates", "XfrmOutPolBlock", "XfrmOutError")},
                           "rekey_reads": len(h.get("before_rekey", [])), "read_error": r.get("error")})
        # ESP counters per pair, generation and direction: sender's outbound SA and receiver's inbound SA
        def sa_in(container, spi, extra=()):
            out = []
            for h in self.helpers:
                if h["container"] != container:
                    continue
                for r in [reads.get(h["helper"], {})] + [x["read"] for x in h.get("before_rekey", [])]:
                    out += [s for s in r.get("sas", []) if s.get("spi") == spi]
            return out
        pairs = []
        reasons = []
        for p in self.pairs:
            gens = []
            for hist in p.history:
                g = {"gen": hist["gen"]}
                for d, s, t, sc, rc_ in (("ab", p.a, p.b, p.a, p.b), ("ba", p.b, p.a, p.b, p.a)):
                    spi = hist["spi_" + d]
                    snd = sa_in(sc, spi); rcv = sa_in(rc_, spi)
                    g[f"{sc[7:]}->{rc_[7:]}"] = {
                        "spi": spi,
                        "sender_out_packets": max([x.get("packets", 0) for x in snd], default=None),
                        "receiver_in_packets": max([x.get("packets", 0) for x in rcv], default=None),
                        "replay_window": sorted({x.get("replay_window") for x in snd + rcv}),
                        "replay_errors": max([x.get("replay_errors", 0) for x in rcv], default=None),
                        "integrity_failed": max([x.get("integrity_failed", 0) for x in rcv], default=None)}
                gens.append(g)
            both_up = all(any(h["container"] == x and h.get("released_ms") is not None or (h["container"] == x and x not in DEPS)
                              for h in self.helpers) for x in (p.a, p.b))
            capd = {}
            if cap:
                A, B = IP[p.a], IP[p.b]
                capd = {"esp_" + p.a[7:] + "->" + p.b[7:]: cap["esp_by_direction"].get(f"{A}>{B}", 0),
                        "esp_" + p.b[7:] + "->" + p.a[7:]: cap["esp_by_direction"].get(f"{B}>{A}", 0),
                        "plain_sctp": sum(n for k, n in cap["plain_sctp_by_direction"].items()
                                          if k.startswith(f"{A}>{B} ") or k.startswith(f"{B}>{A} "))}
            rec = {"pair": p.name, "interface": p.iface, "a": [p.a, IP[p.a]], "b": [p.b, IP[p.b]], "both_ends_up": both_up,
                   "generations": gens, "capture": capd}
            if both_up:
                last = gens[-1] if gens else {}
                for k, v in last.items():
                    if k == "gen":
                        continue
                    if not v.get("receiver_in_packets"):
                        reasons.append(f"{p.name}: no ESP packet received on {k} (gen {last['gen']})")
                    if v.get("replay_window") != [REPLAY_WINDOW]:
                        reasons.append(f"{p.name}: replay window {v.get('replay_window')} on {k}")
            pairs.append(rec)
        never = [c for c in DEPS if any(h["container"] == c for h in self.helpers) and
                 not any(h["container"] == c and h.get("released_ms") is not None for h in self.helpers)]
        if never:
            reasons.append("started but never released: " + ", ".join(never))
        if self.errors:
            reasons.append(f"{len(self.errors)} guard error(s)")
        if cap is None:
            reasons.append("no capture")
        else:
            if not cap["listening_before_first_release"]:
                reasons.append("capture not listening before the first release")
            cap["stopped_by"] = getattr(self, "cap_stop_why", None)
            if not str(cap["stopped_by"]).startswith("kill "):
                reasons.append(f"capture stopped by '{cap['stopped_by']}', not by the teardown")
            if cap["dropped_by_kernel"] is None:
                reasons.append("capture statistics missing")
            elif cap["dropped_by_kernel"] > 0:
                reasons.append(f"capture dropped {cap['dropped_by_kernel']} packets")
        if cap and cap["plain_sctp_total"] > 0:
            verdict = "LEAK"
            reasons.insert(0, f"{cap['plain_sctp_total']} plain SCTP packet(s) seen at the CU-CPs")
        elif reasons:
            verdict = "UNVERIFIED"
        else:
            verdict = "PROTECTED"
        doc = {
            "tag": self.tag, "verdict": verdict, "verdict_reasons": reasons,
            "pairs_both_ends_up": sum(1 for r in pairs if r["both_ends_up"]), "pairs_total": len(pairs),
            "transform": {"protocol": "ESP", "mode": "transport", "aead": AEAD, "key_bits": 128, "salt_bits": 32,
                          "icv_bits": ICV_BITS, "replay_window_requested": REPLAY_WINDOW,
                          "selector": "proto 132 (SCTP) between the two addresses of each pair, policies dir out and dir in, level required",
                          "keys": "random per run, per pair and per direction (python secrets), in memory only, passed to ip -batch on stdin"},
            "helper_image": IMG,
            "esp_packets": {r["pair"]: {k: v.get("receiver_in_packets") for k, v in (r["generations"][-1] if r["generations"] else {}).items() if k != "gen"}
                            for r in pairs},
            "pairs": pairs, "namespaces": ns_rec, "capture": cap,
            "first_release_ms": self.first_release_ms, "events": self.events, "errors": self.errors,
        }
        tmp = self.out / "ipsec.json.tmp"
        tmp.write_text(json.dumps(doc, indent=1) + "\n")
        tmp.replace(self.out / "ipsec.json")
        for h in self.helpers:
            run(["docker", "rm", "-f", h["helper"]], timeout=60)
        (self.out / "DONE").write_text(verdict + "\n")
        print(json.dumps({"ms": ms(), "verdict": verdict, "reasons": reasons}), flush=True)


def main():
    tag, outdir = sys.argv[1], sys.argv[2]
    g = Guard(tag, outdir)

    def term(*_):
        g.stop = True
    signal.signal(signal.SIGTERM, term)
    try:
        g.loop()
    except Exception as ex:                  # noqa: BLE001
        g.err("guard loop failed", str(ex))
    g.finish()


if __name__ == "__main__":
    main()
