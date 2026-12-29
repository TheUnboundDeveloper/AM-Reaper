#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Watcher: the System Log mirror neither repeats nor loses lines (2026-12-20 check, H-B1 = P-26).

WHY THIS EXISTS. The mirror (store kind "slog") copies the lines the System Log got since the last check. Its position
lived in /tmp only: after a reboot the whole log that survived in /jffs was appended again; and when the log rotated,
the lines the old file got after the last check were never copied. The position is now "<lines> <id>" (the id = the
log's first line, hashed), kept in /tmp and beside the mirror through rstore; a rotation copies the rest of the old
file (when its first line is the id) before the new file.

WHAT IT DOES. Lifts the block out of rc/rwatch.c, points it at scratch files with a stand-in rstore, and runs it check
by check under sh and busybox ash: first run, new lines, a reboot, a rotation, a reboot with a rotation while the router
was down. The mirror must hold every line once, in order. Exit 0 pass, 1 fail, 77 skipped (no router tree).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")):
    print("SKIP: no router source tree"); sys.exit(77)
rw = open(os.path.join(SRC, "rc", "rwatch.c"), encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:500]) if detail and not cond else ""))
    if not cond: fails.append(name)

a = rw.find('"case \\"$DS\\" in *,slog,*)\\n"'); z = rw.find('"esac\\n"', a)
check("the mirror block is found", 0 < a < z)
lines = []
for ln in rw[a:z + 12].split("\n"):
    m = re.match(r'\s*"(.*)\\n"', ln)
    if m: lines.append(m.group(1).encode("latin-1", "backslashreplace").decode("unicode_escape"))
block = "\n".join(lines) + "\n"
check("the position is kept beside the mirror through rstore, never by path",
      "/usr/sbin/rstore put \"$BASE\" - syslog.mirror.pos" in block and "/usr/sbin/rstore get \"$BASE\" - syslog.mirror.pos" in block)

T = tempfile.mkdtemp(prefix="slog_")
try:
    BB = shutil.which("busybox")
    for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        d = os.path.join(T, label); jf = os.path.join(d, "jffs"); tmp = os.path.join(d, "tmp"); st = os.path.join(d, "store")
        for x in (jf, os.path.join(tmp, "reaper"), st): os.makedirs(x)
        real = os.path.join(jf, "syslog.log"); link = os.path.join(tmp, "syslog.log")
        os.symlink(real, link)
        body = block.replace("/tmp/syslog.log", link).replace("/tmp/reaper/", os.path.join(tmp, "reaper") + "/").replace("/usr/sbin/rstore", "rstore")
        stub = ('rstore() { case "$1" in append) cat >> "%(st)s/$4";; put) cp "$5" "%(st)s/$4"; echo x >> "%(st)s/puts";; '
                'get) [ -f "%(st)s/$4" ] && cp "%(st)s/$4" "$5";; esac; }\nDS=",slog,"; VOLATILE=0; BASE=x\n') % {"st": st}
        sc = os.path.join(d, "t.sh"); open(sc, "w").write(stub + body)
        n = [0]; allines = []
        def add(k):
            with open(real, "a") as f:
                for _ in range(k):
                    n[0] += 1; s = "Dec 20 18:%02d:%02d line %d" % (n[0] // 60, n[0] % 60, n[0]); f.write(s + "\n"); allines.append(s)
        def tick():
            r = subprocess.run(shl + [sc], capture_output=True, text=True, timeout=30)
            return r.returncode, r.stderr
        def mirror():
            p = os.path.join(st, "syslog.mirror"); return open(p).read().splitlines() if os.path.exists(p) else []
        def reboot(): os.unlink(os.path.join(tmp, "reaper", "rhist.slogn"))
        def rotate(): os.replace(real, real + "-1")
        t = "[%s] " % label
        add(3); rc = tick()
        check(t + "first run: the whole log", mirror() == allines and rc[1] == "", (mirror(), rc))
        add(2); tick()
        check(t + "new lines are appended once", mirror() == allines, mirror())
        reboot(); add(1); tick()
        check(t + "after a reboot the surviving log is NOT appended again, the new line is", mirror() == allines, mirror())
        add(2); rotate(); add(2); tick()
        check(t + "a rotation: the old file's last lines are copied, then the new file - nothing lost, nothing twice", mirror() == allines, mirror())
        add(1); reboot(); rotate(); add(3); tick()
        check(t + "a reboot with a rotation while down: the old file's rest from the stored position, then the new file", mirror() == allines, mirror())
        puts = lambda: len(open(os.path.join(st, "puts")).readlines())
        p0 = puts(); tick()
        check(t + "a check with nothing new adds nothing", mirror() == allines, len(mirror()))
        check(t + "... and does not write the position again (each write is synced to the store)", puts() == p0, (p0, puts()))
        add(1); tick()
        check(t + "the next new line writes the position once", puts() == p0 + 1 and mirror() == allines, (p0, puts()))
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
