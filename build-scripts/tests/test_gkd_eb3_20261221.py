#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gkd, cheaper (review 2026-12-20 P-06 / X2, T2 EB3, 2026-12-21; REAPER-GKD-EB3).

WHY THIS EXISTS. gkd started about 100 of its 128 processes a minute for three things: `ip -6 neigh show` every 10 s
with IPv6 switched off, one `wl -i <if> assoclist` per Wi-Fi interface every 30 s (a shell and a wl each), and the
armed test of the self-heal - one shell with eight listings and three greps every 30 s. Now: no neighbour poll while
IPv6 is off; the association list asked of the driver (WLC_GET_ASSOCLIST); the armed test from one dump per table,
parsed in C, at the same 30 s (X2).
WHAT IT DOES. Compiles the parser (between REAPER-GKD-ARMED-BEGIN / -END in gkd/gkd.c) on the host and feeds it table
dumps: everything in place is armed; each of the eight things missing on its own is not (a chain, a jump, the IPv6
chains, the ebtables rule); a jump to the wrong chain or a look-alike name is not. Reads the source for the other two
changes. Exit 0 pass, 1 fail, 77 skipped (no router tree or no compiler).
"""
import os, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
G = os.path.join(SRC, "gkd", "gkd.c")
if not SRC or not os.path.isfile(G):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host compiler"); sys.exit(77)
g = open(G, encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(name)

# ---- the source
i = g.find("static void scan_ndp(long now)"); nd = g[i:g.find("\n}\n", i)]
check("no IPv6 neighbour poll while IPv6 is off (it returns before the shell)",
      'if (nvram_match("ipv6_service", "disabled"))' in nd and nd.find("ipv6_service") < nd.find("ip -6 neigh show"), nd[:300])
i = g.find("static void scan_wl(void)"); wl = g[i:g.find("\n}\n", i)]
check("the association list comes from the driver (WLC_GET_ASSOCLIST), no `wl assoclist` shell any more",
      "wl_ioctl(e->d_name, WLC_GET_ASSOCLIST, ml, sizeof(mbuf))" in wl and "assoclist 2>/dev/null" not in g
      and "cnt > GK_MAXSTA" in wl, wl[:300])
check("the interface-name guard stays in front of the call", wl.find("strspn(e->d_name") < wl.find("wl_ioctl("))
i = g.find("static int chains_armed(void)"); ca = g[i:g.find("\n}\n", i)]
check("the armed test is one shell with one dump per table, parsed in C",
      "reaper_popen_bounded(\"iptables -S" in ca and "gk_armed_parse(p)" in ca and "grep -q" not in ca, ca[:300])

# ---- the parser
a = g.index("/* REAPER-GKD-ARMED-BEGIN"); b = g.index("/* REAPER-GKD-ARMED-END */")
T = tempfile.mkdtemp(prefix="gkd_eb3_")
try:
    c = os.path.join(T, "p.c")
    open(c, "w").write("#include <stdio.h>\n#include <string.h>\n" + g[a:b] +
                       "\nint main(void) { printf(\"%d\\n\", gk_armed_parse(stdin)); return 0; }\n")
    exe = os.path.join(T, "p")
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-o", exe, c], capture_output=True, text=True)
    check("the parser compiles on the host (-Wall -Wextra -Werror)", r.returncode == 0, r.stderr[-400:])
    GOOD = {
        "f4": ["-P INPUT ACCEPT", "-N REAPER_GKF", "-N REAPER_GKI", "-N REAPER_HOOK", "-N REAPER_HOOK_F",
               "-A INPUT -j REAPER_HOOK", "-A REAPER_HOOK -i br0 -j REAPER_GKI", "-A REAPER_HOOK_F -i br0 -j REAPER_GKF",
               "-A REAPER_GKF -m mac --mac-source AA:BB:CC:DD:EE:01 -j DROP"],
        "n4": ["-P PREROUTING ACCEPT", "-N REAPER_GKN", "-A PREROUTING -i br0 -j REAPER_GKN"],
        "f6": ["-P INPUT ACCEPT", "-N REAPER_GKF", "-N REAPER_HOOK_F"],
        "n6": ["-P PREROUTING ACCEPT", "-N REAPER_GKN"],
        "eb": ["Bridge table: filter", "", "Bridge chain: FORWARD, entries: 1, policy: ACCEPT", "-j REAPER_GK"],
    }
    def dump(parts):
        return "\n".join(parts["f4"] + ["@NAT4"] + parts["n4"] + ["@F6"] + parts["f6"] + ["@NAT6"] + parts["n6"] + ["@EB"] + parts["eb"]) + "\n"
    def armed(parts):
        return subprocess.run([exe], input=dump(parts), capture_output=True, text=True).stdout.strip()
    if r.returncode == 0:
        check("everything in place: armed", armed(GOOD) == "1")
        cases = [
            ("REAPER_GKF (IPv4) missing", "f4", "-N REAPER_GKF"),
            ("REAPER_GKI missing", "f4", "-N REAPER_GKI"),
            ("the jump to REAPER_GKF in REAPER_HOOK_F missing", "f4", "-A REAPER_HOOK_F -i br0 -j REAPER_GKF"),
            ("the jump to REAPER_GKI in REAPER_HOOK missing (C-4)", "f4", "-A REAPER_HOOK -i br0 -j REAPER_GKI"),
            ("REAPER_GKN (IPv4 nat) missing", "n4", "-N REAPER_GKN"),
            ("REAPER_GKF (IPv6) missing", "f6", "-N REAPER_GKF"),
            ("REAPER_GKN (IPv6 nat) missing", "n6", "-N REAPER_GKN"),
            ("the ebtables rule missing", "eb", "-j REAPER_GK"),
        ]
        for name, part, line in cases:
            parts = {k: [l for l in v if not (k == part and l == line)] for k, v in GOOD.items()}
            check("not armed: " + name, armed(parts) == "0")
        parts = {k: list(v) for k, v in GOOD.items()}
        parts["f4"] = [l if l != "-A REAPER_HOOK -i br0 -j REAPER_GKI" else "-A REAPER_HOOK_F -i br0 -j REAPER_GKI" for l in parts["f4"]]
        check("not armed: the INPUT jump sits in the wrong front chain", armed(parts) == "0")
        parts = {k: list(v) for k, v in GOOD.items()}
        parts["f4"] = [l if l != "-N REAPER_GKF" else "-N REAPER_GKF_OLD" for l in parts["f4"]]
        check("not armed: a look-alike chain name is not the chain", armed(parts) == "0")
        parts = {k: list(v) for k, v in GOOD.items()}
        parts["n4"] = []; parts["f4"] = parts["f4"] + ["-N REAPER_GKN"]
        check("not armed: REAPER_GKN in the filter table is not the nat chain", armed(parts) == "0")
        check("not armed: no output at all (the shell failed)", subprocess.run([exe], input="", capture_output=True, text=True).stdout.strip() == "0")
finally:
    shutil.rmtree(T, ignore_errors=True)
if fails:
    print("FAILED %d check(s)" % len(fails)); sys.exit(1)
print("all checks passed: gkd asks the same questions with a fraction of the process starts")
