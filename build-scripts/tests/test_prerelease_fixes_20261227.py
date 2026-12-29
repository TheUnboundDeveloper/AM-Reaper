#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Small fixes of the pre-release review of 2026-12-27.

WHAT IT PINS.
  REAPER-RFLOGD-STATSBACKOFF  the firewall log collector: a stats file that cannot be made moves the next try on, so the
                              main loop's poll() cannot return at once for ever.
  REAPER-PBR-RESV-REASK       Policy Routing: a rebuild asked for and lost is asked for again after 5 minutes; a build
                              and the teardown take the mark away.
  REAPER-PUNCT-ONEPID         puncturing applier: a second run leaves the pid file of a live first run alone.
  REAPER-SMB-SVCCTL-OFF       the Windows service control RPC is off in smb.conf, and fixed in the Samba source
                              (CVE-2026-125632: both upstream patches, applied or the build stops).
  strongSwan                  the guards of upstream 6.2.0's fixes for CVE-2026-132811, -132812, -132816, -132817, -132820
                              and -132821 are in the source (the packets themselves were run against charon by hand).

The first three run the REAL functions, lifted from the source and compiled on the host; every other function they call
is a stand-in named below. Exit 0 pass, 1 fail, 77 skipped (no router tree / no host compiler).
"""
import os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rflogd", "rflogd.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)
def rd(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()
def fn(s, sig):
    a = s.index("\n" + sig) + 1
    return s[a:s.index("\n}\n", a) + 3]
T = tempfile.mkdtemp(prefix="pre27_")
def build(name, code):
    c, x = os.path.join(T, name + ".c"), os.path.join(T, name)
    open(c, "w", encoding="utf-8", errors="surrogateescape").write(code)
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wno-unused-function", "-o", x, c], capture_output=True, text=True)
    check(name + ": the lifted code compiles on the host", r.returncode == 0, r.stderr)
    return x if r.returncode == 0 else None

try:
    # ---- rflogd: the head of rfl_stats(), up to the fdopen. Stand-ins: mono(), clock_set(), mkstemp() that fails.
    st = fn(rd("rflogd/rflogd.c"), "static void rfl_stats(time_t now)\n{")
    head = st[:st.index("	if ((f = fdopen(")]
    x = build("rflogd_stats", r'''#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#define RFL_DIR "/tmp/x"
static time_t since; static long mono_start, stats_at, clk = 100; static int stats_dirty = 1;
static long mono(void) { return clk; }
static int clock_set(time_t t) { (void)t; return 1; }
#define mkstemp(t) ((void)(t), -1)
''' + head.replace("	FILE *f;\n", "").replace("int fd, i;", "int fd;") + r'''	(void)fd;
}
int main(void)
{	/* the main loop's own arithmetic: how often would poll() get 0 ms in 60 s of a store that takes no file? */
	long tries = 0, zero = 0, end = 160;
	while (clk < end && tries < 100000) {
		long due = stats_at + (stats_dirty ? 2 : 30), w = due - clk;
		if (w <= 0) { zero++; w = 0; }
		clk += w; tries++;
		if (stats_dirty && clk - stats_at >= 2) rfl_stats(0);
	}
	printf("%ld %ld\n", tries, zero); return 0;
}
''')
    if x:
        o = subprocess.run([x], capture_output=True, text=True, timeout=30).stdout.split()
        check("rflogd: 60 s without a writable stats file = about 30 looks, not a spin", len(o) == 2 and int(o[0]) < 40 and int(o[1]) <= 1, o)

    # ---- Policy Routing: reaper_pbr_resv_sync(). Stand-ins: nvram, the rule list, the digest, file helpers, system().
    pbr = rd("rc/reaper_pbr.c")
    d = os.path.join(T, "pbr"); os.makedirs(d)
    x = build("pbr_resv", r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <sys/stat.h>
#define PPBR_DIR "''' + d + r'''"
static int nvram_match(const char *k, const char *v) { (void)k; (void)v; return 1; }
static const char *reaper_pbr_rl_get(void) { return "<1>n>src>192.0.2.1>>>WGC1"; }
static unsigned int digest;
static unsigned int ppbr_resv_digest(void) { return digest; }
static int f_read_string(const char *p, char *b, int n) { FILE *f = fopen(p, "r"); int r; if (!f) return -1; r = fread(b, 1, n - 1, f); fclose(f); b[r] = 0; return r; }
static int f_write_string(const char *p, const char *s, unsigned fl, unsigned m) { FILE *f = fopen(p, "w"); (void)fl; (void)m; if (!f) return -1; fputs(s, f); fclose(f); return 0; }
static void logmessage(const char *a, const char *b, ...) { (void)a; (void)b; }
#define system(c) (printf("ASK\n"), 0)
''' + fn(pbr, "void reaper_pbr_resv_sync(void)\n{") + r'''
int main(int c, char **v) { (void)c; digest = strtoul(v[1], NULL, 16); reaper_pbr_resv_sync(); return 0; }
''')
    if x:
        resv, asked = os.path.join(d, "resv"), os.path.join(d, "resv.asked")
        run = lambda h: subprocess.run([x, h], capture_output=True, text=True, timeout=30).stdout.count("ASK")
        open(resv, "w").write("0000000a\n")
        check("PBR: rules built for this state ask nothing", run("a") == 0)
        check("PBR: a changed state asks once", (run("b"), run("b"), run("b")) == (1, 0, 0))
        old = time.time() - 301; os.utime(asked, (old, old))
        check("PBR: a request lost for 5 minutes is asked again, once", (run("b"), run("b")) == (1, 0))
        fut = time.time() + 86400; os.utime(asked, (fut, fut))
        check("PBR: a mark from the future (the clock was set back) does not block the request", run("b") == 1)
        check("PBR: another state is asked for at once", run("c") == 1)
    check("PBR: a build and the teardown take the mark away",
          pbr.count('"/resv.asked\\n"') == 2 and 'PPBR_DIR "/resv\\nrm -f " PPBR_DIR "/resv.asked\\n"' in pbr)

    # ---- the puncturing applier's pid file. The real functions; only the path is a scratch one.
    pu = rd("rc/reaper_punct.c")
    pf = os.path.join(T, "p.pid")
    x = build("punct_pid", r'''#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#define PU_PIDFILE "''' + pf + '"\n' + fn(pu, "static int pu_pid_live(void)\n{") + fn(pu, "static void pu_pidfile(int on)\n{") + r'''
int main(int c, char **v) { (void)c; pu_pidfile(1); printf("%d\n", (int)getpid()); fflush(stdout); usleep(atoi(v[1]) * 1000); pu_pidfile(0); return 0; }
''')
    if x:
        app = os.path.join(T, "reaper_punct"); shutil.copy2(x, app)
        rdp = lambda: open(pf).read().strip() if os.path.exists(pf) else ""
        a = subprocess.Popen([app, "1500"], stdout=subprocess.PIPE, text=True); pa = a.stdout.readline().strip()
        subprocess.run([app, "10"], capture_output=True, timeout=30)
        check("punct: a second run neither takes over nor removes the live first run's file", rdp() == pa, (rdp(), pa))
        a.wait(timeout=30)
        check("punct: the first run takes its file away at its end", rdp() == "", rdp())
        open(pf, "w").write("%d\n" % os.getpid())
        b = subprocess.Popen([app, "400"], stdout=subprocess.PIPE, text=True); pb = b.stdout.readline().strip()
        check("punct: a pid that is alive under another name is replaced (a reused pid)", rdp() == pb, (rdp(), pb)); b.wait(timeout=30)
        open(pf, "w").write("999999999\n")
        b = subprocess.Popen([app, "400"], stdout=subprocess.PIPE, text=True); pb = b.stdout.readline().strip()
        check("punct: a file left by a killed run is replaced", rdp() == pb, (rdp(), pb)); b.wait(timeout=30)
finally:
    shutil.rmtree(T, ignore_errors=True)

# ---- Samba
sc = rd("libdisk/write_smb_conf.c")
a = sc.index('"rpc_server:svcctl = disabled\\n"')
check("smb.conf: svcctl off, in the Samba 4 branch beside mdssvc",
      0 < a - sc.index('"rpc_server:mdssvc = disabled\\n"') < 600 and "#endif" not in sc[sc.index('"rpc_server:mdssvc'):a])
br = rd("samba-4.15.13/build-reaper.sh")
pd = os.path.join(SRC, "samba-4.15.13", "reaper-patches")
ps = [f for f in sorted(os.listdir(pd)) if "CVE-2026-125632" in f]
check("Samba: both upstream CVE-2026-125632 patches, with their author", len(ps) == 2 and all("From: Volker Lendecke" in open(os.path.join(pd, f), encoding="utf-8").read() for f in ps), ps)
check("Samba: the build stops when either fix is not in the source, and the version says b",
      "ERROR: CVE-2026-125632 fixes not in source" in br and "VENDOR_SUFFIX=Reaper-b/" in br and "=Reaper-a" not in br)

# ---- strongSwan: the guard of each fix, in the function it belongs to
ss = lambda f: rd("strongswan/src/" + f)
tm2 = ss("libcharon/sa/ikev2/task_manager_v2.c"); rj = tm2[tm2.index("static inline bool reject_request("):]; rj = rj[:rj.index("\n}\n")]
check("strongSwan 132817: an exchange not named is refused while the IKE_SA is not established",
      re.search(r"case INFORMATIONAL:\s+case CREATE_CHILD_SA:\s+default:\s+reject = state == IKE_CREATED \|\| state == IKE_CONNECTING;", rj) is not None)
check("strongSwan 132817: AUTH_LIFETIME and MOBIKE only once authenticated",
      ss("libcharon/sa/ikev2/tasks/ike_auth_lifetime.c").count("COND_AUTHENTICATED") >= 3 and ss("libcharon/sa/ikev2/tasks/ike_mobike.c").count("== INFORMATIONAL &&") >= 2)
inf = ss("libcharon/sa/ikev1/tasks/informational.c")
check("strongSwan 132821: unprotected notifies are ignored before the SA stands, UNITY_LOAD_BALANCE only as initiator",
      0 < inf.index("ignoring unprotected %N notify") < inf.index("type == INITIAL_CONTACT_IKEV1") < inf.index("EXT_CISCO_UNITY") < inf.index("host_create_from_chunk"))
tm1 = ss("libcharon/sa/ikev1/task_manager_v1.c"); dpd = tm1[tm1.index("static bool process_dpd("):]
check("strongSwan 132821: DPD only on an established SA", "!= IKE_ESTABLISHED" in dpd[:dpd.index("\n}\n")])
for cve, what, f, pin in (
    ("132812", "a CRL sent by the peer is ignored (IKEv2)", "libcharon/sa/ikev2/tasks/ike_cert_pre.c", '"%s.accept_crls", FALSE'),
    ("132812", "a CRL sent by the peer is ignored (IKEv1)", "libcharon/sa/ikev1/tasks/isakmp_cert_pre.c", '"%s.accept_crls", FALSE'),
    ("132816", "an incomplete first fragment keeps its half-open entry", "libcharon/sa/ikev1/task_manager_v1.c", "UPDATE_HOSTS_FORCE_ADDRS"),
    ("132820", "an OID with octets after its terminal symbol is unknown", "libstrongswan/asn1/asn1.c", "no metadata to parse further octets"),
    ("132811", "a responder without AUTH only where EAP-only is configured", "libcharon/sa/ikev2/tasks/ike_auth.c", "if (!eap_only_allowed(this))"),
    ("132811", "EAP-only insists on a mutual method", "libcharon/sa/ikev2/authenticators/eap_authenticator.c", "this->require_mutual && !this->method->is_mutual(this->method)")):
    check("strongSwan %s: %s" % (cve, what), pin in ss(f), f)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
