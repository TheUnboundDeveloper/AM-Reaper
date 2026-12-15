#!/usr/bin/env python3
"""Rules engine: the per-source rate limit is held to what iptables accepts (REAPER-RFW-RATECAP, 2026-12-12).

WHY THIS EXISTS. A rule of the rules engine may carry a per-source rate ("20/sec"), emitted as
`-m hashlimit --hashlimit-above <rate>`. rfw_valid_rate() (rc/reaper_fw.c) took up to 1000000 of any unit, but the
iptables this model ships (1.4.x) has only hashlimit revision 1, whose parser refuses a rate above
XT_HASHLIMIT_SCALE (10000) per second with "Rate too fast" (libxt_hashlimit.c parse_rate). So 20000/sec passed the
page and the engine, and failed in iptables at load: the rule silently missing (review 2026-11-30, section 5).
The ceiling is now per unit: 10000/sec, 600000/min (the same rate), 1000000/hour (as before); the page checks the
same before saving, and a stored rule above it is dropped at generation with a log line that names the limits.

WHAT IT DOES. Reads the bound from the tree's own iptables sources (the scale and the "too fast" test), cuts
rfw_valid_rate() out of rc/reaper_fw.c and runs it on the host against the edges, pins the log line, and runs the
page's rfwRateOk() in node against the same edges.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_fw.c")):
    skip("no router tree with rc/reaper_fw.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
NODE = shutil.which("node") or shutil.which("nodejs")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def rd(*p):
    f = os.path.join(SRC, *p)
    return open(f, encoding="latin1").read() if os.path.isfile(f) else ""

# Edges: (value, accepted)
CASES = [("", True), ("1/sec", True), ("20/sec", True), ("10000/sec", True), ("10001/sec", False),
         ("20000/sec", False), ("600000/min", True), ("600001/min", False), ("1000000/hour", True),
         ("1000001/hour", False), ("0/sec", False), ("5/day", False), ("abc", False), ("/sec", False),
         ("10/sec ", False), ("10/Sec", False), ("99999999999/hour", False)]

# ---------------------------------------------------------------- the bound, from the tree's own iptables
hdr = rd("iptables-1.4.x", "include", "linux", "netfilter", "xt_hashlimit.h")
m = re.search(r"#define\s+XT_HASHLIMIT_SCALE\s+(\d+)", hdr)
scale = int(m.group(1)) if m else 0
check("iptables 1.4.x: XT_HASHLIMIT_SCALE read from the tree", scale > 0, hdr[:200])
lib = rd("iptables-1.4.x", "extensions", "libxt_hashlimit.c")
check("iptables 1.4.x: parse_rate refuses a rate above the scale per unit ('Rate too fast')",
      "r / ud->mult > XT_HASHLIMIT_SCALE" in lib and "Rate too fast" in lib)
check("iptables 1.4.x: hashlimit has no revision above 1 (so the 1.8 'v2' scale never applies here)",
      not re.search(r"\.revision\s*=\s*[2-9]", lib))

fw = rd("rc", "reaper_fw.c")
defs = dict((k, v) for k, v in re.findall(r"#define\s+(RFW_RATE_MAX_\w+)\s+(.+)", fw))
check("rc: per-unit ceilings defined", set(defs) >= {"RFW_RATE_MAX_SEC", "RFW_RATE_MAX_MIN", "RFW_RATE_MAX_HOUR"}, defs)
sec = int(defs.get("RFW_RATE_MAX_SEC", "0").strip()) if defs.get("RFW_RATE_MAX_SEC", "").strip().isdigit() else 0
check("rc: the /sec ceiling is within what iptables accepts (<= XT_HASHLIMIT_SCALE)", 0 < sec <= scale, (sec, scale))
check("rc: the /min ceiling is the /sec one times 60", defs.get("RFW_RATE_MAX_MIN", "").replace(" ", "") == "(RFW_RATE_MAX_SEC*60)")
check("rc: the old flat 1000000 ceiling of every unit is gone", "if (n > 1000000) return 0;" not in fw)
check("rc: the drop line names the limits",
      'invalid rate (or above the firewall\'s limit of %d/sec, %d/min, %d/hour) - rule DROPPED' in fw)

# ---------------------------------------------------------------- rfw_valid_rate() on the host
a = fw.find("#define RFW_RATE_MAX_SEC")
b = fw.find("\n}\n", fw.find("static int rfw_valid_rate(const char *s)"))
body = fw[a:b + 3] if 0 <= a < b else ""
check("rc: rfw_valid_rate() and its ceilings cut out", "static int rfw_valid_rate" in body)
if CC and body:
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "t.c")
        with open(c, "w") as f:
            f.write("#include <stdio.h>\n#include <string.h>\n#include <ctype.h>\n" + body +
                    "\nint main(int c, char **v){ int i; for (i = 1; i < c; i++) printf(\"%d\\n\", rfw_valid_rate(v[i])); return 0; }\n")
        exe = os.path.join(td, "t")
        r = subprocess.run([CC, "-Wall", "-Werror", "-o", exe, c], capture_output=True, text=True)
        check("host: rfw_valid_rate() compiles (-Wall -Werror)", r.returncode == 0, r.stderr)
        if r.returncode == 0:
            out = subprocess.run([exe] + [v for v, _ in CASES], capture_output=True, text=True).stdout.split()
            for (v, want), got in zip(CASES, out):
                check("host: rfw_valid_rate(%r) = %d" % (v, int(want)), got == str(int(want)), got)
else:
    print("note: no C compiler - host run skipped")

# ---------------------------------------------------------------- the page
page = rd("www", "Reaper_Firewall.asp")
fa = page.find("function rfwRateOk(v){")
fb = page.find("\n}\n", fa)
fn = page[fa:fb + 3] if 0 <= fa < fb else ""
check("page: rfwRateOk() present with the same ceilings", "cap={sec:10000,min:600000,hour:1000000}" in fn, fn)
check("page: the rule form checks the rate with rfwRateOk()", "if(r[9]&&!rfwRateOk(r[9]))return bad(`<#RFW_67#>`);" in page)
check("page: the shape-only rate check is gone", "!/^\\d+\\/(sec|min|hour)$/.test(r[9])" not in page)
if NODE and fn:
    js = fn + "\nvar C=%s;var o=C.map(function(c){return rfwRateOk(c[0])===c[1]?'ok':'bad:'+c[0];});console.log(o.join(' '));\n" % (
        "[" + ",".join("[%s,%s]" % (repr(v), "true" if w else "false") for v, w in CASES if v) + "]")
    # (the empty value = no limit: the page never calls rfwRateOk() for it, the engine accepts it)
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t.js")
        open(p, "w").write(js)
        r = subprocess.run([NODE, p], capture_output=True, text=True)
        check("node: rfwRateOk() agrees with rfw_valid_rate() on every edge", r.returncode == 0 and "bad:" not in r.stdout, r.stdout + r.stderr)
else:
    print("note: no node - page run skipped")

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
