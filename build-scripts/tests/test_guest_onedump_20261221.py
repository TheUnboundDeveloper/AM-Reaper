#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The guest watcher reads one table dump per family and says exactly what the fourteen separate calls said.

WHY THIS EXISTS. Review 2026-12-20 C-P7 (plan T2 EB7, REAPER-GUEST-ONEDUMP): rg_live / rg_state (the watcher's tick,
every 5 min on a router with a guest network, and heal.sh / apply.sh) asked iptables fourteen times - three `-S <chain>`
and three `-C` per family, two nat calls - each a load of the whole table. They now read one `-S` per family and one nat
`-S`, and rg_jumps one `-S` per family for its eight `-C`. The checksum they print is recorded by apply.sh and compared
by the watcher, so the text must be the SAME as before, byte for byte, or every tick would read a drift.

WHAT IT DOES. Prints the three macros from rc/reaper_hook.h through the compiler and runs them, next to the old text
kept here as the reference, against a stand-in iptables that holds realistic tables - decoys included: a chain whose
name starts like a guest chain, jumps with an interface match, rules in other chains naming the guest chains, a
missing family, the nat redirect with and without its jump. Under sh and busybox ash. Same output in every case, and
the call count falls from fourteen to three.
Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC).
"""
import json, os, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_hook.h")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# the readers as they stood before 2026-12-21, expanded - the reference
OLD = r'''rg_live() { for T in iptables ip6tables; do $T -S REAPER_GUI 2>/dev/null; $T -S REAPER_GUF 2>/dev/null; $T -S REAPER_GUA 2>/dev/null
    $T -C REAPER_HOOK -j REAPER_GUI 2>/dev/null && echo "$T in"; $T -C REAPER_HOOK_F -j REAPER_GUF 2>/dev/null && echo "$T fwd"
    $T -C REAPER_HOOK_F -j REAPER_GUA 2>/dev/null && echo "$T acc"
  done | md5sum | cut -d' ' -f1; }
rg_state() { _gx=REAPER_GU; _gx=${_gx}N; { rg_live; iptables -t nat -S $_gx 2>/dev/null; iptables -t nat -C PREROUTING -j $_gx 2>/dev/null && echo nat; } | md5sum | cut -d' ' -f1; }
rg_jumps() { _rj=0; for _rjT in iptables ip6tables; do for _rjp in 'INPUT REAPER_HOOK' 'FORWARD REAPER_HOOK_F' 'REAPER_HOOK REAPER_GUI' 'REAPER_HOOK_F REAPER_GUF'; do $_rjT -C ${_rjp% *} -j ${_rjp#* } 2>/dev/null || _rj=$((_rj+1)); done; done; echo $_rj; }
'''
# rg_live without its checksum, to compare the text itself
PLAIN = lambda fns: fns.replace(" | md5sum | cut -d' ' -f1; }\nrg_state()", "; }\nrg_state()", 1)

FAKE = r'''#!%s
import json, os, sys
me = os.path.basename(sys.argv[0]); a = sys.argv[1:]
fam = "6" if me.startswith("ip6") else "4"
open(os.environ["CALLS"], "a").write(me + " " + " ".join(a) + "\n")
try: st = json.load(open(os.environ["TABLES"]))
except Exception: st = {}
if fam not in st: sys.exit(3)          # this family's tool is not there
t = "filter"
if a[:2] == ["-t", "nat"]: t, a = "nat", a[2:]
tab = st[fam].get(t, {})
BUILTIN = {"filter": ["INPUT", "FORWARD", "OUTPUT"], "nat": ["PREROUTING", "INPUT", "OUTPUT", "POSTROUTING"]}[t]
def head(c): return "-P %%s ACCEPT" %% c if c in BUILTIN else "-N " + c
if a == ["-S"]:
    for c in BUILTIN: print(head(c))
    for c in tab:
        if c not in BUILTIN: print(head(c))
    for c in BUILTIN + [c for c in tab if c not in BUILTIN]:
        for r in tab.get(c, []): print("-A %%s %%s" %% (c, r))
    sys.exit(0)
if len(a) == 2 and a[0] == "-S":
    c = a[1]
    if c not in tab and c not in BUILTIN:
        sys.stderr.write("iptables: No chain/target/match by that name.\n"); sys.exit(1)
    print(head(c))
    for r in tab.get(c, []): print("-A %%s %%s" %% (c, r))
    sys.exit(0)
if len(a) >= 3 and a[0] == "-C":
    c = a[1]
    if c not in tab and c not in BUILTIN: sys.exit(2)
    sys.exit(0 if " ".join(a[2:]) in tab.get(c, []) else 1)
sys.exit(2)
''' % sys.executable

full = {"filter": {
            "INPUT": ["-j REAPER_HOOK", "-i lo -j ACCEPT", "-i br54 -j REAPER_GUI"],
            "FORWARD": ["-j REAPER_HOOK_F", "-i br54 -j REAPER_GUF"],
            "REAPER_HOOK": ["-j REAPER_WARDEN", "-j REAPER_GUI", "-i br0 -j REAPER_GKI"],
            "REAPER_HOOK_F": ["-j REAPER_WARDEN", "-j REAPER_GUF", "-j REAPER_FWF", "-j REAPER_GUA"],
            "REAPER_WARDEN": ["-m set --match-set rw_ban src -j DROP"],
            "REAPER_GUIX": ["-j REAPER_GUI"],
            "REAPER_GUI": ["-i br54 -p udp -m udp --dport 67 -j RETURN", "-i br54 -j DROP"],
            "REAPER_GUF": ["-i br54 -o br0 -j DROP", "-i br54 -j RETURN"],
            "REAPER_GUA": ["-i br54 -o br0 -d 192.168.50.10 -m conntrack --ctstate NEW -j ACCEPT"],
            "REAPER_FWF": [], "REAPER_GKI": []},
        "nat": {"PREROUTING": ["-i br0 -j REAPER_GKN", "-j REAPER_GUN", "-i br54 -j REAPER_GUN"],
                "REAPER_GUN": ["-i br54 -p udp -m udp --dport 53 -j DNAT --to-destination 192.168.54.1"],
                "REAPER_GKN": []}}
def variant(**kw):
    v = json.loads(json.dumps({"4": full, "6": {"filter": full["filter"], "nat": {}}}))
    for k, f in kw.items():
        f(v)
    return v
CASES = {
    "complete": variant(),
    "v6 jump into REAPER_GUF missing": variant(x=lambda v: v["6"]["filter"].__setitem__("REAPER_HOOK_F", ["-j REAPER_WARDEN", "-j REAPER_FWF", "-j REAPER_GUA"])),
    "the guest jump only with an interface match": variant(x=lambda v: v["4"]["filter"].__setitem__("REAPER_HOOK", ["-i br54 -j REAPER_GUI"])),
    "no REAPER_GUA chain": variant(x=lambda v: (v["4"]["filter"].pop("REAPER_GUA"), v["6"]["filter"].pop("REAPER_GUA"))),
    "REAPER_GUF flushed": variant(x=lambda v: v["4"]["filter"].__setitem__("REAPER_GUF", [])),
    "no guest chains at all": variant(x=lambda v: [v[f]["filter"].pop(c) for f in "46" for c in ("REAPER_GUI", "REAPER_GUF", "REAPER_GUA")]),
    "base jumps gone": variant(x=lambda v: (v["4"]["filter"].__setitem__("INPUT", ["-i lo -j ACCEPT"]), v["4"]["filter"].__setitem__("FORWARD", []))),
    "nat redirect without its plain jump": variant(x=lambda v: v["4"]["nat"].__setitem__("PREROUTING", ["-i br54 -j REAPER_GUN"])),
    "no nat redirect chain": variant(x=lambda v: (v["4"]["nat"].pop("REAPER_GUN"), v["4"]["nat"].__setitem__("PREROUTING", []))),
    "no IPv6 tool": variant(x=lambda v: v.pop("6")),
    "empty tables": {"4": {"filter": {}, "nat": {}}, "6": {"filter": {}, "nat": {}}},
}

td = tempfile.mkdtemp(prefix="onedump_")
try:
    c = os.path.join(td, "p.c"); exe = os.path.join(td, "p")
    open(c, "w").write('#include <stdio.h>\n#define RFL_DIR "/nonexistent"\n#include "reaper_fwlog.h"\n#include "reaper_hook.h"\n'
                       'int main(void) { fputs(REAPER_RG_LIVE_SH REAPER_RG_STATE_SH REAPER_RG_JUMPS_SH, stdout); return 0; }\n')
    r = subprocess.run([CC, "-iquote", os.path.join(SRC, "shared"), "-iquote", os.path.join(SRC, "rc"), "-o", exe, c], capture_output=True, text=True)
    check("the three readers print through the compiler", r.returncode == 0, r.stderr)
    if r.returncode:
        raise SystemExit
    NEW = subprocess.run([exe], capture_output=True, text=True).stdout
    check("the new text never spells the guest nat chain (reaper_guest_nat_reassert runs every apply.sh line that does)", "REAPER_GUN" not in NEW)
    check("one -S per family, no -C left", NEW.count("$T -S 2>/dev/null") == 1 and NEW.count("$_rjT -S 2>/dev/null") == 1
          and "iptables -t nat -S 2>/dev/null" in NEW and " -C " not in NEW)
    b = os.path.join(td, "bin"); os.mkdir(b)
    for t in ("iptables", "ip6tables"):
        open(os.path.join(b, t), "w").write(FAKE); os.chmod(os.path.join(b, t), 0o755)
    tables, calls = os.path.join(td, "t.json"), os.path.join(td, "calls")
    BB = shutil.which("busybox")
    for label, sh in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        envb = dict(os.environ, PATH=b + os.pathsep + os.environ["PATH"], TABLES=tables, CALLS=calls)
        def run(fns, call):
            open(calls, "w").close()
            r = subprocess.run(sh + ["-c", fns + call], capture_output=True, text=True, env=envb)
            return r.stdout, r.stderr, len(open(calls).read().splitlines())
        T = "[%s] " % label
        same = []
        for name, tb in CASES.items():
            json.dump(tb, open(tables, "w"))
            o = {k: run(OLD, k + "\n") for k in ("rg_live", "rg_state", "rg_jumps")}
            n = {k: run(NEW, k + "\n") for k in ("rg_live", "rg_state", "rg_jumps")}
            ot, nt = run(PLAIN(OLD), "rg_live\n")[0], run(PLAIN(NEW), "rg_live\n")[0]
            ok = all(o[k][0] == n[k][0] and n[k][0].strip() and not n[k][1] for k in o) and ot == nt
            same.append((name, ok, o["rg_jumps"][0].strip(), {k: (o[k][2], n[k][2]) for k in o}))
            check(T + name + ": rg_live text, rg_live / rg_state checksums and rg_jumps count as before", ok,
                  (ot, nt, {k: (o[k][0].strip(), n[k][0].strip(), n[k][1]) for k in o}))
        calls_c = dict((nm, cc) for nm, _, _, cc in same)["complete"]
        check(T + "rg_state: 14 table calls -> 3; rg_jumps: 8 -> 2", calls_c["rg_state"] == (14, 3) and calls_c["rg_jumps"] == (8, 2), calls_c)
        jm = dict((nm, j) for nm, _, j, _ in same)
        check(T + "the cases are real: the complete layer has no missing jump, the others do where they should",
              jm["complete"] == "0" and jm["v6 jump into REAPER_GUF missing"] == "1" and jm["base jumps gone"] == "2"
              and jm["no IPv6 tool"] == "4" and jm["empty tables"] == "8", jm)
except SystemExit:
    pass	# nothing left to run; the failed check is reported below, with exit 1
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
