#!/usr/bin/env python3
"""The limit on ICMPv6 Packet Too Big to the router itself (REAPER-PTB6-LIMIT, 2026-12-27, kernel CVE-2026-146023).

Each Packet Too Big message addressed to the router makes the kernel keep a path-MTU entry for the destination the
message quotes; no open connection is needed. Past 1024 entries the 4.19 kernel's route cache cleanup makes every
further entry wait with bottom halves off, and a flood stalls the CPUs. rc now limits those messages to one a second
(burst 20) in the INPUT chain of the IPv6 mangle table, so the cache stays below the threshold.

Read from the source (the rules themselves were proved with real packets on a Linux firewall, and the walker's reading
of the chain is in test_fwsim.py):
  - the helper: chain REAPER_PTB6 in the mangle table, a limit rule that RETURNs and a DROP behind it, one jump from
    INPUT for type 2 that leaves loopback out; nothing while IPv6 is off; the jump is added only when it is not there
  - the numbers: rate x entry lifetime + burst stays below the cleanup threshold (kernel constants read from the
    kernel source when it is beside the router source)
  - the call sites: after every whole flush of the IPv6 mangle table - start_firewall() after the mangle step and its
    IPv6-off flush, and each of the three QoS paths that put Policy Routing's chain back
  - no whole flush of the IPv6 mangle table exists that this test does not know (a new one needs the call)
  - it is in the mangle table, not the filter table: the filter table accepts ICMPv6 errors before any limit could
    count (the RELATED accept, the rules engine's protective head)
Exit 0 pass, 1 fail, 77 skipped (no router source).
"""
import os, re, sys

src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not src or not os.path.isfile(os.path.join(src, "rc", "firewall.c")):
    print("SKIP: no router source tree (pass release/src/router as argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
rd = lambda *p: open(os.path.join(src, *p), encoding="utf-8", errors="replace").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

fw = rd("rc", "firewall.c"); qos = rd("rc", "qos.c"); rch = rd("rc", "rc.h")

# ---- the helper
m = re.search(r"\nvoid reaper_ptb6_limit\(void\)\n\{\n(.*?)\n\}\n", fw, re.S)
check("firewall.c defines reaper_ptb6_limit()", m is not None)
body = m.group(1) if m else ""
flat = re.sub(r"\s+", " ", body)
check("the chain name is REAPER_PTB6", '#define REAPER_PTB6_CHAIN\t"REAPER_PTB6"' in fw)
check("rc.h declares it", "extern void reaper_ptb6_limit(void);" in rch)
check("nothing is loaded while IPv6 is off", re.search(r"if \(!ipv6_enabled\(\)\)\s+return;", body) is not None
      and body.index("ipv6_enabled()") < body.index("_eval("), body[:200])
check("every command is ip6tables on the mangle table", len(re.findall(r'"ip6tables", "-t", "mangle"', body)) == 6
      and '"iptables"' not in body and '"filter"' not in body, re.findall(r'"ip6?tables", "-t", "[a-z]+"', body))
check("the chain is created (a refusal is quiet) and emptied before it is filled",
      '"-N", REAPER_PTB6_CHAIN' in flat and '"-F", REAPER_PTB6_CHAIN' in flat
      and flat.index('_eval(n, ">/dev/null"') < flat.index("_eval(f, NULL") < flat.index('"-A", REAPER_PTB6_CHAIN'), flat[:300])
LIM = '"-A", REAPER_PTB6_CHAIN, "-m", "limit", "--limit", "1/second", "--limit-burst", "20", "-j", "RETURN"'
DRP = '"-A", REAPER_PTB6_CHAIN, "-j", "DROP"'
check("the limit rule returns: one a second, burst 20", LIM in flat, flat)
check("what is over the limit is dropped, and that rule comes second", DRP in flat and flat.index(LIM) < flat.index(DRP))
JMP = '"INPUT", "!", "-i", "lo", "-p", "ipv6-icmp", "--icmpv6-type", "2", "-j", REAPER_PTB6_CHAIN'
check("one jump from INPUT: ICMPv6 type 2 only, loopback left out", flat.count(JMP) == 2 and '"-C", ' + JMP in flat and '"-I", ' + JMP in flat, flat.count(JMP))
check("the jump is added only when the check says it is not there",
      re.search(r'if \(_eval\(c, ">/dev/null", 0, NULL\) != 0\) eval\("ip6tables", "-t", "mangle", "-I", "INPUT"', flat) is not None)
check("no log rule and no log line (the drop is counted by the rule)", "LOG" not in body and "logger" not in body and "reaper_log" not in body)
check("types 1, 3 and 4 are not limited", not re.search(r'"--icmpv6-type", "[134]"', body))

# ---- the numbers
rate = 1; burst = 20
kroot = os.path.normpath(os.path.join(src, "..", "..", "src-rt-5.04behnd.4916", "kernel", "linux-4.19"))
kroute = os.path.join(kroot, "net", "ipv6", "route.c")
if os.path.isfile(kroute):
    kr = open(kroute, encoding="utf-8", errors="replace").read()
    g = re.search(r"\.gc_thresh\s*=\s*(\d+),", kr); e = re.search(r"ip6_rt_mtu_expires = (\d+)\*(\d+)\*HZ;", kr)
    check("kernel source: the cleanup threshold and the entry lifetime are found", g is not None and e is not None)
    if g and e:
        thresh = int(g.group(1)); life = int(e.group(1)) * int(e.group(2))
        check("rate x lifetime + burst stays below the cleanup threshold (%d x %d + %d < %d)" % (rate, life, burst, thresh),
              rate * life + burst < thresh, (rate * life + burst, thresh))
else:
    print("note the kernel source is not beside the router source: the threshold check is left out")
check("the limit is inside what iptables accepts (rate and burst up to 10000)", 1 <= rate <= 10000 and 1 <= burst <= 10000)

# ---- the call sites
CALL = "reaper_ptb6_limit();"
check("three calls in all in firewall.c text: the definition aside, one call", fw.count(CALL) == 1, fw.count(CALL))
k = fw.find("\treaper_pbr_fw_ensure(1);\n\t" + CALL)
check("start_firewall(): right after Policy Routing's chain goes back", k > 0)
off = fw.rfind('if (!ipv6_enabled())\n\t{\n\t\teval("ip6tables", "-F");\n\t\teval("ip6tables", "-t", "mangle", "-F");', 0, k if k > 0 else len(fw))
check("start_firewall(): after the mangle step and after the IPv6-off flush", k > 0 and 0 < off < k
      and max(fw.rfind("mangle_setting(wan_if", 0, k), fw.rfind("mangle_setting2(lan_if", 0, k)) < off, (off, k))
check("qos.c: a call after each place that puts Policy Routing's chain back after a whole-table flush",
      qos.count("reaper_pbr_reassert();") == 3 and qos.count(CALL) == 3
      and len(re.findall(r"reaper_pbr_reassert\(\);[^\n]*\n\t+reaper_ptb6_limit\(\);", qos)) == 3, (qos.count("reaper_pbr_reassert();"), qos.count(CALL)))

# ---- every whole flush of the IPv6 mangle table is one of the known ones
FL = '"ip6tables", "-t", "mangle", "-F")'
found = {}
rcdir = os.path.join(src, "rc")
for f in sorted(os.listdir(rcdir)):
    if f.endswith(".c"):
        n = open(os.path.join(rcdir, f), encoding="utf-8", errors="replace").read().count(FL)
        if n: found[f] = n
check("whole flushes of the IPv6 mangle table: firewall.c x3 (both builders, IPv6 off) and qos.c x1 - a new one needs the call",
      found == {"firewall.c": 3, "qos.c": 1}, found)

# ---- why not the filter table
check("the filter table accepts related ICMPv6 before its ICMPv6 rules (so a limit there would not count them)",
      fw.count('fprintf(fp_ipv6, "-A INPUT -m state --state RELATED,ESTABLISHED -j %s\\n", logaccept);') == 2)
rf = rd("rc", "reaper_fw.c")
check("the rules engine's protective head keeps type 2 (so a limit behind the front chain would be passed by)",
      re.search(r"rfw_icmp6_keep\[\] = \{ 1, 2, 3, 4,", rf) is not None)

if fails:
    print("\n%d check(s) failed:\n  " % len(fails) + "\n  ".join(fails)); sys.exit(1)
print("all checks passed: Packet Too Big to the router is limited in the IPv6 mangle table, and put back after every rebuild of it")
