#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Warden: one LAN resolver passes the outbound country rules for DNS (2026-12-20, RT-BE88U field report R2, owner D10).

WHY THIS EXISTS. A tester runs Unbound behind Pi-hole: Unbound asks the world's authoritative name servers itself, and
Warden's outbound country rules dropped its port-53 queries to servers in blocked countries (24 drops) - those names
failed with SERVFAIL for every device. rwarden_dns_resolver (Warden page, empty) names ONE main-network IPv4 address
whose DNS queries (UDP and TCP 53) return from RW_OUT before the country rules. The threat feeds still apply (the rule
does not hold for a destination in rw_threat), the ban and allow lists come first, the router's own traffic (RW_SELF)
and IPv6 are not touched, and an address that is not a device on the main network is refused with one log line.

WHAT IT DOES. Builds rw_dns_resolver() and rw_emit_dst_group() from rc/rwarden.c on this machine with stand-ins for
nvram and the country rules, and reads the rules they write. Pins the page, the default and the backup row.
Exit 0 pass, 1 fail, 77 skipped (no router tree, or no gcc).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("gcc"):
    print("SKIP: no gcc"); sys.exit(77)
rd = lambda p: open(os.path.join(SRC, p), encoding="utf-8", errors="replace").read()
rw, page, dfl, web = rd("rc/rwarden.c"), rd("www/Reaper_Warden.asp"), rd("shared/defaults.c"), rd("httpd/web.c")
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:500]) if detail and not cond else ""))
    if not cond: fails.append(name)
def func(sig):
    a = rw.find(sig); z = rw.find("\n}\n", a)
    return rw[a:z + 3] if a >= 0 else ""
res, grp = func("static int rw_dns_resolver(char *out, size_t n)"), func("static void rw_emit_dst_group(FILE *f, const char *ipt, const char *chain,")
check("both functions are in rc/rwarden.c", bool(res) and bool(grp))
check("the default is empty, the backup carries it in the Warden section, the page saves it",
      '{ "rwarden_dns_resolver", "", CKN_STR15,' in dfl and '{ "warden", "rwarden_dns_resolver", 16 },' in web
      and '<input type="hidden" name="rwarden_dns_resolver" value="">' in page and "f.rwarden_dns_resolver.value = dnsres;" in page)

H = r'''
#include <stdio.h>
#include <string.h>
#include <stdarg.h>
#include <arpa/inet.h>
static const char *nv_res = "", *nv_ip = "192.168.50.1", *nv_nm = "255.255.255.0";
static int nlog; static char last[300];
static const char *nvram_safe_get(const char *k) { return !strcmp(k, "rwarden_dns_resolver") ? nv_res : !strcmp(k, "lan_ipaddr") ? nv_ip : !strcmp(k, "lan_netmask") ? nv_nm : ""; }
static void logmessage(const char *t, const char *fmt, ...) { va_list ap; (void)t; va_start(ap, fmt); vsnprintf(last, sizeof(last), fmt, ap); va_end(ap); nlog++; }
static void rw_emit_country_rules(FILE *f, const char *ipt, const char *chain, const char *dir, const char *drop, int v6) { (void)dir; (void)drop; fprintf(f, "%%s -A %%s COUNTRY%%s\n", ipt, chain, v6 ? "6" : ""); }
%(res)s
%(grp)s
static void run(const char *tag, const char *addr, const char *chain, int v6)
{
	char buf[4096] = ""; FILE *f = fmemopen(buf, sizeof(buf), "w"); int before = nlog;
	nv_res = addr; rw_emit_dst_group(f, v6 ? "ip6tables" : "iptables", chain, "RW_ODROP", v6); fclose(f);
	printf("== %%s|%%d|%%s\n%%s", tag, nlog - before, nlog - before ? last : "", buf);
}
int main(void)
{
	run("good", "192.168.50.53", "RW_OUT", 0);
	run("empty", "", "RW_OUT", 0);
	run("other subnet", "10.0.0.53", "RW_OUT", 0);
	run("router", "192.168.50.1", "RW_OUT", 0);
	run("network", "192.168.50.0", "RW_OUT", 0);
	run("broadcast", "192.168.50.255", "RW_OUT", 0);
	run("junk", "192.168.50.53;reboot", "RW_OUT", 0);
	run("self chain", "192.168.50.53", "RW_SELF", 0);
	run("v6", "192.168.50.53", "RW_OUT", 1);
	return 0;
}
'''
T = tempfile.mkdtemp(prefix="wres_")
try:
    c = os.path.join(T, "t.c"); open(c, "w").write(H % {"res": res, "grp": grp})
    exe = os.path.join(T, "t")
    r = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-D_GNU_SOURCE", "-o", exe, c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    check("the two functions build for this machine with no warning", r.returncode == 0 and not r.stdout.strip(), r.stdout.decode("utf-8", "replace"))
    if r.returncode == 0:
        out = subprocess.run([exe], stdout=subprocess.PIPE).stdout.decode()
        S = {}
        for part in out.split("== ")[1:]:
            head, _, body = part.partition("\n"); tag, n, msg = head.split("|", 2)
            S[tag] = (int(n), msg, [l for l in body.splitlines() if l])
        g = S["good"][2]
        want = ["iptables -A RW_OUT -m set --match-set rw_allow dst -j RETURN",
                "iptables -A RW_OUT -m set --match-set rw_ban dst -j RW_ODROP",
                "iptables -A RW_OUT -s 192.168.50.53 -p udp --dport 53 -m set ! --match-set rw_threat dst -j RETURN",
                "iptables -A RW_OUT -s 192.168.50.53 -p tcp --dport 53 -m set ! --match-set rw_threat dst -j RETURN",
                "iptables -A RW_OUT COUNTRY",
                "iptables -A RW_OUT -m set --match-set rw_threat dst -j RW_ODROP"]
        check("a main-network resolver: allow, ban, its two DNS rules (not for a threat-feed address), the country rules, the threat feed - in that order",
              g == want and S["good"][0] == 0, g)
        check("empty: no resolver rule, no log line", not any("--dport 53" in l for l in S["empty"][2]) and S["empty"][0] == 0, S["empty"])
        for tag in ("other subnet", "router", "network", "broadcast", "junk"):
            check("refused (%s): no rule, one log line" % tag, not any("--dport 53" in l for l in S[tag][2]) and S[tag][0] == 1
                  and "not a device address on the main network" in S[tag][1], S[tag])
        check("the junk value is cut in the log line and never reaches a rule", ";reboot" not in "".join(S["junk"][2]))
        check("the router's own chain (RW_SELF) and IPv6 get no resolver rule",
              not any("--dport 53" in l for l in S["self chain"][2] + S["v6"][2]), (S["self chain"], S["v6"]))
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
