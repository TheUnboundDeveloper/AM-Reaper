#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A device that Policy Routing sends through a VPN client uses that client's DNS (2026-12-07).

WHY. Field report: a device routed to an OpenVPN client by a VPN Director rule, with the client's Accept DNS
set to Exclusive, used the tunnel's DNS; the same device routed by a Policy Routing source rule left through
the tunnel but kept the router's resolver. A hand-added DNAT fixed it. The exclusive-DNS chain (nat DNSVPN<n>,
libovpn/amvpn_routing.c) was built from the VPN Director list alone, and Policy Routing (rc/reaper_pbr.c) never
wrote a DNS line in any version.

THE FIX. The two functions that build the chain now also write lines for Policy Routing, matched on the mark
Policy Routing puts on the packet (mangle PREROUTING runs before nat PREROUTING): an entry of a source or MAC
rule that targets this client is redirected to this client's DNS while it carries this client's mark; a mark
for any other target leaves the chain. Policy Routing asks for the chains that exist to be rebuilt when its
rule list changes (apply, revert, the timed revert from cron).

WHAT IT DOES.
  - compiles the real reaper_pbr_dns_lines() and its helpers on the host and runs them on rule lists: which
    entries get a line, in which position, with which mark; what is left out (IPv6, destination rules, a
    switched-off rule, a value the shell must never see); the 50-rule cap; nothing while Policy Routing is off;
  - compiles the real ppbr_target() next to rpd_code() and compares the mark code of every target, and the
    mask and rule cap of the two files;
  - replays the lines into a model of the chain behind VPN Director's own lines and checks the order;
  - walks the result with the real rule simulator (reaper_fwsim): a marked device is redirected, a device
    marked for the WAN is not (though a VPN Director subnet line would take it), an unmarked device keeps
    what VPN Director gives it, and no row is undecidable;
  - runs wallguard.sh dns_bypass() on the new line form (the Wallguard banner still names the DNS server);
  - checks the call sites in the source: before the port-53 jumps, OpenVPN only in Exclusive mode, every
    rc-side run of the recovery script followed by a rebuild, the cron-side run asking rc for one.
Exit 0 pass, 1 fail, 77 skipped (no host C compiler, or no router source tree - pass release/src/router as
argv[1] or REAPER_ROUTER_SRC).

2026-12-11 (review 2026-12-10, REAPER-VPNDNS-IFACE and REAPER-VPNDNS-ARGS): the "redirect every lookup" line of a
Redirect-all client named no interface, so port 53 arriving on the WAN was redirected into the tunnel too; it is now
written once per LAN-side interface group (every bridge, the started OpenVPN servers, the enabled WireGuard servers).
A VPN Director source and a WireGuard DNS word were printed into the root script after a check that stops at the
first character it does not know; both are now held to an address's characters. The host build takes the two new
helpers and three constants; the catch-all check expects the interface; new runs cover the server interfaces and
hostile values (no line, and nothing of the value in the script).
"""
import json, os, re, shutil, subprocess, sys, tempfile


def skip(msg):
    print("SKIP: " + msg); sys.exit(77)


def die(msg):
    print("FAIL: " + msg); sys.exit(1)


SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
AMV = os.path.join(SRC, "libovpn", "amvpn_routing.c") if SRC else ""
PBR = os.path.join(SRC, "rc", "reaper_pbr.c") if SRC else ""
if not SRC or not os.path.isfile(AMV) or not os.path.isfile(PBR):
    skip("no router source tree (pass release/src/router as argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    skip("no host C compiler")


def rd(rel):
    with open(os.path.join(SRC, rel), encoding="utf-8", errors="replace") as f:
        return f.read()


amv, pbr, svc, rch = rd("libovpn/amvpn_routing.c"), rd("rc/reaper_pbr.c"), rd("rc/services.c"), rd("rc/rc.h")

fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))


def extract(src, signature, where):
    i = src.find(signature)
    if i < 0:
        die("signature not found in %s: %r" % (where, signature))
    j = src.index("{", i); depth = 0; k = j
    while k < len(src):
        c = src[k]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
        k += 1
    die("unbalanced braces after %r" % signature)


def nocomment(c):
    """C source without its comments (a fix's own comment must not satisfy a check on the code)."""
    c = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
    return re.sub(r"(?m)//.*$", "", c)


def define(src, name):
    m = re.search(r"^#define\s+%s\s+(\S+)" % name, src, re.M)
    return m.group(1) if m else None


td = tempfile.mkdtemp(prefix="pbrdns-")
try:
    # ------------------------------------------------------------------ the real functions, on the host
    STUBS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <ctype.h>
#include <arpa/inet.h>
static const char *envs(const char *k) { const char *v = getenv(k); return v ? v : ""; }
static const char *nvget(const char *k) { char e[80]; snprintf(e, sizeof(e), "NV_%s", k); return envs(e); }
int nvram_match(const char *k, const char *v) { return !strcmp(nvget(k), v); }
int nvram_get_int(const char *k) { return atoi(nvget(k)); }
const char *nvram_safe_get(const char *k) { return nvget(k); }
int ovpn_is_client_enabled(int unit) { return 1; }
char *reaper_pbr_rl_get(void) { return (char *)envs("PBR_LIST"); }
void logmessage(const char *tag, const char *fmt, ...) { va_list ap; va_start(ap, fmt); fprintf(stderr, "%s: ", tag); vfprintf(stderr, fmt, ap); fputc('\n', stderr); va_end(ap); }
int _vstrsep(char *buf, const char *sep, ...) { va_list ap; char **p; int n = 0; va_start(ap, sep); while ((p = va_arg(ap, char **)) != NULL) { *p = strsep(&buf, sep); if (!*p) break; n++; } va_end(ap); return n; }
#define vstrsep(buf, sep, args...) _vstrsep(buf, sep, args, NULL)
'''
    defs = []
    for n in ("RPD_MASK", "RPD_MAX_RULES"):
        v = define(amv, n)
        if v is None:
            die("#define %s not found in amvpn_routing.c" % n)
        defs.append("#define %s %s" % (n, v))
    MAIN = r'''
int main(int argc, char **argv)
{
	int i;
	if (argc == 5 && !strcmp(argv[1], "lines")) { reaper_pbr_dns_lines(stdout, atoi(argv[2]), argv[3], argv[4]); return 0; }
	if (argc > 2 && !strcmp(argv[1], "codes")) {
		for (i = 2; i < argc; i++) {
			int code = 0, fc = 0, wg = 0; const char *tb = NULL;
			int known = ppbr_target(argv[i], &code, &tb, &fc, &wg);
			printf("%s %d %d\n", argv[i], rpd_code(argv[i]), known ? code : 0);
		}
		return 0;
	}
	if (argc == 3 && !strcmp(argv[1], "src")) { printf("%d\n", rpd_src_ok(argv[2])); return 0; }
	if (argc == 3 && !strcmp(argv[1], "mac")) { printf("%d\n", rpd_mac_ok(argv[2])); return 0; }
	return 2;
}
'''
    parts = [STUBS, "\n".join(defs),
             extract(pbr, "static int ppbr_target(", "reaper_pbr.c"),
             extract(amv, "static int rpd_code(", "amvpn_routing.c"),
             extract(amv, "static int rpd_src_ok(", "amvpn_routing.c"),
             extract(amv, "static int rpd_mac_ok(", "amvpn_routing.c"),
             extract(amv, "static void reaper_pbr_dns_lines(", "amvpn_routing.c"),
             MAIN]
    csrc = os.path.join(td, "t.c")
    with open(csrc, "w") as f:
        f.write("\n".join(parts))
    exe = os.path.join(td, "t")
    p = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wno-unused-function", "-o", exe, csrc], capture_output=True, text=True)
    if p.returncode != 0:
        die("host compile failed:\n" + p.stderr)
    if "warning" in p.stderr:
        die("host compile warnings:\n" + p.stderr)

    def lines(rules, self_, server, chain, on="1"):
        env = dict(os.environ, PBR_LIST="<".join(rules), NV_reaper_pbr_enable=on)
        r = subprocess.run([exe, "lines", str(chain), self_, server], capture_output=True, text=True, env=env)
        return [l for l in r.stdout.split("\n") if l], r.stderr

    PRE = "/usr/sbin/iptables -t nat -I DNSVPN%d %d "
    M = "-m mark --mark 0x%X0000/0x000F0000 "
    RULES = [
        "1>pc>src>192.168.50.30>>>OVPN1",
        "1>two and an IPv6 one>src>192.168.50.31, 192.168.50.64/26,2001:db8::5>>>OVPN1",
        "1>tv>mac>aa:bb:cc:dd:ee:ff>>>OVPN1",
        "1>streaming>ipset>myobj>>>OVPN1",
        "1>console>src>192.168.50.40>>>WAN",
        "1>work>src>192.168.50.41>>>WGC2",
        "0>switched off>src>192.168.50.42>>>OVPN1",
        "1>no such client>src>192.168.50.43>>>OVPN9",
        "1>short record>src>192.168.50.44",
    ]
    got, log = lines(RULES, "OVPN1", "10.64.0.1", 6)
    want = [
        (PRE % (6, 1)) + "-s 192.168.50.30 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
        (PRE % (6, 2)) + "-s 192.168.50.31 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
        (PRE % (6, 3)) + "-s 192.168.50.64/26 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
        (PRE % (6, 4)) + "-m mac --mac-source aa:bb:cc:dd:ee:ff " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
        (PRE % (6, 5)) + (M % 7) + "-j RETURN",
        (PRE % (6, 6)) + (M % 11) + "-j RETURN",
    ]
    check("OpenVPN client 1: a line per IPv4 source entry and per MAC rule, then one way out per other target in use",
          got == want, "\n".join(got))
    check("...the IPv6 entry, the destination rule, the switched-off rule and the two bad records write nothing",
          not any(x in "\n".join(got) for x in ("2001:db8", "myobj", "192.168.50.42", "192.168.50.43", "192.168.50.44")))
    check("...and the log says how many entries follow the tunnel's DNS", "4 Policy Routing source entries" in log and "10.64.0.1" in log, log)

    got, _ = lines(RULES, "WGC2", "10.9.0.1", 2)
    check("WireGuard client 2: its own source entry is redirected, the OpenVPN and WAN marks leave the chain",
          got == [(PRE % (2, 1)) + "-s 192.168.50.41 " + (M % 7) + "-j DNAT --to-destination 10.9.0.1",
                  (PRE % (2, 2)) + (M % 1) + "-j RETURN", (PRE % (2, 3)) + (M % 11) + "-j RETURN"], "\n".join(got))

    for srv in ("", "10.64.0.1;reboot", "999.1.1.1", "2001:db8::53", "10.64.0.1 -j ACCEPT"):
        got, log = lines(RULES, "OVPN1", srv, 6)
        check("no usable DNS server (%r): no redirect, only the ways out" % srv,
              got == [(PRE % (6, 1)) + (M % 7) + "-j RETURN", (PRE % (6, 2)) + (M % 11) + "-j RETURN"] and "go to its DNS" not in log,
              "\n".join(got))

    for on in ("0", ""):
        got, _ = lines(RULES, "OVPN1", "10.64.0.1", 6, on=on)
        check("Policy Routing off (reaper_pbr_enable=%r): nothing is written" % on, got == [], got)
    got, _ = lines(RULES, "OVPN7", "10.64.0.1", 6)
    check("a client name that is not a target: nothing is written", got == [], got)
    got, _ = lines([], "OVPN1", "10.64.0.1", 6)
    check("an empty rule list: nothing is written", got == [], got)
    got, _ = lines(["1>only me>src>192.168.50.30>>>OVPN1"], "OVPN1", "10.64.0.1", 6)
    check("no other target in use: the redirect alone, no way-out line", len(got) == 1 and got[0].endswith("--to-destination 10.64.0.1"), got)

    # values the shell must never see
    HOSTILE = [
        "1>x>src>192.168.50.30;reboot>>>OVPN1", "1>x>src>$(reboot)>>>OVPN1", "1>x>src>`reboot`>>>OVPN1",
        "1>x>src>192.168.50.30 -j ACCEPT>>>OVPN1", "1>x>src>192.168.50.30/0>>>OVPN1", "1>x>src>192.168.50.30/33>>>OVPN1",
        "1>x>src>192.168.50.30/>>>OVPN1", "1>x>src>/24>>>OVPN1", "1>x>src>192.168.50>>>OVPN1", "1>x>src>192.168.50.300>>>OVPN1",
        "1>x>mac>aa:bb:cc:dd:ee:f>>>OVPN1", "1>x>mac>aa:bb:cc:dd:ee:ff -j ACCEPT>>>OVPN1", "1>x>mac>aa-bb-cc-dd-ee-ff>>>OVPN1",
        "1>x>mac>aa:bb:cc:dd:ee:gg>>>OVPN1", "1>x>mac>aabbccddeeff00112>>>OVPN1", "1>x>mac>>>>OVPN1", "1>x>src>>>>OVPN1",
        "1>x>domain>evil;reboot>>>OVPN1", "1>x>bogus>192.168.50.30>>>OVPN1",
    ]
    got, _ = lines(HOSTILE, "OVPN1", "10.64.0.1", 6)
    check("a malformed source, CIDR or hardware address writes no line at all", got == [], "\n".join(got))
    LINE = re.compile(r"^/usr/sbin/iptables -t nat -I DNSVPN\d+ \d+ (-s [0-9./]+ |-m mac --mac-source [0-9a-fA-F:]{17} )?"
                      r"-m mark --mark 0x[0-9A-F]0000/0x000F0000 -j (DNAT --to-destination [0-9.]+|RETURN)$")
    got, _ = lines(RULES + HOSTILE, "OVPN1", "10.64.0.1", 6)
    check("every line written has the one fixed shape", got and all(LINE.match(l) for l in got), [l for l in got if not LINE.match(l)])

    many = ["0>off %d>src>192.168.70.%d>>>OVPN1" % (i, i) for i in range(1, 11)] + \
           ["1>r%d>src>192.168.60.%d>>>OVPN1" % (i, i) for i in range(1, 61)]
    got, _ = lines(many, "OVPN1", "10.64.0.1", 6)
    check("the rule cap is the generator's: 50 enabled rules, switched-off ones not counted",
          len(got) == 50 and got[-1].startswith((PRE % (6, 50)) + "-s 192.168.60.50 "), (len(got), got[-1:] if got else ""))

    # ------------------------------------------------------------------ the two files agree
    toks = ["OVPN%d" % i for i in range(1, 6)] + ["WGC%d" % i for i in range(1, 6)] + ["WAN", "BLOCK"]
    bad = ["OVPN0", "OVPN6", "OVPN12", "WGC0", "WGC6", "wan", "block", "OVPN", "WGC", "X"]
    r = subprocess.run([exe, "codes"] + toks + bad, capture_output=True, text=True, env=dict(os.environ))
    rows = [l.split() for l in r.stdout.split("\n") if l]
    check("every target has the same mark code in libovpn and in the generator",
          len(rows) == len(toks) + len(bad) and all(a == b for _, a, b in rows) and all(int(a) > 0 for t, a, _ in rows if t in toks)
          and all(int(a) == 0 for t, a, _ in rows if t in bad), rows)
    check("...and the codes are the documented ones (OpenVPN 1-5, WireGuard 6-10, WAN 11, block 15)",
          [int(a) for _, a, _ in rows[:len(toks)]] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 15])
    check("the mark mask is the generator's", define(amv, "RPD_MASK") == define(pbr, "PPBR_MASK") == '"0x000F0000"',
          (define(amv, "RPD_MASK"), define(pbr, "PPBR_MASK")))
    check("the rule cap is the generator's", define(amv, "RPD_MAX_RULES") == define(pbr, "PPBR_MAX_RULES") == "50",
          (define(amv, "RPD_MAX_RULES"), define(pbr, "PPBR_MAX_RULES")))

    # ------------------------------------------------------------------ where the lines land in the chain
    def replay(script):
        ch = {}
        for l in script:
            t = l.split()
            if t[:3] != ["/usr/sbin/iptables", "-t", "nat"]:
                continue
            op, name, rest = t[3], t[4], t[5:]
            if op == "-N":
                ch.setdefault(name, [])
            elif op == "-A":
                ch.setdefault(name, []).append(" ".join(rest))
            elif op == "-I":
                pos = 1
                if rest and rest[0].isdigit():
                    pos = int(rest[0]); rest = rest[1:]
                ch.setdefault(name, []).insert(pos - 1, " ".join(rest))
        return ch
    director = [
        "/usr/sbin/iptables -t nat -N DNSVPN6",
        "/usr/sbin/iptables -t nat -A DNSVPN6 -s 192.168.50.0/24 -j DNAT --to-destination 10.64.0.1",
        "/usr/sbin/iptables -t nat -I DNSVPN6 -s 192.168.50.9 -j RETURN",
    ]
    ours, _ = lines(RULES, "OVPN1", "10.64.0.1", 6)
    jumps = ["/usr/sbin/iptables -t nat -I PREROUTING -p udp -m udp --dport 53 -j DNSVPN6",
             "/usr/sbin/iptables -t nat -I PREROUTING -p tcp -m tcp --dport 53 -j DNSVPN6"]
    ch = replay(director + ours + jumps)
    c6 = ch.get("DNSVPN6", [])
    check("in the chain: the Policy Routing redirects first, then its ways out, then VPN Director's own lines untouched",
          len(c6) == 8 and all("--mark 0x10000" in x and "DNAT" in x for x in c6[:4]) and all(x.endswith("-j RETURN") and "--mark" in x for x in c6[4:6])
          and c6[6:] == ["-s 192.168.50.9 -j RETURN", "-s 192.168.50.0/24 -j DNAT --to-destination 10.64.0.1"], c6)

    # ------------------------------------------------------------------ the rule simulator walks it
    walker = os.path.join(SRC, "reaper_fwsim", "reaper_fwsim.c")
    static = os.path.join(SRC, "reaper_fwsim", "witness.static")
    if os.path.isfile(walker) and os.path.isfile(static):
        wexe = os.path.join(td, "fwsim")
        p = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Wno-unused-parameter", "-Wno-sign-compare", "-DFWSIM_HOST", "-o", wexe, walker],
                           capture_output=True, text=True)
        if p.returncode != 0:
            die("could not build the walker: " + p.stderr[-800:])
        # the chain exactly as replayed above, in the form iptables-save prints it (mask without leading zeros)
        nat = "".join("-A DNSVPN6 %s\n" % x.replace("0x000F0000", "0xf0000").replace("-s 192.168.50.30 ", "-s 192.168.50.30/32 ")
                      .replace("-s 192.168.50.31 ", "-s 192.168.50.31/32 ").replace("-s 192.168.50.9 ", "-s 192.168.50.9/32 ")
                      .replace("0xB0000", "0xb0000").replace("aa:bb:cc:dd:ee:ff", "AA:BB:CC:DD:EE:FF") for x in c6)
        SAVE4 = r'''# Generated by iptables-save (synthetic, public - test_pbr_exclusive_dns.py)
*mangle
:PREROUTING ACCEPT [0:0]
:INPUT ACCEPT [0:0]
:FORWARD ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]
:REAPER_PBR - [0:0]
-A PREROUTING -j REAPER_PBR
-A REAPER_PBR -m conntrack --ctdir REPLY -j RETURN
-A REAPER_PBR -m mark ! --mark 0x0/0xf0000 -j RETURN
-A REAPER_PBR -s 192.168.50.30/32 -m mark --mark 0x0/0xf0000 -j MARK --set-xmark 0x10000/0xf0000
-A REAPER_PBR -m mac --mac-source AA:BB:CC:DD:EE:FF -m mark --mark 0x0/0xf0000 -j MARK --set-xmark 0x10000/0xf0000
-A REAPER_PBR -s 192.168.50.40/32 -m mark --mark 0x0/0xf0000 -j MARK --set-xmark 0xb0000/0xf0000
-A REAPER_PBR -j CONNMARK --save-mark --nfmask 0xf0000 --ctmask 0xf0000
COMMIT
*nat
:PREROUTING ACCEPT [0:0]
:INPUT ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:POSTROUTING ACCEPT [0:0]
:DNSVPN6 - [0:0]
-A PREROUTING -p tcp -m tcp --dport 53 -j DNSVPN6
-A PREROUTING -p udp -m udp --dport 53 -j DNSVPN6
''' + nat + r'''COMMIT
*filter
:INPUT ACCEPT [0:0]
:FORWARD ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT
-A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT
COMMIT
'''
        ADDR = ("1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever\n"
                "2: eth0    inet 203.0.113.5/24 brd 203.0.113.255 scope global eth0\\       valid_lft forever preferred_lft forever\n"
                "3: br0    inet 192.168.50.1/24 brd 192.168.50.255 scope global br0\\       valid_lft forever preferred_lft forever\n")
        NV = ("sw_mode=1\nlan_ifname=br0\nlan_ipaddr=192.168.50.1\nwan0_ifname=eth0\nwan0_proto=dhcp\nwan0_ipaddr=203.0.113.5\n"
              "wan0_nat_x=1\ngk_enable=0\nrwarden_enable=0\nreaper_fw_enable=0\n")
        # id|feature|fam|in|src|dst|proto|port|ct|expect|out|mac
        WIT = ("D1|a source rule's device: its lookup is redirected|4|br0|192.168.50.30|192.168.50.1|udp|53|NEW|DNAT\n"
               "D2|the same over TCP|4|br0|192.168.50.30|192.168.50.1|tcp|53|NEW|DNAT\n"
               "D3|a MAC rule's device: its lookup is redirected|4|br0|192.168.50.77|192.168.50.1|udp|53|NEW|DNAT||AA:BB:CC:DD:EE:FF\n"
               "D4|a device Policy Routing sends to the WAN is not redirected by the VPN Director subnet line|4|br0|192.168.50.40|192.168.50.1|udp|53|NEW|NODNAT\n"
               "D5|a device VPN Director keeps on the WAN is still left alone|4|br0|192.168.50.9|192.168.50.1|udp|53|NEW|NODNAT\n"
               "D6|a device only VPN Director routes is still redirected|4|br0|192.168.50.123|192.168.50.1|udp|53|NEW|DNAT\n"
               "D7|a lookup sent to a public resolver by a source rule's device is redirected too|4|br0|192.168.50.30|1.1.1.1|udp|53|NEW|DNAT\n"
               "D8|other traffic of that device is not touched|4|br0|192.168.50.30|1.1.1.1|tcp|443|NEW|NODNAT\n")

        def wfile(name, text):
            pth = os.path.join(td, name)
            with open(pth, "w") as f:
                f.write(text)
            return pth
        jf = os.path.join(td, "w.json")
        r = subprocess.run([wexe, "--save4", wfile("w.v4", SAVE4), "--addr", wfile("w.addr", ADDR), "--members", wfile("w.members", ""),
                            "--nv", wfile("w.nv", NV), "--static", static, "--lan", "br0", "--wan", "eth0", "--json", jf,
                            "--witness", wfile("w.wit", WIT), "--print", "--print"], capture_output=True, text=True)
        try:
            with open(jf) as f:
                j = json.load(f)
        except Exception as e:
            die("no JSON from the walker (%s): rc=%d %s" % (e, r.returncode, r.stderr[-600:]))
        byid = dict((x["id"], x) for x in j["witnesses"])
        for wid in ("D1", "D2", "D3", "D4", "D5", "D6", "D7", "D8"):
            x = byid.get(wid)
            check("walker %s: %s" % (wid, x["feature"] if x else "missing"), x is not None and x["state"] == "green",
                  (x or {}).get("state", "") + " " + (x or {}).get("rule", "") + " " + (x or {}).get("depends", ""))
        check("walker: no row is undecidable on the new line forms (-m mark, -m mac in the nat table)",
              not any(byid[w]["state"] == "depends" for w in byid if w.startswith("D")),
              [(w, byid[w]["state"]) for w in byid if w.startswith("D")])
    else:
        print("note: no rule simulator in this tree - walk not run")

    # ------------------------------------------------------------------ the Wallguard banner still sees the redirect
    WGSH = os.path.join(SRC, "wallguard", "wallguard.sh")
    if os.path.isfile(WGSH):
        sh_src = open(WGSH, encoding="utf-8").read()
        m = re.search(r"^dns_bypass\(\) \{\n.*?^\}\n", sh_src, re.S | re.M)
        check("dns_bypass() is in wallguard.sh", m is not None)
        if m:
            work = os.path.join(td, "wg"); os.makedirs(os.path.join(work, "bin")); os.makedirs(os.path.join(work, "D"))
            FAKES = {
                "nvram": '[ "$1" = get ] && [ "$2" = lan_ipaddr ] && echo 192.168.50.1; exit 0',
                "iptables": 'if [ "$1" = -t ] && [ "$2" = nat ] && [ "$3" = -S ]; then cat "$W/nat4"; exit 0; fi; exit 1',
                "ip6tables": 'exit 1',
                "ip": 'echo "9: br0    inet 192.168.50.1/24 brd 192.168.50.255 scope global br0"',
            }
            for n, b in FAKES.items():
                pth = os.path.join(work, "bin", n)
                with open(pth, "w") as f:
                    f.write("#!/bin/sh\n" + b + "\n")
                os.chmod(pth, 0o755)
            with open(os.path.join(work, "nat4"), "w") as f:
                f.write("-N DNSVPN6\n-A PREROUTING -p tcp -m tcp --dport 53 -j DNSVPN6\n-A PREROUTING -p udp -m udp --dport 53 -j DNSVPN6\n"
                        "-A DNSVPN6 -s 192.168.50.30/32 -m mark --mark 0x10000/0xf0000 -j DNAT --to-destination 10.64.0.1\n"
                        "-A DNSVPN6 -m mark --mark 0xb0000/0xf0000 -j RETURN\n")
            SHIM = "".join('%s() { "$W/bin/%s" "$@"; }\n' % (n, n) for n in FAKES)
            sp = os.path.join(work, "run.sh")
            with open(sp, "w") as f:
                f.write(SHIM + 'D="%s"\n' % os.path.join(work, "D") + m.group(0) + 'echo "[$(dns_bypass)]"\n')
            r = subprocess.run(["sh", sp], capture_output=True, text=True, env=dict(os.environ, W=work, LC_ALL="C"), timeout=30)
            check("Wallguard's banner names the tunnel's DNS server for a Policy Routing redirect as well", r.stdout.strip() == "[10.64.0.1 ]", (r.stdout, r.stderr))

    # ------------------------------------------------------------------ the two chain writers, whole, on the host
    # ovpn_set_exclusive_dns() and wgc_set_exclusive_dns() as they are in the source, with only their file paths
    # pointed at a short temp directory (their own buffers are 64 and 32 bytes) and stubs for nvram, the VPN
    # Director list and eval. What they write is the dns.sh the router runs.
    hdr, rth, shut = rd("libovpn/openvpn_config.h"), rd("libovpn/amvpn_routing.h"), rd("shared/shutils.h")
    enums = [m.group(0) for m in re.finditer(r"enum \{[^}]*\};", hdr) if "OVPN_RGW_NONE" in m.group(0) or "OVPN_DNSMODE_IGNORE" in m.group(0)]
    proto = re.search(r"typedef enum \{[^}]*VPNDIR_PROTO_OPENVPN[^}]*\} vpndir_proto_t;", rth)
    fe44 = re.search(r"#define foreach_44\(word, wordlist, next\)(?:.*\\\n)+.*\n", shut)
    wgmax = define(hdr, "WG_CLIENT_MAX")
    if len(enums) != 2 or not proto or not fe44 or not wgmax:
        die("could not lift the enums / foreach_44 / WG_CLIENT_MAX the chain writers use")
    # 2026-12-11: the per-interface redirect lines need the server counts and the OpenVPN server interface base
    srvmax, srvbase, wgsmax = define(hdr, "OVPN_SERVER_MAX"), define(hdr, "OVPN_SERVER_BASE"), define(rd("shared/vpn_utils.h"), "WG_SERVER_MAX")
    if not srvmax or not srvbase or not wgsmax:
        die("could not lift OVPN_SERVER_MAX / OVPN_SERVER_BASE / WG_SERVER_MAX")
    wd = tempfile.mkdtemp(prefix="pd", dir="/tmp")
    try:
        os.mkdir(os.path.join(wd, "o1")); os.mkdir(os.path.join(wd, "w"))
        STUBS2 = STUBS + r'''
#include <unistd.h>
#include <sys/stat.h>
int nvram_pf_get_int(const char *prefix, const char *name) { char k[64]; snprintf(k, sizeof(k), "%s%s", prefix, name); return atoi(nvget(k)); }
char *nvram_pf_safe_get(const char *prefix, const char *name) { char k[64]; snprintf(k, sizeof(k), "%s%s", prefix, name); return (char *)nvget(k); }
size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
size_t strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l < n) strlcpy(d + l, s, n - l); return l + strlen(s); }
int f_exists(const char *p) { return access(p, F_OK) == 0; }
static int eval(const char *p) { printf("EVAL %s\n", p); return 0; }
#define RTCONFIG_WIREGUARD 1
#define OVPN_SERVER_MAX ''' + srvmax + """
#define OVPN_SERVER_BASE """ + srvbase + """
#define WG_SERVER_MAX """ + wgsmax + r'''
#define WG_CLIENT_MAX ''' + wgmax + "\n" + "\n".join(enums) + "\n" + proto.group(0) + "\n" + fe44.group(0) + r'''
char *amvpn_get_policy_rules(int unit, char *buffer, int bufferlen, vpndir_proto_t proto) { snprintf(buffer, bufferlen, "%s", envs(unit ? "VD_UNIT" : "VD_WAN")); return buffer; }
'''
        ovf = extract(amv, "void ovpn_set_exclusive_dns(int unit)", "amvpn_routing.c").replace("/etc/openvpn/client%d/", wd + "/o%d/")
        wgf = extract(amv, "void wgc_set_exclusive_dns(int unit)", "amvpn_routing.c").replace("/etc/wg/dns%d.sh", wd + "/w/dns%d.sh")
        if wd not in ovf or wd not in wgf:
            die("the chain writers' file paths were not found")
        MAIN2 = r'''
int main(int argc, char **argv)
{
	if (argc == 3 && !strcmp(argv[1], "ovpn")) { ovpn_set_exclusive_dns(atoi(argv[2])); return 0; }
	if (argc == 3 && !strcmp(argv[1], "wg")) { wgc_set_exclusive_dns(atoi(argv[2])); return 0; }
	return 2;
}
'''
        c2 = os.path.join(td, "t2.c")
        with open(c2, "w") as f:
            f.write("\n".join([STUBS2, "\n".join(defs),
                               extract(amv, "static int rpd_code(", "amvpn_routing.c"), extract(amv, "static int rpd_src_ok(", "amvpn_routing.c"),
                               extract(amv, "static int rpd_mac_ok(", "amvpn_routing.c"), extract(amv, "static void reaper_pbr_dns_lines(", "amvpn_routing.c"),
                               extract(amv, "static void rvd_all_lines(", "amvpn_routing.c"), extract(amv, "static int rvd_src_chars_ok(", "amvpn_routing.c"),
                               ovf, wgf, MAIN2]))
        exe2 = os.path.join(td, "t2")
        p = subprocess.run([CC, "-std=gnu99", "-w", "-Darm=1", "-o", exe2, c2], capture_output=True, text=True)
        if p.returncode != 0:
            die("host compile of the chain writers failed:\n" + p.stderr[-1500:])

        def writer(kind, unit, nv, vd_unit="", vd_wan="", rules=RULES, on="1"):
            for pth in (os.path.join(wd, "o1", "dns.sh"), os.path.join(wd, "w", "dns2.sh")):
                if os.path.exists(pth):
                    os.unlink(pth)
            env = dict(os.environ, PBR_LIST="<".join(rules), NV_reaper_pbr_enable=on, VD_UNIT=vd_unit, VD_WAN=vd_wan)
            for k, v in nv.items():
                env["NV_" + k] = v
            r = subprocess.run([exe2, kind, str(unit)], capture_output=True, text=True, env=env)
            pth = os.path.join(wd, "o1", "dns.sh") if kind == "ovpn" else os.path.join(wd, "w", "dns2.sh")
            if not os.path.exists(pth):
                return None, r
            with open(pth) as f:
                return [l for l in f.read().split("\n") if l], r
        with open(os.path.join(wd, "o1", "resolv.dnsmasq"), "w") as f:
            f.write("server=/corp.example/10.64.0.1\nserver=10.64.0.1\nserver=10.64.0.2\n")
        VDU = "<1>lan>192.168.50.0/24>>OVPN1<1>one site>192.168.50.99>203.0.113.9>OVPN1"
        VDW = "<1>keep>192.168.50.9>>WAN"
        JMP = ["/usr/sbin/iptables -t nat -I PREROUTING -p udp -m udp --dport 53 -j DNSVPN6",
               "/usr/sbin/iptables -t nat -I PREROUTING -p tcp -m tcp --dport 53 -j DNSVPN6"]
        sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "2", "vpn_client1_adns": "3"}, VDU, VDW)
        ch = replay(sc or []).get("DNSVPN6", [])
        check("OpenVPN, Exclusive + VPN Director: the script creates the chain, fills it, and jumps to it last; rc runs it",
              sc is not None and sc[0] == "#!/bin/sh" and sc[1] == "/usr/sbin/iptables -t nat -N DNSVPN6" and sc[-2:] == JMP
              and "EVAL " + os.path.join(wd, "o1", "dns.sh") in r.stdout, (sc, r.stdout, r.stderr))
        check("...the chain: Policy Routing's four redirects to the first server, its two ways out, then VPN Director's WAN exclusion and subnet",
              ch == ["-s 192.168.50.30 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
                     "-s 192.168.50.31 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
                     "-s 192.168.50.64/26 " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
                     "-m mac --mac-source aa:bb:cc:dd:ee:ff " + (M % 1) + "-j DNAT --to-destination 10.64.0.1",
                     (M % 7) + "-j RETURN", (M % 11) + "-j RETURN",
                     "-s 192.168.50.9 -j RETURN", "-s 192.168.50.0/24 -j DNAT --to-destination 10.64.0.1"], ch)
        if sc:
            sp = os.path.join(td, "dns_check.sh")
            with open(sp, "w") as f:
                f.write("\n".join(sc) + "\n")
            check("...and it parses as shell", subprocess.run(["sh", "-n", sp], capture_output=True).returncode == 0)
        sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "1", "vpn_client1_adns": "3"}, VDU, VDW)
        ch = replay(sc or []).get("DNSVPN6", [])
        # 2026-12-11: the catch-all names the LAN side (every bridge); with no VPN server running it is the one line
        check("OpenVPN, Exclusive + redirect all: Policy Routing's lines sit above the catch-all redirect, which names the LAN bridges",
              len(ch) == 7 and all("--mark" in x for x in ch[:6]) and ch[6] == "-i br+ -j DNAT --to-destination 10.64.0.1", ch)
        check("...no redirect line of that chain is left without an interface, a source or a mark (port 53 from the WAN is not redirected)",
              ch and not [x for x in ch if "DNAT" in x and not re.match(r"(-i \S+ |-s \S+ |-m mac --mac-source \S+ )", x)], ch)
        RA = {"vpn_client1_rgw": "1", "vpn_client1_adns": "3"}
        DN = "-j DNAT --to-destination 10.64.0.1"
        sc, r = writer("ovpn", 1, dict(RA, vpn_serverx_start="1,2", wgs1_enable="1", wgs2_enable="0"), VDU, VDW)
        ch = replay(sc or []).get("DNSVPN6", [])
        check("redirect all with both OpenVPN servers started and WireGuard server 1 on: the bridges, tun21, tun22, wgs1 - in that order, nothing else",
              ch[6:] == ["-i br+ " + DN, "-i tun21 " + DN, "-i tun22 " + DN, "-i wgs1 " + DN], ch[6:])
        sc, r = writer("ovpn", 1, dict(RA, vpn_serverx_start="2", wgs1_enable="0", wgs2_enable="1"), VDU, VDW)
        ch = replay(sc or []).get("DNSVPN6", [])
        check("...only the started / enabled servers get a line (OpenVPN server 2, WireGuard server 2)",
              ch[6:] == ["-i br+ " + DN, "-i tun22 " + DN, "-i wgs2 " + DN], ch[6:])
        sc, r = writer("ovpn", 1, dict(RA, vpn_serverx_start="1;touch X,9,0,-1,x,2 -j ACCEPT", wgs1_enable="x", wgs2_enable=""), VDU, VDW)
        ch = replay(sc or []).get("DNSVPN6", [])
        check("...a server list with junk in it: a number outside 1..2 gives no line, and only the number of a word reaches the script",
              ch[6:] == ["-i br+ " + DN, "-i tun21 " + DN, "-i tun22 " + DN] and sc is not None
              and not [l for l in sc if ";" in l or "touch" in l or "ACCEPT" in l], sc)
        # REAPER-VPNDNS-ARGS: a VPN Director source goes into `-s <source>` of a line that root's shell runs. The old
        # test (an address parser on the part before the slash, a number parser on the part after it) stopped at the
        # first character it did not know and called the value good.
        BADSRC = ["192.0.2.1/32;touch X", "192.0.2.1 x", "192.0.2.1/24$(id)", "192.0.2.1`id`", "192.0.2.1/2|x", "192.0.2.1\\", "192.0.2.1/3a"]
        vdu = "".join("<1>bad%d>%s>>OVPN1" % (i, v) for i, v in enumerate(BADSRC)) + "<1>good>192.0.2.7/32>>OVPN1"
        vdw = "".join("<1>bad%d>%s>>WAN" % (i, v) for i, v in enumerate(BADSRC)) + "<1>keep>192.0.2.9>>WAN"
        sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "2", "vpn_client1_adns": "3"}, vdu, vdw, on="0")
        ch = replay(sc or []).get("DNSVPN6", [])
        check("OpenVPN, VPN Director: a source with anything but digits, dots and a slash gives no line (redirect or exclusion); the good ones keep theirs",
              ch == ["-s 192.0.2.9 -j RETURN", "-s 192.0.2.7/32 -j DNAT --to-destination 10.64.0.1"] and sc is not None
              and not [l for l in sc if re.search(r"[;$`|\\\\]|touch| x$", l)], sc)
        sc, r = writer("wg", 2, {"wgc2_enable": "1", "wgc2_dns": "10.9.0.1"},
                       "".join("<1>bad%d>%s>>WGC2" % (i, v) for i, v in enumerate(BADSRC)) + "<1>good>192.0.2.7>>WGC2", vdw, on="0")
        ch = replay(sc or []).get("DNSVPN2", [])
        check("WireGuard, VPN Director: the same for its sources",
              ch == ["-s 192.0.2.9 -j RETURN", "-s 192.0.2.7 -j DNAT --to-destination 10.9.0.1"] and sc is not None
              and not [l for l in sc if re.search(r"[;$`|\\\\]|touch| x$", l)], sc)
        # a WireGuard client's DNS list is comma separated; each word went into `--to-destination <word>` as stored
        sc, r = writer("wg", 2, {"wgc2_enable": "1", "wgc2_dns": "192.0.2.53;touch X,$(id),2001:db8::53,10.9.0.2/32"},
                       "<1>w>192.168.50.60>>WGC2", VDW)
        ch = replay(sc or []).get("DNSVPN2", [])
        check("WireGuard DNS words that are not an IPv4 address give no line (a command, an IPv6 address); the good word keeps its line, for VPN Director and Policy Routing",
              sc is not None and [x for x in ch if x.startswith("-s 192.168.50.60 ")] == ["-s 192.168.50.60 -j DNAT --to-destination 10.9.0.2"]
              and not [l for l in sc if re.search(r"[;$`|]|touch|2001:db8", l)]
              and ("-s 192.168.50.41 " + (M % 7) + "-j DNAT --to-destination 10.9.0.2") in ch, (sc, r.stderr[-300:]))
        sc, r = writer("wg", 2, {"wgc2_enable": "1", "wgc2_dns": "192.0.2.54 x,10.9.0.2"}, "<1>w>192.168.50.60>>WGC2", VDW)
        ch = replay(sc or []).get("DNSVPN2", [])
        check("a WireGuard DNS word with a blank and a second word in it reaches no line of the script",
              sc is not None and [x for x in ch if x.startswith("-s 192.168.50.60 ")] == ["-s 192.168.50.60 -j DNAT --to-destination 10.9.0.2"]
              and not [l for l in sc if "192.0.2.54" in l or l.endswith(" x")], (sc, r.stderr[-300:]))
        for adns, what in (("2", "Strict"), ("1", "Relaxed")):
            sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "2", "vpn_client1_adns": adns}, VDU, VDW)
            check("OpenVPN in %s mode: no Policy Routing line is written" % what, sc is not None and not any("--mark" in l for l in sc), sc)
        sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "0", "vpn_client1_adns": "3"}, VDU, VDW)
        check("OpenVPN with no default route in its table (Redirect = No): no Policy Routing line is written",
              sc is not None and not any("--mark" in l for l in sc), sc)
        sc, r = writer("ovpn", 1, {"vpn_client1_rgw": "2", "vpn_client1_adns": "3"}, VDU, VDW, on="0")
        ch = replay(sc or []).get("DNSVPN6", [])
        check("Policy Routing off: the script is VPN Director's alone, as before",
              ch == ["-s 192.168.50.9 -j RETURN", "-s 192.168.50.0/24 -j DNAT --to-destination 10.64.0.1"], ch)
        sc, r = writer("wg", 2, {"wgc2_enable": "1", "wgc2_dns": "10.9.0.1/32,10.9.0.2"}, "<1>w>192.168.50.60>>WGC2", VDW)
        ch = replay(sc or []).get("DNSVPN2", [])
        check("WireGuard client 2: Policy Routing's redirect to the first server and its ways out, above VPN Director's lines",
              sc is not None and ch[:3] == ["-s 192.168.50.41 " + (M % 7) + "-j DNAT --to-destination 10.9.0.1", (M % 1) + "-j RETURN", (M % 11) + "-j RETURN"]
              and ch[3] == "-s 192.168.50.9 -j RETURN" and ch[4] == "-s 192.168.50.60 -j DNAT --to-destination 10.9.0.1"
              and sc[-1].endswith("--dport 53 -j DNSVPN2"), (ch, r.stderr))
        sc, r = writer("wg", 2, {"wgc2_enable": "1", "wgc2_dns": ""}, "<1>w>192.168.50.60>>WGC2", VDW)
        ch = replay(sc or []).get("DNSVPN2", [])
        check("WireGuard client with no DNS server: no redirect, only the ways out and VPN Director's exclusion",
              ch == [(M % 1) + "-j RETURN", (M % 11) + "-j RETURN", "-s 192.168.50.9 -j RETURN"], ch)
        sc, r = writer("wg", 2, {"wgc2_enable": "0", "wgc2_dns": "10.9.0.1"}, "<1>w>192.168.50.60>>WGC2", VDW)
        check("WireGuard client switched off: no script at all", sc is None, sc)
    finally:
        shutil.rmtree(wd, ignore_errors=True)

    # ------------------------------------------------------------------ the call sites
    a = nocomment(amv)
    ov = extract(a, "void ovpn_set_exclusive_dns(int unit)", "amvpn_routing.c")
    wg = extract(a, "void wgc_set_exclusive_dns(int unit)", "amvpn_routing.c")
    JUMP = "-I PREROUTING -p udp -m udp --dport 53 -j DNSVPN%d"
    i_c, i_j = ov.find("reaper_pbr_dns_lines(fp_dns, unit + WG_CLIENT_MAX, iface_match, first);"), ov.find(JUMP)
    check("OpenVPN: the Policy Routing lines are written once, before the port-53 jumps (the chain is complete when it goes live)",
          0 < i_c < i_j and ov.count("reaper_pbr_dns_lines(") == 1, (i_c, i_j))
    i_x = ov.rfind('nvram_pf_get_int(prefix, "adns") == OVPN_DNSMODE_EXCLUSIVE', 0, i_c if i_c > 0 else 0)
    check("...only for a client in Exclusive mode that carries a default route (redirect all, or VPN Director)",
          0 < i_x and "OVPN_RGW_ALL" in ov[i_x:i_c] and "OVPN_RGW_POLICY" in ov[i_x:i_c]
          and ov[i_x:i_c].count("{") - ov[i_x:i_c].count("}") == 1,	# the call sits inside that if's own block
          ov[i_x:i_c] if i_x > 0 else "")
    check("...after VPN Director's own lines (its WAN exclusions are inserted at the top; ours go above them)",
          0 < ov.find("-I DNSVPN%d -s %s -j RETURN") < i_c)
    i_c, i_j = wg.find("reaper_pbr_dns_lines(fp_dns, unit, iface_match, first);"), wg.find(JUMP)
    check("WireGuard: the Policy Routing lines are written once, after VPN Director's and before the port-53 jumps",
          0 < wg.find("-I DNSVPN%d -s %s -j RETURN") < i_c < i_j and wg.count("reaper_pbr_dns_lines(") == 1, (i_c, i_j))
    hl = extract(a, "static void reaper_pbr_dns_lines(", "amvpn_routing.c")
    check("the lines read the list the engine itself reads (staged change first) and the engine's switch",
          "reaper_pbr_rl_get()" in hl and 'nvram_match("reaper_pbr_enable", "1")' in hl)

    b = nocomment(pbr)
    reb = extract(b, "static void ppbr_dns_rebuild(void)", "reaper_pbr.c")
    check("the rebuild touches only chains that exist, clears before it sets, and puts the jumps back in order",
          reb.count("if (!f_exists(p)) continue;") == 2
          and reb.find("amvpn_clear_exclusive_dns(i, VPNDIR_PROTO_OPENVPN);") < reb.find("ovpn_set_exclusive_dns(i);")
          and reb.find("amvpn_clear_exclusive_dns(i, VPNDIR_PROTO_WIREGUARD);") < reb.find("wgc_set_exclusive_dns(i);")
          and reb.find("ovpn_set_exclusive_dns(i);") < reb.find("if (n) amvpn_update_exclusive_dns_rules();"), reb)
    ref = extract(b, "void reaper_pbr_dns_refresh(void)", "reaper_pbr.c")
    check("reaper_pbr_dns_refresh() rebuilds under the VPN routing lock",
          ref.find("file_lock(VPNROUTING_LOCK)") < ref.find("ppbr_dns_rebuild();") < ref.find("file_unlock(lock);") and ref.find("file_lock(VPNROUTING_LOCK)") > 0)
    rr = extract(b, "static void ppbr_rollback_run(int locked)", "reaper_pbr.c")
    check("rc runs the recovery script with PBR_RC set, then rebuilds - without taking a lock its caller holds",
          'system("PBR_RC=1 sh " PPBR_ROLLBACK' in rr and rr.find("system(") < rr.find("if (locked) ppbr_dns_rebuild();") < rr.find("else reaper_pbr_dns_refresh();"))
    check("no rc-side run of the recovery script is left without the rebuild",
          'system("sh " PPBR_ROLLBACK' not in b and b.count("ppbr_rollback_run(0);") == 4 and b.count("ppbr_rollback_run(1);") == 1,
          (b.count("ppbr_rollback_run(0);"), b.count("ppbr_rollback_run(1);")))
    regen = extract(b, "void reaper_pbr_regen(void)", "reaper_pbr.c")
    check("the one run that already holds the VPN routing lock is the one in reaper_pbr_regen()",
          regen.count("ppbr_rollback_run(1);") == 1 and "ppbr_rollback_run(0);" not in regen)
    s = nocomment(svc)
    i_l = s.find('strncmp(script, "vpnrouting" ,10) == 0')
    blk = s[i_l:s.find("file_unlock(lock);", i_l)] if i_l > 0 else ""
    check("...and reaper_pbr_regen() is called with that lock held, in the vpnrouting restart only",
          "file_lock(VPNROUTING_LOCK)" in blk and "reaper_pbr_regen();" in blk and s.count("reaper_pbr_regen();") == 1 and b.count("reaper_pbr_regen();") == 0)
    ap = extract(b, "void reaper_pbr_apply(void)", "reaper_pbr.c")
    i_r, i_d = ap.find("reaper_pbr_dns_refresh();"), ap.find('fopen(PPBR_DEADLINE, "w")')
    check("an apply rebuilds the DNS chains once the candidate is live, before the deadline is stamped",
          0 < ap.find("rc = ppbr_run(PPBR_CAND, c.enable);") < i_r < i_d and ap.count("reaper_pbr_dns_refresh();") == 1, (i_r, i_d))
    gr = extract(pbr, "static int ppbr_gen_rollback(void)", "reaper_pbr.c")
    KICK = r'''"[ -n \"$PBR_RC\" ] || service start_reaper_pbr_dns >/dev/null 2>&1\n"'''
    check("the recovery script asks rc for the rebuild when cron runs it (its last line, after the result is logged)",
          KICK in gr and gr.find("reverted to the last confirmed routing rules") < gr.find(KICK) and gr.find(KICK) > gr.rfind('"fi\\n"'))
    check("...and never takes the early way out with it (nothing to revert = nothing to rebuild)",
          gr.find("revert skipped'; exit 0; }") < gr.find(KICK) and gr.find("revert skipped'; exit 0; }") > 0)
    i_h = s.find('strcmp(script, "reaper_pbr_dns") == 0')
    check("rc answers start_reaper_pbr_dns with the rebuild",
          i_h > 0 and "if(action & RC_SERVICE_START) { reaper_pbr_dns_refresh(); rednsd_refresh(); }" in s[i_h:i_h + 160], s[i_h:i_h + 160] if i_h > 0 else "")
    check("a restart of the engine rebuilds them as well",
          "if(action & RC_SERVICE_START) { start_reaper_pbr(); reaper_pbr_dns_refresh(); rednsd_refresh(); }" in s)
    check("rc.h declares reaper_pbr_dns_refresh()", re.search(r"^extern void reaper_pbr_dns_refresh\(void\);", rch, re.M) is not None)
finally:
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
sys.exit(0)
