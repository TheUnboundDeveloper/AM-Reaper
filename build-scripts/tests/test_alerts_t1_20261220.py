#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Alerts sender: four bugs and lows of the 2026-12-20 check (plan Phase A, BA2).

WHY THIS EXISTS.
  D-B2  rnotify.sh emit queued events in AP / node mode, where the job never runs (the C sources already needed
        sw_mode 1); rc's start_rnotify() now empties what an earlier mode left.
  D-B3  a state file holding a number with a leading zero ("08") is a bad octal number in $(( )): the run ended there
        with its lock held. Every value read from a file is now checked on its own and a leading zero is not taken.
  D-4   an event detail may carry a device name: < > | @ became links, markup or mentions in a chat. clean() drops
        them; the Slack / Discord payloads say plain text, no mentions (pinned in test_alerts_20261209.py).
  D-7   with the hour's allowance used, important events waited without a line in the log. Now one warning an hour,
        and the first held important event of an hour may use the critical room (the cap tests carry the rest).

WHAT IT DOES. Runs the shipped script under sh and, where there is one, busybox ash, with stand-ins for nvram, curl
and cru (nothing leaves the machine). Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import os, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SH = os.path.join(SRC, "wallguard", "rnotify.sh")
RC = os.path.join(SRC, "rc", "rnotify.c")
if not SRC or not os.path.isfile(SH):
    print("SKIP: no router source tree"); sys.exit(77)
sh = open(SH, encoding="utf-8").read()
rc = open(RC, encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

# ---- static
i_mode = rc.find("if (!is_router_mode())\n\t\teval(\"rm\", \"-rf\", REAPER_ALERT_DIR \"/q\"")
check("D-B2: start_rnotify() empties the queue outside router mode, before the off-switch check",
      0 < i_mode < rc.find("if (!on && !d_exists(REAPER_ALERT_DIR \"/prev\")"))
check("D-B3: no state value is checked as two values joined together any more",
      'case "$_tr$_nx"' not in sh and 'case "$_ptr$_pnx"' not in sh and 'case "$_bl$_bp"' not in sh)

T = tempfile.mkdtemp(prefix="rn_t1_")
try:
    def wr(p, s):
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(s)
    stub = os.path.join(T, "stub")
    wr(os.path.join(stub, "nvram"), '#!/bin/sh\n[ "$1" = get ] && cat "$NVDIR/$2" 2>/dev/null\nexit 0\n')
    wr(os.path.join(stub, "curl"), '#!/bin/sh\necho "$*" >> "$CALLS"\nprintf 200\nexit 0\n')
    wr(os.path.join(stub, "logger"), '#!/bin/sh\necho "$*" >> "$LOGF"\n')
    for f in ("nvram", "curl", "logger"): os.chmod(os.path.join(stub, f), 0o755)
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        t = "[%s] " % label
        d = os.path.join(T, label); D, J, NV = os.path.join(d, "n"), os.path.join(d, "j"), os.path.join(d, "nv")
        for x in (D, J, NV): os.makedirs(x, exist_ok=True)
        def nv(**kw):
            for k, v in kw.items(): wr(os.path.join(NV, k), v)
        nv(rnotify_enable="1", sw_mode="1", ntp_ready="1", lan_hostname="Lab", rnotify_detail="1", rnotify_ch="hook:1:1", rnotify_ev="")
        wr(os.path.join(J, "dest"), "hook url=https%3A%2F%2Fhooks.example%2Fx\n")
        env = dict(os.environ, PATH=stub + ":" + os.environ["PATH"], NVDIR=NV, CALLS=os.path.join(d, "calls"), LOGF=os.path.join(d, "log"),
                   RNOTIFY_DIR=D, RNOTIFY_JFFS=J, RNOTIFY_NVRAM=os.path.join(stub, "nvram"), RNOTIFY_CURL=os.path.join(stub, "curl"),
                   RNOTIFY_CRU="true", RNOTIFY_UP="5000")
        def run(*a, now=1800000000):
            return subprocess.run(shl + [SH] + list(a), capture_output=True, text=True, env=dict(env, RNOTIFY_NOW=str(now)), timeout=60)
        def qn():
            q = os.path.join(D, "q"); return len(os.listdir(q)) if os.path.isdir(q) else 0
        def log(): return open(env["LOGF"]).read() if os.path.exists(env["LOGF"]) else ""
        def reset():
            shutil.rmtree(D, ignore_errors=True); os.makedirs(D)
            for f in (env["CALLS"], env["LOGF"]):
                if os.path.exists(f): os.unlink(f)

        # D-B2
        nv(sw_mode="3"); r = run("emit", "review-change", "x")
        check(t + "D-B2: in AP mode emit queues nothing and says nothing", r.returncode == 0 and qn() == 0 and not r.stderr, (r.returncode, qn(), r.stderr))
        nv(sw_mode="1"); r = run("emit", "review-change", "x")
        check(t + "D-B2: in router mode the same event is queued", r.returncode == 0 and qn() == 1, (r.returncode, qn()))

        # D-B3: every state file with a leading zero, then a run: it ends normally and leaves no lock
        reset(); run("emit", "review-change", "x")
        wr(os.path.join(D, "dropped"), "08\n")
        sp = os.path.join(D, "sp", "hook", "1799999000.1"); os.makedirs(sp)
        for f, v in (("title", "Lab: t\n"), ("body", "b\n"), ("prio", "2\n"), ("ev", "[]\n"), ("created", "09\n"), ("try", "08 09\n")):
            wr(os.path.join(sp, f), v)
        for k in ("warden-self", "warden-out"): wr(os.path.join(D, "blk." + k), "08 09 010\n")
        r = run("run")
        check(t + "D-B3: state values with a leading zero do not end the run (no arithmetic error) and no lock is left",
              r.returncode == 0 and "arithmetic" not in r.stderr.lower() and "syntax" not in r.stderr.lower() and not os.path.exists(os.path.join(D, "lock")),
              (r.returncode, r.stderr[-300:]))
        check(t + "D-B3: a spooled message whose creation time is not a number is dropped, the queued event still goes",
              not os.path.exists(sp) and qn() == 0 and os.path.exists(env["CALLS"]), (os.path.exists(sp), qn()))

        # D-4: clean() drops < > | @ from a detail
        reset(); run("emit", "review-change", 'name <a href="x">@everyone|y</a>')
        q = os.path.join(D, "q"); body = open(os.path.join(q, os.listdir(q)[0])).read() if qn() else ""
        det = body.rstrip("\n").split("\t")[-1]
        check(t + "D-4: < > | @ never reach a queued detail", det and not any(c in det for c in "<>|@") and "everyone" in det, det)

        # D-7: allowance used, an important event and an informational one wait: one line, once an hour
        reset()
        wr(os.path.join(D, "sent"), "".join("%d\n" % (1800000000 - 100 - i) for i in range(20)))
        wr(os.path.join(D, "held.room"), "1799999990\n")
        run("emit", "login-new", "a"); run("run", now=1800000060)
        n1 = log().count("alert allowance is used")
        run("emit", "login-new", "b", now=1800000100); run("run", now=1800000120)
        n2 = log().count("alert allowance is used")
        check(t + "D-7: events held by the hour's allowance are said once an hour, not at every run",
              (label != "sh" or (n1 == 1 and n2 == 1)) and qn() == 2 and not os.path.exists(env["CALLS"]), (n1, n2, qn(), log()[-300:]))
        # (busybox ash runs its own logger applet, not the stand-in: the line is read under sh only)
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
