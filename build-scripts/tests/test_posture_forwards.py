#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The Security Posture card names port forwards that any address can use (REAPER-POSTURE-FWD, 2026-12-16).

WHY THIS EXISTS. Field suggestion: a port forward without a source restriction is easily forgotten, and the Security Review
reports only a change of the list. Found while building it: stock built a forward whose source text it could not read
WITHOUT a source, open to everyone. Since REAPER-FWD-SRC (owner, the same day) it is left out and logged; one reader,
shared/reaper_fwdsrc.h, serves the firewall, this card and Rule Status.

WHAT IT DOES. Builds the counting block of httpd/web.c on the host together with the firewall's own write_port_forwarding()
and compares them over many source texts: open, limited and left out must be the same thing in both. What the firewall writes
must be a form iptables takes (one bad line makes it refuse the whole nat table). Then counts sample lists (stock records,
records the firewall leaves out, the rules engine's forwards with intercepts between them and a 0.0.0.0/0 object). Runs the dashboard's fwdState() under node when there is one. Pins the wiring: only fetched, never
printed into the page; the live rules, not a draft; the switches that make the lists count.

Exit 0 pass, 1 fail, 77 skipped (no gcc, or no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
CC = shutil.which("gcc") or shutil.which("cc")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")) or not CC:
    print("SKIP: no router tree (argv[1] or REAPER_ROUTER_SRC) or no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:900])
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
web, fw, dash = rd("httpd", "web.c"), rd("rc", "firewall.c"), rd("www", "Main_ReaperDash.asp")
m = re.search(r"REAPER-POSTURE-FWD-BEGIN[^\n]*\*/\n(.*?)/\* REAPER-POSTURE-FWD-END \*/", web, re.S)
def cut(sig):
    k = fw.find("\n" + sig); return fw[k:fw.index("\n}\n", k) + 3] if k >= 0 else ""
parts = [cut("static int __attribute__((unused)) " + n) for n in ("_fw_field_safe(", "_fw_ports_ok(", "_fw_fwd_src(")]
parts.insert(1, cut("static void __attribute__((unused)) _fw_strip_spaces("))
parts.append(cut("void write_port_forwarding(").replace("#ifdef RTCONFIG_DEMOUI", "#if 0"))
check("the counting block and the firewall's five functions are there", bool(m) and all(parts))
bodies = parts[-1]
check("every branch of the firewall's builder leaves such a forward out, none reads the field itself",
      bodies.count("if (!_fw_fwd_src(desc, srcip, srcips, sizeof(srcips)))") == 3 and "addr_type_parse" not in bodies and '#include "reaper_fwdsrc.h"' in web)
if fails: sys.exit(1)
tmp = tempfile.mkdtemp(prefix="pfwd_")
try:
    c = os.path.join(tmp, "p.c")
    open(c, "w").write(r'''#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <arpa/inet.h>
#include <stdarg.h>
#include <syslog.h>
#include "reaper_fwdsrc.h"
static const char *LIST = "";
static char *nvram_safe_get(const char *k) { return !strcmp(k, "vts_rulelist") ? (char *)LIST : ""; }
static int nvram_get_int(const char *k) { (void)k; return 0; }
static int nvram_match(const char *k, const char *v) { (void)v; return !strcmp(k, "vts_enable_x"); }
static int is_nat_enabled(void) { return 1; }
static void reaper_log(int l, const char *t, const char *f, ...) { va_list a; (void)l; (void)t; va_start(a, f); printf("LOG "); vprintf(f, a); printf("\n"); va_end(a); }
static int vstrsep_(char *b, const char *sep, ...) { va_list a; char **p; int n = 0; va_start(a, sep); while ((p = va_arg(a, char **)) != NULL) { if (!(*p = strsep(&b, sep))) break; n++; } va_end(a); return n; }
#define vstrsep(b, s, args...) vstrsep_(b, s, args, NULL)
''' + "".join(parts) + m.group(1) + r'''
static void show(void *arg, const char *w, const char *n, const char *p, int why) { (void)arg; printf("%s|%s|%s|%d\n", w, n, p, why); }
int main(int c, char **v)
{
	struct pfwd k = { 0, 0, 0 };
	if (!strcmp(v[1], "src")) {	/* what the card says, then what the firewall builds */
		printf("%d\n", pfwd_src(v[3])); LIST = v[2];
		write_port_forwarding(stdout, "vts_rulelist", "V", "192.0.2.1", "br0"); return 0;
	}
	if (!strcmp(v[1], "stock")) pfwd_stock(&k, v[2], "pf", show, NULL); else pfwd_engine(&k, v[2], v[3], show, NULL);
	printf("%d/%d/%d\n", k.open, k.total, k.left); return 0;
}
''')
    exe = os.path.join(tmp, "p")
    r = subprocess.run([CC, "-Wall", "-Werror", "-Wno-unused-function", "-Wno-unused-variable", "-Wno-unused-parameter", "-I", os.path.join(SRC, "shared"), "-o", exe, c], capture_output=True, text=True)
    check("it builds with -Wall -Werror", r.returncode == 0, r.stderr)
    if r.returncode: sys.exit(1)
    run = lambda *x: subprocess.run([exe] + list(x), capture_output=True, text=True).stdout.split("\n")[:-1]
    # text -> the match the firewall has to write
    LIMITED = {"203.0.113.5": "-s 203.0.113.5", " 203.0.113.5 ": "-s 203.0.113.5", "203.0.113.0/24": "-s 203.0.113.0/24", "203.0.113.0/255.255.255.0": "-s 203.0.113.0/24",
               "198.51.100.1-198.51.100.9": "-m iprange --src-range 198.51.100.1-198.51.100.9", "198.51.100.1-20": "-m iprange --src-range 198.51.100.1-198.51.100.20",
               "00:00:5E:00:53:01": "-m mac --mac-source 00:00:5E:00:53:01", "10.0.0.0/8": "-s 10.0.0.0/8", "203.0.113.5/32": "-s 203.0.113.5/32", "0.0.0.0/8": "-s 0.0.0.0/8"}
    ANY = ["", " ", "ALL", "undefined", "0.0.0.0", "0.0.0.0/0", "203.0.113.5/0", "203.0.113.5/0.0.0.0", "0.0.0.0-255.255.255.255"]
    BAD = ["office", "myhost.example", "203.0.113", "203.0.113.300", "2001:db8::1", "any", "203.0.113.9-203.0.113.1", "203.0.113.5,203.0.113.6", "x-y", "x-255.255.255.255",
           "203.0.113.5-", "203.0.113.5-300", "203.0.113.5/", "203.0.113.5/99", "203.0.113.5/x", "203.0.113.0/0.0.0.255", "office/0", "00:00:5E:00:53:01-x", "00:00:5E:00:53",
           "203.0.113.5;reboot", "a$b", "(x)", "203.0.113.5 -j ACCEPT", "203.0.113.5\n-A V -j ACCEPT", "1" * 90]
    def both(x):
        o = run("src", "<f>80>192.0.2.10>>TCP>" + x, x); return o[0], o[1:]
    RULE = "-A V %s -p tcp -m tcp --dport 80 -j DNAT --to 192.0.2.10"
    r1 = {x: both(x) for x in LIMITED}; r2 = {x: both(x) for x in ANY}; r3 = {x: both(x) for x in BAD}
    check("limited: an address, a network, a range, a MAC - the firewall writes the match, the card agrees", all(r1[x] == ("0", [RULE % LIMITED[x]]) for x in LIMITED), {x: v for x, v in r1.items() if v != ("0", [RULE % LIMITED[x]])})
    check("no source, ALL, undefined (the stock Open NAT page writes it), 0.0.0.0, a /0, the whole range: anyone, in both", all(r2[x] == ("1", [RULE % ""]) for x in ANY), r2)
    odd = {x: v for x, v in r3.items() if not (v[0] == "2" and len(v[1]) == 1 and v[1][0].startswith("LOG port forward 'f' dropped: its source '"))}
    check("a text that cannot be read (%d of them): NO rule, one log line that names the forward, the card says left out" % len(BAD), not odd, odd)
    check("the source in the log is cut short and has no control character", all(len(v[1][0]) < 190 for v in r3.values()) and "'203.0.113.5?-A V -j ACCEPT'" in r3["203.0.113.5\n-A V -j ACCEPT"][1][0], r3["203.0.113.5\n-A V -j ACCEPT"])
    check("a range that covers nearly the whole internet is called open", both("0.0.0.0-224.0.0.0")[0] == "1")
    o = run("stock", "<Web>443>192.0.2.10>443>TCP><NAS>5001>192.0.2.11>>TCP>203.0.113.0/24<Cam>8000:8010>192.0.2.12>>BOTH>home<old>25>192.0.2.13>>TCP<bad>>192.0.2.1>>TCP><short>80>192.0.2.1<evil>81>192.0.2.1>>TCP>a;b")
    check("the Port Forwarding list: open ones named, an old record without a source field too; left out ones named and not counted as forwards; incomplete ones skipped",
          o == ["pf|Web|443|1", "pf|Cam|8000:8010|2", "pf|old|25|1", "pf|evil|81|2", "2/3/2"], o)
    OBJ = "<office>cidr>203.0.113.0/24>c<world>cidr>0.0.0.0/0>c<eu>geo>de>c"
    o = run("engine", "<1>tcp>443>192.0.2.10>443><1>tcp>22>192.0.2.11>22>office>1><1>tcp>23>192.0.2.12>23>world>1>>forward<0>tcp>24>192.0.2.13>24><1>udp>53>192.0.2.14>53>>1>>intercept>lan"
            "<1>udp>54>>54>>1>>redirect>lan<1>tcp>26>192.0.2.15>26>eu>1>", OBJ)
    check("the rules engine: no object or a /0 object is open; off, intercept and redirect records are no forwards", o == ["fw|192.0.2.10|443|1", "fw|192.0.2.12|23|1", "2/4/0"], o)
    check("empty lists", run("stock", "") == ["0/0/0"] and run("engine", "", "") == ["0/0/0"])
finally:
    shutil.rmtree(tmp, ignore_errors=True)

h = web[web.find("ej_reaper_open_forwards(int eid"):]; h = h[:h.find("\n}\n")]
check("httpd: the lists count only while they are in force: NAT on, the Port Forwarding switch, the rules engine's switch",
      'nat && nvram_match("vts_enable_x", "1")' in h and 'nat && nvram_match("reaper_fw_enable", "1")' in h and 'nat && !illegal_ipv4_address(nvram_safe_get("dmz_ip"))' in h)
check("httpd: the rules engine's list in force is read, not a draft", 'reaper_fw_list_live("nat")' in h and "reaper_fw_list_get" not in h and "free(fw);" in h and "free(ob);" in h)
check("httpd: a rule's name goes through the JSON escape", "gk_json_esc(o->wp, name);" in web and "gk_json_esc(o->wp, port);" in web and web.count('{ "reaper_open_forwards", ej_reaper_open_forwards}') == 1)
check("dashboard: the list is asked for, never printed into the page", "reaper_open_forwards(); %>" not in dash and "hook.push('reaper_open_forwards()');" in dash and "if(j.reaper_open_forwards) FWDJ=j.reaper_open_forwards;" in dash)
check("dashboard: the row, its painter in the card's paint, text set as text", dash.count('id="srow_fwd"') == 1 and "      paintFwd();\n" in dash and "s.textContent=v.sub" in dash)
NODE = shutil.which("node") or shutil.which("nodejs")
if NODE:
    i = dash.index("function fwdState(j){"); f = dash[i:dash.index("\nfunction paintFwd(){", i)]
    EN = dict(re.findall(r"^(RDSH_13[1-7]|CTL_open)=(.*)$", rd("www", "EN.dict"), re.M))
    js = re.sub(r"<#(\w+)#>", lambda x: EN[x.group(1)], f)
    cases = [{"total": 0, "open": 0, "dmz": 0, "list": []}, {"total": 2, "open": 0, "dmz": 0, "list": []},
             {"total": 4, "open": 1, "left": 1, "dmz": 0, "list": [{"w": "pf", "t": "$& Web", "p": "443", "s": 1}, {"w": "pf", "t": "Cam", "p": "80", "s": 2}]},
             {"total": 1, "open": 1, "dmz": 0, "list": [{"w": "fw", "t": "192.0.2.10", "p": "22", "s": 1}]}, {"total": 0, "open": 0, "dmz": 1, "list": []},
             {"total": 20, "open": 15, "dmz": 0, "list": [{"w": "pf", "t": "n%d" % k, "p": "1", "s": 1} for k in range(12)]},
             {"total": 0, "open": 0, "left": 1, "dmz": 0, "list": [{"w": "pf", "t": "Cam", "p": "80", "s": 2}]}]
    o = json.loads(subprocess.run([NODE, "-e", js + ";console.log(JSON.stringify(%s.map(fwdState)))" % json.dumps(cases)], capture_output=True, text=True).stdout or "[]")
    check("page (node): none, limited, open by name, only the rules engine, DMZ", len(o) == 7 and [(x["tag"], x["cls"], x["go"]) for x in o[:5]] == [
          ("None", "ok", "Reaper_NAT.asp?tab=pf"), ("Limited", "ok", "Reaper_NAT.asp?tab=pf"), ("Open", "warn", "Reaper_NAT.asp?tab=pf"), ("Open", "warn", "Reaper_Firewall.asp?t=nat"), ("Open", "warn", "Reaper_NAT.asp?tab=dmz")], o)
    check("page (node): only a left out forward = amber, by name, not 'No port forwards'", len(o) == 7 and (o[6]["cls"], o[6]["sub"]) == ("warn", "Not in use, the source is not understood: Cam (80)"), o[-1:])
    check("page (node): the line", len(o) == 7 and o[2]["sub"] == "1 of 4 open to any address: $& Web (443) \u00b7 Not in use, the source is not understood: Cam (80)" and o[0]["sub"] == "No port forwards"
          and o[4]["sub"].startswith("DMZ is on") and o[5]["sub"].endswith("n11 (1), +3"), [x["sub"] for x in o])
else: print("note: no node - the painter is not run")
# ---- the row beside it (REAPER-POSTURE-VPNS): the router's own VPN servers
KEYS = ("wgs1_enable", "wgs2_enable", "vpn_serverx_start", "ipsec_server_enable", "ipsec_ig_enable", "pptpd_enable")
rp = dash[dash.index("function refreshPosture(){"):]
check("dashboard, VPN servers: each server's own switch is read at load and again with the other rows; the page's copy wgs_enable is not used",
      all('nvram_get_js("%s")' % k in dash and rp.count("'%s'" % k) == 2 for k in KEYS) and "wgs_enable" not in re.sub(r"/\*.*?\*/", "", dash, flags=re.S))
check("dashboard: an even number of posture rows (two columns)", dash[dash.index("<!-- SECURITY POSTURE -->"):dash.index("<!-- CLIENTS -->")].count('<div class="srow"') == 18,
      dash[dash.index("<!-- SECURITY POSTURE -->"):dash.index("<!-- CLIENTS -->")].count('<div class="srow"'))
if NODE:
    i = dash.index("function vpnsState(s){"); f = dash[i:dash.index("\nfunction paintVpns(){", i)]
    EN = dict(re.findall(r"^(RDSH_1(?:39|4[0-2])|Reaper_c_on)=(.*)$", rd("www", "EN.dict"), re.M))
    js = re.sub(r"<#(\w+)#>", lambda x: EN[x.group(1)], f)
    cases = [{}, {"vs_wg1": "1", "vs_ovpn": "1,2,"}, {"vs_ovpn": "2"}, {"vs_ovpn": "12,"}, {"vs_wg2": "1", "vs_ipsec": "1", "vs_ig": "1"}, {"vs_wg1": "1", "vs_pptp": "1"}, {"vs_wg1": "0", "vs_ovpn": "", "vs_pptp": "0"}]
    o = json.loads(subprocess.run([NODE, "-e", js + ";console.log(JSON.stringify(%s.map(vpnsState)))" % json.dumps(cases)], capture_output=True, text=True).stdout or "[]")
    got = [(x["tag"], x["cls"], x["sub"].split(" \u00b7 ")[0], x["go"].split("=")[-1]) for x in o]
    NONE = ("None", "ok", "No VPN server on this router is switched on", "Reaper_VPNServer.asp")
    check("page (node), VPN servers: none, names, only whole unit numbers, PPTP amber with its reason", got == [NONE, (EN["Reaper_c_on"], "ok", "WireGuard, OpenVPN 1, OpenVPN 2", "wg"),
          (EN["Reaper_c_on"], "ok", "OpenVPN 2", "ovpn"), NONE, (EN["Reaper_c_on"], "ok", "WireGuard, IPsec, Instant Guard", "wg"), ("Weak", "warn", "WireGuard, PPTP", "pptp"), NONE] and "broken" in o[5]["sub"], got)
check("the two pages the row opens know the tabs it names", 'data-t="nat"' in rd("www", "Reaper_Firewall.asp") and all(t in rd("www", "Reaper_NAT.asp") for t in ('data-t="pf"', 'data-t="dmz"')))
print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
