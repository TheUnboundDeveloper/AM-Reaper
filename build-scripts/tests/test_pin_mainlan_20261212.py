#!/usr/bin/env python3
"""Devices: Pin IP and the IPv6 pin are offered only for a device on the main LAN subnet (REAPER-PIN-MAINLAN, 2026-12-12).

WHY THIS EXISTS. Field report on v4.0.0: on a router with Guest Network Pro networks that have subnets of their own, the
Devices page offered Pin IP for every device with an IPv4 address, and for a device on such a network the router
answered "The IP address is not inside the LAN subnet." Both pins reserve in the main LAN's own lists
(dhcp_staticlist; the main dnsmasq's dhcp-host lines for IPv6 suffixes), while a GNP network with its own subnet is
served by its own DHCP server, so the IPv4 pin was refused and an IPv6 pin saved without effect. Owner (2026-12-12): as
a starting adjustment, the pin controls show only main-subnet devices (the DHCP page's client list already does).
A GNP network that shares the main subnet keeps them; an existing reservation can always be removed.

WHAT IT DOES. Pins the page code and runs pinMainLan() in node on the cases that matter.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Reaper_Devices.asp") if SRC else ""
if not SRC or not os.path.isfile(P):
    print("SKIP: no router tree with www/Reaper_Devices.asp (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
page = open(P, encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))

check("page reads the main LAN address and mask with nvram_get_js (ej-nvram-get-quote rule)",
      'var PIN_LAN = {ip: <% nvram_get_js("lan_ipaddr"); %>, mask: <% nvram_get_js("lan_netmask"); %>};' in page)
check("Pin IP is offered only for a main-subnet device",
      "(d.ip && pinMainLan(d.ip) ? '<button class=\"btng btnsm\"' + (D.resv_addon" in page)
check("the IPv6 pin likewise (a device with no IPv4 keeps it)",
      "(d.ip6 && (!d.ip || pinMainLan(d.ip)) ? ' <button class=\"btng btnsm\" data-pin6=" in page)
check("Unpin (IPv4 and IPv6) is not gated: a reservation can always be removed",
      "'<button class=\"btng btnsm\" data-unpin=\"' + i + '\">'" in page and "(d.resv6 ? ' <button class=\"btng btnsm\" data-unpin6=" in page)
check("the pin dialogs have no other caller than the row buttons",
      page.count("pinAsk(") == 2 and page.count("pin6Ask(") == 2)
check("the DHCP page's client list already offers main-subnet clients only",
      "!inSub(ip, NV.lan_ipaddr, NV.lan_netmask)" in open(os.path.join(SRC, "www", "Reaper_LAN.asp"), encoding="utf-8").read())

a = page.find("function pinMainLan(ip){")
b = page.find("\n}\n", a)
fn = page[a:b + 3] if 0 <= a < b else ""
check("pinMainLan() cut out", fn.startswith("function pinMainLan"))
NODE = shutil.which("node") or shutil.which("nodejs")
CASES = [  # (lan ip, lan mask, device ip, offered)
    ("192.168.50.1", "255.255.255.0", "192.168.50.23", True),    # main LAN
    ("192.168.50.1", "255.255.255.0", "192.168.52.23", False),   # GNP network with a subnet of its own
    ("192.168.50.1", "255.255.255.0", "192.168.50.200", True),   # GNP network sharing the main subnet
    ("192.168.50.1", "255.255.254.0", "192.168.51.9", True),     # a /23 main LAN
    ("10.0.0.1", "255.0.0.0", "10.200.3.4", True),
    ("192.168.50.1", "255.255.255.0", "192.168.50", False),      # malformed device address
    ("192.168.50.1", "255.255.255.0", "192.168.50.256", False),
    ("", "", "192.168.52.23", True),                              # LAN settings unreadable: as before
]
if NODE and fn:
    js = fn + "\nvar PIN_LAN, C=%s, o=[];\nC.forEach(function(c){ PIN_LAN={ip:c[0],mask:c[1]}; o.push(pinMainLan(c[2])===c[3]?'ok':'bad:'+c.join('/')); });\nconsole.log(o.join(' '));\n" % (
        "[" + ",".join("[%r,%r,%r,%s]" % (l, m, d, "true" if w else "false") for l, m, d, w in CASES) + "]")
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "t.js"); open(p, "w").write(js)
        r = subprocess.run([NODE, p], capture_output=True, text=True)
        check("node: pinMainLan() on main LAN / own-subnet GNP / shared-subnet GNP / /23 / /8 / malformed / unreadable",
              r.returncode == 0 and "bad:" not in r.stdout and r.stdout.count("ok") == len(CASES), r.stdout + r.stderr)
else:
    print("note: no node - run skipped")

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
