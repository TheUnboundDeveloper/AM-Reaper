#!/usr/bin/env python3
"""Broadcom's radio power-cycle helper wifi_dsps.sh is not put into the image (REAPER-WIFI-DSPS-OUT).

WHY. The helper was added early in the v4.1.0 work so that a radio whose firmware crashed would be power-cycled instead of the
whole Wi-Fi driver being reloaded. Two things were found afterwards. The helper runs, as root, files under fixed
names in the shared /tmp, and it is started before every radio operation once two such files exist -
a process that is not root became root at the next Wi-Fi restart. And the crash recovery never used it: after a
crash the helper is handed a name that is no interface, answers "not initialized", and the driver reload runs
11 seconds later, as before.

WHAT CHANGED. targets/buildFS no longer installs the file (it removes a staged copy), reaper_verify fails an image
that carries it, and the image marker that demanded it is gone.

WHAT IT DOES. Static checks on the build script, the verifier and the marker manifest.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import glob, os, re, sys

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

HERE = os.path.dirname(os.path.abspath(__file__))
BS = os.path.dirname(HERE)
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
plat = sorted(glob.glob(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.*", "targets", "buildFS"))) if SRC else []

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

# 2026-12-13 (surface review): the two checks on this repository's own files first. The skip for "no router tree"
# stood above them, so where only this repository is checked out (the hygiene job) nothing of this test ran.
ver = open(os.path.join(BS, "reaper_verify.sh"), encoding="utf-8").read()
a = ver.find('if [ -e "$FS/usr/sbin/wifi_dsps.sh" ]'); b = ver.find('fail "dsps-helper"'); c = ver.find('pass "dsps-helper"')
check("reaper_verify fails an image that carries the helper, passes one without", 0 < a < b < c, (a, b, c))

mk = open(os.path.join(BS, "verify_markers.txt"), encoding="utf-8").read()
lines = [l for l in mk.split("\n") if l and not l.startswith("#") and "wifi_dsps" in l]
check("the marker manifest no longer demands the helper", not lines, lines)

if not plat:
    if fails:
        print("\n%d check(s) failed:" % len(fails))
        for f in fails:
            print("  - " + f)
        sys.exit(1)
    skip("the checks on this repository passed; no router tree with a platform targets/buildFS for the rest (argv[1] or REAPER_ROUTER_SRC)")

bf = open(plat[0], encoding="latin1").read()
code = "\n".join(l for l in bf.split("\n") if not l.lstrip().startswith("#"))
check("buildFS: no line installs wifi_dsps.sh", not re.search(r"\b(install|cp|ln)\b[^\n]*wifi_dsps\.sh", code),
      re.findall(r"[^\n]*wifi_dsps\.sh[^\n]*", code))
check("buildFS: a staged copy is removed", "rm -f $R_FS/usr/sbin/wifi_dsps.sh" in code)
check("buildFS: the hunk says why (REAPER-WIFI-DSPS-OUT)", "REAPER-WIFI-DSPS-OUT" in bf)

# nothing in the open router tree installs it under another name either
hits = []
for mk in glob.glob(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.*", "bcmdrivers", "broadcom", "net", "wl", "impl*", "main",
                                 "components", "apps", "utils", "Makefile")) + [os.path.join(SRC, "Makefile")]:
    if os.path.isfile(mk):
        for n, line in enumerate(open(mk, encoding="latin1"), 1):
            if "wifi_dsps" in line and not line.lstrip().startswith("#"):
                hits.append("%s:%d" % (os.path.basename(os.path.dirname(mk)), n))
check("no Makefile of the router tree or the Wi-Fi tools folder installs it", not hits, hits)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
