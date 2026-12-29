#!/usr/bin/env python3
"""Row menus of one width, and a server box that keeps its length (owner, 2026-12-22, test image _r10).

WHY. A browser sizes a select by its own options. The Gatekeeper rows do not all have the same options (the router-services
entry is there for internet-only and guest devices only), so the menus at the right were 103, 143 and 149 px wide side by
side, and a box changed its length with its row's state. The server box of the speed test grew from 200 to 600 px when the
server list arrived.

WHAT IT CHECKS. Every option text a row menu can have is in the list the shared width is measured from (so a new option
cannot bring the ragged column back), the stylesheets use that width, and the speed test's boxes have a length of their own
that no option can stretch. Exit 0 pass, 1 fail, 77 skipped."""
import os, re, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
W = os.path.join(SRC, "www")
if not SRC or not os.path.isfile(os.path.join(W, "Reaper_GK.asp")):
    print("SKIP: no router source tree"); sys.exit(77)
fails = []
def check(n, c, d=""):
    print(("ok   " if c else "FAIL ") + n + (" :: " + str(d)[:400] if d and not c else ""))
    if not c: fails.append(n)
def rd(f): return open(os.path.join(W, f), encoding="utf-8").read()
gk, dv, sp, kit = rd("Reaper_GK.asp"), rd("Reaper_Devices.asp"), rd("Reaper_Speed.asp"), rd("reaper/rp.js")
row = gk[gk.index('<select class="rowsel"'):]; row = row[:row.index("</select>")]
opts = set(re.findall(r"<option[^>]*><#(\w+)#>", row))
m = re.search(r"rp\.selWidth\('rowsel', \[(.*?)\]\)", gk)
have = set(re.findall(r"<#(\w+)#>", m.group(1))) if m else set()
check("Gatekeeper: the width is measured from every option a row can have", len(opts) >= 7 and have == opts, (sorted(opts), sorted(have)))
check("Gatekeeper: the row menu uses it", ".rowsel{width:var(--selw-rowsel,auto);" in gk)
a = dv.index("var gkopts = ["); seg = dv[a:dv.index("'</select>'", a)]
opts = set(re.findall(r"T\('(RDEV_\d+)'\)", seg))
m = re.search(r"rp\.selWidth\('acc', \[(.*?)\]", dv)
have = set(re.findall(r"RDEV_\d+", m.group(1))) if m else set()
check("Devices: the width is measured from every option a row can have", len(opts) == 5 and have == opts, (sorted(opts), sorted(have)))
check("Devices: the row menu uses it", "select.acc{width:var(--selw-acc,auto);" in dv)
check("kit: measured again when the web font is in", "rp.selWidth = function(cls, labels){" in kit and "document.fonts.ready.then(measure)" in kit)
check("Speed test: the boxes have a length of their own and shrink on a narrow screen", ".srvrow select{flex:0 1 420px;width:100%;min-width:0;max-width:420px;" in sp and "minmax(0,1fr)" in sp)
r = re.search(r"\.srvrow select\{([^}]*)\}", sp)
check("Speed test: the boxes are dark like the kit's", bool(r) and "background:#000" in r.group(1) and "color:var(--bone)" in r.group(1))
print("\n%d failure(s)" % len(fails)); sys.exit(1 if fails else 0)
