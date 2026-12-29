#!/usr/bin/env python3
"""WireGuard client: its DNS address no longer takes the router's own traffic into the tunnel (field report 2026-12-29).

WHY. For every WireGuard client with a DNS address the stock code added "ip rule add iif lo to <dns> table <client>".
That rule matches everything the router itself sends to that ADDRESS. A user with the same address as WAN DNS and in the
WireGuard client found the router's own DNS-over-TLS running through the VPN, with no VPN Director rule set. The rule's
one user is the dnsmasq of a network bound to the client. Since this change that dnsmasq asks through a socket bound to
the tunnel ("server=<dns>@wgcN", the form OpenVPN clients have had since 2026-10-30), and a WireGuard client gets one
rule per family that matches such sockets only: "oif wgcN table <client>".

WHAT IT DOES. Compiles the real functions from rc/vpnc_fusion.c on the build host (-Wall -Werror) against a mock rule
table and checks: the servers file of a WireGuard client is bound to its tunnel; the add makes no rule by destination
and one "oif" rule per address family in use; a restart leaves no copy; an old address rule is replaced; a delete
removes this client's rules only; an OpenVPN client and a client that is the default connection keep the stock rules.
Mutation: with the WireGuard test taken out of the helper the address rule is back (so the checks are real).
Pins what the change relies on: WireGuard tunnels run with loose reverse-path filtering and dnsmasq keeps the right to
bind a socket to a device when it reads a servers file.
Exit 0 pass, 1 fail, 77 skipped (no compiler or no router source: pass release/src/router or set REAPER_ROUTER_SRC).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "vpnc_fusion.c")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host C compiler"); sys.exit(77)
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="surrogateescape").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def func(src, sig):
    a = src.index(sig); return src[a:src.index("\n}\n", a) + 3]

vf, wg, sh, shu, mt, dm = (rd("rc/vpnc_fusion.c"), rd("rc/wireguard.c"), rd("shared/shared.h"), rd("shared/shutils.h"),
                           rd("shared/mtlan_utils.c"), rd("dnsmasq/src/dnsmasq.c"))
parts, missing = {}, []
for key, sig in (("HELPER", "static int reaper_vpnc_wg_dev(const int vpnc_idx, char *dev, size_t sz)\n{"),
                 ("GEN", "int _gen_vpnc_resolv_conf(const int vpnc_idx)\n{"),
                 ("GENDEV", "int _gen_vpnc_resolv_conf_dev(const int vpnc_idx, const char *dev)\n{"),
                 ("PURGE", "void vpnc_purge_dns_rules(const int vpnc_idx)\n{"),
                 ("ADD", "static int _set_network_routing_rule(const VPNC_ROUTE_CMD cmd, const int vpnc_idx)\n{")):
    try:
        parts[key] = func(vf, sig)
    except ValueError:
        parts[key] = ""; missing.append(key)
fe = re.search(r"#define foreach\(word, wordlist, next\) \\\n(?:.*\\\n)*.*\n", shu)
pref = re.search(r"#define IP_RULE_PREF_VPNC_POLICY_IF\s+(\d+)", sh)
tbl = re.search(r"#define IP_ROUTE_TABLE_ID_VPNC_BASE\s+(\d+)", sh)
mx = re.search(r"#define REAPER_VPNC_DNS_RULES_MAX\s+(\d+)", vf)
check("the five functions, the foreach macro and the rule numbers are found in the source",
      not missing and fe and pref and tbl and mx, (missing, bool(fe), bool(pref), bool(tbl), bool(mx)))
check("the fixed index mapping the helper reads: clients 1 to 5 are WireGuard, above that OpenVPN (shared/mtlan_utils.c)",
      re.search(r"if \(vpnc_idx > 5\) \{\s*vpnx->proto = VPN_PROTO_OVPN;\s*vpnx->unit = vpnc_idx - 5;", mt) is not None
      and re.search(r"vpnx->proto = VPN_PROTO_WG;\s*vpnx->unit = vpnc_idx;", mt) is not None)
check("wireguard.c writes the servers file through _gen_vpnc_resolv_conf() at the start and at the reconnect",
      wg.count("_gen_vpnc_resolv_conf(vpnc_idx);") == 2)
try:
    stop = func(wg, "void stop_wgc(int unit)\n{"); start = func(wg, "void start_wgc(int unit)\n{")
except ValueError:
    stop = start = ""
check("start_wgc: every dnsmasq reads the servers file again once it names the tunnel",
      re.search(r"_gen_vpnc_resolv_conf\(vpnc_idx\);\n#ifdef RTCONFIG_MULTILAN_CFG\n(?:\s*/\*.*?\*/\n)?\s*reload_dnsmasq\(ALL_SDN\);", start, re.S) is not None)
check("reconnect: the same, before vpnc_up()",
      "_gen_vpnc_resolv_conf(vpnc_idx);\n\t\t\t\treload_dnsmasq(ALL_SDN);" in wg)
i1, i2, i3, i4 = (stop.find(x) for x in ("vpnc_purge_dns_rules(vpnc_idx);", "_gen_vpnc_resolv_conf_dev(vpnc_idx, NULL);", "reload_dnsmasq(ALL_SDN);", "/// delete tunnel"))
check("stop_wgc: rules cleared, the file back to plain lines, every dnsmasq told - in that order, before the tunnel is deleted",
      0 < i1 < i2 < i3 < i4, (i1, i2, i3, i4))
check("WireGuard client tunnels run with loose reverse-path filtering (the answer to a bound socket arrives on the tunnel)",
      'echo 2 >> /proc/sys/net/ipv4/conf/%s/rp_filter' in wg)
check("dnsmasq keeps CAP_NET_RAW when it reads a servers file (binding a socket to a device needs it)",
      "if (daemon->servers_file && (data->permitted & (1 << CAP_NET_RAW)))" in dm)

HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <sys/stat.h>
#include <net/if.h>
#define RTCONFIG_MULTILAN_CFG 1
#define RTCONFIG_WIREGUARD 1
#define WG_CLIENT_IF_PREFIX "wgc"
#define IP_RULE_PREF_VPNC_POLICY_IF %(PREF)d
#define IP_ROUTE_TABLE_ID_VPNC_BASE %(TBL)d
#define REAPER_VPNC_DNS_RULES_MAX %(MAX)d
%(FOREACH)s
typedef enum { VPN_PROTO_OVPN, VPN_PROTO_WG } VPN_PROTO_T;
typedef struct { VPN_PROTO_T proto; int unit; } VPN_VPNX_T;
typedef enum { VPNC_ROUTE_ADD, VPNC_ROUTE_DEL } VPNC_ROUTE_CMD;
/* the fixed mapping of shared/mtlan_utils.c (pinned above) */
static VPN_VPNX_T *get_vpnx_by_vpnc_idx(VPN_VPNX_T *v, int idx)
{ if (idx > 5) { v->proto = VPN_PROTO_OVPN; v->unit = idx - 5; } else { v->proto = VPN_PROTO_WG; v->unit = idx; } return v; }
static char vpnc_resolv_path[256];
static char *nvram_safe_get(const char *k) { static char none[1]; char e[64], *x; snprintf(e, sizeof e, "NV_%%s", k); x = getenv(e); return x ? x : none; }
static int nvram_get_int(const char *k) { return atoi(nvram_safe_get(k)); }
static char *strlcat_r(const char *a, const char *b, char *buf, size_t sz) { snprintf(buf, sz, "%%s%%s", a, b); return buf; }
static int is_valid_ip6(const char *s) { return strchr(s, ':') != NULL; }
static int SDN;
static int update_sdn_by_vpnc(const int idx) { (void)idx; SDN++; return 0; }

/* the rule table: what "ip rule add" stored, deleted the way the kernel deletes (an attribute not given matches all) */
struct rule { int v6, pref, table, live; char iif[16], oif[16], dst[48]; };
static struct rule R[64]; static int NR;
static void put(int v6, int pref, const char *iif, const char *oif, const char *dst, int table)
{ struct rule *r = &R[NR++]; memset(r, 0, sizeof *r); r->v6 = v6; r->pref = pref; r->table = table; r->live = 1;
  snprintf(r->iif, sizeof r->iif, "%%s", iif); snprintf(r->oif, sizeof r->oif, "%%s", oif); snprintf(r->dst, sizeof r->dst, "%%s", dst); }
static int ip(int argc, char *const a[])
{
	int i, k, v6 = 0, pref = -1, table = -1, del; const char *iif = NULL, *oif = NULL, *dst = NULL;
	if (argc < 4 || strcmp(a[0], "ip")) return 9;
	k = 1; if (a[k][0] == '-') { v6 = !strcmp(a[k], "-6"); k++; }
	if (strcmp(a[k], "rule")) return 9;
	del = !strcmp(a[k + 1], "del"); if (!del && strcmp(a[k + 1], "add")) return 9;
	for (k += 2; k + 1 < argc; k += 2) {
		if (!strcmp(a[k], "priority")) pref = atoi(a[k + 1]); else if (!strcmp(a[k], "table")) table = atoi(a[k + 1]);
		else if (!strcmp(a[k], "iif")) iif = a[k + 1]; else if (!strcmp(a[k], "oif")) oif = a[k + 1];
		else if (!strcmp(a[k], "to")) dst = a[k + 1]; else return 9;
	}
	if (k != argc) return 9;
	if (!del) { put(v6, pref, iif ? iif : "", oif ? oif : "", dst ? dst : "", table); return 0; }
	for (i = 0; i < NR; i++)
		if (R[i].live && R[i].v6 == v6 && (pref < 0 || R[i].pref == pref) && (table < 0 || R[i].table == table)
		    && (!iif || !strcmp(R[i].iif, iif)) && (!oif || !strcmp(R[i].oif, oif)) && (!dst || !strcmp(R[i].dst, dst)))
		{ R[i].live = 0; return 0; }
	return 2;
}
static int _eval(char *const argv[], const char *path, int timeout, int *ppid)
{ int n = 0; (void)path; (void)timeout; (void)ppid; while (argv[n]) n++; { int r = ip(n, argv); if (r == 9) printf("BADARGV "); return r; } }
static int eval_(const char *a0, ...)
{ char *v[24]; int n = 0, r; va_list ap; const char *s; v[n++] = (char *)a0; va_start(ap, a0);
  while (n < 23 && (s = va_arg(ap, const char *))) v[n++] = (char *)s; va_end(ap); v[n] = NULL; r = ip(n, v); if (r == 9) printf("BADARGV "); return r; }
#define eval(...) eval_(__VA_ARGS__, (char *)0)
static void dump(void)
{ int i; for (i = 0; i < NR; i++) if (R[i].live) printf("%%s|%%d|iif=%%s|oif=%%s|to=%%s|%%d ", R[i].v6 ? "v6" : "v4", R[i].pref, R[i].iif, R[i].oif, R[i].dst, R[i].table);
  printf("\n"); }

%(HELPER)s
int _gen_vpnc_resolv_conf_dev(const int vpnc_idx, const char *dev);
%(GEN)s
%(GENDEV)s
%(PURGE)s
%(ADD)s

int main(int argc, char **argv)
{
	int idx = argc > 3 ? atoi(argv[3]) : 1, r, i;
	const char *s = argc > 1 ? argv[1] : "";
	int B1 = IP_RULE_PREF_VPNC_POLICY_IF + 3, B2 = IP_RULE_PREF_VPNC_POLICY_IF + 6;
	int T1 = IP_ROUTE_TABLE_ID_VPNC_BASE + 1, T2 = IP_ROUTE_TABLE_ID_VPNC_BASE + 2;
	snprintf(vpnc_resolv_path, sizeof vpnc_resolv_path, "%%s/resolv.vpnc%%%%d", argv[2]);
	if (!strcmp(s, "file")) {
		char p[300], line[128]; FILE *f;
		r = _gen_vpnc_resolv_conf(idx);
		snprintf(p, sizeof p, vpnc_resolv_path, idx);
		printf("ret=%%d ", r);
		if ((f = fopen(p, "r"))) { while (fgets(line, sizeof line, f)) { line[strcspn(line, "\n")] = 0; printf("[%%s]", line); } fclose(f); }
		else printf("NOFILE");
		printf("\n");
	} else if (!strcmp(s, "add")) {
		_set_network_routing_rule(VPNC_ROUTE_ADD, idx); dump();
	} else if (!strcmp(s, "twice")) {
		for (i = 0; i < 3; i++) _set_network_routing_rule(VPNC_ROUTE_ADD, idx);
		dump();
	} else if (!strcmp(s, "upgrade")) {	/* an address rule from before the change, another client's rules, a device rule */
		put(0, B1 + 1, "lo", "", "1.1.1.1", T1); put(0, B1, "br54", "", "", T1);
		put(0, B2 + 1, "", "wgc2", "", T2); put(1, B2 + 1, "", "wgc2", "", T2);
		_set_network_routing_rule(VPNC_ROUTE_ADD, 1); dump();
	} else if (!strcmp(s, "del")) {
		put(0, B1 + 1, "", "wgc1", "", T1); put(1, B1 + 1, "", "wgc1", "", T1); put(0, B1, "br54", "", "", T1);
		put(0, B2 + 1, "", "wgc2", "", T2);
		_set_network_routing_rule(VPNC_ROUTE_DEL, 1); dump();
	}
	return 0;
}
'''

def build(td, name, helper):
    c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
    with open(c, "w") as fh:
        fh.write(HARNESS % {"PREF": int(pref.group(1)), "TBL": int(tbl.group(1)), "MAX": int(mx.group(1)), "FOREACH": fe.group(0), "HELPER": helper,
                            "GEN": parts["GEN"], "GENDEV": parts["GENDEV"], "PURGE": parts["PURGE"], "ADD": parts["ADD"]})
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Werror", "-Wno-unused-function", "-o", exe, c], capture_output=True, text=True)
    return exe, r

def run(exe, td, verb, idx, **nv):
    env = dict(os.environ); env.update({"NV_" + k: str(v) for k, v in nv.items()})
    r = subprocess.run([exe, verb, td, str(idx)], capture_output=True, text=True, env=env, timeout=30)
    return r.stdout.strip() if r.returncode == 0 else "<exit %d> %s" % (r.returncode, r.stdout.strip())

td = tempfile.mkdtemp(prefix="wgdns-")
try:
    if missing or not (fe and pref and tbl and mx):
        raise SystemExit
    exe, r = build(td, "h", parts["HELPER"])
    check("the real functions compile on the host (-Wall -Werror)", r.returncode == 0, r.stderr[:1500])
    if r.returncode != 0:
        raise SystemExit
    P, T = int(pref.group(1)), int(tbl.group(1))
    B1, B2, B6, T1, T2, T6 = P + 3, P + 6, P + 18, T + 1, T + 2, T + 6
    rules = lambda o: sorted(o.split())

    o = run(exe, td, "file", 1, vpnc1_dns="1.1.1.1")
    check("WireGuard client 1: the servers file is bound to its tunnel", o == "ret=0 [server=1.1.1.1@wgc1]", o)
    o = run(exe, td, "file", 2, vpnc2_dns="10.2.0.1 fd00::2")
    check("WireGuard client 2, IPv4 + IPv6 servers: both bound to wgc2", o == "ret=0 [server=10.2.0.1@wgc2][server=fd00::2@wgc2]", o)
    o = run(exe, td, "file", 6, vpnc6_dns="10.9.0.1")
    check("OpenVPN client (index 6): plain lines from this entry (its own start passes the tunnel name)", o == "ret=0 [server=10.9.0.1]", o)
    o = run(exe, td, "file", 1, vpnc1_dns="")
    check("no DNS address: the file goes", o == "ret=-1 NOFILE", o)

    o = run(exe, td, "add", 1, vpnc1_dns="1.1.1.1")
    check("the report's case (DNS 1.1.1.1): NO rule by destination address; one rule for sockets bound to wgc1",
          rules(o) == ["v4|%d|iif=|oif=wgc1|to=|%d" % (B1 + 1, T1)], o)
    o = run(exe, td, "add", 2, vpnc2_dns="10.2.0.1 fd00::2 10.2.0.2")
    check("IPv4 + IPv6 servers: one rule per family, whatever the number of addresses",
          rules(o) == ["v4|%d|iif=|oif=wgc2|to=|%d" % (B2 + 1, T2), "v6|%d|iif=|oif=wgc2|to=|%d" % (B2 + 1, T2)], o)
    o = run(exe, td, "add", 1, vpnc1_dns="fd00::1")
    check("IPv6 server only: the IPv6 rule only", rules(o) == ["v6|%d|iif=|oif=wgc1|to=|%d" % (B1 + 1, T1)], o)
    o = run(exe, td, "add", 1, vpnc1_dns="")
    check("no DNS address: no rule", o == "", o)
    o = run(exe, td, "twice", 2, vpnc2_dns="10.2.0.1 fd00::2")
    check("three starts in a row leave one rule per family (the clear runs before every add)", len(rules(o)) == 2, o)
    o = run(exe, td, "upgrade", 1, vpnc1_dns="1.1.1.1")
    check("an address rule left by the old code is replaced; the device rule and client 2's rules stay",
          rules(o) == sorted(["v4|%d|iif=br54|oif=|to=|%d" % (B1, T1), "v4|%d|iif=|oif=wgc2|to=|%d" % (B2 + 1, T2),
                              "v6|%d|iif=|oif=wgc2|to=|%d" % (B2 + 1, T2), "v4|%d|iif=|oif=wgc1|to=|%d" % (B1 + 1, T1)]), o)
    o = run(exe, td, "del", 1, vpnc1_dns="1.1.1.1")
    check("stop: this client's rules go in both families; its device rule and client 2's rule stay",
          rules(o) == sorted(["v4|%d|iif=br54|oif=|to=|%d" % (B1, T1), "v4|%d|iif=|oif=wgc2|to=|%d" % (B2 + 1, T2)]), o)
    o = run(exe, td, "add", 1, vpnc1_dns="10.6.0.1 fd00::1", vpnc_default_wan=1)
    check("a client that is the default connection keeps the stock rules by address (the router's resolver uses them)",
          rules(o) == sorted(["v4|%d|iif=lo|oif=|to=10.6.0.1|%d" % (B1 + 1, T1), "v6|%d|iif=lo|oif=|to=fd00::1|%d" % (B1 + 2, T1)]), o)
    o = run(exe, td, "add", 1, vpnc1_dns="1.1.1.1", vpnc_default_wan=2)
    check("another client being the default connection changes nothing for this one", rules(o) == ["v4|%d|iif=|oif=wgc1|to=|%d" % (B1 + 1, T1)], o)
    o = run(exe, td, "add", 6, vpnc6_dns="10.9.0.1")
    check("another protocol reaching this routine keeps the stock rule", rules(o) == ["v4|%d|iif=lo|oif=|to=10.9.0.1|%d" % (B6 + 1, T6)], o)
    check("no command the mock could not read", "BADARGV" not in "".join(run(exe, td, v, i, **{"vpnc%d_dns" % i: "1.1.1.1 fd00::1"})
                                                                         for v in ("add", "twice", "upgrade", "del") for i in (1, 6)))

    mut = parts["HELPER"].replace("vpnx.proto == VPN_PROTO_WG", "vpnx.proto == VPN_PROTO_WG && 0")
    exm, r = build(td, "m", mut)
    o = run(exm, td, "add", 1, vpnc1_dns="1.1.1.1") if r.returncode == 0 else r.stderr[:300]
    f2 = run(exm, td, "file", 1, vpnc1_dns="1.1.1.1") if r.returncode == 0 else ""
    check("MUTATION: with the WireGuard test taken out, the address rule and the plain file are back (so the checks above are real)",
          mut != parts["HELPER"] and rules(o) == ["v4|%d|iif=lo|oif=|to=1.1.1.1|%d" % (B1 + 1, T1)] and f2 == "ret=0 [server=1.1.1.1]", (o, f2))
except SystemExit:
    pass	# nothing left to run; the failed check is reported below, with exit 1
finally:
    shutil.rmtree(td, ignore_errors=True)

print("\n%d check(s) failed" % len(fails) if fails else "\nall checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
