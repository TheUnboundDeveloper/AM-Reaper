#!/usr/bin/env python3
"""System Log: two events only ASUS's Notification Center heard now have a syslog line (2026-12-12).

WHY THIS EXISTS. nt_center runs at every boot and stores the events the firmware sends it, but in Reaper nothing reads
that store (no ASUS app push, no notification page, the history CGI removed). Two events from open code had no syslog
line at all:
- REAPER-SYSLOG-WIFISW: radio_switch() (rc/lan.c) turned every radio off (or on) - the Wi-Fi button, the WPS button as
  a radio toggle, or the "radio switch" command. Only a dbG and SYS_ALL_WIFI_TURN_OFF_EVENT; the log never said why
  Wi-Fi went down.
- REAPER-SYSLOG-UNPUBLIC: check_unpublic_event() (rc/wanduck.c) found that the internet does not see the router's WAN
  address (double NAT, carrier-grade NAT, a USB mobile connection) - the usual hidden reason port forwards and the VPN
  servers fail. Only a _dprintf and SYS_WAN_UNPUBLIC_IP_EVENT.

WHAT IT CHECKS. Each line is a plain logmessage (not an iptables log rule), placed where it fires exactly when the
event does: the Wi-Fi line after the radios were set, OUTSIDE the RTCONFIG_NOTIFICATION_CENTER block (it does not
depend on nt_center); the WAN line INSIDE the same once-per-connection latch as the send (sent_unpublic), before it.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "lan.c")) or not os.path.isfile(os.path.join(SRC, "rc", "wanduck.c")):
    print("SKIP: no router tree with rc/lan.c and rc/wanduck.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="latin1").read()

lan = rd("rc", "lan.c")
a = lan.find("int radio_switch(int subunit)\n{")
b = lan.find("\n}\n", a)
rs = lan[a:b] if 0 <= a < b else ""
WIFI = 'logmessage("wireless", "Wi-Fi switched %s on all radios (Wi-Fi button or radio switch command)", sw ? "on" : "off");'
check("radio_switch() found", bool(rs))
check("Wi-Fi line present, once", rs.count(WIFI) == 1, rs[-1200:])
i_w = rs.find(WIFI); i_restart = rs.find("restart_wireless();"); i_nc = rs.find("#ifdef RTCONFIG_NOTIFICATION_CENTER")
check("Wi-Fi line after the radios are set and restarted", 0 <= i_restart < i_w)
check("Wi-Fi line outside the Notification Center block (does not depend on nt_center)", 0 <= i_w < i_nc)
check("sw is the NEW state (1 = on) where the line reads it", rs.find("sw = !sw;") >= 0 and rs.find("sw = !sw;") < i_w)

wd = rd("rc", "wanduck.c")
a = wd.find("void check_unpublic_event(const int wan_unit, const int link_internet){")
b = wd.find("\n}\n", a)
cu = wd[a:b] if 0 <= a < b else ""
WAN = ('logmessage("WAN Connection", "WAN(%d): the internet does not see this router\'s WAN address (double NAT, '
       'carrier-grade NAT or a mobile connection) - port forwards, the VPN servers and remote access cannot be reached '
       'from the internet", wan_unit);')
check("check_unpublic_event() found", bool(cu))
check("WAN line present, once", cu.count(WAN) == 1, cu[-1500:])
latch = cu.find("if(needed && !sent_unpublic){")
i_l = cu.find(WAN); i_send = cu.find('eval("Notify_Event2NC", tmp, "");'); i_set = cu.find("sent_unpublic = 1;")
check("WAN line inside the once-per-connection latch, before the send and the latch set", 0 <= latch < i_l < i_send < i_set)
check("the latch is cleared when the primary WAN goes down (so it logs again on the next connection)",
      wd.count("sent_unpublic = 0;") >= 2)
for name, line in (("Wi-Fi", WIFI), ("WAN", WAN)):
    fmt = re.search(r'logmessage\("[^"]+", "((?:[^"\\]|\\.)*)"', line).group(1)
    nconv = len(re.findall(r"%[sd]", fmt))
    nargs = line[line.find(fmt) + len(fmt):].count(",")
    check("%s line: format conversions match its arguments (%d)" % (name, nconv), nconv == nargs == 1)
    check("%s line: plain ASCII" % name, all(ord(c) < 128 for c in line))

if fails:
    print("\n%d FAIL:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall pass")
