#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guest isolation that is lost or half loaded is noticed, repaired and alerted (REAPER-GUEST-WATCH, 2026-12-16).

WHY THIS EXISTS. Every firewall build ends with the guest layer's apply.sh, but nothing looked afterwards. A script that
flushed REAPER_GUF, or a load in which the kernel refused a rule, left guest devices on the main network, and the only
sign was a red row on Rule Status. Owner rule: a guest never reaches a non-guest device or the router.

WHAT IT DOES. Builds the rule writer and the heal.sh writer of rc/reaper_guest.c on the host, lifts section 3f2 out of
rc/rwatch.c, and runs all three against a stand-in iptables that keeps real chains. Checked under sh and, when there is
one, busybox ash: a good layer is no finding; a flushed chain, a removed rule, a removed jump, a removed DNS redirect, a
refused rule and a load that never finished are found on the SECOND tick, repaired through heal.sh and alerted once; a
rebuild that is over before the repair runs is no finding; after two failed repairs it stops, says so once and stays a
failure; the last guest network deleted is no finding; Warden's apply.sh is never called and $CRIT never set. Also: no
line of apply.sh outside the nat load names the nat chain, because reaper_guest_nat_reassert() runs every line that does.

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_guest.c")):
    skip("no router tree with rc/reaper_guest.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail: print("       " + str(detail)[:900])

def read(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

gs, rw, hh = read("rc/reaper_guest.c"), read("rc/rwatch.c"), read("rc/reaper_hook.h")
check("the marker is in the three files", all("REAPER-GUEST-WATCH" in t for t in (gs, rw, hh)))
if fails:
    print("\n1 check failed"); sys.exit(1)

# ---- the C-literal lifter (as test_rwatch_review.py; tests stay self-contained)
UNESC = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'"}
def unesc(s):
    return re.sub(r"\\(.)", lambda m: UNESC.get(m.group(1), "\\" + m.group(1)), s)
def macros_of(text):
    d = {}
    for name, rest in re.findall(r'^#define\s+(\w+)\s+(.*)$', text, re.M):
        v, good = "", True
        for s, ident in re.findall(r'"((?:[^"\\]|\\.)*)"|([A-Za-z_]\w*)', rest):
            if ident and ident not in d: good = False; break
            v += d[ident] if ident else unesc(s)
        if good and v: d[name] = v
    return d
MAC = macros_of(hh)
a = rw.index('"# 3f2) guest isolation'); b = rw.index('"# 3e) Warden outbound', a)
SECTION = ""
for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|(/\*.*?\*/)|([A-Za-z_]\w*)', rw[a:b], re.S):
    if m.group(1) is not None: SECTION += unesc(m.group(1))
    elif m.group(3): SECTION += MAC[m.group(3)]

# a stand-in iptables / ip6tables / iptables-restore: chains in files, positions ignored except -I
FAKE = r'''#!/usr/bin/env python3
import json, os, sys
me, a = os.path.basename(sys.argv[0]), sys.argv[1:]
fam = "6" if me.startswith("ip6") else "4"
P = os.environ["FW"]
try: st = json.load(open(P))
except Exception: st = {}
BASE = {"filter": ["INPUT", "FORWARD", "OUTPUT"], "nat": ["PREROUTING"]}
def tab(t):
    d = st.setdefault(fam + t, {})
    for c in BASE[t]: d.setdefault(c, [])
    return d
bad = os.environ.get("REFUSE", "")
def one(t, a):
    if a == ["-S"]:    # 2026-12-21 (REAPER-GUEST-ONEDUMP): the whole table, as iptables -S prints it
        d = tab(t)
        for c in d:
            print(("-P %s ACCEPT" % c) if c in BASE[t] else ("-N " + c))
        for c in d:
            for x in d[c]: print("-A %s %s" % (c, x))
        return 0
    d, op, c, r = tab(t), a[0], a[1], " ".join(a[2:])
    if bad and op in ("-A", "-I") and bad in r: return 1
    if op == "-N":
        if c in d: return 1
        d[c] = []; return 0
    if c not in d: return 1
    if op == "-F": d[c] = []
    elif op == "-X": del d[c]
    elif op == "-A": d[c].append(r)
    elif op == "-I": d[c].insert(0, r.split(" ", 1)[1] if r.split(" ", 1)[0].isdigit() else r)
    elif op in ("-D", "-C"):
        if r not in d[c]: return 1
        if op == "-D": d[c].remove(r)
    elif op == "-S":
        print("-N " + c); [print("-A %s %s" % (c, x)) for x in d[c]]
    elif op not in ("-nL", "-Z"): return 2
    return 0
rc = 0
if me.endswith("-restore"):
    t, keep = "filter", json.dumps(st)
    for l in sys.stdin.read().splitlines():
        if l.startswith("*"): t = l[1:]
        elif l.startswith(":"): tab(t)[l[1:].split()[0]] = []
        elif l == "COMMIT" or not l: pass
        else: rc = rc or one(t, l.split())
    if rc: st = json.loads(keep)
else:
    t = "filter"
    if a[:1] == ["-t"]: t, a = a[1], a[2:]
    rc = one(t, a)
json.dump(st, open(P, "w"))
sys.exit(rc)
'''

tmp = tempfile.mkdtemp(prefix="rgw_")
try:
    m = re.search(r"/\* REAPER-GUEST-PURE-BEGIN.*?\*/(.*?)/\* REAPER-GUEST-PURE-END \*/", gs, re.S)
    c = os.path.join(tmp, "g.c"); exe = os.path.join(tmp, "g")
    open(c, "w").write('#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <net/if.h>\n#define RFL_DIR "/nonexistent"\n'
        '#include "reaper_fwlog.h"\n#include "reaper_hook.h"\n#define REAPER_AIMESH_SET "reaper_aimesh"\n' + m.group(1) + r'''
int main(int argc, char **argv) { struct rg_net g[2]; char wan4[2][IFNAMSIZ] = { "eth0", "" };
	if (!strcmp(argv[1], "heal")) { rg_write_heal(stdout); return 0; }
	if (!strcmp(argv[1], "record")) { rg_write_record(stdout); return 0; }
	memset(g, 0, sizeof(g));
	g[0].sdn_idx = 4; strcpy(g[0].ifname, "tun22"); strcpy(g[0].brname, "br55"); strcpy(g[0].subnet, "192.0.2.0/24"); g[0].portal = 1;
	g[1].sdn_idx = 5; strcpy(g[1].ifname, "br56"); strcpy(g[1].brname, "br56"); strcpy(g[1].subnet, "198.51.100.0/24");
	rg_write(stdout, g, atoi(argv[1]), wan4, 1, "eth0", "if " REAPER_HOOK_DEFER_TEST "; then :; else sh \"$HOOKSH\"; fi\n"); return 0; }
''')
    r = subprocess.run([CC, "-Wall", "-Wno-unused-function", "-iquote", os.path.join(SRC, "shared"), "-iquote", os.path.join(SRC, "rc"),
                        "-o", exe, c], capture_output=True, text=True)
    check("the rule writer and the heal writer build on the host", r.returncode == 0, r.stderr)
    if r.returncode: sys.exit(1)
    gen = lambda w: subprocess.run([exe, w], capture_output=True, text=True).stdout
    APPLY, NONE, HEAL, RECORD = gen("2"), gen("0"), gen("heal"), gen("record")

    named = [l for l in APPLY.splitlines() if "REAPER_GUN" in l and not l.startswith("#")]
    check("apply.sh: only the nat load names the nat chain (nat_reassert runs every line that does)",
          named and all("iptables -t nat" in l for l in named) and not any("rg_state" in l or "rg_live" in l or ".state" in l for l in named), named)
    ok_list = rw[rw.index("int reaper_lockrun_main"):]
    check("reaper_lockrun may run heal.sh", '"/tmp/rguest/heal.sh"' in ok_list[:ok_list.index("NULL")])
    check("the section never sets $CRIT (that branch re-applies Warden)", "CRIT=" not in SECTION and "rwarden" not in SECTION)

    binp = os.path.join(tmp, "bin"); os.mkdir(binp)
    for n in ("iptables", "ip6tables", "iptables-restore", "ip6tables-restore"):
        open(os.path.join(binp, n), "w").write(FAKE); os.chmod(os.path.join(binp, n), 0o755)
    for n in ("ipset", "conntrack", "fc"):
        open(os.path.join(binp, n), "w").write("#!/bin/sh\nexit 0\n"); os.chmod(os.path.join(binp, n), 0o755)
    open(os.path.join(binp, "logger"), "w").write('#!/bin/sh\necho "$*" >> "$LOGF"\n'); os.chmod(os.path.join(binp, "logger"), 0o755)

    BB = shutil.which("busybox")
    for label, sh in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        d = os.path.join(tmp, label); RG = os.path.join(d, "rguest"); RT = os.path.join(d, "reaper")
        os.makedirs(RG); os.makedirs(RT)
        loc = lambda t: t.replace("/tmp/rguest", RG).replace("/tmp/reaper", RT)
        hook = os.path.join(d, "hook.sh")
        # 2026-12-20 (review C-3, REAPER-GUEST-JUMPS): the base-chain jumps too, as the real hook.sh puts them; with
        # HOOK_NOGUF set it leaves out the jump into REAPER_GUF - a load that ends without it
        open(hook, "w").write("for T in iptables ip6tables; do for C in REAPER_HOOK REAPER_HOOK_F; do $T -N $C 2>/dev/null; $T -F $C; done\n"
            "$T -nL REAPER_GUI && $T -A REAPER_HOOK -j REAPER_GUI; [ -n \"$HOOK_NOGUF\" ] || { $T -nL REAPER_GUF && $T -A REAPER_HOOK_F -j REAPER_GUF; }\n"
            "$T -nL REAPER_GUA && $T -A REAPER_HOOK_F -j REAPER_GUA\n"
            "$T -C INPUT -j REAPER_HOOK 2>/dev/null || $T -I INPUT 1 -j REAPER_HOOK; $T -C FORWARD -j REAPER_HOOK_F 2>/dev/null || $T -I FORWARD 1 -j REAPER_HOOK_F; done; true\n")
        logf, alertf, fw = (os.path.join(d, x) for x in ("log", "alerts", "fw.json"))
        env = dict(os.environ, PATH=binp + os.pathsep + os.environ["PATH"], FW=fw, LOGF=logf, HOOKSH=hook)
        apply_p, heal_p, record_p = os.path.join(RG, "apply.sh"), os.path.join(RG, "heal.sh"), os.path.join(RG, "record.sh")
        state_p = apply_p + ".state"

        def run(cmd, **e):
            return subprocess.run(cmd, capture_output=True, text=True, env=dict(env, **e))
        def ipt(*a): return run(["iptables"] + list(a))
        def slurp(p): return open(p).read() if os.path.exists(p) else ""
        def fresh(body=APPLY):
            for p in (logf, alertf, fw): open(p, "w").close()
            for x in os.listdir(RT): os.unlink(os.path.join(RT, x))
            for x in os.listdir(RG): os.unlink(os.path.join(RG, x))
            open(apply_p, "w").write(body); open(heal_p, "w").write(loc(HEAL)); open(record_p, "w").write(loc(RECORD))
            return run(sh + [apply_p])
        def tick(up, before_heal="", **e):
            p = os.path.join(d, "tick.sh")
            # the function stands for rc's wrapper (fixed list, firewall lock); it records what it was asked to run
            open(p, "w").write("UP=%d; HEALGRACE=300; FAIL=''; CRIT=''\n_ntf() { echo \"$1|$2\" >> '%s'; }\n"
                "reaper_lockrun() { echo \"$1\" >> '%s/ran'; %s\n %s \"$1\"; }\n" % (up, alertf, d, before_heal or ":", " ".join(sh))
                + loc(SECTION) + "\necho \"F=$FAIL C=$CRIT\"\n")
            return run(sh + [p], **e).stdout.strip()
        alerts = lambda: slurp(alertf).splitlines()
        def ran():
            x = slurp(os.path.join(d, "ran")).split(); open(os.path.join(d, "ran"), "w").close(); return x
        good = lambda: slurp(state_p).startswith("0 ")
        T = "[%s] " % label

        r = fresh()
        check(T + "a full load leaves '0 <checksum>'", re.match(r"^0 [0-9a-f]{32}\n$", slurp(state_p)) is not None, (slurp(state_p), r.stderr))
        ran()
        check(T + "a layer in order is no finding", tick(400) == tick(700) == "F= C=" and not alerts() and not ran())
        # C-3 (REAPER-GUEST-JUMPS): a load that ends without a jump into the guest chains is not "complete"
        fresh(); r = run(sh + [apply_p], HOOK_NOGUF="1")
        check(T + "C-3: a load that ends without the jumps into REAPER_GUF is recorded as refused (2: one per family), with a log line",
              slurp(state_p).startswith("2 ") and (label != "sh"   # busybox ash runs its own logger applet, not the stand-in
                                                   or "2 jump(s) into the guest chains missing after the load" in slurp(logf)),
              (slurp(state_p), slurp(logf)[-300:], r.stderr))
        ran(); o1 = tick(400); o2 = tick(700)
        check(T + "C-3: ...and the watcher loads it again on the second tick (heal.sh), after which the record is in order",
              o1 == "F= C=" and ran() == [heal_p] and good(), (o1, o2, slurp(state_p)))

        # REAPER-HOOK-ONCE (review 2026-12-20 P-16, plan X1): inside a firewall build's tail the hook run is deferred, and
        # the record - with C-3's test of the jumps - is written by record.sh after the one hook.sh run. Both orders.
        fresh(); ran(); want = slurp(state_p)
        for p in (logf, alertf, fw): open(p, "w").close()
        for x in (state_p, apply_p + ".sig"):
            if os.path.exists(x): os.unlink(x)
        open(apply_p, "w").write(loc(APPLY))	# the token file is read at its mapped path
        deff = os.path.join(RT, "hook.defer"); open(deff, "w").write("1.42.7\n")
        r = run(sh + [apply_p], REAPER_HOOK_DEFER="1.42.7")
        jumps_now = run(["iptables", "-C", "REAPER_HOOK_F", "-j", "REAPER_GUF"]).returncode == 0
        check(T + "X1: a deferred apply.sh skips its hook run, writes no record and leaves its counts in .pending",
              not jumps_now and not os.path.exists(state_p) and re.match(r"^0 1 [0-9a-f]{32}\n$", slurp(state_p + ".pending")) is not None,
              (jumps_now, slurp(state_p), slurp(state_p + ".pending"), r.stderr))
        os.unlink(deff); run(sh + [hook]); run(sh + [record_p])
        check(T + "X1: the tail's order (hook.sh, then record.sh): the record is complete, the same as an undeferred load's, .pending gone",
              slurp(state_p) == want and good() and not os.path.exists(state_p + ".pending") and os.path.exists(apply_p + ".sig"),
              (slurp(state_p), want))
        check(T + "X1: ...and the watcher finds the layer in order", tick(400) == tick(700) == "F= C=" and not alerts() and not ran())
        for p in (fw,): open(p, "w").close()
        open(deff, "w").write("1.42.8\n"); run(sh + [apply_p], REAPER_HOOK_DEFER="1.42.8"); os.unlink(deff)
        run(sh + [record_p]); early = slurp(state_p); run(sh + [hook])
        check(T + "X1: the other order (record before the hook) is what the rule forbids - it records the jumps as missing",
              re.match(r"^8 [0-9a-f]{32}\n$", early) is not None, early)
        fresh(); ran()
        r = run(sh + [apply_p], REAPER_HOOK_DEFER="1.42.7")
        check(T + "X1: a token without its file (a daemon that kept the variable) runs the hook and writes the record itself",
              good() and slurp(state_p) == want and not os.path.exists(state_p + ".pending"), (slurp(state_p), r.stderr))
        run(sh + [record_p])
        check(T + "X1: record.sh with nothing deferred changes nothing", slurp(state_p) == want)

        def broken(name, brk, word):
            fresh(); ran(); tick(400)
            brk()
            o1 = tick(700)
            first = (o1 == "F= C=" and not alerts() and not ran())
            o2 = tick(1000)
            al, rr = alerts(), ran()
            o3 = tick(1300)
            check(T + name + ": quiet on the first tick, repaired and alerted once on the second, then quiet",
                  first and o2 == "F= C=" and rr == [heal_p] and len(al) == 1 and al[0].startswith("watch-critical|") and word in al[0]
                  and "repaired" in al[0] and "NOT" not in al[0] and o3 == "F= C=" and alerts() == al and good(),
                  (o1, o2, o3, al, rr, slurp(logf)[-500:]))
        broken("REAPER_GUF flushed", lambda: ipt("-F", "REAPER_GUF"), "missing or changed")
        broken("the DROP out of a guest network removed", lambda: ipt("-D", "REAPER_GUF", "-i", "br56", "-j", "DROP"), "missing or changed")
        broken("an ACCEPT put into REAPER_GUI", lambda: ipt("-I", "REAPER_GUI", "1", "-j", "ACCEPT"), "missing or changed")
        broken("the jump into REAPER_GUF removed", lambda: ipt("-D", "REAPER_HOOK_F", "-j", "REAPER_GUF"), "missing or changed")
        broken("the IPv6 chain flushed", lambda: run(["ip6tables", "-F", "REAPER_GUF"]), "missing or changed")
        broken("the portal's DNS redirect removed", lambda: ipt("-t", "nat", "-D", "PREROUTING", "-j", "REAPER_GUN"), "missing or changed")
        broken("a load that never finished", lambda: os.unlink(state_p), "not loaded")

        fresh(); ran(); tick(400); ipt("-F", "REAPER_GUF"); tick(700); run(sh + [apply_p])
        o = tick(1000)
        check(T + "a rebuild between the two ticks is no finding", o == "F= C=" and not alerts() and not ran())
        ipt("-F", "REAPER_GUF"); tick(1300)
        o = tick(1600, before_heal="%s %s" % (" ".join(sh), apply_p))
        check(T + "a rebuild that ends while the repair waits for the lock is no finding", o == "F= C=" and not alerts() and len(ran()) == 1 and not slurp(os.path.join(RT, "rguest.n")).startswith("1"),
              (o, alerts()))

        r = fresh(); ran()
        run(sh + [apply_p], REFUSE="-i br56 -j DROP")
        check(T + "a refused rule is in the record", re.match(r"^[1-9][0-9]* [0-9a-f]{32}", slurp(state_p)) is not None, slurp(state_p))
        outs = [tick(u, REFUSE="-i br56 -j DROP") for u in (400, 700, 1000, 1300, 1600, 1900, 2200)]
        al, rr, lg = alerts(), ran(), slurp(logf)
        check(T + "refused for good: a failure from the second tick on, two repairs 600 s apart, then it stops",
              outs[0] == "F= C=" and all(x == "F= guest-chain-drift C=" for x in outs[1:]) and len(rr) == 2, (outs, rr))
        check(T + "... one alert, and it says NOT repaired", len(al) == 1 and "NOT repaired" in al[0] and "refused" in al[0], al)
        if label == "sh":	# Ubuntu's busybox ash runs its own logger applet whatever PATH says
            check(T + "... the log says once that repairing has stopped", lg.count("repairing has STOPPED") == 1, lg[-600:])
        run(sh + [apply_p]); tick(2500); ipt("-F", "REAPER_GUF"); tick(2800); tick(3100)
        check(T + "put in order by hand and lost again inside the hour: a new alert, still no third repair", len(alerts()) == 2 and not ran(), alerts())
        run(sh + [apply_p]); tick(6000); ipt("-F", "REAPER_GUF"); tick(6300); tick(6600)
        check(T + "in order an hour after the last repair: it repairs again", len(ran()) == 1 and good() and "- repaired" in alerts()[-1], alerts())

        fresh(); ran(); open(apply_p, "w").write(NONE); run(sh + [apply_p])
        check(T + "the last guest network deleted: no record, no finding",
              not os.path.exists(state_p) and tick(400) == tick(700) == tick(1000) == "F= C=" and not alerts() and not ran())
        fresh(); ran(); ipt("-F", "REAPER_GUF")
        check(T + "nothing inside the boot grace", tick(100) == tick(200) == "F= C=" and not alerts() and not ran())
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
