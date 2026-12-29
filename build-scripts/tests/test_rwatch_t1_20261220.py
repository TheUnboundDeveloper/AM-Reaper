#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Watcher: the review's log lines and the failed-login record (2026-12-20 check + RT-BE88U report; plan BA3).

WHY THIS EXISTS.
  O1    the one-time adoption lines were written at info (hidden at the usual log level) and named every key on one
        line, which syslog cut (a tester saw 16 of 23 ports). _rv_say writes them at notice, ten names a line.
  O3    the change line said "7 change(s)" and named 6; it now says "and 1 more".
  E-B3  auth.seen (who was told about failed logins) was never pruned; now one hour, 200 lines. More than five
        sources in one window: five lines and one summary.
  D-4   a device name in the new-device line keeps letters, digits, space . _ - and stands last, quoted (pinned in
        test_new_members_log.py).
  H-B3  /jffs/reaper is made 0700 by the store lookup, as every other writer makes it.

WHAT IT DOES. Lifts _rv_say out of rc/rwatch.c and runs it under sh and busybox ash (no BusyBox awk trap: a name
followed by a bracket is a function call there); pins the other changes in the source.
Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")):
    print("SKIP: no router source tree"); sys.exit(77)
rw = open(os.path.join(SRC, "rc", "rwatch.c"), encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

def c_unescape(s):
    return s.encode("latin-1", "backslashreplace").decode("unicode_escape")
def lift(first):
    a = rw.find('"%s\\n"' % first)
    lines, i = [], a
    while i >= 0:
        e = rw.find("\n", i); ln = rw[i:e]
        m = re.match(r'\s*"(.*)\\n"', ln)
        if not m:
            i = e + 1; continue
        lines.append(c_unescape(m.group(1)))
        if m.group(1) == "}": break
        i = e + 1
    return "\n".join(lines) + "\n"
say = lift("_rv_say() {")
check("O1: _rv_say is in the generated script and logs at notice", say.startswith("_rv_say() {") and "logger -p user.notice -t rwatch" in say, say[:200])
check("O1: no adoption line is written at info any more, and each one goes through _rv_say",
      "user.info -t rwatch \\\"security review: now watching" not in rw and "adopted, not a change: $_a" not in rw
      and rw.count("| _rv_say \\\"security review:") == 5)
check("O3: the change line says how many it did not name", '[ \\"$_rn\\" -gt 6 ] && _rf=\\"$_rf and $((_rn - 6)) more\\"' in rw)
check("E-B3: the record keeps the last hour, 200 lines at most",
      "awk -v n=\\\"$_now\\\" '$3 + 0 > n - 3600' $RV_TMP/auth.seen | tail -n 200 > $RV_TMP/auth.seen.tmp" in rw)
check("E-B3: five sources a window get a line each, the rest one summary line (and one alert)",
      "_aq=$((_aq + 1)); if [ $_aq -gt 5 ]; then _ax=$((_ax + 1)); continue; fi" in rw
      and "failed logins from $_ax more source(s) in the last check window" in rw)
check("H-B3: the store lookup makes /jffs/reaper root-only", "jffs) mkdir -p -m 0700 /jffs/reaper 2>/dev/null;" in rw)
# O2 (field report): the outbound line names its window instead of "this statistics window"
check("O2: the Warden outbound line names the window's start and the setting",
      "this statistics window: $_od" not in rw and rw.count("blocked $_ow: $_od") == 3
      and "(statistics kept: $(_nvc rwarden_reset | tr -cd 'a-z0-9'))" in rw)
# 2026-12-20 (REAPER-WARDEN-NOZERO): the count and the window's start come from blocks.sh win, lifted with the text
oa = rw.find('"        _ob=$(sh /tmp/rwarden/blocks.sh win'); oz = rw.find('"        _rl=$(_nvc rwarden_log)', oa)
ow = "".join(re.match(r'\s*"(.*)\\n"', l).group(1).encode("latin-1", "backslashreplace").decode("unicode_escape") + "\n"
             for l in rw[oa:oz].split("\n") if re.match(r'\s*"(.*)\\n"', l))
check("O2: the window text is found", oa > 0 and "_ow=" in ow, ow[:200])

T = tempfile.mkdtemp(prefix="rwsay_")
try:
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        log = os.path.join(T, "log." + label)
        sc = os.path.join(T, "s.sh")
        open(sc, "w").write('logger() { shift 4; printf "%s\\n" "$*" >> "' + log + '"; }\n' + say +
                            'printf "%s\\n" a b c | _rv_say "H1"\n'
                            'i=1; while [ $i -le 23 ]; do echo "k$i"; i=$((i + 1)); done | _rv_say "H2" ", "\n'
                            'printf "" | _rv_say "H3"\n')
        r = subprocess.run(shl + [sc], capture_output=True, text=True, timeout=30)
        L = open(log).read().splitlines() if os.path.exists(log) else []
        check("[%s] O1: three names - one line, no count" % label, L[:1] == ["H1: a b c"], (L, r.stderr))
        want = ["H2: " + ", ".join("k%d" % i for i in range(1, 11)) + " (1 of 3)",
                "H2: " + ", ".join("k%d" % i for i in range(11, 21)) + " (2 of 3)",
                "H2: k21, k22, k23 (3 of 3)"]
        check("[%s] O1: 23 names - three lines of at most ten, each with (n of 3), the separator kept" % label, L[1:4] == want, L)
        check("[%s] O1: no names - no line" % label, len(L) == 4 and r.returncode == 0 and not r.stderr, (L, r.stderr))
        # O2: the window text. blocks.sh win answers "<outbound in the window> <start>", or nothing when its lock is busy
        for rs, sv, ans, wants in (("30d", "1", "42591612 1766188800", ("since 2025-12-20", "(statistics kept: 30d)", "|42591612")),
                                   ("", "1", "42591612 1766188800", ("kept: until cleared)", "|42591612")),
                                   ("7d", "0", "17 1766188800", ("since 2025-12-20", "(statistics are not saved)", "|17")),
                                   ("7d", "1", "", ("since the statistics began", "|not read this tick")),
                                   ("", "1", "5 0", ("since the statistics began", "|5"))):
            bs = os.path.join(T, "blocks.sh"); open(bs, "w").write("#!/bin/sh\n[ \"$1\" = win ] && printf '%%s' '%s'\n" % ans)
            s2 = os.path.join(T, "o2.sh")
            open(s2, "w").write("_nvc() { case \"$1\" in rwarden_reset) echo '%s';; rwarden_stats_save) echo '%s';; esac; }\n" % (rs, sv)
                                + ow.replace("/tmp/rwarden/blocks.sh", bs) + 'printf "%s|%s" "$_ow" "$_od"\n')
            r2 = subprocess.run(shl + [s2], capture_output=True, text=True, timeout=30, env=dict(os.environ, TZ="UTC"))
            check("[%s] O2: reset %r, saving %s, blocks.sh %r -> %r" % (label, rs, sv, ans, r2.stdout),
                  all(w in r2.stdout for w in wants) and not r2.stderr and ("kept" not in r2.stdout or sv == "1"), (r2.stdout, r2.stderr))
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
