#!/usr/bin/env python3
"""Encrypted DNS: the DHCP option 162 log line says what changed (REAPER-DNR-LOGWHY, 2026-11-28).

WHY THIS EXISTS. rc/encdns.c restarts dnsmasq when what it should publish differs from what the running config
publishes. The compared record is "<name> <dot> <doh>" with DNS Director's digest after it, so a DNS Director rule
change alone is a difference: the restart is right (the option's device tags changed), but the log said "automatic
setup for devices (DHCP option 162) is offered" as if the offer had just been switched on.

THE RULE. Nothing to publish = "is withdrawn". Same name and the same two protocols on both sides = the offer stayed
and only the devices it goes to changed: the line names DNS Director. Anything else = "is offered".

WHAT IT RUNS. The real red_dnr_why() is cut out of rc/encdns.c and compiled on the host.

Exit 0 pass, 1 fail, 77 skipped (no router source tree or no host C compiler)."""
import os, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
ENC = os.path.join(SRC, "rc", "encdns.c") if SRC else ""
if not ENC or not os.path.isfile(ENC):
    skip("no router source tree with rc/encdns.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

enc = open(ENC, encoding="utf-8", errors="surrogateescape").read()
a = enc.find("static const char *red_dnr_why(const char *want, const char *have)")
b = enc.find("/* after rednsd was started, stopped or refreshed", a + 1) if a >= 0 else -1
why = enc[a:b] if 0 <= a < b else ""

# ---------------------------------------------------------------- source pins
check("the helper exists, once", enc.count("static const char *red_dnr_why(const char *want, const char *have)") == 1 and why)
NEW = 'logmessage("rednsd", "automatic setup for devices (DHCP option 162) %s", red_dnr_why(want, have));'
check("both log lines (the sync after a rednsd change, the five-minute watch) ask the helper", enc.count(NEW) == 2, enc.count(NEW))
check("no log line decides from the wanted state alone any more", '*want ? "is offered" : "is withdrawn"' not in enc)

# ---------------------------------------------------------------- behaviour: the real function on the host
tmp = tempfile.mkdtemp(prefix="dnrwhy")
try:
    c = os.path.join(tmp, "t.c"); x = os.path.join(tmp, "t")
    open(c, "w").write('#include <stdio.h>\n#include <string.h>\n' + why +
                       '\nint main(int argc, char **argv) { if (argc != 3) return 2; puts(red_dnr_why(argv[1], argv[2])); return 0; }\n')
    r = subprocess.run([CC, "-Wall", "-Werror", "-o", x, c], capture_output=True, text=True)
    check("the real helper compiles on the host without a warning", r.returncode == 0, r.stderr)
    if r.returncode == 0:
        def w(want, have):
            return subprocess.run([x, want, have], capture_output=True, text=True).stdout.strip()
        STAY = "stays offered: the devices it goes to changed (DNS Director or a VPN rule)"
        N = "myhome.asuscomm.com"
        CASES = [
            ("nothing to publish any more", "", N + " 1 1", "is withdrawn"),
            ("nothing to publish, a DNS Director part recorded", "", N + " 1 1 0a1b2c3d", "is withdrawn"),
            ("first offer (no record yet)", N + " 1 1", "", "is offered"),
            ("a rule added (digest appears)", N + " 1 1 0a1b2c3d", N + " 1 1", STAY),
            ("a rule changed (digest differs)", N + " 1 1 0a1b2c3d", N + " 1 1 99999999", STAY),
            ("the last rule removed (digest gone)", N + " 1 1", N + " 1 1 0a1b2c3d", STAY),
            ("a protocol switched on together with a rule change", N + " 1 1 0a1b2c3d", N + " 1 0", "is offered"),
            ("a protocol switched off", N + " 1 0", N + " 1 1", "is offered"),
            ("the published name changed", "other.example.org 1 1", N + " 1 1", "is offered"),
            ("a record that cannot be read", N + " 1 1", "garbage", "is offered"),
        ]
        for name, want, have, exp in CASES:
            got = w(want, have)
            check("log: " + name + " -> " + exp, got == exp, got)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
