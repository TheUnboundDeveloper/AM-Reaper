#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A new AiMesh node, and a new device with Gatekeeper off, are in the System Log (REAPER-AIMESH-NODELOG,
REAPER-NEWDEV-NOGK, 2026-12-16).

WHY THIS EXISTS. Both events reached only ASUS's Notification Center, whose page is gone. A mesh node is trusted by every
Reaper layer, so one joining must not pass unseen; a new device was named in the log only while Gatekeeper was on.

WHAT IT DOES. (A) Builds the node-list block of rc/reaper_aimesh.c on the host and walks it through joins and leaves: a new
node at once, a list that is empty for a moment says nothing, a node gone for ten minutes is reported once and is new again
when it returns. (B) Lifts section 3j out of rc/rwatch.c and runs it under sh, and busybox ash when there is one, against an
event store made here, read with the staged sqlite3 (under qemu) or the host's: nothing on the first run, nothing with
Gatekeeper on, each new device once, names cleaned, five at most and then a number, a cleaned store and a damaged one.

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, sqlite3, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
CC = shutil.which("gcc") or shutil.which("cc")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_aimesh.c")) or not CC:
    print("SKIP: no router tree (argv[1] or REAPER_ROUTER_SRC) or no host C compiler"); sys.exit(77)
FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:900])
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
am, rw = rd("rc", "reaper_aimesh.c"), rd("rc", "rwatch.c")
tmp = tempfile.mkdtemp(prefix="nml_")
try:
    # ------------------------------------------------------------------ (A) the node list
    m = re.search(r"/\* REAPER-AIMESH-NODES-BEGIN.*?\*/(.*?)/\* REAPER-AIMESH-NODES-END \*/", am, re.S)
    v = re.search(r"static int aimesh_valid_mac\(const char \*m\)\n\{.*?\n\}\n", am, re.S)
    check("reaper_aimesh.c carries the node-list block", bool(m and v))
    if not (m and v): sys.exit(1)
    c = os.path.join(tmp, "a.c")
    open(c, "w").write("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <ctype.h>\n#define AIMESH_GONE 600\n" + v.group(0) + m.group(1) + r'''
static void say(int a, const char *m) { printf("%s%s ", a ? "+" : "-", m + 15); }
int main(int c, char **v) { char known[4][18], now[8][18]; long missed[8] = {0}; int nk = 0, i, n, ch;
	for (i = 1; i + 1 < c; i += 2) { n = aimesh_nodes(v[i + 1], now, 8);
		if (i == 1) { memcpy(known, now, sizeof(known)); nk = n; printf("start %d\n", nk); continue; }
		ch = aimesh_diff(known, missed, &nk, now, n, atol(v[i]), 4, say); printf("| %d %d\n", ch, nk); }
	return 0; }
''')
    r = subprocess.run([CC, "-Wall", "-Werror", "-o", os.path.join(tmp, "a"), c], capture_output=True, text=True)
    check("it builds with -Wall -Werror", r.returncode == 0, r.stderr)
    A, B, C = "02:00:5E:00:53:0A", "02:00:5E:00:53:0b", "02:00:5E:00:53:0C"
    rec = lambda *x: "".join("<%s>02:00:5E:00:53:71>02:00:5E:00:53:72>1700000000" % y for y in x)
    def walk(*steps): return [l.strip() for l in subprocess.run([os.path.join(tmp, "a")] + [str(y) for s in steps for y in s], capture_output=True, text=True).stdout.splitlines()]
    o = walk((0, rec(A)), (10, rec(A)), (20, rec(A, B)), (30, rec(A, B)))
    check("only the node's own address counts; a new one is said once", o == ["start 1", "| 0 1", "+0B | 1 2", "| 0 2"], o)
    o = walk((0, rec(A, B)), (100, ""), (400, rec(B, A)), (700, ""), (1200, rec(A, B)))
    check("a list that is empty for a moment says nothing", o == ["start 2"] + ["| 0 2"] * 4, o)
    o = walk((0, rec(A, B)), (100, rec(A)), (699, rec(A)), (700, rec(A)), (800, rec(A)), (900, rec(A, B)))
    check("gone for ten minutes: said once, and new again when it returns", o == ["start 2", "| 0 2", "| 0 2", "-0B | 1 1", "| 0 1", "+0B | 1 2"], o)
    o = walk((0, rec(A)), (5000, ""), (100, ""), (600, ""), (701, ""))
    check("a restart (the uptime starts again) does not shorten the ten minutes", o == ["start 1", "| 0 1", "| 0 1", "| 0 1", "-0A | 1 0"], o)
    o = walk((0, "junk<zz>1<%s" % A[:10]), (5, ";reboot<%s>x" % A))
    check("text that is no address is nothing", o == ["start 0", "+0A | 1 1"], o)
    code = re.sub(r"/\*.*?\*/", "", am, flags=re.S)
    check("the applet does it under its lock, not inside rc itself, and not on a mesh node",
          re.search(r'if \(getpid\(\) != 1\) \{\s*lock = file_lock\("reaper_aimesh"\);\s*aimesh_nodelog\(\);\s*aimesh_alias\(door, nd\);\s*file_unlock\(lock\);', code) is not None
          and 'if (nvram_get_int("re_mode") == 1)' in code)
    check("a new node is a warning and an alert, a leave a plain line", 'reaper_log(LOG_WARNING, "reaper_aimesh", "a new AiMesh node joined' in code
          and code.count('reaper_alert("mesh-node"') == 1 and 'logmessage("reaper_aimesh", "an AiMesh node left' in code)
    check("the known nodes are kept in /jffs, root only, written aside and renamed", '#define AIMESH_KNOWN  "/jffs/reaper/aimesh_nodes"' in am and "fchmod(fileno(f), 0600);" in code
          and 'rename(AIMESH_KNOWN ".tmp", AIMESH_KNOWN)' in code)

    # ------------------------------------------------------------------ (B) new devices without Gatekeeper
    U = {"n": "\n", "t": "\t"}
    a = rw.index('"# 3j) a device new'); b = rw.index('"# 4) GDX host-TCP pool', a)
    sec = "".join(re.sub(r"\\(.)", lambda x: U.get(x.group(1), x.group(1)), s) for s in re.findall(r'"((?:[^"\\]|\\.)*)"', re.sub(r"/\*.*?\*/", "", rw[a:b], flags=re.S)))
    q, sq = shutil.which("qemu-arm-static"), os.path.join(FS, "usr", "sbin", "sqlite3")
    wrap = os.path.join(tmp, "sqlite3")
    if q and os.path.isfile(sq): open(wrap, "w").write('#!/bin/sh\nexec %s -L %s %s "$@"\n' % (q, FS, sq))
    elif shutil.which("sqlite3"): open(wrap, "w").write('#!/bin/sh\nexec %s "$@"\n' % shutil.which("sqlite3"))
    else: wrap = None
    if not wrap: print("note: no sqlite3 to run - section 3j is not run")
    else:
        os.chmod(wrap, 0o755)
        BB = shutil.which("busybox")
        for label, shl in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
            T = "[%s] " % label
            d = os.path.join(tmp, label); os.mkdir(d); db = os.path.join(d, "nt.db")
            def new_db(n):
                if os.path.exists(db): os.unlink(db)
                k = sqlite3.connect(db); k.execute("CREATE TABLE nt_center(tstamp VARCHAR(12),event VARCHAR(8),status UNSIGNED BIG INT,msg VARCHAR(512))")
                for i in range(n): k.execute("insert into nt_center values('1704067253','10010',0,?)", ('{ "cname": "old", "macaddr": "02:00:5E:00:53:%02X", "dut": "X" }' % i,))
                k.commit(); k.close()
            def add(*rows):
                k = sqlite3.connect(db)
                for e, msg in rows: k.execute("insert into nt_center values('1704067253',?,0,?)", (e, msg))
                k.commit(); k.close()
            dev = lambda mac, name: '{ "cname": "%s", "macaddr": "%s", "dut": "X" }' % (name, mac)
            def tick(gk="0", mode="1"):
                for f in ("log", "al"):
                    open(os.path.join(d, f), "w").close()
                p = os.path.join(d, "t.sh")
                open(p, "w").write("_nvc() { case $1 in gk_enable) echo %s;; sw_mode) echo %s;; esac; }\nlogger() { echo \"$*\" >> %s/log; }\n_ntf() { echo \"$1|$2\" >> %s/al; }\n" % (gk, mode, d, d)
                                   + sec.replace("/jffs/.sys/nc/nt_db.db", db).replace("/usr/sbin/sqlite3", wrap).replace("/tmp/reaper/", d + "/"))
                r = subprocess.run(shl + [p], capture_output=True, text=True, cwd=d)
                return open(os.path.join(d, "log")).read().splitlines(), open(os.path.join(d, "al")).read().splitlines(), r.stderr
            new_db(3)
            check(T + "the first run says nothing about the devices already in the store", tick() == ([], [], ""), tick())
            add(("10010", dev("02:00:5e:00:53:01", "Kitchen-TV")), ("10015", "{}"), ("10011", dev("02:00:5E:00:53:02", "")))
            lg, al, er = tick()
            check(T + "each new device once, Wi-Fi or cable, an old date does not matter", lg == ['-t rwatch new device on the network: 02:00:5E:00:53:01, by Wi-Fi, named "Kitchen-TV"',
                  '-t rwatch new device on the network: 02:00:5E:00:53:02, by cable, named "no name"'] and al == ["new-device|Kitchen-TV (02:00:5E:00:53:01), by Wi-Fi", "new-device|no name (02:00:5E:00:53:02), by cable"] and er == "", (lg, al, er))
            check(T + "not a second time", tick()[:2] == ([], []))
            add(("10010", dev("02:00:5E:00:53:03", "$(touch PWNED)`touch PWNED`\\n|x" + "y" * 60)), ("10010", dev("not a mac; reboot", "n")), ("10010", "{ broken"))
            lg, al, er = tick()
            # review 2026-12-20 (D-4, log half): the name keeps letters, digits, space . _ - only and stands last, quoted
            check(T + "a hostile name stays text, on one line, cut short, without $ ( ) ` | and quotes; what is no address or no JSON is left out",
                  len(lg) == 1 and "touch PWNED" in lg[0] and not any(c in lg[0].split("named", 1)[1].strip()[1:-1] for c in "$()`|\"\\") and len(lg[0]) < 110 and not os.path.exists(os.path.join(d, "PWNED")) and er == "", (lg, er))
            add(*[("10010", dev("02:00:5E:00:53:%02X" % (i + 32), "d%d" % i)) for i in range(9)])
            lg, al, er = tick()
            check(T + "many at once: five lines, then a number", len(lg) == 6 and lg[5] == "-t rwatch 4 more new device(s) on the network since the last check" and al[5] == "device-burst|4 more new devices since the last check", lg)
            add(("10010", dev("02:00:5E:00:53:41", "with-gk")))
            check(T + "with Gatekeeper on nothing is said, and switching it off later does not bring it up", tick(gk="1")[:2] == ([], []) and tick()[:2] == ([], []) and not tick(mode="3")[0])
            tick(); new_db(1)
            check(T + "a store that was cleaned is followed from where it is", tick()[:2] == ([], []))
            add(("10010", dev("02:00:5E:00:53:42", "after")))
            check(T + "... and the next device is said", len(tick()[0]) == 1)
            at = open(os.path.join(d, "newdev.row")).read(); open(db, "w").write("not a database, not a database, not a database")
            lg, al, er = tick()
            check(T + "a damaged store is no answer: nothing is said, the place is kept", (lg, al, er) == ([], [], "") and open(os.path.join(d, "newdev.row")).read() == at, (lg, er))
            os.unlink(db)
            check(T + "no store, nothing", tick() == ([], [], ""))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
