#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reaper's nat chains are put back when the WAN-down redirect rules load (REAPER-NAT-REASSERT-WANDOWN, 2026-12-18).

WHY THIS EXISTS. When the WAN goes down the router loads /tmp/redirect_rules (the "no Internet" page) with
iptables-restore, which REPLACES the nat table. That file holds stock chains only. start_nat_rules() puts Reaper's
chains back after its own restore (guests' DNS redirect REAPER_GUN, the rules engine's chains, Gatekeeper's
REAPER_GKN); stop_nat_rules() did not. Router reading 2026-12-18: REAPER_GKN (38 rules) in the live table, absent
from the redirect file. So for as long as the WAN was down a held device's DNS went to the real resolver path and a
guest's DNS was no longer forced to the guest resolver (review 2026-11-30, section 5).

WHAT IT DOES. Pins that stop_nat_rules() makes the same three calls as start_nat_rules(), in the same order, after
the restore and before the "load refused" return, and that its two early returns still come first (nothing is
loaded there, so nothing is to be put back). Pins the facts the change relies on: the redirect file's writer names
no Reaper chain, and each of the two chain generators puts its jump at the HEAD of PREROUTING, so Reaper's rules are
met before the redirect page's. Then a small model of the nat table shows the order a packet meets.
Exit 0 pass, 1 fail, 77 skipped (no router tree: argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
"""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    print("SKIP: no router source tree"); sys.exit(77)
def read(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="replace").read()
svc, fw, guest, gk = read("rc/services.c"), read("rc/firewall.c"), read("rc/reaper_guest.c"), read("rc/gatekeeper.c")

fails = []
def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name)

a = svc.find("\nint start_nat_rules(void)\n")
b = svc.find("\nint stop_nat_rules(void)\n", a)
start = svc[a:b] if 0 < a < b else ""
stop = svc[b:svc.find("\n}\n", b) + 3] if b > 0 else ""
check("both functions are found", bool(start) and bool(stop))
CALLS = ["reaper_guest_nat_reassert();", "reaper_fw_nat_reassert();", "gk_nat_reassert();"]
def order(b): return [c for c in re.findall(r"\b(?:reaper_guest_nat_reassert|reaper_fw_nat_reassert|gk_nat_reassert)\(\);", b)]
check("start_nat_rules: the three reasserts, once each, in the known order", order(start) == CALLS)
check("stop_nat_rules: the same three, once each, in the same order", order(stop) == CALLS)
r = stop.find('eval("iptables-restore", REDIRECT_RULES)')
c0 = stop.find(CALLS[0]); c2 = stop.find(CALLS[2]); bad = stop.find("if (ret != 0)")
check("stop_nat_rules: they come after the restore and before the 'load refused' return",
      0 < r < c0 < c2 < bad)
check("stop_nat_rules: the guest call is under RTCONFIG_MULTILAN_CFG, as in start_nat_rules",
      "#ifdef RTCONFIG_MULTILAN_CFG\n\treaper_guest_nat_reassert();\n#endif\n\treaper_fw_nat_reassert();\n\tgk_nat_reassert();" in stop)
e1 = stop.find("if (nat_state == NAT_STATE_REDIRECT)"); e2 = stop.find('if (!nvram_get_int("nat_redirect_enable"))')
check("stop_nat_rules: the two early returns still come before the restore (nothing loaded, nothing put back)",
      0 < e1 < e2 < r)
check("the marker is in the source", "REAPER-NAT-REASSERT-WANDOWN" in stop)
# 2026-12-27 (built for _r12, after REAPER-NAT-HEAD of 12-20): the fixed order of the three jumps, as in start_nat_rules()
check("both functions put the jumps in their fixed order after the reasserts (reaper_nat_head)",
      stop.count("reaper_nat_head();") == 1 and c2 < stop.find("reaper_nat_head();") < bad
      and start.count("reaper_nat_head();") == 1 and start.rfind(CALLS[2]) < start.find("reaper_nat_head();"))

a = fw.find("fopen(REDIRECT_RULES")
writer = fw[a:a + 6000]
check("firewall.c: the redirect file's writer is found and names no Reaper chain (so they must be put back)",
      a > 0 and "REAPER_" not in writer and "--to-ports 9053" in writer)
check("reaper_guest.c: the guests' jump is put at the head of PREROUTING",
      "echo '-I PREROUTING 1 -j REAPER_GUN'" in guest)
check("gatekeeper.c: Gatekeeper's jump is put at the head of PREROUTING",
      re.search(r"-I PREROUTING 1 -i [^\n]{0,40}-j REAPER_GKN", gk) is not None)

# ---- a model: the table after the redirect file, then after the reasserts -------------------------------------
REDIRECT = """-A PREROUTING -d 192.0.2.71 -j VSERVER
-A PREROUTING -i br+ -p udp -m udp --dport 53 -j DNSFILTER
-A PREROUTING -i br+ -p tcp -m tcp --dport 53 -j DNSFILTER
-A PREROUTING ! -d 192.168.50.0/24 -p tcp --dport 80 -j DNAT --to-destination 192.168.50.1:18017
-A PREROUTING -p udp --dport 53 -j DNAT --to-destination 192.168.50.1:18018""".split("\n")
def match(rule, pkt):
    m = re.search(r"-i (\S+)", rule)
    if m:
        want = m.group(1)
        if not (pkt["in"] == want or (want.endswith("+") and pkt["in"].startswith(want[:-1]))): return False
    m = re.search(r"-p (\S+)", rule)
    if m and m.group(1) != pkt["proto"]: return False
    m = re.search(r"--dport (\d+)", rule)
    if m and int(m.group(1)) != pkt["dport"]: return False
    if "-d 192.0.2.71" in rule: return False
    return True
def first(table, pkt):
    for rule in table:
        if match(rule, pkt): return rule.split("-j ", 1)[1]
    return "ACCEPT"
held = {"in": "br0", "proto": "udp", "dport": 53}
gdns = {"in": "br52", "proto": "udp", "dport": 53}
before = list(REDIRECT)
check("model, before the change: a held device's DNS meets the stock chain, not Gatekeeper's", first(before, held) == "DNSFILTER")
check("model, before the change: a guest's DNS meets the stock chain, not the guests' own", first(before, gdns) == "DNSFILTER")
after = list(REDIRECT)
after.insert(0, "-A PREROUTING -j REAPER_GUN")          # reaper_guest_nat_reassert: -I PREROUTING 1
after.insert(0, "-A PREROUTING -i br0 -j REAPER_GKN")   # gk_nat_reassert: -I PREROUTING 1, the later call ends on top
check("model, after: a held device's DNS meets Gatekeeper's chain first", first(after, held) == "REAPER_GKN")
check("model, after: a guest's DNS meets the guests' chain first (Gatekeeper's jump is for the main bridge only)",
      first(after, gdns) == "REAPER_GUN")
check("model, after: the redirect page's own rules are all still there, in their order", after[2:] == REDIRECT)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
