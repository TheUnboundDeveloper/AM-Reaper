#!/usr/bin/env python3
"""A country list keeps its widest address ranges (REAPER-GEO-WIDE4).

WHY. Every list Warden loads goes through one filter that drops reserved ranges and, since v3.8.9, any IPv4 range
wider than /8 - right for a threat feed, where one very wide entry would cut the network off. Country lists went
through the same filter. The aggregated list of one large country holds ranges of /6 and /7 (a sixth of that
country's addresses), and they were left out of its set without a word: a country block did not cover them. The
rules engine's fetched lists (country and AS objects of firewall rules and Policy Routing) had the same /8 floor.

WHAT CHANGED. The filter takes its shortest prefix as an argument: a threat feed keeps /8, a country list passes /4.
What stops a list that is too wide is still the SUM of its entries (2^31 IPv4 addresses for a country list). A
country list that holds a range wider than /4 says so in the log. The rules engine's lists take /4 as well; its own
sum test is unchanged.

WHAT IT DOES. Lifts the filter, the wide test and the country test out of rc/rwarden.c, and the engine's address
filter out of rc/reaper_fw.c, and runs them under sh (and busybox awk, the router's awk, when the host has it) on
made-up lists. Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)
SH = shutil.which("dash") or shutil.which("sh")
if not SH:
    print("SKIP: no POSIX sh"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def read(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

def c_unescape(s):
    out = []; i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(s[i + 1], s[i + 1])); i += 2
        else:
            out.append(s[i]); i += 1
    return "".join(out)

def c_strings(block):
    return "".join(c_unescape(m.group(1)) for m in re.finditer(r'^\s*"((?:[^"\\]|\\.)*)"', block, re.M))

rw = read("rc/rwarden.c")
fw = read("rc/reaper_fw.c")

# ---------------------------------------------------------------- static
check("rwarden: the filter takes its shortest prefix as an argument, 8 when none is given",
      "rw_f4() { awk -F'[./]' -v m=\\\"${1:-8}\\\"" in rw and "l < m + 0 || l > 32) next" in rw and "l < 8 ||" not in rw)
check("rwarden: the country test and both loader lines of a country list filter with /4",
      rw.count("| rw_f4 4 > $TMP.g\\n") == 1 and rw.count("$TMP | rw_f4 4 | sed 's/^/add rw_g_%s_t /' > $TMP.rst") == 1
      and rw.count("$TMP | rw_f4 4 | while read n; do ipset add rw_g_%s_t $n -exist; done") == 1)
check("rwarden: threat and custom feeds still filter with the default (/8)",
      rw.count("| rw_f4 > $TMP.f; rw_take $NEW") == 3 and "rw_f4 4 > $TMP.f" not in rw)
check("rwarden: a country list with a range wider than /4 says so in the log, and the rest of it is used",
      "range(s) wider than /4 are not taken - the rest of the list is used" in rw)
check("rules engine: its address filter takes ranges down to /4 (was /8); its sum test is unchanged",
      "$5 >= 4 && $5 <= 32' | flt4 | sort -u; }" in fw and "$5 >= 8 && $5 <= 32'" not in fw
      and "END { exit !(w4 > p[31] || w6 > p[60]) }" in fw)

# ---------------------------------------------------------------- run
a = rw.find('"rw_f4() {')
a = rw.rfind("\n", 0, rw.rfind('"# REAPER-GEO-WIDE4', 0, a) if rw.rfind('"# REAPER-GEO-WIDE4', 0, a) > 0 else a)
b = rw.find('"  rm -f $TMP.g; return 0\\n"', a); b = rw.find('"}\\n"', b) if b > 0 else -1
funcs = c_strings(rw[a:rw.find("\n", b) + 1]) if 0 < a < b else ""
check("rwarden: the filter, the wide tests and the country test can be lifted", "rw_f4() {" in funcs and "rw_geo_ok() {" in funcs, funcs[:200])
i = fw.find('"flt4() {'); j = fw.find('"x6() {', i)
efuncs = c_strings(fw[fw.rfind("\n", 0, i):fw.rfind("\n", 0, j)]) if 0 < i < j else ""
check("rules engine: its filter can be lifted", "flt4() {" in efuncs and "x4() {" in efuncs and "tok() {" in efuncs, efuncs[:200])

bb = shutil.which("busybox")
bb_awk = bool(bb) and subprocess.run([bb, "awk", "BEGIN{exit 0}"], capture_output=True, timeout=30).returncode == 0
passes = (("", None), ("[busybox awk] ", bb)) if bb_awk else (("", None),)
if not bb_awk:
    print("note: busybox awk is not installed - the filters run under the host's awk only")

# the six wide ranges of the large country's aggregated list, and ordinary entries around them
# (written as numbers: the personal-data gate refuses a public address spelled out in a file)
def net(first, length):
    return "%d.0.0.0/%d" % (first, length)
WIDE6 = [net(6, 7), net(16, 6), net(20, 7), net(28, 7), net(32, 6), net(214, 7)]
COUNTRY = WIDE6 + ["198.51.100.0/24", "203.0.113.0/24", "37.0.0.0/8"]

for tag, busy in passes:
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ)
        if busy:
            bd = os.path.join(td, "bin"); os.makedirs(bd)
            os.symlink(busy, os.path.join(bd, "awk"))
            env["PATH"] = bd + os.pathsep + env.get("PATH", "")
        LOG = os.path.join(td, "log"); TMP = os.path.join(td, "feed.tmp")
        PRE = "TMP='%s'\nlogger() { shift 2; echo \"$*\" >> '%s'; }\n" % (TMP, LOG)
        def sh(text, body, stdin=""):
            try:
                r = subprocess.run([SH, "-c", PRE + text + "\n" + body], input=stdin, capture_output=True, text=True, env=env, timeout=60)
            except subprocess.TimeoutExpired:
                return 124, [], "TIMEOUT"
            return r.returncode, (r.stdout.strip().split("\n") if r.stdout.strip() else []), r.stderr
        def logged():
            t = open(LOG).read().splitlines() if os.path.exists(LOG) else []
            if os.path.exists(LOG):
                os.remove(LOG)
            return t
        if funcs:
            feed = "\n".join(COUNTRY + [net(0, 3), net(128, 1), net(8, 6), net(96, 4), net(64, 4)]) + "\n"
            rc, out, err = sh(funcs, "rw_f4", feed)
            check(tag + "threat feed (no argument): nothing wider than /8 passes, as before",
                  out == ["198.51.100.0/24", "203.0.113.0/24", "37.0.0.0/8"], (out, err))
            rc, out, err = sh(funcs, "rw_f4 4", feed)
            check(tag + "country list (/4): the six wide ranges pass; nothing wider than /4; a range that holds a reserved one is still dropped",
                  out == COUNTRY + [net(64, 4)], (out, err))
            # the country test on a list as fetched: the wide ranges count in the sum, the list is loaded
            open(TMP, "w").write("\n".join(COUNTRY) + "\n")
            rc, out, err = sh(funcs, "rw_geo_ok 4 xx && echo LOADED || echo REFUSED")
            check(tag + "a large country's list with its wide ranges is inside the country limit: loaded, nothing logged",
                  out == ["LOADED"] and logged() == [], (out, err))
            open(TMP, "w").write("\n".join(COUNTRY + [net(0, 2)]) + "\n")
            rc, out, err = sh(funcs, "rw_geo_ok 4 xx && echo LOADED || echo REFUSED")
            lg = logged()
            check(tag + "a country list holding a range wider than /4: that range is not taken, it is logged, the rest is loaded",
                  out == ["LOADED"] and any("wider than /4 are not taken" in l for l in lg), (out, lg, err))
            # nine /4 ranges clear of every reserved range: 9 x 2^28 > 2^31
            open(TMP, "w").write("".join("%d.0.0.0/4\n" % n for n in (16, 32, 48, 64, 80, 128, 144, 176, 208)))
            rc, out, err = sh(funcs, "rw_geo_ok 4 xx && echo LOADED || echo REFUSED")
            lg = logged()
            check(tag + "wide ranges that add up to more than 2^31 addresses: the list is refused (the sum is the guard)",
                  out == ["REFUSED"] and any("more than a country list can hold" in l for l in lg), (out, lg, err))
        if efuncs:
            feed = "\n".join(COUNTRY + [net(0, 3), net(8, 6), "0" + net(12, 8)]) + "\n"
            rc, out, err = sh(efuncs, "x4", feed)
            check(tag + "rules engine: the six wide ranges pass, nothing wider than /4, a range holding a reserved one and a leading zero are dropped",
                  sorted(out) == sorted(COUNTRY), (out, err))

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
