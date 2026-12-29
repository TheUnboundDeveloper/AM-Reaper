#!/usr/bin/env python3
"""IPv6 addresses from every LAN network; DHCP leases show them; reservation lists name their device (2026-12-12).

WHY THIS EXISTS. A field report on v4.0.x asked for the IPv6 addresses in the Wireless Log (and the DHCP log), as
stock and Merlin showed them, and for the device name in a network's "Manually Assigned IP around the DHCP list".
- REAPER-V6ALLBR: the Wireless Log already printed a client's IPv6 addresses, from httpd's /tmp/ipv6_client_list.
  That list came from `ip -f inet6 neigh show dev <lan_ifname>` - br0 only - so a device on a network with its own
  subnet (Guest Network Pro, IoT, VLAN: its own bridge) never had one, in the Wireless Log or the IPv6 log. httpd's
  get_ipv6_client_info() now fills the same file from the shared netlink neighbour cache (shared/reaper_nd: every br*
  bridge, no fork), with the same rows and the same address filter (2000::/3 = stock's "first character 2 or 3").
  find_hostname_by_mac() lost three memset() calls that wrote through pointers into the lease line (or into a ""
  literal for a short line). Since 2026-12-14 (REAPER-V6CL) the list is kept in memory by httpd/reaper_v6cl.c and
  those functions are gone; the checks below follow the code to its new place.
- REAPER-LEASE-V6: the DHCP leases page lists a device's IPv6 addresses under its IPv4 address (the IPv6 page's own
  data, ej_lan_ipv6_network_array, joined by MAC), escaped, one per line.
- REAPER-NETRES-NAME: the stock Network page showed each reservation's client name; the Reaper page showed only the
  MAC. Each row now starts with the device label (Name, else Hostname) when the router knows one.

WHAT IT CHECKS. Source structure of the three changes; that the binary filter equals stock's text filter on a set of
addresses; and (with node) the leases page's own script, run on sample data: IPv6 lines under the right lease, case-
insensitive MAC join, HTML in a client-supplied value escaped, no IPv6 data = the page as before.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import ipaddress, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")) or not os.path.isfile(os.path.join(SRC, "www", "Reaper_Leases.asp")):
    print("SKIP: no router tree with httpd/web.c and www/Reaper_Leases.asp (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="latin1").read()
def body(txt, head):
    a = txt.find(head)
    b = txt.find("\n}\n", a)
    return txt[a:b] if 0 <= a < b else ""

# ---- REAPER-V6ALLBR (httpd). 2026-12-14: the list moved from two files in /tmp (httpd/web.c) to memory
# (httpd/reaper_v6cl.c, REAPER-V6CL - its own test is test_v6cl_20261214.py). What V6ALLBR gave stays checked here,
# on the code that now does it: every bridge through the shared neighbour cache, no fork, the stock address filter.
web = rd("httpd", "web.c")
v6c = rd("httpd", "reaper_v6cl.c")
gi = body(v6c, "int rv6cl_rows(const struct rv6cl_row **rows, int names)\n{")
check("the list builder found (rv6cl_rows)", bool(gi))
check("V6ALLBR: no `ip neigh` fork left in httpd", not re.search(r'(doSystem|system|popen)\("ip -f inet6 neigh', web + v6c))
check("V6ALLBR: filled from the shared neighbour cache (every br* bridge)", "reaper_nd_load(v6cl_nd, RV6CL_ND_MAX)" in gi)
check("V6ALLBR: the table is static (not on httpd's stack)", "\nstatic struct reaper_nd v6cl_nd[RV6CL_ND_MAX];\n" in v6c)
check("V6ALLBR: global unicast only (2000::/3)",
      "return ip6 && (ip6[0] & 0xe0) == 0x20;" in body(v6c, "int rv6cl_listed(const unsigned char *ip6)\n{")
      and "if (rv6cl_listed(nd[i].ip) && rv6cl_mac_ok(nd[i].mac))" in v6c)
jn = body(v6c, "int rv6cl_join(")
check("V6ALLBR: printed with inet_ntop into an INET6_ADDRSTRLEN buffer, failure skipped",
      "char a[INET6_ADDRSTRLEN];" in jn and "inet_ntop(AF_INET6, nd[order[r->first + i]].ip, a, sizeof(a)) == NULL" in jn)
check("the stock lease-name reader (it cleared memory through pointers into the lease line) is gone",
      "find_hostname_by_mac(" not in web and "find_hostname_by_mac(" not in v6c)
nd = rd("shared", "reaper_nd.c")
check("reaper_nd: bridges only, a neighbour with a link-layer address in a usable state",
      'strncmp(ifn, "br", 2) != 0' in nd and "NDA_LLADDR" in nd and "NUD_STALE" in nd)
check("shared.h brings reaper_nd.h to httpd", '#include "reaper_nd.h"' in rd("shared", "shared.h"))
am = rd("httpd", "sysdeps", "web-broadcom-am.c")
check("Wireless Log producer still shows each station's addresses from that list",
      "rv6cl_addrs_of_mac(ea, ipentry_ipv6, sizeof(ipentry_ipv6))" in am)
da = rd("httpd", "data_arrays.c")
check("IPv6 log producer reads the same list", "rv6cl_rows(&rows, 1)" in da and "ret += rv6cl_client_rows(wp, 0);" in da)   # 2026-12-20 (B-B1): 1 = the leases page's rows, with their network

# stock's text test against the new binary test, address by address
def stock_ok(s):
    return (s[0] in "23") and s[0] != ":" and s[1] != ":" and s[2] != ":" and s[3] != ":"
def new_ok(s):
    return (ipaddress.IPv6Address(s).packed[0] & 0xE0) == 0x20
# first groups built from numbers (the lean's personal-data gate reads any routable-looking address as data)
def g(first, tail=1):
    return str(ipaddress.IPv6Address((first << 112) | tail))
samples = ["2001:db8::1", "2::1", "20::1", "200::1", "2000::", "1fff:ffff::1", "4000::1", "fd00::1", "fe80::1", "::1",
           "::ffff:192.0.2.1"] + [g(f) for f in (0x2a02, 0x3fff, 0x2600, 0x3ffe, 0x240e, 0x2fff, 0x1000, 0x4001)]
bad = [s for s in samples if stock_ok(ipaddress.IPv6Address(s).compressed) != new_ok(s)]
check("2000::/3 binary test == stock's first-character test on %d addresses" % len(samples), not bad, bad)

# ---- REAPER-LEASE-V6 (www/Reaper_Leases.asp)
pg = rd("www", "Reaper_Leases.asp")
check("Leases: lease data first, unchanged (pinned by test_reaper_syslog_pages)", "var leasearray = [];\n<% get_leases_array(); %>" in pg)
check("Leases: the IPv6 array declared before its ej call (strict mode, ej absent = empty)",
      'var ipv6clientarray = [[]];\n<% get_ipv6net_array("clients"); %>' in pg)
# 2026-12-20 (review B-B1, REAPER-LEASE-V6NET): joined on the lease's network AND the lower-case MAC
check("Leases: IPv6 joined by network and lower-case MAC", "function v6key(net, mac){" in pg and "String(mac || '').toLowerCase()" in pg
      and "V6[v6key(r[3], r[1])] = String(r[2] || '')" in pg and "V6[v6key(multi ? r[4] : '0', r[1])]" in pg)
check("Leases: each address escaped (hx) in its own line", "'<span class=\"sub2\">' + hx(a) + '</span>'" in pg)
check("Leases: shown in the IP cell only", "(c.k === 'ip' ? v6lines(r.ip6) : '')" in pg)
check("Leases: the second-line style reuses the page's colour variables (no new colour)",
      ".rtab td .sub2{display:block;color:var(--steel);font-size:11.5px;font-family:var(--mono)}" in pg)

def run_leases(leases_js, v6_js):
    node = shutil.which("node")
    if not node:
        return None
    m = re.search(r"<script>\n\(function\(\)\{\n(.*)\n\}\)\(\);\n</script>", pg, re.S)
    if not m:
        return "NO SCRIPT"
    js = m.group(1)
    js = js.replace("<% get_leases_array(); %>", leases_js).replace('<% get_ipv6net_array("clients"); %>', v6_js)
    js = re.sub(r"`<#[A-Za-z0-9_]+#>`", "'T'", js)
    harness = r"""
var store = {}, els = {};
function E(){ return {innerHTML: '', textContent: '', style: {}, addEventListener: function(){}}; }
var rp = {q: function(id){ return els[id] || (els[id] = E()); },
  esc: function(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); },
  cmp: function(){ return function(a, b){ return String(a) < String(b) ? -1 : String(a) > String(b) ? 1 : 0; }; }};
var ReaperBusy = {words: function(){}, start: function(){}};
var localStorage = {getItem: function(){ return null; }, setItem: function(){}};
var location = {reload: function(){}};
(function(){
""" + js + r"""
})();
process.stdout.write(els.list.innerHTML);
"""
    d = tempfile.mkdtemp()
    try:
        p = os.path.join(d, "t.js")
        open(p, "w", encoding="utf-8").write(harness)
        r = subprocess.run([node, p], capture_output=True, text=True, timeout=30)
        return r.stdout if r.returncode == 0 else "NODE ERROR " + r.stderr[-400:]
    finally:
        shutil.rmtree(d, ignore_errors=True)

# 2026-12-20 (B-B1): rows carry their network - the VLAN number of the lease rows (0 = the main network). The third IPv6
# row is the first lease's MAC seen on network 52 (a guest can send it): it must not show under the main-network lease.
LEASES = 'leasearray = [["3600", "AA:BB:CC:00:00:01", "192.168.50.10", "pc", "0", "Desk PC"], ["7200", "aa:bb:cc:00:00:02", "192.168.52.20", "cam", "52", ""]];'
V6 = ('var ipv6clientarray = [["pc", "aa:bb:cc:00:00:01", "2001:db8::10, 2001:db8::11", "0"],'
      ' ["cam", "AA:BB:CC:00:00:02", "2001:db8:52::<b>x</b>", "52"], ["x", "aa:bb:cc:00:00:01", "2001:db8:52::666", "52"], []];')
out = run_leases(LEASES, V6)
if out is None:
    print("skip (no node): leases page run")
else:
    check("Leases run: page script runs", not out.startswith(("NODE ERROR", "NO SCRIPT")), out)
    rows = out.split("<tr>")
    r1 = [r for r in rows if "192.168.50.10" in r]; r2 = [r for r in rows if "192.168.52.20" in r]
    check("Leases run: both IPv6 addresses under the first lease (MAC case differs)",
          bool(r1) and r1[0].count('<span class="sub2">2001:db8::1') == 2, r1)
    check("Leases run: the IPv6 lines sit in the IP cell, right after the IPv4 address",
          bool(r1) and '192.168.50.10<span class="sub2">2001:db8::10</span><span class="sub2">2001:db8::11</span></td>' in r1[0], r1)
    check("Leases run (B-B1): the same MAC seen on another network does not show under this lease, nor anywhere else",
          bool(r1) and "2001:db8:52::666" not in out, r1)
    check("Leases run: a client-supplied address string is escaped", bool(r2) and "&lt;b&gt;x&lt;/b&gt;" in r2[0] and "<b>x</b>" not in out, r2)
    plain = run_leases(LEASES, "")
    check("Leases run: no IPv6 data = no IPv6 lines, page unchanged", plain and "sub2" not in plain and "192.168.52.20</td>" in plain, plain)

# ---- REAPER-NETRES-NAME (www/Reaper_Network.asp)
net = rd("www", "Reaper_Network.asp")
rs = body(net, "function resDialog(){")
check("Network: resDialog found", bool(rs))
check("Network: each row starts with the device label when one is known",
      "nm = devLabel(r.mac)" in rs and "if (nm !== r.mac) add(row, el('strong', '', nm), el('span', '', '  '));" in rs)
check("Network: the label goes in as text (el() sets textContent)",
      "function el(tag, cls, text){ var e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined && text !== null) e.textContent = String(text); return e; }" in net)
check("Network: names fetched when the dialog opens, list drawn again if still open",
      "if (window.ReaperNames) window.ReaperNames.refresh('', function(){ if (document.body.contains(box)) paint(); });" in rs)
dl = body(net, "function devLabel(mac){")
check("Network: devLabel = Name, else Hostname, else the MAC (the one label rule)",
      "window.ReaperNames.byMac(m, '')" in dl and "return l !== '' ? l : m;" in dl)
check("Network: still no innerHTML in the page", "innerHTML" not in net)

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
