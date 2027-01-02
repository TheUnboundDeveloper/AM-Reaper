#!/usr/bin/env python3
"""DDNS behind another router with the outside address lookup off (field GT-BE98, v4.5.0; REAPER-DDNS-INNER).

WHY THIS EXISTS. start_ddns() has nothing to publish when the WAN address is private and the lookup is off, and it
returns with code 299. The watchdog took that for a failed try: it stopped and started DDNS every 30 s without end,
two log lines each time, and neither the log nor the page said what to switch on. Now the watchdog stands down while
nothing has changed, the log says it once per address, and every change that can help ends the hold by itself.

The real start_ddns(), reaper_realip_want(), ddns_inner_hold() and ddns_check() are compiled here with stand-ins for
everything around them, and ddns_check() is called as the watchdog does.

Exit 0 pass, 1 fail, 77 skipped (no router source tree or no C compiler)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
CC = shutil.which("gcc") or shutil.which("cc")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")) or not CC:
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC) or no C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()

svc, wd, pg = rd("rc", "services.c"), rd("rc", "watchdog.c"), rd("www", "Reaper_DDNS.asp")
def cut(s, a, b):
    i = s.find(a); j = s.find(b, i + 1)
    return s[i:j] if 0 <= i < j else ""
want = cut(svc, "static int reaper_realip_want(", "\n#endif\n")
hold = cut(svc, "#define DDNS_INNER_MARK", "\nint\nstart_ddns(")
start = cut(svc, "\nint\nstart_ddns(char *caller, int isAidisk)\n", "\nvoid\nstop_ddns(void)\n")
chk = cut(wd, "\nvoid ddns_check(void)\n", "\nvoid networkmap_check()\n")
priv = cut(rd("shared", "misc.c"), "int is_private_subnet(const char *ip)\n", "\n// clean_mode")
check("the parts are found in the source", all((want, start, chk, priv)))
check("ddns_inner_hold() is there", bool(hold))

STUB = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <syslog.h>
#include <signal.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <arpa/inet.h>
#include <netinet/in.h>
#define RTCONFIG_INADYN
#define RTCONFIG_GETREALIP
#define RTCONFIG_IPV6
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#ifndef __constant_htonl
#define __constant_htonl(x) __builtin_bswap32(x)
#endif
#define WAN_UNIT_FIRST 0
#define WAN_UNIT_MAX 2
static struct { char k[64], v[256]; } nv[200]; static int nn;
static char *nvram_get(const char *k) { int i; for (i = 0; i < nn; i++) if (!strcmp(nv[i].k, k)) return nv[i].v; return NULL; }
static char *nvram_safe_get(const char *k) { char *v = nvram_get(k); return v ? v : (char *)""; }
static int nvram_set(const char *k, const char *v) { int i; char t[256]; snprintf(t, sizeof(t), "%s", v ? v : "");
  for (i = 0; i < nn; i++) if (!strcmp(nv[i].k, k)) { strcpy(nv[i].v, t); return 0; }
  snprintf(nv[nn].k, 64, "%s", k); strcpy(nv[nn++].v, t); return 0; }
static int nvram_unset(const char *k) { return nvram_set(k, ""); }
static int nvram_get_int(const char *k) { return atoi(nvram_safe_get(k)); }
static int nvram_set_int(const char *k, int v) { char t[16]; snprintf(t, sizeof(t), "%d", v); return nvram_set(k, t); }
static int nvram_match(const char *k, const char *v) { return !strcmp(nvram_safe_get(k), v); }
static char *strcat_r(const char *a, const char *b, char *t) { sprintf(t, "%s%s", a, b); return t; }
static int starts, stops, lines, warns, lookups, clients, scripts; static char last[512], script_ip[64];
static void vsay(const char *f, va_list ap) { vsnprintf(last, sizeof(last), f, ap); lines++; }
static void logmessage(const char *t, const char *f, ...) { va_list ap; va_start(ap, f); vsay(f, ap); va_end(ap); }
static void reaper_log(int l, const char *t, const char *f, ...) { va_list ap; va_start(ap, f); vsay(f, ap); va_end(ap); if (l == LOG_WARNING) warns++; }
#define _dprintf(...) do { } while (0)
static int eval_(const char *c) { if (!strcmp(c, "getrealip.sh")) { lookups++; nvram_set("wan0_realip_state", "2"); nvram_set("wan0_realip_ip", "203.0.113.7"); } return 0; }
#define eval(c, ...) eval_(c)
static int _eval(char *const a[], const char *p, int t, pid_t *pid) { if (strstr(a[0], "inadyn")) clients++; return 0; }
static int is_routing_enabled(void) { return 1; }
static void rwarden_ddns_seed(void) { }
static int wan_primary_ifunit(void) { return 0; }
static int is_wan_connect(int u) { return 1; }
static char *get_ddns_macaddr(void) { return ""; }
static char *ppp_safe_escape(const char *s, char *b, size_t n) { snprintf(b, n, "%s", s); return b; }
static int is_valid_domainname(const char *s) { return *s != 0; }
static char *get_wan_ifname(int u) { return "eth0"; }
static char v6[64];
static int _get_ipv6_addr(const char *i, char *b, size_t n) { if (!v6[0]) return -1; snprintf(b, n, "%s", v6); return 0; }
static int ipv6_enabled(void) { return nvram_match("t_v6", "1"); }
static char *ipv6_nvname_by_unit(const char *n, int u) { return (char *)n; }
static in_addr_t inet_addr_(const char *s) { struct in_addr a; return inet_pton(AF_INET, s, &a) > 0 ? a.s_addr : INADDR_ANY; }
static int pids(const char *n) { return 0; }
static int killall_tk(const char *n) { return 0; }
static int killall(const char *n, int s) { return 0; }
static int f_exists(const char *p) { return 0; }
static void ddns_tunbkr_rule(int a) { }
static void append_custom_config(const char *n, FILE *f) { }
static void use_custom_config(const char *n, const char *t) { }
static void run_postconf(const char *n, const char *t) { }
static void run_custom_script(const char *n, int t, const char *a, const char *b) { scripts++; snprintf(script_ip, sizeof(script_ip), "%s", a ? a : ""); }
static char mark[64]; static int mark_set;
static int f_read_string(const char *p, char *b, int n) { if (!mark_set) { b[0] = 0; return -1; } snprintf(b, n, "%s", mark); return strlen(b); }
static int f_write_string(const char *p, const char *b, unsigned f, unsigned m) { snprintf(mark, sizeof(mark), "%s", b); mark_set = 1; return 0; }
static int t_unlink(const char *p) { if (strstr(p, "ddns_inner")) mark_set = 0; return 0; }
#define unlink t_unlink
static FILE *t_fopen(const char *p, const char *m) { return (fopen)("/dev/null", m); }
#define fopen t_fopen
#define chmod(a, b) 0
static int t_system(const char *c) { return 0; }
#define system t_system
static int ddns_check_count, ddns_recover_min;
static int rand_seed_by_time(void) { return 1; }
static void regular_ddns_check(void) { lines++; }
'''
MAIN = r'''
static void stop_ddns(void) { stops++; }
static void t_start(char *c, int a) { starts++; real_start_ddns(c, a); }
#define start_ddns t_start
@CHK@
#undef start_ddns
static void zero(void) { starts = stops = lines = warns = lookups = clients = scripts = 0; }
static void ticks(int n) { while (n--) ddns_check(); }
static void fresh(const char *ip, const char *look) { nn = 0; v6[0] = 0; mark_set = 0; ddns_check_count = ddns_recover_min = 0;
  nvram_set("ddns_enable_x", "1"); nvram_set("ddns_server_x", "CLOUDFLARE.COM"); nvram_set("ddns_hostname_x", "home.example.com");
  nvram_set("ntp_ready", "1"); nvram_set("link_internet", "2"); nvram_set("wan0_ipaddr", ip); nvram_set("reaper_realip", look);
  nvram_set("ddns_ipv6_update", "1"); nvram_set("ddns_check_retry", "10"); zero(); }
#define OUT(n) printf("%s starts=%d lines=%d warns=%d lookups=%d clients=%d scripts=%d ip=%s code=%s last=%s\n", n, starts, lines, warns, lookups, clients, scripts, script_ip, nvram_safe_get("ddns_return_code_chk"), last)
int main(void) {
  fresh("192.168.0.57", "0"); real_start_ddns(NULL, 0); OUT("first"); zero(); ticks(40); OUT("held");
  zero(); real_start_ddns(NULL, 0); OUT("wanup");
  nvram_set("wan0_ipaddr", "10.1.2.3"); zero(); real_start_ddns(NULL, 0); OUT("newinner");
  nvram_set("reaper_realip", "1"); zero(); ticks(1); OUT("lookup_on");
  fresh("192.168.0.57", "0"); real_start_ddns(NULL, 0); nvram_set("wan0_ipaddr", "198.51.100.9"); zero(); ticks(1); OUT("public");
  fresh("192.168.0.57", "0"); nvram_set("t_v6", "1"); real_start_ddns(NULL, 0); zero(); ticks(20); OUT("v6_absent");
  strcpy(v6, "2001:db8::1"); nvram_unset("ddns_ipv6_absent"); zero(); ticks(1); OUT("v6_came");
  fresh("198.51.100.9", "0"); real_start_ddns(NULL, 0); OUT("plain");
  fresh("192.168.0.57", "0"); nvram_set("ddns_server_x", "CUSTOM"); real_start_ddns(NULL, 0); zero(); ticks(20); OUT("custom_off");
  nvram_set("reaper_realip", "1"); zero(); ticks(1); OUT("custom_on");
  fresh("192.168.0.57", "0"); nvram_set("ddns_regular_check", "1"); nvram_set("ddns_regular_period", "30"); real_start_ddns(NULL, 0); zero(); ticks(200); OUT("verify");
  fresh("192.168.0.57", "0"); real_start_ddns(NULL, 0); nvram_set("ddns_enable_x", "0"); real_start_ddns(NULL, 0); nvram_set("ddns_enable_x", "1"); zero(); real_start_ddns(NULL, 0); OUT("off_on");
  fresh("198.51.100.9", "0"); nvram_set("link_internet", "1"); real_start_ddns(NULL, 0); zero(); ticks(3); OUT("nolink");
  return 0;
}
'''
if all((want, start, chk, priv)):
    d = tempfile.mkdtemp()
    c = (STUB + priv + "\n" + want + "\n" + (hold or "#define DDNS_INNER_MARK \"x\"\n")
         + start.replace("\nstart_ddns(char *caller", "\nreal_start_ddns(char *caller", 1) + MAIN.replace("@CHK@", chk))
    open(os.path.join(d, "t.c"), "w", encoding="utf-8", errors="surrogateescape").write(c)
    p = subprocess.run([CC, "-w", "-O1", "-o", os.path.join(d, "t"), os.path.join(d, "t.c")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    check("the real functions compile with the stand-ins", p.returncode == 0, p.stdout.decode("utf-8", "replace"))
    r = {}
    if p.returncode == 0:
        o = subprocess.run([os.path.join(d, "t")], stdout=subprocess.PIPE, timeout=30).stdout.decode("utf-8", "replace")
        for l in o.splitlines():
            m = re.match(r"(\w+) starts=(\d+) lines=(\d+) warns=(\d+) lookups=(\d+) clients=(\d+) scripts=(\d+) ip=(\S*) code=(\S*) last=(.*)$", l)
            if m: r[m.group(1)] = dict(zip(("starts", "lines", "warns", "lookups", "clients", "scripts"), map(int, m.groups()[1:7])), ip=m.group(8), code=m.group(9), last=m.group(10))
    shutil.rmtree(d, ignore_errors=True)
    def g(n, **kw): return n in r and all(r[n][k] == v for k, v in kw.items())
    check("private WAN address, lookup off: one warning that names the switch and the address, nothing is sent",
          g("first", warns=1, clients=0, scripts=0, lookups=0, code="299") and "Outside address lookup is off" in r["first"]["last"]
          and "192.168.0.57" in r["first"]["last"] and "WAN > DDNS" in r["first"]["last"], r.get("first"))
    check("the watchdog then stands down: 40 checks (20 minutes), no start and no log line", g("held", starts=0, lines=0), r.get("held"))
    check("a WAN-up with the same address says nothing new", g("wanup", lines=0, clients=0), r.get("wanup"))
    check("another private address is said once more", g("newinner", warns=1, clients=0) and "10.1.2.3" in r["newinner"]["last"], r.get("newinner"))
    check("lookup switched on: the next check starts DDNS, asks once, and the outside address goes out",
          g("lookup_on", starts=1, lookups=1, clients=1, ip="203.0.113.7"), r.get("lookup_on"))
    check("a public WAN address ends the hold by itself", g("public", starts=1, clients=1, lookups=0, ip="198.51.100.9"), r.get("public"))
    check("IPv6 on but no address yet: held as well", g("v6_absent", starts=0, lines=0), r.get("v6_absent"))
    check("the IPv6 address arrives: DDNS starts", g("v6_came", starts=1, clients=1), r.get("v6_came"))
    check("a public WAN address works as before, without a lookup", g("plain", clients=1, lookups=0, warns=0, ip="198.51.100.9"), r.get("plain"))
    check("Custom with the lookup off: held, the script does not run", g("custom_off", starts=0, scripts=0, lines=0), r.get("custom_off"))
    check("Custom with the lookup on: the script gets the outside address", g("custom_on", starts=1, scripts=1, ip="203.0.113.7"), r.get("custom_on"))
    check("the host name check does not restart DDNS during the hold (100 minutes)", g("verify", starts=0, lines=0), r.get("verify"))
    check("DDNS off and on again: the reason is said again", g("off_on", warns=1), r.get("off_on"))
    check("a real failure (no link) is still retried", g("nolink", starts=3), r.get("nolink"))

check("rc.h declares ddns_inner_hold()", "extern int ddns_inner_hold(int unit);" in rd("rc", "rc.h"))
check("page: Cloudflare names its two fields and says which token it needs",
      "var cf = v === 'CLOUDFLARE.COM';" in pg and "v === 'WWW.NAMECHEAP.COM' || cf ? `<#RDDN_19#>`" in pg
      and ": cf ? `<#RDDN_46#>` : " in pg and "(cf ? `<#RDDN_63#>` + ' ' : '') + (PASS_SET ? `<#RDDN_24#>` : '')" in pg)
www = os.path.join(SRC, "www"); packs = sorted(f for f in os.listdir(www) if re.match(r"^[A-Z]{2}\.dict$", f)); bad = []; pos = set(); en = {}
for f in ["EN.dict"] + [x for x in packs if x != "EN.dict"]:
    L = rd("www", f).split("\n"); kv = {k: (i, l.split("=", 1)[1]) for i, l in enumerate(L) for k in [l.split("=", 1)[0]] if k in ("RDDN_19", "RDDN_46", "RDDN_62", "RDDN_63")}
    if len(kv) != 4: bad.append(f + ": a text is missing"); continue
    pos.add((kv["RDDN_62"][0], kv["RDDN_63"][0]))
    if f == "EN.dict": en = kv
    elif kv["RDDN_62"][1] == en["RDDN_62"][1] or kv["RDDN_63"][1] == en["RDDN_63"][1]: bad.append(f + ": English text")
    if not all(w in kv["RDDN_62"][1] for w in ("DDNS", "IPv6", "ddns-start")): bad.append(f + ": RDDN_62")
    if not all(w in kv["RDDN_63"][1] for w in ("Zone / DNS / Edit", "Zone / Zone / Read", "Global API Key", "example.com", kv["RDDN_19"][1], kv["RDDN_46"][1])): bad.append(f + ": RDDN_63")
check("25 packs carry both texts on the same lines, translated, with the field names of that language", len(packs) == 25 and not bad and len(pos) == 1, bad or pos)
# the note under the switch was hidden by an inline display:none, which rp.show() (it switches the class "off") cannot undo:
# it never showed in v4.5.0
hid = []
for f in sorted(x for x in os.listdir(www) if x.endswith(".asp")):
    s = rd("www", f)
    if "show = rp.show" in s:
        hid += ["%s: %s" % (f, i) for i in re.findall(r'id="([\w-]+)"[^>]*style="[^"]*display:\s*none', s) if re.search(r"(?<![\w.])show\('%s'" % re.escape(i), s)]
check("no page hides with an inline style what the kit's show() is meant to show", not hid, hid)
check("the note under the switch starts hidden by the class and is a warning", '<div class="hint warn off" id="h_realip"' in pg)
check("no text says the private address is registered", "registers the private address" not in rd("www", "EN.dict") and "registers that inner address" not in pg)

if fails:
    print("\n%d FAILED" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nALL PASS")
