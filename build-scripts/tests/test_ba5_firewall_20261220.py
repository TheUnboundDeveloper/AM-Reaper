#!/usr/bin/env python3
"""Firewall integrity of the 2026-12-20 check (plan package BA5): the order of the Reaper nat jumps, the guest record,
the hook fallback, the AP-isolation node cap.

WHY.
  C-B1  Guest isolation (REAPER_GUN: a portal guest's DNS to the guest network's own resolver), Gatekeeper (REAPER_GKN,
        one jump per bridge) and the rules engine (REAPER_FWN) each insert their nat PREROUTING jump at position 1, so
        the last one in was first, and which one was last depended on the event: a firewall build and wanduck's
        start_nat_rules() left two different heads. A portal guest's lookup could then be redirected by an intercept
        or a VPN DNS line first, and dropped.
  C-3   apply.sh recorded the live guest layer as "complete" even when the jumps into its chains were missing - the
        watcher and heal.sh then read "in order" for ever.
  C-4   hook.sh's rule-by-rule fallback ran its -A lines unchecked and exited 0, and no watcher looked at what a front
        chain holds; gkd checked Gatekeeper's FORWARD jump only. (The hook.sh behaviour is in test_hook_atomic.py.)
  G-B2  AP Isolation "Wi-Fi and LAN ports" read 64 registry addresses and dropped the rest without a word.

WHAT IT DOES.
  Lifts REAPER_NAT_HEAD_SH and REAPER_RG_JUMPS_SH out of rc/reaper_hook.h and runs them under sh and, when it is
  installed, busybox ash (with busybox's awk, grep, sed, head and wc) against stand-ins for iptables / ip6tables and
  their restore tools that keep the nat PREROUTING list in a file. C-B1: the two event orders of the review, doubled
  jumps, several bridges, the order already right (nothing written), refused loads (tried again, then one log line),
  no Reaper jump at all, IPv6 (no guest jump there) - and both event orders end with the same head. C-3: the jump count.
  Then pins every call site, the record and heal.sh lines, rwatch 3d2, gkd's check and the node cap.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no sh).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_hook.h")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("sh"):
    print("SKIP: no sh"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:500]) if detail and not cond else ""))
    if not cond:
        fails.append(name)

def rd(*rel):
    return open(os.path.join(SRC, *rel), encoding="utf-8", errors="surrogateescape").read()

def c_unescape(s):
    return s.encode("latin-1", "backslashreplace").decode("unicode_escape")

HH = rd("rc", "reaper_hook.h")
# the plain string macros of the header (NAME "literal"), for the names a macro text is built from
SIMPLE = {m.group(1): c_unescape(m.group(2)) for m in re.finditer(r'#define\s+(\w+)\s+"((?:[^"\\]|\\.)*)"\s*$', HH, re.M)}
def macro(name):
    a = HH.find("#define " + name + " ")
    if a < 0:
        return ""
    e = a
    while True:   # the definition runs to the first line that does not end in a backslash
        n = HH.find("\n", e)
        if HH[e:n].rstrip().endswith("\\"):
            e = n + 1
        else:
            break
    body = HH[a + len("#define " + name):n]
    body = re.sub(r"\\\n", " ", body)
    out = ""
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|\b([A-Z_][A-Z0-9_]*)\b', body):
        out += c_unescape(m.group(1)) if m.group(1) is not None else SIMPLE.get(m.group(2), "")
    return out

NH = macro("REAPER_NAT_HEAD_SH")
RJ = macro("REAPER_RG_JUMPS_SH")
check("C-B1: the helper is in rc/reaper_hook.h, with its run line", "_rnh1() {" in NH and "_rnh() {" in NH
      and re.search(r'#define REAPER_NAT_HEAD_RUN\s+REAPER_NAT_HEAD_SH "_rnh\\n"', HH), NH[:200])
check("C-B1: the helper never spells the guest chain's name (reaper_guest_nat_reassert runs every apply.sh line that does)",
      "REAPER_GUN" not in NH and "GU[N]" in NH)
check("C-B1: the helper holds no percent sign (Gatekeeper prints it with fprintf)", "%" not in NH)
check("C-B1: no BusyBox-awk trap (a name, a space, a bracket)", not re.search(r"\b(?!if|for|while|return|in)[a-z]\w* \(", re.sub(r"'[^']*'", lambda m: m.group(0), "".join(re.findall(r"awk '([^']*)'", NH)))),
      re.findall(r"awk '([^']*)'", NH))
# 2026-12-21 (review 2026-12-20 C-P7, REAPER-GUEST-ONEDUMP): the four jumps are looked up in one -S per family
check("C-3: rg_jumps is in rc/reaper_hook.h and names both front chains", RJ.startswith("rg_jumps() {")
      and 'w["-A INPUT -j REAPER_HOOK"]' in RJ and 'w["-A FORWARD -j REAPER_HOOK_F"]' in RJ and 'w["-A REAPER_HOOK -j REAPER_GUI"]' in RJ
      and 'w["-A REAPER_HOOK_F -j REAPER_GUF"]' in RJ, RJ)

# ------------------------------------------------------------------------------------------------ the stand-ins
FAKE = r'''#!%s -S
import json, os, sys
D = os.environ["NH_DIR"]
tool = os.path.basename(sys.argv[0]); args = sys.argv[1:]
fam = "6" if tool.startswith("ip6") else "4"
def load(n):
    p = D + "/" + n + "." + fam
    return json.load(open(p)) if os.path.exists(p) else []
def note(rc, data=None):
    with open(D + "/calls.log", "a") as f:
        f.write(json.dumps({"t": tool, "a": args, "in": data, "rc": rc}) + "\n")
if tool.endswith("-restore"):
    data = sys.stdin.read()
    rp = D + "/refuse." + fam
    n = int(open(rp).read()) if os.path.exists(rp) else 0
    if n > 0:
        open(rp, "w").write(str(n - 1)); note(1, data); sys.exit(1)
    pre = load("nat"); intable = False; done = False
    for line in data.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line == "*nat" and not intable:
            intable = True
        elif line == "COMMIT" and intable:
            intable = False; done = True
        elif intable and line.startswith("-D PREROUTING "):
            spec = line[len("-D PREROUTING "):]
            if spec not in pre:
                note(1, data); sys.exit(1)
            pre.remove(spec)
        elif intable and line.startswith("-I PREROUTING 1 "):
            pre.insert(0, line[len("-I PREROUTING 1 "):])
        else:
            note(1, data); sys.exit(1)
    if not done:
        note(1, data); sys.exit(1)
    json.dump(pre, open(D + "/nat." + fam, "w")); note(0, data); sys.exit(0)
if args == ["-t", "nat", "-S", "PREROUTING"]:
    note(0)
    print("-P PREROUTING ACCEPT")
    for r in load("nat"):
        print("-A PREROUTING " + r)
    sys.exit(0)
if args == ["-S"]:   # 2026-12-21 (REAPER-GUEST-ONEDUMP): rg_jumps reads one dump per family
    note(0)
    for j in load("jumps"):
        c, t = j.split(" ", 1); print("-A " + c + " -j " + t)
    sys.exit(0)
if len(args) == 4 and args[0] == "-C" and args[2] == "-j":
    note(0)
    sys.exit(0 if (args[1] + " " + args[3]) in load("jumps") else 1)
note(2); sys.stderr.write("unexpected call\n"); sys.exit(2)
''' % sys.executable

def run(shell, script, nat4, nat6=None, refuse=None, jumps=None, bbtools=False):
    d = tempfile.mkdtemp(prefix="nathead.")
    try:
        os.mkdir(os.path.join(d, "bin"))
        for t in ("iptables", "ip6tables", "iptables-restore", "ip6tables-restore"):
            p = os.path.join(d, "bin", t); open(p, "w").write(FAKE); os.chmod(p, 0o755)
        if bbtools:   # the router's own text tools, not the host's
            for t in ("awk", "grep", "sed", "head", "wc", "cat"):
                os.symlink(BB, os.path.join(d, "bin", t))
        json.dump(nat4, open(os.path.join(d, "nat.4"), "w"))
        json.dump(nat6 or [], open(os.path.join(d, "nat.6"), "w"))
        for fam, n in (refuse or {}).items():
            open(os.path.join(d, "refuse." + fam), "w").write(str(n))
        for fam, j in (jumps or {}).items():
            json.dump(j, open(os.path.join(d, "jumps." + fam), "w"))
        open(os.path.join(d, "calls.log"), "w").close()
        sc = os.path.join(d, "s.sh")
        open(sc, "w").write('logger() { printf "%%s\\n" "$*" >> "%s/log.txt"; }\nsleep() { :; }\n' % d + script)
        env = dict(os.environ, NH_DIR=d, PATH=os.path.join(d, "bin") + os.pathsep + os.environ.get("PATH", ""))
        p = subprocess.run(shell + [sc], capture_output=True, text=True, timeout=60, env=env, cwd=d)
        lp = os.path.join(d, "log.txt")
        return {"rc": p.returncode, "out": p.stdout, "err": p.stderr,
                "nat4": json.load(open(os.path.join(d, "nat.4"))), "nat6": json.load(open(os.path.join(d, "nat.6"))),
                "calls": [json.loads(l) for l in open(os.path.join(d, "calls.log")) if l.strip()],
                "log": open(lp).read().splitlines() if os.path.exists(lp) else []}
    finally:
        shutil.rmtree(d, ignore_errors=True)

def loads(r, fam="4"):
    return [c for c in r["calls"] if c["t"] == ("ip6tables-restore" if fam == "6" else "iptables-restore")]

GUN, GK0, GK52, FWN = "-j REAPER_GUN", "-i br0 -j REAPER_GKN", "-i br52 -j REAPER_GKN", "-j REAPER_FWN"
DNSVPN, VSRV, GVSRV = "-i br0 -j DNSVPN5", "-d 198.51.100.7/32 -j VSERVER", "-d 198.51.100.7/32 -j GAME_VSERVER"
HEAD = [GUN, GK0, FWN]
# the two heads of the review: after a firewall build, and after wanduck's start_nat_rules()
FWBUILD = [GUN, FWN, GK0, GVSRV, VSRV]
NATRULES = [FWN, DNSVPN, GK0, GUN, GVSRV, VSRV]

BB = shutil.which("busybox")
SHELLS = [("sh", ["sh"], False)] + ([("ash", [BB, "ash"], True)] if BB else [])
if not BB:
    print("note: no busybox on this host - the ash / busybox-awk run is left out")
NHRUN = NH + "_rnh\n"
for label, shell, bbt in SHELLS:
    tag = "[%s] " % label
    a = run(shell, NHRUN, FWBUILD, bbtools=bbt)
    check(tag + "C-B1: after a firewall build - guest, Gatekeeper, engine first; the stock jumps behind, in their order",
          a["rc"] == 0 and a["nat4"] == HEAD + [GVSRV, VSRV] and not a["log"] and not a["err"], (a["nat4"], a["err"], a["log"]))
    check(tag + "C-B1: ...in ONE load: a -D per Reaper jump, then the -I lines",
          len(loads(a)) == 1 and loads(a)[0]["in"].split("\n")[:8] == ["*nat", "-D PREROUTING " + GUN, "-D PREROUTING " + FWN, "-D PREROUTING " + GK0,
                                                                         "-I PREROUTING 1 " + FWN, "-I PREROUTING 1 " + GK0, "-I PREROUTING 1 " + GUN, "COMMIT"],
          loads(a)[0]["in"] if loads(a) else None)
    b = run(shell, NHRUN, NATRULES, bbtools=bbt)
    check(tag + "C-B1: after start_nat_rules() - the same head; Merlin's DNSVPN jump stays where it was among the rest",
          b["rc"] == 0 and b["nat4"] == HEAD + [DNSVPN, GVSRV, VSRV] and len(loads(b)) == 1, (b["nat4"], b["err"]))
    check(tag + "C-B1: both event orders end with the same Reaper head", a["nat4"][:3] == b["nat4"][:3] == HEAD)
    c = run(shell, NHRUN, HEAD + [DNSVPN, VSRV], bbtools=bbt)
    check(tag + "C-B1: in order already - one read, nothing loaded", c["rc"] == 0 and not loads(c) and c["nat4"] == HEAD + [DNSVPN, VSRV], c["calls"])
    d = run(shell, NHRUN, [GK0, GUN, VSRV, GUN, FWN, FWN], bbtools=bbt)
    check(tag + "C-B1: doubled jumps - every copy taken out, one of each put back", d["rc"] == 0 and d["nat4"] == HEAD + [VSRV], d["nat4"])
    e = run(shell, NHRUN, [FWN, GK52, VSRV, GK0, GUN], bbtools=bbt)
    check(tag + "C-B1: several bridges - Gatekeeper's jumps keep their own order, together, between guest and engine",
          e["rc"] == 0 and e["nat4"] == [GUN, GK52, GK0, FWN, VSRV], e["nat4"])
    f = run(shell, NHRUN, [VSRV, GVSRV], bbtools=bbt)
    check(tag + "C-B1: no Reaper jump - nothing loaded, nothing moved", f["rc"] == 0 and not loads(f) and f["nat4"] == [VSRV, GVSRV], f["calls"])
    g = run(shell, NHRUN, [VSRV, GK0], nat6=[FWN, "-i br0 -j DNSVPN5", GK0], bbtools=bbt)
    check(tag + "C-B1: IPv6 (no guest jump there) - Gatekeeper then engine; IPv4 on its own",
          g["rc"] == 0 and g["nat6"] == [GK0, FWN, "-i br0 -j DNSVPN5"] and g["nat4"] == [GK0, VSRV], (g["nat4"], g["nat6"]))
    h = run(shell, NHRUN, FWBUILD, refuse={"4": 2}, bbtools=bbt)
    check(tag + "C-B1: refused twice - taken at the third try from a fresh read, no log line",
          h["rc"] == 0 and [c["rc"] for c in loads(h)] == [1, 1, 0] and h["nat4"] == HEAD + [GVSRV, VSRV] and not h["log"], ([c["rc"] for c in loads(h)], h["log"]))
    i = run(shell, NHRUN, FWBUILD, refuse={"4": 9}, bbtools=bbt)
    check(tag + "C-B1: refused three times - left as it was, ONE warning naming the family; IPv6 still done",
          i["rc"] == 0 and len(loads(i)) == 3 and i["nat4"] == FWBUILD and len(i["log"]) == 1
          and "-p user.warning -t reaper nat: the Reaper redirects could not be put back in their order at the head of PREROUTING (iptables)" in i["log"][0],
          (len(loads(i)), i["log"]))
    # C-3: rg_jumps
    full = ["INPUT REAPER_HOOK", "FORWARD REAPER_HOOK_F", "REAPER_HOOK REAPER_GUI", "REAPER_HOOK_F REAPER_GUF"]
    j = run(shell, RJ + "rg_jumps\n", [], jumps={"4": full, "6": full}, bbtools=bbt)
    check(tag + "C-3: every jump in place - rg_jumps says 0", j["rc"] == 0 and j["out"].strip() == "0", (j["out"], j["err"]))
    k = run(shell, RJ + "rg_jumps\n", [], jumps={"4": full, "6": full[:3]}, bbtools=bbt)
    check(tag + "C-3: the IPv6 jump into REAPER_GUF missing - rg_jumps says 1", k["out"].strip() == "1", k["out"])
    m = run(shell, RJ + "rg_jumps\n", [], jumps={"4": full[:2], "6": []}, bbtools=bbt)
    check(tag + "C-3: the IPv4 layer jumps and every IPv6 jump missing - rg_jumps says 6", m["out"].strip() == "6", m["out"])

# ------------------------------------------------------------------------------------------------ the call sites
hc, gst, gk, fw, svc, rch = rd("rc", "reaper_hook.c"), rd("rc", "reaper_guest.c"), rd("rc", "gatekeeper.c"), rd("rc", "reaper_fw.c"), rd("rc", "services.c"), rd("rc", "rc.h")
check("C-B1: reaper_nat_head() runs the helper, declared in rc.h", 'eval("sh", "-c", REAPER_NAT_HEAD_RUN);' in hc and "extern void reaper_nat_head(void);" in rch)
i = gst.find("static void rg_write_nat("); fn = gst[i:gst.find("\n}\n", i)]
check("C-B1: the guest apply.sh runs it after its own nat jump (both paths)", fn.rstrip().endswith("fputs(REAPER_NAT_HEAD_RUN, f);") and "R iptables -t nat -I PREROUTING 1 -j REAPER_GUN" in fn)
# 2027-01-01 (REAPER-GK-NOTEAR): the jumps ride in the nat commit; the hooks section looks at them again, then runs it
i = gk.find('"[ \\"$_gkje\\" = 1 ] || _gk_je\\n"')
check("C-B1: Gatekeeper's script runs it right after its per-bridge jumps", i > 0 and gk.find("REAPER_NAT_HEAD_RUN", i) - i < 500
      and gk.find("REAPER_NAT_HEAD_RUN", i) < gk.find("REAPER_HOOK_RUN", i))
i = fw.find("REAPER-FW-BATCH-COMMIT: load what"); j = fw.find("REAPER_NAT_HEAD_RUN, f);", i)
check("C-B1: the engine script runs it after its batch commit, only with a nat line", i > 0 and j > i
      and fw.rfind("else", i, j) > fw.find("if (!(c->nat && *c->nat))", i) > i)
i = svc.find("\trun_wgc_fw_nat_scripts();\n#endif\n")
check("C-B1: start_nat_rules() runs it after the VPN nat scripts and the three reasserts", i > 0 and 0 < svc.find("\treaper_nat_head();", i) - i < 600
      and svc.rfind("gk_nat_reassert();", 0, i) > svc.rfind("int start_nat_rules", 0, i))
# C-3
i = gst.find("static void rg_write_heal("); heal = gst[i:gst.find("\n}\n", i)]
# 2026-12-21 (REAPER-HOOK-ONCE, X1): record.sh, the record a deferred apply.sh leaves to the firewall tail, is the third
check("C-3: apply.sh, heal.sh and record.sh all define rg_jumps", gst.count("REAPER_RG_STATE_SH REAPER_RG_JUMPS_SH") == 3)
check("C-3: apply.sh counts the missing jumps as refused, logs them, and signs nothing while one is missing",
      'RG_JMISS=$(rg_jumps); case \\"$RG_JMISS\\" in \'\'|*[!0-9]*) RG_JMISS=1;; esac' in gst
      and 'echo \\"$((RG_FAIL + RG_JMISS)) $(rg_state)\\" > \\"$RGST.t\\"' in gst
      and '[ \\"$RG_FAIL\\" = 0 ] && [ \\"$RG_JMISS\\" = 0 ] && [ -n \\"$RG_NEW\\" ]' in gst
      and "jump(s) into the guest chains missing after the load - the watcher loads it again" in gst)
check("C-3: heal.sh loads again when a jump is missing", '[ \\"$(rg_jumps)\\" = 0 ] && exit 0' in heal)
rw = rd("rc", "rwatch.c")
check("C-3: rwatch 3f2 names both causes of a non-zero record", 'RGDRIFT=\\"$_gf rule(s) refused or jump(s) missing\\"' in rw)
# C-4
i = rw.find("REAPER-HOOK-CHECK (review 2026-12-20 C-4)"); blk = rw[i:rw.find("/* Tolerated company in front of us", i)]
check("C-4: rwatch 3d2 asks hook.sh --check, needs two ticks, repairs under the lock 600 s apart, two at most",
      i > 0 and "_kd=$(sh /tmp/reaper/hook.sh --check 2>/dev/null)" in blk and "/tmp/reaper/hookc.miss" in blk
      and "reaper_lockrun /tmp/reaper/hook.sh" in blk and "-ge 600" in blk and '\\"$_kn\\" -ge 2' in blk
      and "-ge 3600" in blk and 'FAIL=\\"$FAIL front-chain-content\\"' in blk)
gkd = rd("gkd", "gkd.c")
i = gkd.find("static int chains_armed(void)"); ca = gkd[i:gkd.find("\n}\n", i)]
check("C-4: gkd's armed test reads Gatekeeper's INPUT jump too, in the same one fork (REAPER-GKD-EB3: from one dump per table since T2; the parser is proven in test_gkd_eb3_20261221.py)", 'strstr(line, " -j REAPER_GKI")' in gkd and '"-A REAPER_HOOK ", 15' in gkd and "gk_armed_parse(p)" in ca, ca[:200])
# G-B2
lan = rd("rc", "lan.c")
i = lan.find("static int reaper_brport_nodes("); bn = lan[i:lan.find("\n}\n", i)]
check("G-B2: AP isolation uses the shared registry cap", "#define REAPER_BRPORT_NODES\tREAPER_AIMESH_MAX" in lan and "#define REAPER_BRPORT_NODES\t64" not in lan
      and re.search(r"#define REAPER_AIMESH_MAX 256", rch))
check("G-B2: it keeps the overflow count and says it once per change",
      "n = reaper_aimesh_macs(macs, REAPER_BRPORT_NODES, &dropped);" in bn and "REAPER_BRPORT_NODEDROP" in bn
      and "strcmp(cur, was[0] ? was : \"0\")" in bn and "are not known as nodes, and a wired uplink among them is isolated like a client port" in bn)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
