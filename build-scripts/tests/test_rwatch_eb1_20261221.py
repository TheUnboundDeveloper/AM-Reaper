#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The watcher's tick, cheaper (review 2026-12-20 E-P1, E-P6, E-P4, P-04; T2 EB1, 2026-12-21).

WHY THIS EXISTS. The five-minute watcher script started about 1,540 processes a tick on the owner's router. Four of
its parts did the same work over and over:
  E-P1  the netlink-leak check ran `ls -l /proc/PID/fd | grep -q socket:[N]` once per (daemon pid x netlink socket):
        about 1,000 starts. Now one listing per pid, counted in awk.
  E-P6  the Warden canary ran two `ipset test` per country set every tick (166 starts with 83 countries). Now the
        ban and threat sets every tick, the country sets only when their names or entry counts changed since the last
        clean pass, or an hour after it; a pass that finds a poisoned set keeps no record, so the next tick tests all.
  E-P4  the write-for-everyone walk ran one `ls` per folder under /tmp and /var (about 50). Now one `ls` per root, the
        folders as arguments - a folder whose name has a space is still one argument.
  P-04  two fixed key lists of the Security Review were built by shell loops on every tick; they are text now, the
        same names in the same order.
WHAT IT DOES. Lifts each part out of rc/rwatch.c (the C literal, comments stripped as the other lifters do) and runs
it under sh and, where there is one, busybox ash, with stand-ins (iptables, ipset, ls that logs and then runs the real
one). Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import codecs, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
RW = os.path.join(SRC, "rc", "rwatch.c")
if not SRC or not os.path.isfile(RW):
    print("SKIP: no router source tree"); sys.exit(77)
rw = open(RW, encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(name)
def c_text(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "".join(codecs.decode(m.group(1), "unicode_escape") for m in re.finditer(r'"((?:\\.|[^"\\])*)"', text))
def region(a, b):
    i = rw.index(a); j = rw.index(b, i)
    return c_text(rw[i:j])
BB = shutil.which("busybox")
SHELLS = [("sh", ["sh"])] + ([("ash", [BB, "ash"])] if BB else [])

# ---- P-04: the two lists as text, the same names in the same order
want_wg = "".join("wgs%d_c%d_%s " % (u, c, f) for u in (1, 2) for c in range(1, 11) for f in ("enable", "name", "addr", "aips", "caips", "pub"))
want_wf = "".join("wl%d%s_bss_enabled wl%d%s_auth_mode_x wl%d%s_wep_x " % (r, x, r, x, r, x)
                  for r in range(4) for x in ("", ".1", ".2", ".3", ".4", ".5", ".6", ".7"))
for var, want in (("RV_WGP", want_wg), ("RV_WIFI", want_wf)):
    i = rw.index('"%s=\'' % var); j = rw.index('"\'\\n"', i) + 6
    txt = c_text(rw[i:j])
    got = subprocess.run(["sh", "-c", txt + 'printf "%s" "$' + var + '"'], capture_output=True, text=True).stdout
    check("P-04: %s is text, exactly the names and order the shell loop printed (%d names)" % (var, len(want.split())), got == want,
          (len(got), len(want)))
check("P-04: no loop builds either list any more", '"RV_WGP=$(' not in rw and '"RV_WIFI=$(' not in rw)

# ---- E-P1: one listing per pid, counted in awk
line = next(l for l in rw.split("\n") if "_c=$(ls -l /proc/$_p/fd" in l)
prog = re.search(r"awk -v L=\"\$_nl\" '(.*)'\)", c_text(line))
check("E-P1: one ls per pid, the count in awk; no ls per socket", prog is not None and "grep -q \\\"socket" not in rw
      and "for _i in $_nl" not in rw, line[:200])
if prog:
    awkp = prog.group(1)
    ls = ("total 0\nlrwx------ 1 0 0 64 Dec 21 10:00 0 -> /dev/null\n"
          + "".join("lrwx------ 1 0 0 64 Dec 21 10:00 %d -> socket:[%d]\n" % (k + 3, 9000 + k) for k in range(12))
          + "lr-x------ 1 0 0 64 Dec 21 10:00 20 -> pipe:[9001]\nlrwx------ 1 0 0 64 Dec 21 10:00 21 -> socket:[90011]\n")
    nl = "9000\n9001\n9002\n9003\n9004\n9005\n9006\n9007\n9011\n77777"	# eight of the twelve, one more, one unrelated
    awks = [("awk", ["awk"])] + ([("busybox awk", [BB, "awk"])] if BB else [])
    for label, a in awks:
        r = subprocess.run(a + ["-v", "L=" + nl, awkp], input=ls, capture_output=True, text=True)
        check("E-P1 [%s]: counts exactly the descriptors that are netlink sockets (9 of 12 sockets; pipe:[9001] and "
              "socket:[90011] are not)" % label, r.stdout.strip() == "9", (r.stdout, r.stderr))
        r = subprocess.run(a + ["-v", "L=", awkp], input=ls, capture_output=True, text=True)
        check("E-P1 [%s]: no netlink socket on the router: 0" % label, r.stdout.strip() == "0", (r.stdout, r.stderr))

# ---- E-P6: the canary
canary = region('"# 3) Warden canary', '"# 3b) Warden self-filter')
check("E-P6: lifted", "ipset list -t" in canary and "$STATE.canary" in canary, canary[:200])
T = tempfile.mkdtemp(prefix="rw_eb1_")
try:
    stub = os.path.join(T, "stub"); os.makedirs(stub)
    def wr(p, s, x=False):
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
        if x: os.chmod(p, 0o755)
    wr(os.path.join(stub, "iptables"), "#!/bin/sh\nexit 0\n", True)
    # the ipset stand-in: the sets and their sizes from $SETS ("name count" lines), membership from $POISON
    wr(os.path.join(stub, "ipset"), r'''#!/bin/sh
case "$1" in
list) if [ "$2" = -n ]; then awk '{print $1}' "$SETS"; else awk '{print "Name: " $1; print "Type: hash:net"; print "Number of entries: " $2; print ""}' "$SETS"; fi ;;
test) echo "$2" >> "$TESTS"; grep -qx "$2 $3" "$POISON" 2>/dev/null && exit 0; exit 1 ;;
esac
exit 0
''', True)
    for label, shl in SHELLS:
        t = "E-P6 [%s]: " % label
        d = os.path.join(T, label); os.makedirs(d)
        SETS, TESTS, POISON, STATE = (os.path.join(d, x) for x in ("sets", "tests", "poison", "state"))
        wr(SETS, "rw_ban 3\nrw_threat 900\nrw_g_cn 4000\nrw_g_ru 3000\nrw_g_kp 10\n")
        script = os.path.join(d, "c.sh")
        wr(script, 'CRIT=""\n' + canary + '\necho "CRIT=$CRIT"\n')
        def run(up):
            if os.path.exists(TESTS): os.unlink(TESTS)
            env = dict(os.environ, PATH=stub + ":" + os.environ["PATH"], SETS=SETS, TESTS=TESTS, POISON=POISON)
            r = subprocess.run(shl + ["-c", 'LANIP=192.168.50.1; UP=%d; STATE=%s; . %s' % (up, STATE, script)],
                               capture_output=True, text=True, env=env)
            tested = sorted(set(open(TESTS).read().split())) if os.path.exists(TESTS) else []
            return r, tested
        r, ts = run(1000)
        check(t + "the first tick tests every set, country sets included, and records the pass",
              ts == ["rw_ban", "rw_g_cn", "rw_g_kp", "rw_g_ru", "rw_threat"] and os.path.exists(STATE + ".canary"), (ts, r.stderr[-200:]))
        r, ts = run(1300)
        check(t + "the next tick, sets unchanged: the ban and threat sets only", ts == ["rw_ban", "rw_threat"], ts)
        wr(SETS, "rw_ban 3\nrw_threat 900\nrw_g_cn 4001\nrw_g_ru 3000\nrw_g_kp 10\n")
        r, ts = run(1600)
        check(t + "a country set's entry count changed (a list update): every country set again", "rw_g_cn" in ts and "rw_g_kp" in ts, ts)
        r, ts = run(1900)
        check(t + "and then the ban and threat sets only", ts == ["rw_ban", "rw_threat"], ts)
        wr(SETS, "rw_ban 3\nrw_threat 900\nrw_g_cn 4001\nrw_g_ru 3000\nrw_g_kp 10\nrw_g_ir 500\n")
        r, ts = run(2200)
        check(t + "a country added: every country set again", "rw_g_ir" in ts, ts)
        r, ts = run(2200 + 3600)
        check(t + "an hour after the last full pass: every country set again", "rw_g_ru" in ts, ts)
        wr(SETS, "rw_ban 3\nrw_threat 900\nrw_g_cn 4002\nrw_g_ru 3000\nrw_g_kp 10\nrw_g_ir 500\n")
        wr(POISON, "rw_g_cn 192.168.50.1\n")
        r, ts = run(6100)
        check(t + "a country set holding the router's own address: CRIT names it, and no pass is recorded",
              "warden-poison:rw_g_cn" in r.stdout and not os.path.exists(STATE + ".canary"), (r.stdout, r.stderr[-200:]))
        r, ts = run(6400)
        check(t + "so the next tick tests every country set again", "rw_g_cn" in ts and "warden-poison:rw_g_cn" in r.stdout, ts)
        os.unlink(POISON)
        r, ts = run(6700)
        check(t + "once clean, the pass is recorded again", "rw_g_cn" in ts and os.path.exists(STATE + ".canary") and "poison" not in r.stdout, ts)

    # ---- E-P4: one ls per root, and a folder name with a space
    i = rw.index('"_rv_ww() {\\n"'); j = rw.index('"}\\n"', rw.index('"  return 0\\n"', i)) + 6
    fn_ww = c_text(rw[i:j])
    check("E-P4: the folder walk lists a root and its folders with one ls (positional list), not one ls per folder",
          'set -- "$_r/"' in fn_ww and 'ls -lan "$@"' in fn_ww and 'echo "$_d:"; ls -lan "$_d/"' not in fn_ww, fn_ww[:200])
    wr(os.path.join(stub, "ls"), '#!/bin/sh\necho ls >> "$LSLOG"\nexec %s "$@"\n' % shutil.which("ls"), True)
    for label, shl in SHELLS:
        t = "E-P4 [%s]: " % label
        d = os.path.join(T, "ww_" + label); root = os.path.join(d, "root"); rv = os.path.join(d, "rv"); empty = os.path.join(d, "e")
        for x in (root, rv, empty): os.makedirs(x)
        for name, mode in (("ok", 0o755), ("lock", 0o777), ("has space", 0o777), ("stick", 0o1777), ("a", 0o755), ("b", 0o755), ("c", 0o755)):
            os.makedirs(os.path.join(root, name)); os.chmod(os.path.join(root, name), mode)
        os.makedirs(os.path.join(root, "ok", "sub")); os.chmod(os.path.join(root, "ok", "sub"), 0o777)
        LSLOG = os.path.join(d, "lslog")
        script = os.path.join(d, "w.sh")
        wr(script, "RV_TMP=%s\nRV_WWT_ROOTS=%s\nlogger() { :; }\n" % (rv, root) + fn_ww.replace("_wr=/jffs;", "_wr=%s;" % empty) + "\n_rv_ww\n")
        r = subprocess.run(shl + [script], capture_output=True, text=True,
                           env=dict(os.environ, PATH=stub + ":" + os.environ["PATH"], LSLOG=LSLOG))
        nls = open(LSLOG).read().count("ls") if os.path.exists(LSLOG) else -1
        wwt = open(os.path.join(rv, "review.wwt")).read() if os.path.exists(os.path.join(rv, "review.wwt")) else ""
        # (the walk removes its working list when it is done: the count in review.wwt is the result)
        check(t + "the three writable, non-sticky folders are found - the one with a space in its name too (3, not 2)",
              wwt.startswith("wwt 3 "), (wwt, r.stderr[-300:]))
        # busybox ash runs its own ls applet, not the logging stand-in: the count is read under sh only
        if label == "sh":
            check(t + "the /tmp-style part costs one ls per root (and the /jffs part its one), not one per folder", nls == 2, nls)
        check(t + "the count and the first path as before (the root's own entries first, then its folders in order)",
              wwt.startswith("wwt 3 " + root + "/has space") or wwt.startswith("wwt 3 " + root + "/lock"), wwt)
finally:
    shutil.rmtree(T, ignore_errors=True)
if fails:
    print("FAILED %d check(s)" % len(fails)); sys.exit(1)
print("all checks passed: the tick's four repeated parts do the same work with a fraction of the process starts")
