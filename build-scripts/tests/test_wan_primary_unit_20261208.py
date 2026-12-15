#!/usr/bin/env python3
"""WAN primary unit (2026-12-08, field report on v4.0.0-beta, RT-BE86U PPPoE + USB fail-over): the dashboard
Internet card, the header pill and rwatch's PPPoE re-dial pick the primary unit by the per-unit wanN_primary flags.

They read the unindexed nvram wan_primary. On the reporter's router it read 1 while wan0_primary=1 and
wan1_primary=0 (wans_mode=fb, wan0 up, wan1 idle), so every live poll after the first render picked the idle USB
unit and said Disconnected. The firmware itself reads the per-unit flags (wan_primary_ifunit() in
shared/rtstate.c, get_wan_unit(), wanduck), so the pages and rwatch now do too: the first unit whose wanN_primary is
"1", otherwise the unit the page was rendered with (rwatch: unit 0). reaper_diag prints the per-unit flags beside
wan_primary so a mismatch shows in a report.

Exit 0 pass, 1 fail, 77 skipped (no router source tree; the run part needs node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "www", "Main_ReaperDash.asp")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

DASH = rd("www/Main_ReaperDash.asp")
SHELL = rd("www/reaper_shell.asp")
RW = rd("rc/rwatch.c")
DIAG = rd("others/reaper_diag")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

HELPER = re.compile(r"function primaryUnit\(j, dflt\)\{\s*for\(var u=0; u<2; u\+\+\)\{ if\(j\['wan'\+u\+'_primary'\]==='1'\) return String\(u\); \}\s*return String\(dflt\);\s*\}")
check("dashboard: primaryUnit() helper present", bool(HELPER.search(DASH)))
check("shell: primaryUnit() helper present (same body)", bool(HELPER.search(SHELL)))
check("dashboard poll asks for wan0_primary + wan1_primary, not wan_primary",
      "var HK=['wan0_primary','wan1_primary'," in DASH and "'wan_primary'" not in DASH)
check("dashboard poll picks the unit through primaryUnit(j, SSI.wan_unit)",
      "var pu=primaryUnit(j, SSI.wan_unit);" in DASH and "j.wan_primary" not in DASH)
check("shell poll asks for wan0_primary + wan1_primary, not wan_primary",
      "hook=nvram_get(wan0_primary)%3bnvram_get(wan1_primary)%3b" in SHELL and "nvram_get(wan_primary)" not in SHELL)
check("shell poll picks the unit through primaryUnit(j, get_wan_unit())",
      "var pu=primaryUnit(j, '<% get_wan_unit(); %>');" in SHELL and "j.wan_primary" not in SHELL)
check("rwatch PPPoE re-dial reads the per-unit flags, never the unindexed wan_primary",
      'BU=0; [ \\"$(_nv wan0_primary)\\" = 1 ] || { [ \\"$(_nv wan1_primary)\\" = 1 ] && BU=1; }' in RW
      and not re.search(r"_nvc? wan_primary\b", RW))
check("reaper_diag dual-WAN line prints wan0_primary and wan1_primary beside wan_primary",
      "wan0_primary=$(nvram get wan0_primary 2>/dev/null) wan1_primary=$(nvram get wan1_primary 2>/dev/null)" in DIAG)

# run the page helper with the reporter's live values
m = HELPER.search(DASH)
node = shutil.which("node") or shutil.which("nodejs")
if m and node:
    cases = {
        "field": [{"wan_primary": "1", "wan0_primary": "1", "wan1_primary": "0"}, "0"],
        "failover": [{"wan_primary": "1", "wan0_primary": "0", "wan1_primary": "1"}, "0"],
        "empty": [{"wan0_primary": "", "wan1_primary": ""}, "1"],
        "missing": [{}, "0"],
        "none": [{"wan0_primary": "0", "wan1_primary": "0"}, "1"],
    }
    js = m.group(0) + "\nvar C=" + json.dumps(cases) + ", o={};\nfor(var k in C) o[k]=primaryUnit(C[k][0], C[k][1]);\nconsole.log(JSON.stringify(o));\n"
    d = tempfile.mkdtemp(prefix="wanprim_")
    f = os.path.join(d, "t.js")
    open(f, "w", newline="\n").write(js)
    r = subprocess.run([node, f], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    shutil.rmtree(d, ignore_errors=True)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = None
    check("helper runs", o is not None, r.stdout)
    if o is not None:
        check("the field box (wan_primary=1, wan0_primary=1, wan1_primary=0) reads unit 0", o["field"] == "0", o["field"])
        check("a real fail-over (wan1_primary=1) reads unit 1", o["failover"] == "1", o["failover"])
        check("empty flags fall back to the rendered unit", o["empty"] == "1", o["empty"])
        check("missing keys fall back to the rendered unit", o["missing"] == "0", o["missing"])
        check("no flag set falls back to the rendered unit", o["none"] == "1", o["none"])
elif m:
    print("note: node not found - the run part is skipped")

# rwatch line under sh: fake _nv
sh = shutil.which("sh")
lm = re.search(r'"  BU=0; \[ .*?\\n"', RW)
if sh and lm:
    line = json.loads(lm.group(0)).strip()
    res = {}
    for tag, w0, w1 in (("field", "1", "0"), ("fo", "0", "1"), ("none", "0", "0"), ("empty", "", "")):
        prog = '_nv() { case "$1" in wan0_primary) echo "%s" ;; wan1_primary) echo "%s" ;; esac; }\n%s\necho "$BU"\n' % (w0, w1, line)
        r = subprocess.run([sh, "-c", prog], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        res[tag] = r.stdout.strip()
    check("rwatch BU under sh: field 0, fail-over 1, no flag 0, empty 0",
          res == {"field": "0", "fo": "1", "none": "0", "empty": "0"}, res)

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: the WAN status and the PPPoE re-dial read the per-unit primary flags")
