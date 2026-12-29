#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Radio daemons ask the driver in-process; the log collector and the DNS check sleep to their next deadline.

WHY THIS EXISTS. Review 2026-12-20, plan T2 EB4:
  - P-12 / G-P2 / H-P7: reaper_bwfloor asked "is the radio up?" and "is it in a DFS check?" through a shell and the
    1.4 MB `wl` per radio every 15 s (about 35,000 process starts a day); rpunctd read `wl chanim_stats` the same way
    every 10 s per radio and walked every /proc entry twice a tick to see whether the applier ran.
    REAPER-BWFLOOR-IOCTL: WLC_GET_UP and the "dfs_status" iovar (state 1 = PRE-ISM CAC, the only state `wl` prints
    with "(CAC)"); the text read answers only when the call fails. REAPER-RPUNCT-IOCTL: the version-4 record (the
    one `wl chanim_stats` prints - metal 2026-12-21), text on legacy-blob builds and any other reply (plan X16).
    REAPER-RPUNCT-PIDFILE: the applier leaves its pid while it runs; rpunctd checks pid + name.
  - D-P5: rchqd slept a second at a time (it keeps its text read: the busy figures it uses are wl's own arithmetic,
    not in the tree, so a struct read could not be shown to match).
  - D-P6 (REAPER-FWLOG-LIGHT): the watchdog read the collector's stats file and comm every 2 s; now every 30 s, with
    the remembered pid tested every 2 s.
  - D-P7 (REAPER-RFLOGD-DEADLINE, REAPER-RDNSHC-NAP): rflogd and rdnshc woke once a second with nothing to do.

WHAT IT DOES. Lifts the functions out of the source, compiles them on the host with stubs for the driver calls
and checks the answers; checks the mirrored record against the vendor header when the tree has it; runs the
applier check against a real process named reaper_punct; counts hc_nap's wake-ups; pins the wiring statically.
Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router source tree - argv[1] or REAPER_ROUTER_SRC).
"""
import os, re, shutil, signal, subprocess, sys, tempfile, time

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rpunctd", "rpunctd.c")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")
HERE = os.path.dirname(os.path.abspath(__file__))
mk = open(os.path.join(HERE, "..", "verify_markers.txt"), encoding="utf-8").read()

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

bwf, rp, pu, rch, fwl, rfl, dns = (rd(p) for p in ("rc/reaper_bwfloor.c", "rpunctd/rpunctd.c", "rc/reaper_punct.c",
                                                    "rchqd/rchqd.c", "rc/reaper_fwlog.c", "rflogd/rflogd.c", "rc/rdnshc.c"))
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))

def function(s, sig):
    i = s.find(sig)
    if i < 0:
        fails.append("missing function " + sig[:60]); return ""
    return s[i:s.find("\n}\n", i) + 3]

def compile_run(code, label, args=()):
    td = tempfile.mkdtemp(prefix="radioioctl_")
    c = os.path.join(td, "t.c"); exe = os.path.join(td, "t")
    open(c, "w").write(code)
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter", "-o", exe, c],
                       capture_output=True, text=True)
    check(label + ": compiles on the host", r.returncode == 0, r.stderr)
    if r.returncode != 0:
        return "", td
    return subprocess.run([exe] + list(args), capture_output=True, text=True, timeout=60).stdout, td

# ------------------------------------------------------------------ static wiring
ru = function(bwf, "static int radio_up(const char *ifn)\n{")
ic = function(bwf, "static int in_cac(const char *ifn)\n{")
check("bwfloor: radio up asked by WLC_GET_UP first, the text read only when the call fails",
      0 < ru.find("wl_ioctl((char *)ifn, WLC_GET_UP, &up, sizeof(up)) == 0") < ru.find('wl_first_line(ifn, "isup"'))
check("bwfloor: the DFS state by the dfs_status iovar first, the text read only when it fails",
      0 < ic.find('wl_iovar_get((char *)ifn, "dfs_status", st, sizeof(st)) == 0') < ic.find('wl_first_line(ifn, "dfs_status"'))
check("rpunctd: read_phy asks the driver first and keeps the text read behind it",
      re.search(r"if \(read_phy_ioctl\(r, &gl, &bp, &kn\)\) \{.*?\} else \{.*?chanim_stats 2>/dev/null", rp, re.S) is not None)
rpi = function(rp, "static int read_phy_ioctl(struct radio *r, int *gl, int *bp, int *kn)\n{")
check("rpunctd: a legacy-blob build never takes the record (plan X16)",
      rpi.find("#ifdef RTCONFIG_REAPER_LEGACY_BLOBS") > 0 and rpi.find("return 0;\n#else") > rpi.find("#ifdef RTCONFIG_REAPER_LEGACY_BLOBS"))
check("rpunctd: the status says which read gave the figures", '\\"phy_via\\":\\"%s\\"' in rp)
check("rpunctd: no /proc walk for the applier left", "pids(RP_APPLIER_NAME)" not in rp and rp.count("applier_running()") >= 4,
      rp.count("applier_running()"))
main = function(pu, "int reaper_punct_main(int argc, char *argv[])\n{")
check("applier: writes its pid file before anything else it does",
      0 < main.find("pu_pidfile(1);") < main.find("state_read(prev);"))
check("applier: takes it away before each of its returns",
      main.count("return 0;") == 2 and main.count("pu_pidfile(0);\n") == 2
      and all(main.rfind("pu_pidfile(0);", 0, m.start()) > main.rfind("return 0;", 0, m.start())
              for m in re.finditer(r"return 0;", main)))
check("applier and rpunctd name the same file", '"/tmp/reaper/reaper_punct.pid"' in pu and '"/tmp/reaper/reaper_punct.pid"' in rp)
check("rchqd: one sleep per tick", "sleep(RCHQ_TICK);" in rch and "s < RCHQ_TICK && running; s++" not in rch)
w = function(fwl, "void reaper_fwlog_watch(void)\n{")
check("fwlog watch: the stats file every 30 s while the remembered pid answers",
      "if (last_alive == 1 && rfl_pid > 1 && upn - full_at < 30 && upn >= full_at && kill(rfl_pid, 0) == 0)" in w
      and "alive = rfl_alive();\n\t\t\tfull_at = upn;" in w and w.count("rfl_alive()") == 1)
check("rflogd: the poll waits for the nearest timer, at most RFL_BEAT", "n = poll(pf, (nfds_t)C.ngroups, (int)wait_ms);" in rfl
      and "if (wait_ms > RFL_BEAT * 1000L) wait_ms = RFL_BEAT * 1000L;" in rfl and "poll(pf, (nfds_t)C.ngroups, 1000)" not in rfl)
for k in ("bin/rpunctd|/tmp/reaper/reaper_punct.pid|1", "sbin/rc|/tmp/reaper/reaper_punct.pid|1", 'bin/rpunctd|"phy_via":"%s"|1'):
    check("build marker: " + k, k in mk)

if fails:
    for f in fails: print("FAIL " + f)
    sys.exit(1)

# ------------------------------------------------------------------ bwfloor: the answers
code = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int ioctl_fail, up_val = 1, dfs_state, text_calls;
static char text_isup[16] = "1", text_dfs[160] = "";
int wl_ioctl(char *n, int cmd, void *buf, int len) { (void)n; (void)len; if (ioctl_fail) return -1; if (cmd == 162) *(int *)buf = up_val; return 0; }
int wl_iovar_get(char *n, char *v, void *buf, int len) { (void)n; if (ioctl_fail || strcmp(v, "dfs_status")) return -1;
	memset(buf, 0, len); ((unsigned int *)buf)[0] = dfs_state; ((unsigned int *)buf)[1] = 1234; return 0; }
static int wl_first_line(const char *ifn, const char *args, char *buf, size_t len)
{ (void)ifn; text_calls++; snprintf(buf, len, "%s", strcmp(args, "isup") ? text_dfs : text_isup); return 0; }
''' + bwf[bwf.find("#ifndef WLC_GET_UP"):bwf.find("#define BF_DFS_PREISM_CAC")] + "#define BF_DFS_PREISM_CAC\t1\n" + ru + ic + r'''
int main(void)
{
	int s;
	for (s = 0; s < 8; s++) { dfs_state = s; printf("state %d cac %d\n", s, in_cac("wl1")); }
	up_val = 1; printf("up1 %d\n", radio_up("wl1"));
	up_val = 0; printf("up0 %d\n", radio_up("wl1"));
	printf("text calls %d\n", text_calls);
	ioctl_fail = 1;
	strcpy(text_dfs, "state PRE-ISM Channel Availability Check(CAC) time elapsed 3000ms");
	{ int c = in_cac("wl1"), u = radio_up("wl1"); printf("fallback cac %d up %d text calls %d\n", c, u, text_calls); }
	return 0;
}
'''
out, _ = compile_run(code, "bwfloor reads")
print(out, end="")
check("only state 1 (PRE-ISM CAC, the one wl prints with \"(CAC)\") reads as a DFS check",
      all(("state %d cac %d" % (s, 1 if s == 1 else 0)) in out for s in range(8)), out)
check("radio up = the driver's 1, down = 0", "up1 1\n" in out and "up0 0\n" in out)
check("no wl started while the driver answers", "text calls 0\n" in out)
check("a failed call falls back to the text read", "fallback cac 1 up 1 text calls 2" in out)

# ------------------------------------------------------------------ rpunctd: the record
mir = rp[rp.find("#define WL_CHANIM_STATS_VERSION_4"):rp.find("extern int wl_iovar_getbuf(char *ifname, char *iovar, void *param")]
fields = re.findall(r"^\t[a-z0-9_]+ ([a-zA-Z0-9_, \[\]]+);", mir[mir.find("typedef struct {"):mir.find("} chanim_stats_v4_t;")], re.M)
mine = [n.strip().split("[")[0] for f in fields for n in f.split(",")]
hdr = os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "bcmdrivers", "broadcom", "net", "wl", "impl103", "main",
                   "components", "wlioctl", "include", "wlioctl.h")
if os.path.isfile(hdr):
    h = open(hdr, encoding="utf-8", errors="surrogateescape").read()
    blk = h[h.find("typedef struct chanim_stats {"):h.find("} chanim_stats_t;")]
    theirs = [re.sub(r"\[.*", "", l.split()[1].rstrip(";")) for l in blk.splitlines()[1:] if l.strip() and not l.strip().startswith("/")]
    check("the mirrored record lists the vendor chanim_stats_t fields in order (PAD as pad)",
          [x.lower() for x in mine] == [x.lower() for x in theirs], (mine, theirs))
    check("the vendor version is still 4", "#define WL_CHANIM_STATS_VERSION\t\tWL_CHANIM_STATS_VERSION_4" in h)
else:
    print("note: impl103 wlioctl.h not in this tree - the field order check is skipped")
code = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define CCASTATS_MAX 9
#define WL_CHANIM_BUF_LEN (8 * 1024)
#define OFF(t, f) ((unsigned)(size_t)&((t *)0)->f)
static char iobuf[WL_CHANIM_BUF_LEN] __attribute__((aligned(8)));
struct radio { char ifn[16]; };
static int reply_version = 4, reply_count = 1, fail, asked_version, asked_count, asked_len;
''' + mir + r'''
int wl_iovar_getbuf(char *ifname, char *iovar, void *param, int paramlen, void *bufptr, int buflen)
{
	wl_chanim_stats_v4_t *q = param, *r = bufptr;
	(void)ifname; (void)buflen;
	if (fail || strcmp(iovar, "chanim_stats")) return -1;
	asked_version = q->version; asked_count = q->count; asked_len = paramlen;
	memset(bufptr, 0, 256);
	r->buflen = 200; r->version = reply_version; r->count = reply_count;
	r->stats[0].glitchcnt = 808; r->stats[0].badplcp = 47; r->stats[0].bgnoise = -98; r->stats[0].chanspec = 0x1007;
	return 0;
}
''' + rpi + r'''
int main(void)
{
	struct radio r = { "wl0" };
	int gl = 0, bp = 0, kn = 0, ok;
	printf("layout glitch %u badplcp %u cca %u noise %u chanspec %u size %u\n", OFF(chanim_stats_v4_t, glitchcnt),
	       OFF(chanim_stats_v4_t, badplcp), OFF(chanim_stats_v4_t, ccastats), OFF(chanim_stats_v4_t, bgnoise),
	       OFF(chanim_stats_v4_t, chanspec), (unsigned)sizeof(chanim_stats_v4_t));
	ok = read_phy_ioctl(&r, &gl, &bp, &kn);
	printf("v4 ok %d gl %d bp %d kn %d asked v%d count %d len %d\n", ok, gl, bp, kn, asked_version, asked_count, asked_len);
	reply_version = 3; printf("v3 ok %d\n", read_phy_ioctl(&r, &gl, &bp, &kn));
	reply_version = 4; reply_count = 0; printf("count0 ok %d\n", read_phy_ioctl(&r, &gl, &bp, &kn));
	reply_count = 1; fail = 1; printf("fail ok %d\n", read_phy_ioctl(&r, &gl, &bp, &kn));
	return 0;
}
'''
out, _ = compile_run(code, "rpunctd record")
print(out, end="")
check("the record's layout: glitch 0, bad PLCP 4, CCA 8, noise 17, chanspec 18, 80 bytes",
      "layout glitch 0 badplcp 4 cca 8 noise 17 chanspec 18 size 80" in out, out)
check("a version-4 reply gives wl's glitch / badplcp / knoise columns; asked as wl asks (v4, one record)",
      "v4 ok 1 gl 808 bp 47 kn -98 asked v4 count 1 len 92" in out, out)
check("any other version, no record or a failed call leaves it to the text read",
      "v3 ok 0" in out and "count0 ok 0" in out and "fail ok 0" in out)

# ------------------------------------------------------------------ rpunctd: the applier check
ar = function(rp, "static int applier_running(void)\n{")
code = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <unistd.h>\n#include <signal.h>\n"
        "#include <fcntl.h>\n#include <sys/types.h>\n#define RP_APPLIER_NAME \"reaper_punct\"\nstatic const char *pidpath;\n"
        "#define RP_APPLIER_PID pidpath\n" + ar + "int main(int c, char **v) { (void)c; pidpath = v[1]; printf(\"running %d\\n\", applier_running()); return 0; }\n")
out0, td = compile_run(code, "applier check")
exe = os.path.join(td, "t"); pidf = os.path.join(td, "reaper_punct.pid")
def ask():
    return subprocess.run([exe, pidf], capture_output=True, text=True).stdout.strip()
res = {}
res["none"] = ask()
fake = os.path.join(td, "reaper_punct")
shutil.copy(shutil.which("sleep"), fake)
p = subprocess.Popen([fake, "30"])
time.sleep(0.2)
open(pidf, "w").write("%d\n" % p.pid)
res["live"] = ask()
other = subprocess.Popen([shutil.which("sleep"), "30"])
time.sleep(0.2)
open(pidf, "w").write("%d\n" % other.pid)
res["other"] = ask()
other.kill(); other.wait()
p.kill(); p.wait()
open(pidf, "w").write("%d\n" % p.pid)
res["dead"] = ask()
os.unlink(pidf); os.symlink("/proc/self/stat", pidf)
res["link"] = ask()
print(res)
check("no pid file: the applier is idle", res["none"] == "running 0")
check("a live process named reaper_punct: running", res["live"] == "running 1")
check("a live pid with another name (a reused pid): idle", res["other"] == "running 0")
check("a dead pid (a killed run's file): idle", res["dead"] == "running 0")
check("the file is never read through a link", res["link"] == "running 0")
shutil.rmtree(td, ignore_errors=True)

# ------------------------------------------------------------------ rdnshc: the nap
nap = function(dns, "static void hc_nap(int secs, struct uptls *u)\n{")
code = r'''
#include <stdio.h>
#define UT_EVERY 30
struct uptls { long next; int swapped; };
static volatile int g_stop;
static long clk = 1000, wakes, ticks_due, ticks_late;
static long now_s(void) { return clk; }
static unsigned int sleep(unsigned int s) { clk += s; wakes++; return 0; }
static void uptls_tick(struct uptls *u) { if (clk < u->next) return; if (clk > u->next) ticks_late++; ticks_due++; u->next = clk + UT_EVERY; }
''' + nap + r'''
int main(void)
{
	struct uptls u = { 1020, 0 };
	hc_nap(300, &u);
	printf("idle wakes %ld due %ld late %ld end %ld\n", wakes, ticks_due, ticks_late, clk);
	wakes = 0; u.swapped = 1; hc_nap(60, &u);
	printf("swapped wakes %ld\n", wakes);
	wakes = 0; u.swapped = 0; u.next = clk - 5; hc_nap(10, &u);
	printf("overdue due %ld wakes %ld end %ld\n", ticks_due, wakes, clk);
	return 0;
}
'''
out, _ = compile_run(code, "rdnshc nap")
print(out, end="")
check("five idle minutes: about one wake-up per check (11, was 300), every check on its second",
      "idle wakes 11 due 10 late 0 end 1300" in out, out)
check("while a fallback is in place: second by second, as before", "swapped wakes 60" in out)
check("an overdue check runs at once, without a sleep first", re.search(r"overdue due 1[34] wakes 1 end 1370", out) is not None, out)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
