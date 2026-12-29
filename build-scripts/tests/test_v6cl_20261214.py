#!/usr/bin/env python3
"""The IPv6 client list is built in one pass, in memory; names come from the device's own network (2026-12-14).

WHY THIS EXISTS. Review 2026-12-13 (finding C5): the Wireless Log, the IPv6 page and the DHCP leases page all show
a device's IPv6 addresses from one list in httpd. The stock code wrote one row per address to a file in /tmp and
then read that file again from its first line for every row it compared (8 KB cleared per line read); the Wireless
Log asked for it once per radio on every poll, and httpd serves one request at a time. The name came from the main
network's lease file only, matched by MAC alone, so a device on a network with its own subnet had none.
REAPER-V6CL replaces it with httpd/reaper_v6cl.c: one neighbour dump, one sort by (bridge, MAC), rows kept in
memory for two seconds; a row is one MAC on one bridge and takes its name from the lease given on that bridge's own
network (the rule rc/rv6names.c already has). No file, no fork, no signal. The Wireless Log's merged lease text is
read in process too (stock: `cp` and one `cat` per network, per radio, per poll).

WHAT IT CHECKS. (1) Source: the stock helpers and both /tmp files are gone from httpd, the three consumers ask the
new module, the leases page asks for the client array alone, the new file starts no process and writes no file.
(2) The grouping core, compiled on the host from the router's own file (RV6CL_HOST_TEST) and run on tables this
test writes: grouping independent of input order, the address filter, one MAC on two bridges, names by network,
every bound, whole addresses only in a short buffer, and 150 random tables against a Python model and against a
Python copy of the stock grouping. (3) Cost: 1024 neighbours grouped in well under 50 ms.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import ipaddress, json, os, random, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "reaper_v6cl.c")):
    print("SKIP: no router tree with httpd/reaper_v6cl.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="latin1").read()
def body(txt, head):
    a = txt.find(head)
    b = txt.find("\n}\n", a)
    return txt[a:b] if 0 <= a < b else ""

# ---------------------------------------------------------------------------------------------- 1. source
web = rd("httpd", "web.c")
da = rd("httpd", "data_arrays.c")
am = rd("httpd", "sysdeps", "web-broadcom-am.c")
hh = rd("httpd", "httpd.h")
cl = rd("httpd", "reaper_v6cl.c")
ch = rd("httpd", "reaper_v6cl.h")
mk = rd("httpd", "Makefile")
pg = rd("www", "Reaper_Leases.asp")

gone = ["compare_back(", "check_mac_previous(", "find_hostname_by_mac(", "get_ipv6_client_info", "get_ipv6_client_list",
        "IPV6_CLIENT_LIST", "IPV6_CLIENT_INFO", "IPV6_BUFSIZE", "/tmp/ipv6_client"]
note = web[web.find("/* reaper 2026-12-14 REAPER-V6CL (review 2026-12-13, C5)"):]
note = note[:note.find("*/") + 2]
check("web.c: the note that says where the list went", "httpd/reaper_v6cl.c" in note)
left = [g for g in gone if g in web.replace(note, "")]
check("web.c: the stock helpers and their files are gone", not left, left)
check("web.c: no init_file() / save_file() left (they crashed on a file /tmp could not open)",
      not re.search(r"\b(init_file|save_file)\s*\(", web))
for nm, txt in (("data_arrays.c", da), ("web-broadcom-am.c", am), ("httpd.h", hh), ("reaper_v6cl.c", cl)):
    left = [g for g in gone if g in txt]
    check("%s: none of the stock list's names left" % nm, not left, left)
check("Makefile: the new object is linked into httpd", re.search(r"^OBJS \+= reaper_v6cl\.o\b", mk, re.M) is not None)

cr = body(da, "static int rv6cl_client_rows(webs_t wp, int net)\n{")   # 2026-12-20 (B-B1): the leases page's rows carry their network
check("IPv6 array: rows from the list in memory, with names", "rv6cl_rows(&rows, 1)" in cr)
check("IPv6 array: MAC of the one shape only, addresses joined as before",
      'if (!rv6cl_mac_ok(rows[i].mac) || !rv6cl_addrs(&rows[i], addrs, sizeof(addrs), ", "))\n\t\t\tcontinue;' in cr)
check("IPv6 array: the name is escaped for the inline script", "lease_js_escape(host_esc, sizeof(host_esc), host);" in cr)
check("IPv6 array: no name = the stock word the pages read as empty", '"<unknown>"' in cr)
ej = body(da, "ej_lan_ipv6_network_array(int eid, webs_t wp, int argc, char_t **argv)\n{")
check("IPv6 array: \"clients\" writes the client array alone and returns before the settings array",
      'if (ejArgs(argc, argv, "%s", &mode) >= 1 && mode && !strcmp(mode, "clients")) {' in ej
      and 0 < ej.find('!strcmp(mode, "clients")') < ej.find("var ipv6cfgarray"))
check("IPv6 array: IPv6 off = an empty client array in both forms", ej.count("if (on)") == 1 and "if (!on) {" in ej)
check("IPv6 array: no signal to dnsmasq and no sleep any more", "SIGUSR2" not in ej and "usleep" not in ej and "SIGUSR2" not in cr)
check("Leases page: asks for the client array alone",
      'var ipv6clientarray = [[]];\n<% get_ipv6net_array("clients"); %>' in pg and "<% get_ipv6net_array(); %>" not in pg)

# ---- 2026-12-20 (review B-B1, REAPER-LEASE-V6NET): the leases page joins IPv6 addresses on network AND MAC
check("B-B1: the leases page's rows carry the VLAN number of the row's bridge (-1 = no enabled network owns it); the other readers keep three fields",
      'ret += websWrite(wp, "[\\"%s\\", \\"%s\\", \\"%s\\", \\"%d\\"],", host_esc, rows[i].mac, addrs, k < nnets ? nets[k].vlan : -1);' in cr
      and 'ret += websWrite(wp, "[\\"%s\\", \\"%s\\", \\"%s\\"],", host_esc, rows[i].mac, addrs);' in cr
      and "for (k = 0; k < nnets && strcmp(nets[k].br, rows[i].br); k++)" in cr
      and ej.count("rv6cl_client_rows(wp, 1);") == 1 and ej.count("rv6cl_client_rows(wp, 0);") == 1
      and ej.find("rv6cl_client_rows(wp, 1);") < ej.find("var ipv6cfgarray"))
bn = body(da, "static int rv6cl_brnets(struct rlease_net *nets, int max)\n{")
check("B-B1: a bridge's number is the one the lease rows use (0 = the main network, else the network's VLAN)",
      "nets[n++].vlan = i ? pmtl[i].vid : 0;" in bn and "if (!pmtl[i].enable || !pmtl[i].nw_t.br_ifname[0])" in bn
      and "int vlan = i ? pmtl[i].vid : 0;" in da)
a, b = pg.find("var V6 = {};"), pg.find("function v6lines(")
check("B-B1: the page's join is found", 0 < a < b and "ip6: V6[v6key(multi ? r[4] : '0', r[1])] || ''};" in pg)
NODE = shutil.which("node")
if 0 < a < b and NODE:
    js = ('var ipv6clientarray = [["pc", "AA:BB:CC:00:00:01", "2001:db8:1::10", "0"], ["x", "aa:bb:cc:00:00:01", "2001:db8:52::666", "52"],'
          ' ["iot", "aa:bb:cc:00:00:02", "2001:db8:52::20", "52"], ["old", "aa:bb:cc:00:00:03", "2001:db8:1::30"],'
          ' ["stray", "aa:bb:cc:00:00:04", "2001:db8:9::40", "-1"], []];\n' + pg[a:b] +
          'console.log(JSON.stringify([V6[v6key("0", "aa:bb:cc:00:00:01")], V6[v6key("", "AA:BB:CC:00:00:01")], V6[v6key("52", "aa:bb:cc:00:00:01")],'
          ' V6[v6key("52", "aa:bb:cc:00:00:02")], V6[v6key("0", "aa:bb:cc:00:00:02")], V6[v6key("0", "aa:bb:cc:00:00:03")], V6[v6key("-1", "aa:bb:cc:00:00:04")],'
          ' V6[v6key("0", "aa:bb:cc:00:00:04")], Object.keys(V6).length]));\n')
    r = subprocess.run([NODE, "-e", js], capture_output=True, text=True)
    want = ["2001:db8:1::10", "2001:db8:1::10", "2001:db8:52::666", "2001:db8:52::20", None, None, None, None, 3]
    try: got = json.loads(r.stdout)
    except ValueError: got = r.stderr[:300]
    check("B-B1: the same MAC on a second network does not replace the main network's addresses; a row without a network, or on no network, joins nothing",
          got == want, got)
elif not NODE:
    print("note: no node - the page's join was not run")

check("Wireless Log: addresses per station from the list in memory",
      "if (v6on && rv6cl_addrs_of_mac(ea, ipentry_ipv6, sizeof(ipentry_ipv6)) > 0) {" in am)
check("Wireless Log: the IPv6 field is decided for every station (no value carried over from the last one)",
      am.find("foundipv6 = 0;\n#ifdef RTCONFIG_IPV6\n\t\t\t\tif (v6on &&") > 0)
check("Wireless Log: lease text read in process", "leaselist = rv6cl_lease_text();" in am)
check("Wireless Log: no cp / cat fork and no merged file in /tmp",
      "MERGED_LEASE_FILE \"" not in am and 'eval("cp"' not in am and "cat %s >> %s" not in am and "dnsmasq-merged" not in am)

half = cl.find("#ifndef RV6CL_HOST_TEST")
check("module: a pure half the host can compile", half > 0 and "<shared.h>" not in cl[:half] and "nvram" not in cl[:half])
check("module: starts no process", not re.search(r"\b(system|popen|eval|doSystem|fork|execv\w*|killall|kill)\s*\(", cl))
check("module: writes no file", not re.search(r'fopen\([^)]*"[wa]\+?"\)', cl) and "unlink(" not in cl)
check("module: one neighbour dump per build, shared for two seconds",
      cl.count("reaper_nd_load(") == 1 and "if (!v6cl_at || up < v6cl_at || up - v6cl_at >= 2) {" in cl)
check("module: names only when asked for (the Wireless Log does not pay for them)",
      "if (names && !v6cl_named)\n\t\tv6cl_name_rows();" in cl and "rv6cl_rows(NULL, 0);" in body(cl, "int rv6cl_addrs_of_mac("))
rl = body(cl, "static int v6cl_read_leases(struct rv6cl_lease *ls, int max)\n{")
check("module: every lease file, by the one rule for which files are lease files",
      'strncmp(e->d_name, "dnsmasq", 7) != 0 || !reaper_leases_name_ok(e->d_name)' in rl)
check("module: a lease file that belongs to no network names nobody", "if (!fbr[0])\n\t\t\t\tcontinue;" in rl)
check("module: IPv4 lease lines with a well-formed MAC only",
      "inet_pton(AF_INET, ip, &a4) != 1 || !rv6cl_mac_ok(mac)" in rl)
check("module: the Hostname rule on every row", "rdn_client_host(v6cl_row[i].mac, v6cl_row[i].host, h, sizeof(h));" in cl)
lt = body(cl, "char *rv6cl_lease_text(void)\n{")
check("module: lease text = the main file, then each network with its own DHCP server (stock's selection)",
      '"/dnsmasq.leases"' in lt and "if (!pmtl[i].enable || !pmtl[i].nw_t.dhcp_enable)\n\t\t\t\t\tcontinue;" in lt
      and "for (i = 1; i < sz; i++)" in lt)
m = {k: int(v) for k, v in re.findall(r"#define (RV6CL_[A-Z_]+_MAX)\s+(\d+)", ch)}
check("bounds declared", m.get("RV6CL_ND_MAX") == 1024 and m.get("RV6CL_ROW_MAX") == 512 and m.get("RV6CL_ADDR_MAX") == 16
      and m.get("RV6CL_LEASE_MAX") == 512, m)

# ---------------------------------------------------------------------------------------------- 2. the core
CC = shutil.which("gcc") or shutil.which("cc")
HARNESS = r"""
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <arpa/inet.h>
#include "reaper_v6cl.h"
#define TN 4096
static struct reaper_nd nd[TN];
static int order[TN];
static struct rv6cl_row rows[RV6CL_ROW_MAX];
static struct rv6cl_lease ls[RV6CL_LEASE_MAX];
static void cp(char *d, size_t n, const char *s) { snprintf(d, n, "%s", strcmp(s, "-") ? s : ""); }
int main(int argc, char **argv)
{
	char line[512], t[8], a[64], b[64], c[128], out[RV6CL_ADDRS_LEN + 64];
	int n = 0, nl = 0, nr, i, joinlen = argc > 2 && !strcmp(argv[1], "join") ? atoi(argv[2]) : (int)sizeof(out);
	while (fgets(line, sizeof(line), stdin)) {
		if (sscanf(line, "%7s %63s %63s %127s", t, a, b, c) != 4)
			continue;
		if (t[0] == 'N' && n < TN) {
			memset(&nd[n], 0, sizeof(nd[n]));
			cp(nd[n].br, sizeof(nd[n].br), a); cp(nd[n].mac, sizeof(nd[n].mac), b);
			if (inet_pton(AF_INET6, c, nd[n].ip) == 1) n++;
		} else if (t[0] == 'L' && nl < RV6CL_LEASE_MAX) {
			cp(ls[nl].br, sizeof(ls[nl].br), a); cp(ls[nl].mac, sizeof(ls[nl].mac), b); cp(ls[nl].host, sizeof(ls[nl].host), c);
			nl++;
		}
	}
	if (argc > 1 && !strcmp(argv[1], "time")) {
		clock_t t0 = clock();
		for (i = 0; i < 200; i++) { nr = rv6cl_build(nd, n, rows, RV6CL_ROW_MAX, order); rv6cl_names(rows, nr, ls, nl); }
		printf("%d %.3f\n", nr, (double)(clock() - t0) * 1000.0 / CLOCKS_PER_SEC / 200.0);
		return 0;
	}
	nr = rv6cl_build(nd, n, rows, RV6CL_ROW_MAX, order);
	rv6cl_names(rows, nr, ls, nl);
	for (i = 0; i < nr; i++) {
		int w;
		strcpy(out, "seed");
		w = rv6cl_join(nd, order, &rows[i], out, (size_t)joinlen, ",", 0);
		printf("%s|%s|%s|%d|%d|%d|%s\n", rows[i].br[0] ? rows[i].br : "-", rows[i].mac, rows[i].host[0] ? rows[i].host : "-",
		       rows[i].count, rows[i].more, w, out);
	}
	return 0;
}
"""
ADDR_MAX, ROW_MAX = 16, 512
def addr(n, prefix=0x20010db8):
    return str(ipaddress.IPv6Address((prefix << 96) | n))
def g(first, tail=1):     # an address whose first 16 bits are `first`, built from numbers
    return str(ipaddress.IPv6Address((first << 112) | tail))
def mac(n):
    return "aa:bb:cc:%02x:%02x:%02x" % ((n >> 16) & 255, (n >> 8) & 255, n & 255)
def mac_ok(s):
    return re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", s) is not None

def model(nds, leases):
    """the expected rows: (br, mac, host, count, more, 'a,b,c')"""
    kept = set()
    for br, m_, ip in nds:
        p = ipaddress.IPv6Address(ip).packed
        if (p[0] & 0xE0) == 0x20 and mac_ok(m_):
            kept.add((br, m_.lower(), p))
    rows, cur = [], None
    for br, m_, p in sorted(kept):
        if cur and cur[0] == br and cur[1] == m_:
            cur[2].append(p)
        else:
            cur = [br, m_, [p]]; rows.append(cur)
    out = []
    for br, m_, ps in rows[:ROW_MAX]:
        host = "-"
        for lbr, lm, lh in leases:
            if lbr and lbr != "-" and lh and lh != "-" and lbr == br and lm.lower() == m_:
                host = lh; break
        shown = ps[:ADDR_MAX]
        out.append((br or "-", m_, host, len(shown), len(ps) - len(shown),
                    ",".join(str(ipaddress.IPv6Address(p)) for p in shown)))
    return out

def stock(nds):
    """the stock grouping, as web.c had it: rows in file order, every later row with the same MAC joined"""
    info = [(m_, ip) for br, m_, ip in nds if (ipaddress.IPv6Address(ip).packed[0] & 0xE0) == 0x20]
    res, seen = {}, []
    for i, (m_, ip) in enumerate(info):
        if m_ in seen:
            continue
        seen.append(m_)
        res[m_] = [ip] + [ip2 for m2, ip2 in info[i + 1:] if m2 == m_]
    return res

tmp = tempfile.mkdtemp()
exe = os.path.join(tmp, "t")
def run(nds, leases=(), args=()):
    txt = "".join("N %s %s %s\n" % (br or "-", m_ or "-", ip) for br, m_, ip in nds)
    txt += "".join("L %s %s %s\n" % (br or "-", m_, h or "-") for br, m_, h in leases)
    r = subprocess.run([exe] + list(args), input=txt, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return "RUN ERROR " + r.stderr[-300:]
    return r.stdout
def rows_of(out):
    res = []
    for ln in out.splitlines():
        f = ln.split("|")
        res.append((f[0], f[1].lower(), f[2], int(f[3]), int(f[4]), f[6]))
    return res

try:
    if not CC:
        print("skip (no C compiler): the grouping core")
    else:
        open(os.path.join(tmp, "t.c"), "w", encoding="ascii").write(HARNESS)
        r = subprocess.run([CC, "-std=gnu99", "-O2", "-Wall", "-Wextra", "-Werror", "-Darm=1", "-DRV6CL_HOST_TEST",
                            "-I", os.path.join(SRC, "httpd"), "-I", os.path.join(SRC, "shared"), "-o", exe,
                            os.path.join(tmp, "t.c"), os.path.join(SRC, "httpd", "reaper_v6cl.c")],
                           capture_output=True, text=True)
        check("core: the router's own file compiles on the host with -Wall -Wextra -Werror", r.returncode == 0, r.stderr[-600:])
    if CC and os.path.isfile(exe):
        A, B, C = mac(1), mac(2), mac(3)
        nds = [("br0", A, addr(0x10)), ("br0", B, addr(0x20)), ("br0", A, addr(0x11)), ("br52", C, addr(0x30, 0x20010db9)),
               ("br0", A, g(0xfe80, 0x10)), ("br0", B, g(0xfd00, 0x20)), ("br0", B, g(0xff02, 1)), ("br0", C, "::1"),
               ("br0", C, "::ffff:192.0.2.1"), ("br0", C, g(0x4000, 5)), ("br0", C, g(0x1fff, 5))]
        exp = model(nds, [])
        got = rows_of(run(nds))
        check("core: addresses grouped per device", got == exp and len(got) == 3, (got, exp))
        check("core: link-local, ULA, multicast, loopback, v4-mapped and anything outside 2000::/3 are not listed",
              all(not re.search(r"fe80|fd00|ff02|::1$|::ffff|4000:|1fff:", r_[5]) for r_ in got), got)
        sh = list(nds); random.Random(7).shuffle(sh)
        check("core: the result does not depend on the order of the neighbour table", rows_of(run(sh)) == got)
        check("core: one address seen twice is one address", rows_of(run(nds + nds)) == got)
        check("core: MAC compared without regard to case (one row)",
              len(rows_of(run([("br0", A, addr(1)), ("br0", A.upper(), addr(2))]))) == 1)
        bad = [("br0", "zz:bb:cc:00:00:01", addr(1)), ("br0", "", addr(2)), ("br0", "aa:bb:cc:00:00", addr(3)),
               ("br0", "aa-bb-cc-00-00-01", addr(4)), ("br0", A, addr(5))]
        check("core: a neighbour without a well-formed MAC is not listed", rows_of(run(bad)) == model(bad, []) and len(model(bad, [])) == 1)

        two = [("br0", A, addr(1)), ("br52", A, addr(2, 0x20010db9)), ("br0", B, addr(3))]
        got = rows_of(run(two, [("br0", A, "main-pc"), ("br0", B, "desk")]))
        check("core: one MAC on two bridges is two rows", [(r_[0], r_[1]) for r_ in got] == [("br0", A), ("br0", B), ("br52", A)], got)
        check("core: the lease on the main network names the main row only (not the same MAC on a guest bridge)",
              [r_[2] for r_ in got] == ["main-pc", "desk", "-"], got)
        got = rows_of(run(two, [("br0", A, "main-pc"), ("br52", A, "guest-phone")]))
        check("core: each row takes the name its own network's DHCP server holds", [r_[2] for r_ in got] == ["main-pc", "-", "guest-phone"], got)
        got = rows_of(run(two, [("", A, "nobody"), ("br0", A, "")]))
        check("core: a lease from no known network, or with no name, names nobody", [r_[2] for r_ in got] == ["-", "-", "-"], got)

        many = [("br0", A, addr(i + 1)) for i in range(20)] + [("br0", B, addr(0x100))]
        got = rows_of(run(many))
        check("core: %d addresses per row at most, the rest counted" % ADDR_MAX,
              got == model(many, []) and got[0][3] == ADDR_MAX and got[0][4] == 4 and got[1][3] == 1, got[:2])
        out = run(many, args=["join", "40"])
        f = out.splitlines()[0].split("|")
        check("core: a short buffer gets whole addresses only (never a cut one), and is terminated",
              f[5] == "3" and f[6] == ",".join(addr(i + 1) for i in range(3)) and len(f[6]) < 40, f)
        out = run(many, args=["join", "5"])
        check("core: a buffer too short for one address stays empty (no leftover text)", out.splitlines()[0].split("|")[5:] == ["0", ""], out[:200])
        crowd = [("br0", mac(i), addr(i + 1)) for i in range(600)]
        got = rows_of(run(crowd))
        check("core: %d rows at most; the same ones whatever the input order" % ROW_MAX,
              len(got) == ROW_MAX and got == model(crowd, []) and rows_of(run(list(reversed(crowd)))) == got, len(got))
        check("core: an empty table is no rows", run([]) == "")

        rnd = random.Random(20261214)
        badm, bado = [], []
        for trial in range(150):
            nbr = rnd.choice([1, 1, 2, 4])
            brs = ["br0", "br52", "br53", "br54"][:nbr]
            ndev = rnd.randint(1, 60)
            nds, leases = [], []
            for d in range(ndev):
                for _ in range(rnd.randint(0, 5)):
                    kind = rnd.random()
                    ip = g(0xfe80, rnd.randint(1, 1 << 60)) if kind < 0.25 else g(0xfd00, rnd.randint(1, 1 << 60)) if kind < 0.3 \
                        else addr(rnd.randint(1, 1 << 64), rnd.choice([0x20010db8, 0x20010db9]))
                    nds.append((rnd.choice(brs), mac(d), ip))
                if rnd.random() < 0.7:
                    leases.append((rnd.choice(brs + [""]), mac(d), rnd.choice(["pc%d" % d, "", "host-%d" % d])))
            rnd.shuffle(nds)
            got = rows_of(run(nds, leases))
            if got != model(nds, leases):
                badm.append((trial, got[:2], model(nds, leases)[:2]))
            if nbr == 1:
                old = {k: sorted(ipaddress.IPv6Address(x).packed for x in set(v)) for k, v in stock(nds).items()}
                new = {r_[1]: sorted(ipaddress.IPv6Address(x).packed for x in r_[5].split(",")) for r_ in got}
                if old != new:
                    bado.append(trial)
        check("core: 150 random tables match the model row for row (grouping, order, names)", not badm, badm[:1])
        check("core: on one bridge, every device has exactly the addresses the stock grouping gave it", not bado, bado[:5])

        # ------------------------------------------------------------------------------------------ 3. cost
        big = [("br%d" % (d % 4), mac(d), addr(d * 8 + k + 1)) for d in range(342) for k in range(3)][:1024]
        out = run(big, [("br%d" % (d % 4), mac(d), "host-%d" % d) for d in range(342)], args=["time"])
        try:
            nr, ms = out.split(); nr = int(nr); ms = float(ms)
        except ValueError:
            nr, ms = -1, 1e9
        print("     (1024 neighbours, 342 devices, 342 leases: %.3f ms per build on this host)" % ms)
        check("cost: 1024 neighbours grouped and named in under 50 ms", nr == 342 and ms < 50.0, out)
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
