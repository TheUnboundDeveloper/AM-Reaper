#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alerts sender: an idle minute costs nothing (REAPER-ALERT-IDLE, review 2026-12-20 P-03 / X23, T2 2026-12-21).

WHY THIS EXISTS. cron starts rnotify.sh every minute. Each run read five settings, took the lock, compared the saved
settings with its record and read Warden's block counters before it knew there was nothing to send: 82 of its 88
process starts a minute at rest, 5,760 table listings a day. Now a run leaves at once, starting nothing, unless
something waits (a queued event, a message spooled for a retry, the notice to the previous destinations, a count of
dropped events) or the minute is a fifth one, which does the full round: the outside-change check and the block counts.

WHAT IT DOES. Runs the shipped script under sh and, where there is one, busybox ash, with stand-ins for nvram, curl,
cru and every common program (each logs its name), the clock fixed by RNOTIFY_NOW:
  - idle, not a fifth minute: exit 0, no program started, no setting read, no lock, nothing sent;
  - idle on a fifth minute: the full round (the settings are read, the record of what the sender saw is written);
  - a queued event, a spooled message, the previous-destinations notice or a drop count: the full round on any minute,
    and the queued event is sent at once;
  - a destination changed behind the page's back while idle: not seen on minutes 1-4, told on the fifth;
  - RNOTIFY_FULL=1: the full round on any minute (the switch the scenario tests use).
Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import os, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SH = os.path.join(SRC, "wallguard", "rnotify.sh")
if not SRC or not os.path.isfile(SH):
    print("SKIP: no router source tree"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(name)

T = tempfile.mkdtemp(prefix="rn_idle_")
M5 = 1800000000		# 1800000000 / 60 = 30,000,000: a fifth minute
M1 = M5 + 60		# minute 30,000,001
try:
    def wr(p, s):
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
    stub = os.path.join(T, "stub")
    wr(os.path.join(stub, "nvram"), '#!/bin/sh\necho "nvram $*" >> "$PROGS"\n[ "$1" = get ] && cat "$NVDIR/$2" 2>/dev/null\nexit 0\n')
    # the sender hands curl its address in a -K config file (never on the command line): the stand-in keeps both
    wr(os.path.join(stub, "curl"), '#!/bin/sh\necho "curl" >> "$PROGS"\necho "$*" >> "$CALLS"\n'
       'while [ $# -gt 0 ]; do [ "$1" = -K ] && cat "$2" >> "$CALLS"; shift; done\nprintf 200\nexit 0\n')
    wr(os.path.join(stub, "cru"), '#!/bin/sh\necho "cru $*" >> "$PROGS"\nexit 0\n')
    os.makedirs(stub, exist_ok=True)
    # every other common program: logs its name, then runs the real one
    for prog in ("ls", "cat", "rm", "mkdir", "ln", "mv", "tr", "sed", "awk", "grep", "wc", "head", "tail", "cut", "date",
                 "logger", "md5sum", "sort", "touch", "cp", "sleep", "find", "stat", "id", "expr"):
        real = shutil.which(prog)
        if real and not os.path.exists(os.path.join(stub, prog)):
            wr(os.path.join(stub, prog), '#!/bin/sh\necho "%s" >> "$PROGS"\nexec %s "$@"\n' % (prog, real))
    for f in os.listdir(stub):
        os.chmod(os.path.join(stub, f), 0o755)
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        t = "[%s] " % label
        d = os.path.join(T, label); D, J, NV = os.path.join(d, "n"), os.path.join(d, "j"), os.path.join(d, "nv")
        PROGS, CALLS = os.path.join(d, "progs"), os.path.join(d, "calls")
        def nv(**kw):
            for k, v in kw.items(): wr(os.path.join(NV, k), v)
        def reset():
            for x in (D, J, NV):
                shutil.rmtree(x, ignore_errors=True); os.makedirs(x)
            for f in (PROGS, CALLS):
                if os.path.exists(f): os.unlink(f)
            nv(rnotify_enable="1", sw_mode="1", ntp_ready="1", lan_hostname="Lab", rnotify_detail="1", rnotify_ch="hook:1:1", rnotify_ev="")
            wr(os.path.join(J, "dest"), "hook url=https%3A%2F%2Fhooks.example%2Fx\n")
        env = dict(os.environ, PATH=stub + ":" + os.environ["PATH"], NVDIR=NV, CALLS=CALLS, PROGS=PROGS,
                   RNOTIFY_DIR=D, RNOTIFY_JFFS=J, RNOTIFY_NVRAM=os.path.join(stub, "nvram"), RNOTIFY_CURL=os.path.join(stub, "curl"),
                   RNOTIFY_CRU=os.path.join(stub, "cru"), RNOTIFY_UP="5000", RNOTIFY_BLOCKS=os.path.join(T, "none"))
        def run(*a, now=M1, **kw):
            e = dict(env, RNOTIFY_NOW=str(now)); e.update(kw)
            return subprocess.run(shl + [SH] + list(a), capture_output=True, text=True, env=e, timeout=60)
        def progs():
            return open(PROGS).read().split("\n") if os.path.exists(PROGS) else []
        def clearlog():
            for f in (PROGS, CALLS):
                if os.path.exists(f): os.unlink(f)
        seen = os.path.join(J, "seen")

        # a first full round leaves the record of what the sender saw
        reset(); r = run("run", now=M5)
        check(t + "a fifth minute, idle: the full round (the settings are read, the record is written)",
              r.returncode == 0 and os.path.exists(seen) and any(p.startswith("nvram get rnotify_enable") for p in progs()), (r.returncode, r.stderr[-300:]))
        rec = open(seen).read() if os.path.exists(seen) else ""

        for k in range(1, 5):
            clearlog(); r = run("run", now=M5 + 60 * k)
            check(t + "minute %d of 5, idle: leaves at once - no program started, no setting read, no lock, nothing sent" % k,
                  r.returncode == 0 and not [p for p in progs() if p] and not os.path.exists(os.path.join(D, "lock"))
                  and not os.path.exists(CALLS), (r.returncode, progs()[:6], r.stderr[-200:]))
        clearlog(); r = run("run", now=M5 + 300)
        check(t + "the next fifth minute: the full round again", any(p.startswith("nvram get") for p in progs()), progs()[:4])

        # each kind of waiting work makes a full round on any minute
        clearlog(); run("emit", "review-change", "a file changed", now=M1)
        clearlog(); r = run("run", now=M1 + 1)
        check(t + "a queued event: the full round on minute 1, and the event is sent at once",
              r.returncode == 0 and os.path.exists(CALLS) and not os.listdir(os.path.join(D, "q")), (r.returncode, r.stderr[-200:]))
        reset(); run("run", now=M5)
        sp = os.path.join(D, "sp", "hook", "%d.1" % (M1 - 30))
        for f, v in (("title", "Lab: t\n"), ("body", "b\n"), ("prio", "2\n"), ("ev", "[]\n"), ("created", "%d\n" % (M1 - 30)), ("try", "0 0\n")):
            wr(os.path.join(sp, f), v)
        clearlog(); r = run("run", now=M1)
        check(t + "a message spooled for a retry: the full round on minute 1 (it is sent)", os.path.exists(CALLS) and not os.path.exists(sp),
              (os.path.exists(CALLS), os.path.exists(sp), r.stderr[-200:]))
        reset(); run("run", now=M5)
        wr(os.path.join(D, "dropped"), "3\n")
        clearlog(); r = run("run", now=M1)
        check(t + "a count of dropped events: the full round on minute 1", any(p.startswith("nvram get") for p in progs()), progs()[:4])
        reset(); run("run", now=M5)
        os.makedirs(os.path.join(D, "prev"))
        clearlog(); r = run("run", now=M1)
        check(t + "the notice to the previous destinations ($D/prev): the full round on minute 1", any(p.startswith("nvram get") for p in progs()), progs()[:4])

        # a change behind the page's back while idle: seen on the fifth minute, not before
        reset(); run("run", now=M5)
        wr(os.path.join(J, "dest"), "hook url=https%3A%2F%2Fother.example%2Fy\n")
        clearlog(); run("run", now=M1)
        check(t + "a destination changed behind the page's back: not seen on minute 1 (nothing runs)",
              not os.path.exists(CALLS) and not os.path.isdir(os.path.join(D, "prev")), progs()[:4])
        clearlog(); r = run("run", now=M5 + 300)
        check(t + "... told on the next fifth minute (the notice goes to the destination as it was)",
              os.path.exists(CALLS) and "hooks.example" in open(CALLS).read(), (r.stderr[-300:], open(CALLS).read()[:200] if os.path.exists(CALLS) else ""))

        # the scenario tests' switch
        reset(); run("run", now=M5)
        clearlog(); r = run("run", now=M1, RNOTIFY_FULL="1")
        check(t + "RNOTIFY_FULL=1: the full round on any minute", any(p.startswith("nvram get") for p in progs()), progs()[:4])
finally:
    shutil.rmtree(T, ignore_errors=True)
if fails:
    print("FAILED %d check(s)" % len(fails)); sys.exit(1)
print("all checks passed: an idle minute costs nothing; waiting work and every fifth minute get the full round")
