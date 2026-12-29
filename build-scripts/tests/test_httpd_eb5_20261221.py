#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Web server: no 2 s wait for an Alerts test, the port line kept 5 s, the lease text kept 2 s, the "<%" answer kept.

WHY THIS EXISTS. Review 2026-12-20, plan T2 EB5:
  - P-20 / A-P3 (REAPER-ALERT-NOWAIT): "Test" and "Find chat ID" on the Alerts tab looked for the answer ten times
    200 ms apart inside the request - the single-request web server answered nothing else for up to 2 s. Now one
    look after 200 ms, then the page asks once a second; the first 5 s of the job count as at work even before the
    sender has written its mark.
  - P-18 (REAPER-PORTSTAT-CACHE): the dashboard's port tiles started `ATE Get_WanLanStatus` every 5 s per open
    dashboard; its one line is kept 5 s.
  - P-21 / A-P4 (REAPER-V6CL-LEASECACHE): the Wireless Log read every lease file once per radio on every poll; the
    joined text is kept 2 s and every caller still gets its own copy to free.
  - P-21 / A-P2 (REAPER-HASEJ-CACHE): the "<%" scan read a script again on every request; the answer is kept per file
    identity (device, inode, size, change and modification times).
  (A-P5, the session walk on the stall path only, is run in test_httpd_session_hostnote_20261218.py.)

WHAT IT DOES. Lifts reaper_wanlan_line() and reaper_file_has_ej() out of the source and runs them on the host with a
counting popen / fopen; pins the job wait and the lease cache statically.
Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC).
"""
import os, re, shutil, subprocess, sys, tempfile, time

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
web, hc, v6 = rd("httpd/web.c"), rd("httpd/httpd.c"), rd("httpd/reaper_v6cl.c")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

def function(s, sig):
    i = s.find(sig)
    if i < 0:
        fails.append("missing " + sig[:60]); return ""
    return s[i:s.find("\n}\n", i) + 3]

# ------------------------------------------------------------------ P-20
a = web.find('if (!strcmp(action, "test") || !strcmp(action, "tgpair")) {')
b = web.find('if (!strcmp(action, "job")) {', a)
st, jb = web[a:b], web[b:web.find("\n\t}\n", b)]
check("P-20: the start looks once, 200 ms after starting the job, then answers pending",
      st.count("usleep(200 * 1000);") == 1 and "i < 10" not in st
      and 0 < st.find('doSystem("%s", cmd);') < st.find("usleep(200 * 1000);") < st.find("if (ralert_job_answer(stream, id))")
      < st.find('websWrite(stream, "{\\"ok\\":1,\\"pending\\":\\"%llu\\"}", id);'))
check("P-20: the start time is noted before the job starts", 0 < st.find("ralert_job_at = uptime();") < st.find('doSystem("%s", cmd);'))
check("P-20: a poll in the job's first 5 s is pending even before the sender's mark",
      'if (id == ralert_job_id && (f_exists(REAPER_ALERT_DIR "/job.run") ||\n\t\t    (ralert_job_at >= 0 && uptime() >= ralert_job_at && uptime() - ralert_job_at < 5)))' in jb)

# ------------------------------------------------------------------ P-21 lease text (static: rv6cl's host build leaves it out)
lt = function(v6, "char *rv6cl_lease_text(void)\n{")
check("A-P4: a text younger than 2 s is handed out as a copy, no file read",
      lt.find("if (v6cl_leases && v6cl_leases_at && up >= v6cl_leases_at && up - v6cl_leases_at < 2)\n\t\treturn strdup(v6cl_leases);")
      < lt.find("v6cl_slurp(") and lt.find("return strdup(v6cl_leases);") > 0)
check("A-P4: a new text replaces the kept one (the old one freed) and the caller gets a copy",
      "free(v6cl_leases);\n\tv6cl_leases = buf;\n\tv6cl_leases_at = up ? up : 1;\n\treturn buf ? strdup(buf) : NULL;" in lt)
check("A-P4: the caller still frees what it is given",
      "if (leaselist) free(leaselist);" in rd("httpd/sysdeps/web-broadcom-am.c"))

# ------------------------------------------------------------------ P-18, run
wl = function(web, "static int reaper_wanlan_line(char *line, size_t len)\n{")
ej = function(web, "static int\nej_get_wan_lan_status(int eid, webs_t wp, int argc, char **argv)\n{")
check("P-18: ej_get_wan_lan_status reads the kept line, and starts nothing itself",
      "if (!reaper_wanlan_line(line, sizeof(line)))" in ej and "popen(" not in ej and web.count('popen("ATE Get_WanLanStatus", "r")') == 1)
code = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static long now = 100; static int starts, fail;
static long uptime(void) { return now; }
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static FILE *fake_popen(const char *c, const char *m) { static char b[64]; (void)m; if (fail || strcmp(c, "ATE Get_WanLanStatus")) return NULL;
	starts++; snprintf(b, sizeof(b), "W0=G;L1=X;L2=%c;\r\n", 'A' + starts); return fmemopen(b, strlen(b), "r"); }
#define popen fake_popen
#define pclose fclose
''' + wl + r'''
int main(void)
{
	char l[128]; int t;
	for (t = 0; t < 12; t++) { reaper_wanlan_line(l, sizeof(l)); now++; }
	printf("starts %d last %s", starts, l);
	fail = 1; now += 10; printf("fail %d\n", reaper_wanlan_line(l, sizeof(l)));
	return 0;
}
'''
td = tempfile.mkdtemp(prefix="eb5_")
try:
    def build(code, label):
        c = os.path.join(td, label + ".c"); exe = os.path.join(td, label)
        open(c, "w").write(code)
        r = subprocess.run([CC, "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter", "-o", exe, c], capture_output=True, text=True)
        check(label + ": compiles on the host", r.returncode == 0, r.stderr)
        return exe if r.returncode == 0 else None
    exe = build(code, "portstat")
    out = subprocess.run([exe], capture_output=True, text=True).stdout if exe else ""
    print(out, end="")
    check("P-18: twelve asks a second apart start ATE three times (at 0, 5 and 10 s)", out.startswith("starts 3 "), out)
    check("P-18: the kept line is the newest", "L2=D;" in out)
    check("P-18: ATE failing after the window: no line (the hook answers its error as before)", "fail 0" in out)

    # -------------------------------------------------------------- A-P2, run
    he = function(hc, "static int reaper_file_has_ej(const char *file)\n{")
    code = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
static int opens;
static FILE *count_fopen(const char *p, const char *m) { opens++; return fopen(p, m); }
#define REAPER_HASEJ_N 32
''' + he.replace("fopen(file, \"r\")", "count_fopen(file, \"r\")") + r'''
int main(int argc, char **argv)
{
	int i, r = 0;
	(void)argc;
	for (i = 0; i < 5; i++) r += reaper_file_has_ej(argv[1]);
	printf("tag %d opens %d\n", r, opens); opens = 0;
	for (i = 0; i < 5; i++) r = reaper_file_has_ej(argv[2]);
	printf("plain %d opens %d\n", r, opens); opens = 0;
	r = reaper_file_has_ej(argv[3]);
	printf("missing %d opens %d\n", r, opens);
	fflush(stdout);
	return 0;
}
'''
    check("A-P2: the scan is found and keeps its reader", bool(he) and he.count('fopen(file, "r")') == 1)
    exe = build(code, "hasej")
    f1, f2 = os.path.join(td, "a.js"), os.path.join(td, "b.js")
    open(f1, "w").write("var x = '<% nvram_get(\"a\"); %>';\n"); open(f2, "w").write("var y = 1;\n" * 2000)
    out = subprocess.run([exe, f1, f2, os.path.join(td, "none.js")], capture_output=True, text=True).stdout if exe else ""
    print(out, end="")
    check("A-P2: a script with a tag: 1 five times, read once", "tag 5 opens 1\n" in out, out)
    check("A-P2: a script without one: 0 five times, read once", "plain 0 opens 1\n" in out, out)
    check("A-P2: a missing file: 0, as before", "missing 0 opens 1\n" in out, out)
    # a file written again (same size, same mtime second) is read again: the change time or the inode moves
    drv = r'''
int main(int argc, char **argv)
{
	FILE *f; int a, b;
	(void)argc;
	a = reaper_file_has_ej(argv[1]);
	f = fopen(argv[2], "w"); fputs("var x = 'xxxxxxxxxxxxxxxxxxxxxxxx';\n", f); fclose(f);
	rename(argv[2], argv[1]);
	b = reaper_file_has_ej(argv[1]);
	printf("before %d after %d opens %d\n", a, b, opens);
	return 0;
}
'''
    code2 = code[:code.index("int main(int argc, char **argv)")] + drv
    exe2 = build(code2, "hasej2")
    f3, f4 = os.path.join(td, "c.js"), os.path.join(td, "c.new")
    open(f3, "w").write("var x = '<% nvram_get(\"zz\"); %>';\n")
    out = subprocess.run([exe2, f3, f4], capture_output=True, text=True).stdout if exe2 else ""
    print(out, end="")
    check("A-P2: a file replaced by one of the same size loses its tag at once (new inode: read again)",
          "before 1 after 0 opens 2" in out, out)
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
