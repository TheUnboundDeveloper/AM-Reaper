#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A firewall build runs hook.sh once, at the end of its tail, and guest isolation's record after it (REAPER-HOOK-ONCE).

WHY THIS EXISTS. Review 2026-12-20 P-16 / C-P3: every layer script ends with a hook.sh run, and a firewall build's
tail runs four layer scripts back to back - four runs of about a hundred tool starts and two table dumps each, three of
them changing nothing (the carry keeps the front chains and their jumps through the rebuild). Plan X1: guest
isolation's record checks the jumps (C-3), so with the hook run moved to the end the record must follow it.
The tail writes a token to /tmp/reaper/hook.defer and exports the same token; a layer whose token matches the file
skips its run; rc then removes the file, runs hook.sh, flushes the flow cache and runs /tmp/rguest/record.sh. A
daemon a layer started keeps the variable in its environment - without the file it never matches again.

WHAT IT DOES. Prints REAPER_HOOK_RUN from rc/reaper_hook.h through the C compiler and runs it under sh and busybox ash
with a stand-in hook.sh: no token, a matching token, a token without its file, a token that differs. Pins the order
of the tail in rc/firewall.c and of reaper_hook_defer_end(). (The X1 record is run in test_guest_watch.py.)
Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC).
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_hook.h")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
hh, hc, fw = rd("rc/reaper_hook.h"), rd("rc/reaper_hook.c"), rd("rc/firewall.c")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

# ------------------------------------------------------------------ the tail's order
t0 = fw.find("f_write_string(REAPER_FW_BUILT_MARK")
order = ["reaper_hook_defer_begin();", 'eval("sh", "/tmp/gk/apply.sh")', 'system("sh /tmp/rwarden/apply.sh")',
         'system("sh /tmp/reaper_fw/apply.sh")', "reaper_guest_apply(1);", "reaper_hook_defer_end();",
         "file_unlock(llock);", "reaper_pbr_fw_ensure(0);"]
pos = [fw.find(x, t0) for x in order]
check("tail: token, Gatekeeper, Warden, rules engine, guest isolation, the one hook run, unlock, then Policy Routing (not deferred)",
      t0 > 0 and all(p > 0 for p in pos) and pos == sorted(pos), list(zip(order, pos)))
check("tail: begin and end are called once each", fw.count("reaper_hook_defer_begin();") == 1 and fw.count("reaper_hook_defer_end();") == 1)
de = hc[hc.find("void reaper_hook_defer_end(void)"):]
de = de[:de.find("\n}\n")]
p = [de.find(x) for x in ('unsetenv("REAPER_HOOK_DEFER");', "unlink(REAPER_HOOK_DEFER_F);", "if (!had)",
                          'eval("sh", REAPER_HOOK_SH);', "_eval(fc, \">/dev/null\", 0, NULL);", 'eval("sh", REAPER_RG_RECORD);')]
check("end: the token goes first, then hook.sh, the flow cache, and guest isolation's record last (X1)",
      all(x > 0 for x in p) and p == sorted(p), p)
db = hc[hc.find("void reaper_hook_defer_begin(void)"):]
db = db[:db.find("\n}\n")]
check("begin: a token that cannot be written or exported leaves every layer running its own hook",
      (lambda q: all(x > 0 for x in q) and q == sorted(q))([db.find(x) for x in ("reaper_write_atomic(REAPER_HOOK_DEFER_F",
          'setenv("REAPER_HOOK_DEFER", rh_tok, 1) != 0) {', 'unsetenv("REAPER_HOOK_DEFER");', "unlink(REAPER_HOOK_DEFER_F);", "rh_tok[0] = ")]))
check("the token file sits in the root-only folder", '#define REAPER_HOOK_DEFER_F\tREAPER_HOOK_DIR "/hook.defer"' in hh)

# ------------------------------------------------------------------ the hook-run line, run
td = tempfile.mkdtemp(prefix="hookonce_")
try:
    c = os.path.join(td, "p.c"); exe = os.path.join(td, "p")
    open(c, "w").write('#include <stdio.h>\n#define RFL_DIR "/nonexistent"\n#include "reaper_fwlog.h"\n#include "reaper_hook.h"\n'
                       'int main(void) { fputs(REAPER_HOOK_RUN, stdout); fputs("@@", stdout); fputs(REAPER_HOOK_DEFER_TEST, stdout); return 0; }\n')
    r = subprocess.run([CC, "-iquote", os.path.join(SRC, "shared"), "-iquote", os.path.join(SRC, "rc"), "-o", exe, c],
                       capture_output=True, text=True)
    check("REAPER_HOOK_RUN prints through the compiler", r.returncode == 0, r.stderr)
    if r.returncode:
        raise SystemExit
    run_line, test_txt = subprocess.run([exe], capture_output=True, text=True).stdout.split("@@")
    check("no percent sign in the hook line (Gatekeeper prints it with fprintf)", "%" not in run_line)
    hook = os.path.join(td, "hook.sh"); deff = os.path.join(td, "hook.defer"); log = os.path.join(td, "ran")
    open(hook, "w").write('echo ran >> "%s"\n' % log); os.chmod(hook, 0o755)
    line = run_line.replace("/tmp/reaper/hook.sh", hook).replace("/tmp/reaper/hook.defer", deff)
    check("the line names the token file and hook.sh", line != run_line and deff in line and hook in line)
    BB = shutil.which("busybox")
    for label, sh in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        def go(env_tok, file_tok):
            for x in (log, deff):
                if os.path.exists(x): os.unlink(x)
            if file_tok is not None:
                open(deff, "w").write(file_tok + "\n")
            env = dict(os.environ)
            env.pop("REAPER_HOOK_DEFER", None)
            if env_tok is not None:
                env["REAPER_HOOK_DEFER"] = env_tok
            r = subprocess.run(sh + ["-c", line], capture_output=True, text=True, env=env)
            return (os.path.exists(log), r.stderr, r.returncode)
        T = "[%s] " % label
        check(T + "no token: hook.sh runs", go(None, None) == (True, "", 0), go(None, None))
        check(T + "a token that matches the file: skipped, nothing on stderr", go("1.20.3", "1.20.3") == (False, "", 0), go("1.20.3", "1.20.3"))
        check(T + "a token without its file (a daemon kept the variable): runs", go("1.20.3", None) == (True, "", 0), go("1.20.3", None))
        check(T + "a token that differs (an earlier build's): runs", go("1.20.2", "1.20.3") == (True, "", 0))
        check(T + "a file with no token in the environment: runs", go(None, "1.20.3") == (True, "", 0))
        check(T + "an empty token never matches an empty file", go("", "") == (True, "", 0))
except SystemExit:
    pass	# nothing left to run; the failed check is reported below, with exit 1
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
