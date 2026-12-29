#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Small fixes of the 2026-12-20 check (plan Phase A): C-B3, B-B3.

WHY THIS EXISTS.
  C-B3  the port-forward source reader (shared/reaper_fwdsrc.h) passed "192.0.2.010" to inet_aton, which reads a part
        with a leading zero as octal: the forward opened to 192.0.2.8, and the posture card and the walker (same reader)
        agreed on the wrong address. A part, a prefix length or a range end with a leading zero is now refused, the
        rule Warden and the engine follow since F-10.
  B-B3  the setup wizard (QIS_V3/QIS_wizard.htm, the one kept stock page with password boxes) did not load the
        autofill guard every other such page loads (/reaper_util.js).

WHAT IT DOES. Builds reaper_fwdsrc() on this machine and runs a table of inputs; pins the wizard's script line.
Exit 0 pass, 1 fail, 77 skipped (no router tree, or no gcc).
"""
import os, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "shared", "reaper_fwdsrc.h")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("gcc"):
    print("SKIP: no gcc"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

qis = open(os.path.join(SRC, "www", "sysdep", "FUNCTION", "QIS_V3", "QIS_wizard.htm"), encoding="utf-8", errors="replace").read()
check("B-B3: the setup wizard loads the autofill guard", qis.count('<script type="text/javascript" src="/reaper_util.js"></script>') == 1)

CASES = [  # input, kind (-1 bad, 0 any, 1 addr, 2 range), text - documentation ranges only (lean personal-data gate)
    ("192.0.2.010", -1, ""), ("192.0.02.1", -1, ""), ("0192.0.2.1", -1, ""), ("198.51.100.4/08", -1, ""), ("192.0.2.0-010", -1, ""),
    ("192.0.2.10", 1, "192.0.2.10"), ("203.0.113.100", 1, "203.0.113.100"), ("192.0.2.0/24", 1, "192.0.2.0/24"), ("198.51.100.4/8", 1, "198.51.100.4/8"),
    ("192.0.2.0-10", 2, "192.0.2.0-192.0.2.10"), ("198.51.100.0-198.51.100.255", 2, "198.51.100.0-198.51.100.255"), ("0.0.0.0", 0, ""), ("192.0.2.4/0", 0, ""),
    ("", 0, ""), ("ALL", 0, ""), ("192.0.2", -1, ""), ("192.0.2.4/255.255.255.0", 1, "192.0.2.4/24")]
H = '#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include "%s"\nint main(int c, char **v) { char o[64]; int i; for (i = 1; i < c; i++) { int k = reaper_fwdsrc(v[i], o, sizeof(o)); printf("%%d|%%s\\n", k, o); } return 0; }\n'
T = tempfile.mkdtemp(prefix="t1m_")
try:
    c = os.path.join(T, "t.c"); open(c, "w").write(H % os.path.join(SRC, "shared", "reaper_fwdsrc.h"))
    exe = os.path.join(T, "t")
    r = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-o", exe, c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    check("C-B3: the reader builds for this machine with no warning", r.returncode == 0 and not r.stdout.strip(), r.stdout.decode("utf-8", "replace"))
    if r.returncode == 0:
        out = subprocess.run([exe] + [x[0] for x in CASES], stdout=subprocess.PIPE).stdout.decode().splitlines()
        for (inp, kind, text), got in zip(CASES, out):
            check("C-B3: %r -> %d %r" % (inp, kind, text), got == "%d|%s" % (kind, text), got)
finally:
    shutil.rmtree(T, ignore_errors=True)

# ---- BA9 (F-B1 / F-3, owner D2): the VPN address lookup runs only from the status page's Refresh, over HTTPS
si = open(os.path.join(SRC, "httpd", "sysinfo.c"), encoding="utf-8", errors="replace").read()
vs = open(os.path.join(SRC, "www", "Reaper_VPNStatus.asp"), encoding="utf-8", errors="replace").read()
gt = os.path.join(SRC, "rom", "apps_scripts", "gettunnelip.sh"); gts = open(gt, encoding="utf-8").read()
check("F-3: sysinfo looks up only for a request carrying rp_lookup=1 (the Refresh button), before the rate limit",
      'if (strcmp(get_cgi("rp_lookup") ? : "", "1"))\n\t\treturn;\n\tif (last[p][instance] && now - last[p][instance] < 60)' in si)
check("F-3: the page sends it only after Refresh, for one poll",
      "on('refreshbtn', 'click', function(){ LOOKUP = true; poll(); });" in vs and "(LOOKUP ? '?rp_lookup=1' : '')" in vs and "LOOKUP = false;" in vs)
check("F-B1: HTTPS only, no redirect, 64 bytes at most", 'http_servers="https://api.ipify.org https://ident.me"' in gts
      and "--proto =https --max-redirs 0 --max-filesize 64" in gts)
T2 = tempfile.mkdtemp(prefix="gti_")
try:
    def gti(answer, inst="2", proto="openvpn"):
        st = os.path.join(T2, "nv"); open(st, "w").close()
        open(os.path.join(T2, "curl"), "w").write("#!/bin/sh\nprintf '%s' '" + answer + "'\n")
        open(os.path.join(T2, "nvram"), "w").write('#!/bin/sh\necho "$*" >> "' + st + '"\n')
        os.chmod(os.path.join(T2, "curl"), 0o755); os.chmod(os.path.join(T2, "nvram"), 0o755)
        body = gts.replace("/usr/sbin/curl", os.path.join(T2, "curl"))
        sc = os.path.join(T2, "g.sh"); open(sc, "w").write(body)
        subprocess.run(["sh", sc, inst, proto, "http"], env=dict(os.environ, PATH=T2 + ":" + os.environ["PATH"]), capture_output=True, timeout=30)
        return open(st).read().strip()
    check("F-B1: an IPv4 answer is stored, quoted as one argument", gti("203.0.113.7") == "set vpn_client2_rip=203.0.113.7", gti("203.0.113.7"))
    check("F-B1: WireGuard stores under its own name", gti("198.51.100.4", "3", "wireguard") == "set wgc3_rip=198.51.100.4")
    for bad in ("<html>nope</html>", "192.0.2.4;reboot", "", "unknown", "192.0.2"):
        check("F-B1: an answer that is no address stores nothing (%r)" % bad, gti(bad) == "", gti(bad))
    check("F-B1: an instance out of 1-7 stores nothing", gti("203.0.113.7", "9") == "")
finally:
    shutil.rmtree(T2, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
