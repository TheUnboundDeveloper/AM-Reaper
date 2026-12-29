#!/usr/bin/env python3
"""REAPER-PBR-ENCDNS (review 2026-12-20 C-2): which devices' lookups belong to a tunnel's DNS server.

WHY. A device routed into a tunnel that uses its own DNS server has its port-53 lookups redirected there. The router's
own encrypted DNS (853 / 443, offered by DHCP option 162) had no such rule: the router answered over the WAN.
reaper_pbr_dns_each() in rc/reaper_pbr.c names those devices for rednsd's deny list and the offer (rc/encdns.c; that
side is tested in test_dnr_policy_step.py, the IPv6 half of a source rule in test_pbr_apply_script.py).

WHAT IT DOES. Compiles the real reader on the host and runs it on Policy Routing and VPN Director lists; checks that rc
asks again after every event that can change the answer; runs the page's note under node when installed; checks the 25
language packs. Exit 0 pass, 1 fail, 77 skipped."""
import os, re, shutil, subprocess, sys, tempfile
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_pbr.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no cc"); sys.exit(77)
fails = []
def check(n, c, d=""):
    print(("ok   " if c else "FAIL ") + n + (" :: " + str(d)[:600] if d and not c else ""))
    if not c: fails.append(n)
def rd(r): return open(os.path.join(SRC, r), encoding="utf-8", errors="surrogateescape").read()
pbr = rd("rc/reaper_pbr.c")
def fn(sig):
    a = pbr.index("\n" + sig) + 1
    return pbr[a:pbr.index("\n}\n", a) + 3]
FN = "\n".join(fn(s) for s in ("static int ppbr_mac_shape(", "static int ppbr_norm_v4(", "static int ppbr_norm_v6(", "static int ppbr_target(",
    "static int ppbr_dns_exclusive(", "static int ppbr_vd_dns(", "static int ppbr_v4_in(", "static int ppbr_v4_single(", "static char *ppbr_resv(",
    "static char *ppbr_resv_next(", "static int ppbr_dns_tunnel(", "static void ppbr_dns_net(", "void reaper_pbr_dns_each("))
W = tempfile.mkdtemp()
open(W + "/t.c", "w").write(r'''#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <stdarg.h>
#include <arpa/inet.h>
typedef enum { VPNDIR_PROTO_NONE, VPNDIR_PROTO_OPENVPN } vpndir_proto_t;
static const char *nvram_safe_get(const char *k) { char e[64]; const char *v; snprintf(e, sizeof(e), "NV_%s", k); return (v = getenv(e)) ? v : ""; }
static int nvram_get_int(const char *k) { return atoi(nvram_safe_get(k)); }
static int nvram_match(const char *k, const char *v) { return !strcmp(nvram_safe_get(k), v); }
static int ovpn_is_client_enabled(int u) { char k[8]; snprintf(k, sizeof(k), "ov%d", u); return nvram_get_int(k); }
static const char *reaper_resv_ext(void) { return nvram_safe_get("ext"); }
static char *reaper_resv_all(void) { char *o = malloc(8192); snprintf(o, 8192, "%s%s", nvram_safe_get("dhcp_staticlist"), reaper_resv_ext()); return o; }
static const char *reaper_pbr_rl_get(void) { return nvram_safe_get("rl"); }
static char *amvpn_get_policy_rules(int u, char *b, int n, vpndir_proto_t p) { (void)u; (void)p; snprintf(b, n, "%s", nvram_safe_get("vd")); return b; }
static int _vstrsep(char *buf, const char *sep, ...) { va_list ap; char **p; int n = 0; va_start(ap, sep);
  while ((p = va_arg(ap, char **)) != NULL) { if ((*p = strsep(&buf, sep)) == NULL) break; n++; } va_end(ap); return n; }
#define vstrsep(buf, sep, args...) _vstrsep(buf, sep, args, NULL)
#define strlcpy(d, s, n) snprintf(d, n, "%s", s)
void reaper_pbr_dns_each(void (*cb)(const char *mac, const char *net, void *arg), void *arg);
''' + FN + r'''
static void show(const char *m, const char *n, void *a) { (void)a; printf("%s\n", m ? m : n); }
int main(void) { reaper_pbr_dns_each(show, NULL); return 0; }
''')
san = ["-fsanitize=address,undefined"]
r = subprocess.run([CC, "-std=gnu99", "-g", "-Wall", "-Wno-unused-function"] + san + ["-o", W + "/t", W + "/t.c"], capture_output=True, text=True)
if r.returncode and "asan" in r.stderr:
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-o", W + "/t", W + "/t.c"], capture_output=True, text=True)
check("the real reader compiles on the host without a warning", r.returncode == 0 and "warning" not in r.stderr, r.stderr)
M1, M2, M3 = "AA:BB:CC:00:00:01", "AA:BB:CC:00:00:02", "AA:BB:CC:00:00:03"
BASE = dict(reaper_pbr_enable="1", dhcp_static_x="1", dhcp_staticlist="<aa:bb:cc:00:00:01>192.168.50.10>>a<%s>192.168.50.20>>b" % M2,
            wgc1_enable="1", wgc1_dns="10.0.0.1", ov2="1", vpn_client2_adns="3", vpn_client2_rgw="2", wgc3_enable="1")
def who(**kv):
    e = dict(os.environ, **{"NV_" + k: v for k, v in dict(BASE, **kv).items()})
    p = subprocess.run(["setarch", "-R", W + "/t"] if shutil.which("setarch") else [W + "/t"], env=e, capture_output=True, text=True)
    return sorted(p.stdout.split()) if p.returncode == 0 and not p.stderr else ["CRASH " + p.stderr[-300:]]
if r.returncode == 0:
    pr = lambda t, v, g, en="1": "<%s>n>%s>%s>>>%s" % (en, t, v, g)
    vd = lambda s, g, dst="", en="1": "<%s>n>%s>%s>%s" % (en, s, dst, g)
    X = "192.168.50.99"
    for name, kv, exp in (
        ("no rule at all", {}, []),
        ("a MAC rule names its device, in capitals", dict(rl=pr("mac", M3.lower(), "WGC1")), [M3]),
        ("a source rule on a reserved address names the device", dict(rl=pr("src", "192.168.50.10", "WGC1")), [M1]),
        ("an OpenVPN client in Exclusive mode counts too", dict(rl=pr("src", "192.168.50.10", "OVPN2")), [M1]),
        ("an address without a reservation is told as a network", dict(rl=pr("src", X, "WGC1")), [X + "/32"]),
        ("a subnet: its reserved devices, and the network", dict(rl=pr("src", "192.168.50.0/28", "WGC1")), ["192.168.50.0/28", M1]),
        ("a list with an IPv6 entry", dict(rl=pr("src", "192.168.50.20, fd00::1", "WGC1")), [M2, "fd00:0:0:0:0:0:0:1/128"]),
        ("a client without a DNS server of its own", dict(rl=pr("src", "192.168.50.10", "WGC3")), []),
        ("a switched-off client", dict(rl=pr("src", "192.168.50.10", "WGC1"), wgc1_enable="0"), []),
        ("WAN, Block, a disabled rule and an object rule name nobody", dict(rl=pr("src", "192.168.50.10", "WAN") + pr("mac", M3, "BLOCK") + pr("mac", M2, "WGC1", "0") + pr("ipset", "x", "WGC1")), []),
        ("first match wins: a WAN rule above the tunnel's", dict(rl=pr("mac", M1, "WAN") + pr("src", "192.168.50.10", "WGC1")), []),
        ("first match wins: a MAC rule above another target", dict(rl=pr("mac", M1, "WGC1") + pr("src", "192.168.50.10", "WAN")), [M1]),
        ("Policy Routing switched off", dict(rl=pr("mac", M1, "WGC1"), reaper_pbr_enable="0"), []),
        ("reservations switched off: the address stays a network", dict(rl=pr("src", "192.168.50.10", "WGC1"), dhcp_static_x="0"), ["192.168.50.10/32"]),
        ("junk addresses are dropped", dict(rl=pr("mac", "::::", "WGC1") + pr("src", "1.2.3,x/99,", "WGC1")), []),
        ("a VPN Director source rule", dict(vd=vd("192.168.50.10", "OVPN2") + vd("192.168.50.20", "WGC1")), [M1, M2]),
        ("a VPN Director rule with a destination redirects no lookup", dict(vd=vd("192.168.50.10", "WGC1", "9.9.9.9")), []),
        ("a disabled VPN Director rule", dict(vd=vd("192.168.50.10", "WGC1", en="0")), []),
        ("an OpenVPN client that does not follow VPN Director", dict(vd=vd("192.168.50.10", "OVPN2"), vpn_client2_rgw="1"), []),
        ("VPN Director's WAN rule wins", dict(vd=vd("192.168.50.0/24", "WGC1") + vd("192.168.50.10", "WAN")), ["192.168.50.0/24", M2]),
        ("Policy Routing wins over VPN Director", dict(rl=pr("mac", M1, "WAN"), vd=vd("192.168.50.10", "WGC1")), []),
    ):
        g = who(**kv); check("reader: " + name, g == sorted(exp), (g, exp))

sv = rd("rc/services.c")
for what, pat in (("a VPN client started or stopped", r'"vpnclient", 9\) == 0\) \{(?:(?!else if).)*?rednsd_refresh\(\);'),
                  ("a WireGuard client started or stopped", r'strcmp\(script, "wgc"\) == 0\) \{.{0,500}?rednsd_refresh\(\);'),
                  ("the vpnrouting restart, after its lock is released", r'reaper_pbr_regen\(\);\n\t+file_unlock\(lock\);\n\t+rednsd_refresh\(\);'),
                  ("an apply", r'reaper_pbr_apply\(\); rednsd_refresh\(\);'), ("a revert", r'reaper_pbr_rollback\(\); rednsd_refresh\(\);'),
                  ("the timed revert", r'START\) \{ reaper_pbr_dns_refresh\(\); rednsd_refresh\(\);'),
                  ("Policy Routing started", r'start_reaper_pbr\(\); reaper_pbr_dns_refresh\(\); rednsd_refresh\(\);')):
    check("rc asks again after: " + what, re.search(pat, sv, re.S) is not None)
check("a changed reservation asks for a rebuild once per state, from the end of every dnsmasq start",
      "rednsd_refresh();\n\treaper_pbr_resv_sync();" in sv and '"/resv.asked"' in fn("void reaper_pbr_resv_sync(void)") and "&\") == 0" in fn("void reaper_pbr_resv_sync(void)"))

page = rd("www/Reaper_VPNRouting.asp"); node = shutil.which("node") or shutil.which("nodejs")
m = re.search(r"function v4Note\(r\)\{.*?\n\}", page, re.S); check("the page's note is there", bool(m))
if m and node:
    js = "var masterOn=true, V4ONLY=['192.168.50.99','10.0.0.0/8'], esc=function(s){return s;};" + m.group(0).replace("<#RVR_115#>", "NOTE") + """
var r=function(o){return Object.assign({en:true,seltype:'src',selval:'192.168.50.99',target:'WGC1'},o);};
console.log([r({}),r({selval:'1.1.1.1, 10.0.0.0/8'}),r({selval:'192.168.50.9'}),r({en:false}),r({target:'WAN'}),r({seltype:'mac'})].map(function(x){return v4Note(x)?1:0;}).join(''));"""
    p = subprocess.run([node, "-e", js], capture_output=True, text=True); check("the note shows on the rows whose devices' IPv6 is not reached, and only there", p.stdout.strip() == "110000", p.stdout + p.stderr)
packs = [x for x in sorted(os.listdir(os.path.join(SRC, "www"))) if re.fullmatch(r"[A-Z]{2}\.dict", x)]
t = {x: re.findall(r"^RVR_115=(.+)$", rd("www/" + x), re.M) for x in packs}
check("25 language packs carry the note, translated", len(packs) == 25 and all(len(v) == 1 for v in t.values()) and len({v[0] for v in t.values()}) == 25)
shutil.rmtree(W, ignore_errors=True)
print("\n%d failure(s)" % len(fails)); sys.exit(1 if fails else 0)
