#!/usr/bin/env python3
"""The Firewall page's On/Off pill (REAPER-FW-PILL, field report on v4.5.0): only the Status tab filled it, so the page opened on
any other tab showed an empty pill. boot() now fills it from the stored setting before a tab is chosen; the Status tab's live
reading still replaces it. Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
F = os.path.join(SRC, "www", "Reaper_Firewall.asp") if SRC else ""
if not os.path.isfile(F):
    print("SKIP: no router source tree with www/Reaper_Firewall.asp (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
t = open(F, encoding="utf-8", errors="surrogateescape").read(); bad = 0
def check(n, c):
    global bad
    print(("ok   " if c else "FAIL ") + n); bad += not c
pill = re.search(r"\n\s*setPill\((\w+)\.fw_enable_x===?'1'\);", t)
check("the pill is filled from the stored setting", bool(pill))
obj = pill.group(1) if pill else "-"
check("that setting is read from nvram on the same page", re.search(r"var %s\s*=\s*\{[^{}]*?fw_enable_x:<%% nvram_get_js\(\"fw_enable_x\"\); %%>" % re.escape(obj), t) is not None)
check("before the first tab is opened", bool(pill) and re.match(r"[^\n]*\n\s*initTab\(\);", t[pill.end():]) is not None)
check("the Status tab still sets it from its live reading", len(re.findall(r"setPill\(", t)) >= 3)
sys.exit(1 if bad else 0)
