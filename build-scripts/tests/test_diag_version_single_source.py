#!/usr/bin/env python3
"""The diagnostics version has one source (maintainer tooling item 14, owner 2026-12-08).

The version is the `VER="REAPER-DIAG vX.Y.Z"` line of others/reaper_diag. The v1.3.63 bump of 2026-12-08 had to edit
13 tests, the marker file, the script and the page; now the tests read the line through tests/diag_ver.py and the build
marker is version-agnostic, so a bump edits two lines in the tree: VER in the script and the version on the page.

This test keeps it that way:
  - the script has exactly one well-formed VER line, and its header comment names the same version;
  - the Diagnostics page shows that version;
  - the marker file carries the version-agnostic diag marker and no versioned one;
  - no test and no marker hard-codes a diag version (they ask diag_ver instead).
Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import diag_ver

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "others", "reaper_diag")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)
D = open(os.path.join(SRC, "others", "reaper_diag"), encoding="utf-8").read()
A = open(os.path.join(SRC, "www", "Reaper_Diag.asp"), encoding="utf-8").read()
BS = os.path.dirname(HERE)
M = open(os.path.join(BS, "verify_markers.txt"), encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

v = diag_ver.version(D)
check("the script has exactly one well-formed VER line", v is not None and len(diag_ver.VER_RE.findall(D)) == 1, v)
head = "\n".join(D.splitlines()[:6])
check("the script's header comment names the same version", v is not None and ("#  %s (" % v) in head, head[:200])
check("the Diagnostics page shows the script's version", diag_ver.page_span(D) in A
      and len(re.findall(r"REAPER-DIAG v\d+\.\d+\.\d+</span>", A)) == 1)
check("the marker file carries the version-agnostic diag marker and no versioned one",
      'usr/sbin/reaper_diag|VER="REAPER-DIAG v|1' in M.splitlines() and not re.search(r"REAPER-DIAG v\d+\.\d+\.\d+", M))
hard = []
for fn in sorted(os.listdir(HERE)):
    if not fn.endswith(".py") or fn in ("diag_ver.py", os.path.basename(__file__)):
        continue
    t = open(os.path.join(HERE, fn), encoding="utf-8", errors="replace").read()
    for m in re.finditer(r"REAPER-DIAG v\d+[.\\]+\d+[.\\]+\d+", t):
        hard.append("%s: %s" % (fn, m.group(0)))
check("no test hard-codes a diag version (they ask tests/diag_ver.py)", not hard, hard[:8])

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: the diag version has one source (%s)" % v)
