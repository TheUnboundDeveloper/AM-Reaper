#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DHCP replies go to the client itself again, and Diagnostics names one device in trouble (2026-12-28, test image _r17).

WHY THIS EXISTS. Field report 2026-12-28: two small 2.4 GHz devices stopped answering after days of uptime, and the
report said nothing about it.
  DHCP        From 2026-11-11 rc wrote dnsmasq's dhcp-broadcast option into every DHCP configuration, so a reply to a
              client without an address went out as a broadcast. On Wi-Fi a broadcast is sent once, to no station in
              particular, and is never repeated: a station that misses broadcasts got no OFFER and no ACK however
              often it asked. The option is gone from all four places (REAPER-DHCP-DIRECT); the real DHCP exchange
              is proven by test_dnsmasq_dhcp_rtnl.py.
  Diagnostics Section 19b counted DISCOVER lines only and read the last word of the line as the station, which is
              "available" when dnsmasq had no address to give. It now counts DISCOVER / OFFER / ACK / "no address
              available" per station, group key change failures per station, and disconnects in the last 24 hours,
              each with a finding (REAPER-DIAG-WIFI-DAY).

WHAT IT DOES. Pins the rc source, then cuts the new block out of the script and RUNS it on a made-up log: under
busybox (sh, awk, sort, head, tail - the router's tools) when the host has busybox, and under the host's own tools.
Both must print the same lines and the same findings.

Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import diag_ver

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "others", "reaper_diag")):
    print("SKIP: no router source tree"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:700]) if detail and not cond else ""))
    if not cond: fails.append(name)
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def nocomment(c): return re.sub(r"/\*.*?\*/", "", c, flags=re.S)

# ---------------------------------------------------------------- DHCP: the option is written nowhere
svc = rd("rc", "services.c"); sdn = rd("rc", "sdn.c")
check("rc/services.c and rc/sdn.c: no code names dhcp-broadcast",
      "dhcp-broadcast" not in nocomment(svc) and "dhcp-broadcast" not in nocomment(sdn))
others = [f for f in sorted(os.listdir(os.path.join(SRC, "rc"))) if f.endswith(".c") and "dhcp-broadcast" in nocomment(rd("rc", f))]
check("no other rc source writes it", not others, others)
check("the four places say why (REAPER-DHCP-DIRECT): one in sdn.c, three in services.c",
      sdn.count("REAPER-DHCP-DIRECT") == 1 and svc.count("REAPER-DHCP-DIRECT") == 3, (sdn.count("REAPER-DHCP-DIRECT"), svc.count("REAPER-DHCP-DIRECT")))
check("sdn.c still writes dhcp-authoritative for a network with DHCP", 'fprintf(fp, "dhcp-authoritative\\n");' in sdn)
check("services.c: the authoritative line of the main configuration keeps its own test",
      'if (nvram_get_int("dhcpd_auth") >= 0)\n\t\t\tfprintf(fp, "dhcp-authoritative\\n");' in svc)

# ---------------------------------------------------------------- the diag block, as text
D = rd("others", "reaper_diag")
V = diag_ver.version(D) or ""
vn = tuple(int(x) for x in re.findall(r"\d+", V)[:3]) if V else (0, 0, 0)
check("the script's version is the one this block came with, or newer, and its header names it", vn >= (1, 3, 66) and ("#  " + V + " (") in D.split("\n")[2], V)
check("the page names the same version", diag_ver.page_span(D) in rd("www", "Reaper_Diag.asp"))
m = re.search(r"^  # REAPER-DIAG-WIFI-DAY-BEGIN\n(.*?)^  # REAPER-DIAG-WIFI-DAY-END\n", D, re.S | re.M)
pe = re.search(r"^  AWKPE='BEGIN\{.*?\n'\n", D, re.S | re.M)
check("the block and the time helper are in the script, the helper first", bool(m and pe) and pe.start() < m.start())
check("the old list (the last word of the line as the station) is gone", "top DISCOVER sources" not in D and "awk '{print $NF}' | sort | uniq -c" not in D)
if not (m and pe):
    print("\n%d FAILED" % len(fails)); sys.exit(1)
blk = m.group(1)
a = blk.find("WDAY=\"$(awk -v L=\"$_wl\" \"$AWKPE\"'"); b = blk.find("}' \"$SNAP\" 2>/dev/null)\"")
prog = blk[a + len("WDAY=\"$(awk -v L=\"$_wl\" \"$AWKPE\"'"):b] if 0 <= a < b else ""
check("the awk program is found", len(prog) > 600)
check("busybox awk: no quote character in the program, no name followed by a space and a bracket, no ^ operator",
      "'" not in prog and not [w for w in re.findall(r"\b([A-Za-z_]\w*) \(", prog) if w not in ("if", "for", "while", "in")]
      and " ^ " not in prog and "**" not in prog, re.findall(r"\b([A-Za-z_]\w*) \(", prog))
check("the station the 200-in-the-log rule names is kept for the block", '_wtop=""; [ "${1:-0}" -ge 200 ] && _wtop="$2"' in D
      and D.find('_wtop=""; [ "${1:-0}" -ge 200 ]') < m.start())
check("the block leaves the counts for the lines after it alone (no 'set --')", "set -- " not in blk)

# ---------------------------------------------------------------- the made-up log
A, B, C, DD, E, F, G, H, I, J, W, Y = ["aa:aa:aa:aa:aa:%02x" % n for n in range(1, 13)]
def stamp(sec):
    """seconds after Dec 22 00:00:00 -> 'Dec 22 hh:mm:ss' (or Dec 23)"""
    d, s = divmod(sec, 86400)
    return "Dec %2d %02d:%02d:%02d" % (22 + d, s // 3600, s % 3600 // 60, s % 60)
L = []
for i in range(40): L.append("Dec 20 10:%02d:00 dnsmasq-dhcp[41]: DHCPDISCOVER(br57) %s " % (i, A))
for i in range(100): L.append("Dec 20 %02d:%02d:07 dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s " % (12 + i // 60, i % 60, E))
for i in range(2): L.append("Dec 20 1%d:00:00 hostapd: wl0.2: STA %s WPA: group key handshake failed (RSN) after 4 tries" % (i, DD))
for i in range(50): L.append("Dec 22 04:23:29 dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s " % H)          # 86401 s before the end
for i in range(50): L.append("Dec 22 04:23:30 dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s " % I)          # 86400 s: counts
L.append("%s hostapd: wl0.3: STA %s IEEE 802.11: associated (aid 3)" % (stamp(5 * 3600), A))
L.append("%s hostapd: wl0.2: STA %s IEEE 802.11: associated" % (stamp(5 * 3600 + 1), F))
for i in range(60):
    t = 6 * 3600 + i * 600
    L.append("%s dnsmasq-dhcp[41]: DHCPDISCOVER(br57) %s " % (stamp(t), A))
    L.append("%s dnsmasq-dhcp[41]: DHCPOFFER(br57) 192.168.53.5 %s " % (stamp(t), A))
    if i < 55: L.append("%s dnsmasq-dhcp[41]: DHCPDISCOVER(br57) %s no address available" % (stamp(t + 1), B))
    if i < 49: L.append("%s dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s " % (stamp(t + 2), F))
    for dup in (0, 1): L.append("%s hostapd: wl0.1: STA %s IEEE 802.11: disassociated" % (stamp(t + 3), C))   # the same leave, twice
    L.append("%s hostapd: wl0.1: STA %s IEEE 802.11: associated (aid 2)" % (stamp(t + 4), C))
    L.append("%s dnsmasq-dhcp[41]: DHCPDISCOVER(br0) 192.168.50.9 %s " % (stamp(t + 5), C))                   # with a wanted address
    L.append("%s dnsmasq-dhcp[41]: DHCPOFFER(br0) 192.168.50.9 %s " % (stamp(t + 5), C))
    L.append("%s dnsmasq-dhcp[41]: DHCPREQUEST(br0) 192.168.50.9 %s " % (stamp(t + 5), C))
    L.append("%s dnsmasq-dhcp[41]: DHCPACK(br0) 192.168.50.9 %s washer" % (stamp(t + 5), C))
    if i < 48: L.append("%s hostapd: wl1.1: STA %s IEEE 802.11: disassociated" % (stamp(t + 6), G))
    if i < 4: L.append("%s hostapd: wl0.2: STA %s WPA: group key handshake failed (RSN) after 4 tries" % (stamp(t + 7), DD))
L.append("Dec 23 04:23:30 kernel: the newest line")
LOG1 = "\n".join(L) + "\n"
L5 = []
for i in range(90):                                   # W: an appliance that asks anew every 15 minutes and is served each time
    t = 5 * 3600 + i * 900
    for k in ("DISCOVER(br0) ", "OFFER(br0) 192.168.50.8 ", "REQUEST(br0) 192.168.50.8 ", "ACK(br0) 192.168.50.8 "):
        L5.append("%s dnsmasq-dhcp[41]: DHCP%s%s " % (stamp(t), k, W))
    if i < 80:                                        # Y: 80 requests, a lease for 39 of them only
        L5.append("%s dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s " % (stamp(t + 8), Y))
        if i < 39: L5.append("%s dnsmasq-dhcp[41]: DHCPACK(br0) 192.168.50.7 %s " % (stamp(t + 8), Y))
LOG5 = "\n".join(L5) + "\nDec 23 04:23:30 kernel: the newest line\n"
LOG2 = "".join("Dec 31 23:50:%02d dnsmasq-dhcp[41]: DHCPDISCOVER(br0) %s \n" % (i, J) for i in range(50)) + "Jan  1 00:10:00 kernel: the newest line\n"

tmp = tempfile.mkdtemp(prefix="diag_wifi_day_")
def run(tools, log, wtop):
    """tools: 'busybox' or 'host' -> (stdout, findings)"""
    snap = os.path.join(tmp, "snap"); find = os.path.join(tmp, "find"); h = os.path.join(tmp, "h.sh")
    open(snap, "w").write(log); open(find, "w").close()
    open(h, "w").write('FIND=%s; SNAP=%s; _wtop="%s"\nfinding() { echo "  [$1] $2" >> "$FIND"; }\n' % (find, snap, wtop)
                       + pe.group(0) + blk.replace("/tmp/syslog.log", '"$SNAP"'))
    env = dict(os.environ)
    if tools == "busybox":
        shim = os.path.join(tmp, "bb"); os.makedirs(shim, exist_ok=True)
        for t in ("awk", "sort", "head", "tail"):
            if not os.path.lexists(os.path.join(shim, t)): os.symlink(shutil.which("busybox"), os.path.join(shim, t))
        env["PATH"] = shim + os.pathsep + env.get("PATH", ""); cmd = ["busybox", "sh", h]
    else:
        cmd = ["sh", h]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, env=env, timeout=60)
    return r.stdout, open(find).read()
try:
    kinds = (["busybox"] if shutil.which("busybox") else []) + ["host"]
    if "busybox" not in kinds: print("note no busybox on this host - the block runs under the host's tools only")
    res = {}
    for k in kinds:
        out, fnd = run(k, LOG1, "")
        res[k] = (out, fnd); ol = out.split("\n"); fl = [x for x in fnd.split("\n") if x]
        t = "[%s] " % k
        check(t + "no error text", "awk:" not in out and "syntax" not in out.lower() and "not found" not in out, out[-500:])
        dh = ol[ol.index("  -- dhcp: stations asking for an address, most in the whole log first (then the last 24 h) --") + 1:][:5] if "  -- dhcp: stations asking for an address, most in the whole log first (then the last 24 h) --" in ol else []
        check(t + "DHCP list: five stations, the two with 100 requests first, one line each in the fixed form",
              len(dh) == 5 and {x.split()[-1] for x in dh[:2]} == {A, E}
              and "  discover=100    offer=60     ack=0      no-address=0    | 24h: discover=60    offer=60    ack=0     no-address=0    " + A in dh
              and "  discover=60     offer=60     ack=60     no-address=0    | 24h: discover=60    offer=60    ack=60    no-address=0    " + C in dh
              and "  discover=55     offer=0      ack=0      no-address=55   | 24h: discover=55    offer=0     ack=0     no-address=55   " + B in dh, dh)
        check(t + "a station that keeps asking while connected: INFO with its counts",
              "  [INFO] station %s asked for an address 60 times in the last 24 h while it connected 1 time(s) (offers 60, leases 0) - it stays connected and keeps asking: the router's answers do not reach it, or it does not take them (see 19b)" % A in fl, fl)
        check(t + "a DHCP range with nothing left: WARN",
              "  [WARN] station %s asked for an address 55 times in the last 24 h and the router had none to give 55 times - the DHCP range of its network is used up: widen the range or shorten the lease time (see 4b, 11, 19b)" % B in fl, fl)
        check(t + "exactly 24 hours back counts, one second more does not", any(("station %s asked for an address 50 times" % I) in x for x in fl) and H not in fnd)
        check(t + "no DHCP finding for a station that asks once per connection (60 and 60), for 49 requests, or for requests older than a day",
              not any("asked for an address" in x and (C in x or F in x or E in x) for x in fl), fl)
        out5, fnd5 = run(k, LOG5, "")
        check(t + "no finding for an appliance served at every request (90 and 90), one for a station served less than half the time (80 and 39)",
              W not in fnd5 and fnd5.count("\n") == 1 and ("station %s asked for an address 80 times" % Y) in fnd5 and "leases 39" in fnd5
              and any(x.startswith("  discover=90     offer=90     ack=90 ") and x.endswith(W) for x in out5.split("\n")), (out5, fnd5))
        check(t + "group key change: the total line, the station line and one finding",
              "  group key change  : failed 6 time(s) in the log, 4 in the last 24 h, 1 station(s) - the router disconnects the station each time" in ol
              and "  failed=6     (24h: 4) wl0.2: " + DD in ol
              and sum(1 for x in fl if x.startswith("  [INFO] station %s on wl0.2 failed the group key change 4 times in the last 24 h - " % DD)) == 1, (ol[-8:], fl))
        check(t + "disconnects in the last 24 h: a leave logged twice in one second counts once; 60 and 48 are named",
              "  disassoc=60    wl0.1: " + C in ol and "  disassoc=48    wl1.1: " + G in ol
              and "  [INFO] station %s on wl0.1 disconnected 60 times in the last 24 h - a connect / disconnect loop; the System Log lines just before each one say who ended it (see 19b)" % C in fl
              and any(("station %s on wl1.1 disconnected 48 times" % G) in x for x in fl), (ol[-4:], fl))
        check(t + "six findings in all (three DHCP, one group key, two disconnect)", len(fl) == 6, fl)
        out2, fnd2 = run(k, LOG1, G)
        check(t + "the station the older rule already names gets no second disconnect finding", G not in fnd2 and C in fnd2 and len([x for x in fnd2.split("\n") if x]) == 5, fnd2)
        out3, fnd3 = run(k, LOG2, "")
        check(t + "the turn of the year: requests on Dec 31, newest line on Jan 1", ("station %s asked for an address 50 times in the last 24 h" % J) in fnd3, (out3, fnd3))
        out4, fnd4 = run(k, "Dec 23 04:23:30 kernel: nothing else\n", "")
        check(t + "an empty log: the three headings, zeros, no finding",
              fnd4 == "" and "  group key change  : failed 0 time(s) in the log, 0 in the last 24 h, 0 station(s) - the router disconnects the station each time" in out4
              and len(out4.strip().split("\n")) == 3, (out4, fnd4))
        # v1.3.68 (REAPER-DIAG-GKEY-WLC, field report 2026-12-30): a log that holds only the Wi-Fi event line read
        # "failed 0 time(s)" beside 54 such disconnects. Lines as a BQ16 wrote them (the event twice in one second, or
        # one second apart), the longer form of the same line, both programs for one failure, and what must not count.
        P, Q, R, Z = ["AA:AA:AA:AA:BB:%02X" % n for n in (1, 2, 3, 4)]      # upper case, as the event line writes them
        ev = lambda t, i, m, why="Group key update timeout (10)", what="Deauth_ind": "%s wlceventd: wlceventd_proc_event(645): %s: %s %s, status: 0, reason: %s, rssi:-77" % (t, i, what, m, why)
        L6 = ["Dec 20 10:00:00 wlceventd: wlceventd_proc_event(0x0004): 1766000000: wlceventd_proc_event(645): wl2.1: Deauth_ind %s, status: 0, reason: Group key update timeout (10), rssi:-70" % R]
        for n, h in enumerate((6, 7, 8)):
            L6 += ["%s kernel: WLC_SCB_DEAUTHENTICATE_FOR_REASON err -30" % stamp(h * 3600), ev(stamp(h * 3600), "wl0.1", P), ev(stamp(h * 3600 + (1 if n == 2 else 0)), "wl0.1", P)]
        L6 += ["%s hostapd: wl1.1: STA %s WPA: group key handshake failed (RSN) after 4 tries" % (stamp(9 * 3600), Q.lower()), ev(stamp(9 * 3600 + 1), "wl1.1", Q),
               ev(stamp(9 * 3600 + 7), "wl1.1", Q),
               ev(stamp(10 * 3600), "wl0.1", Z, why="Unspecified reason (1)"), ev(stamp(10 * 3600), "wl0.1", Z, what="Disassoc"),
               "%s wlceventd: wlceventd_proc_event(645): wl0.1: Deauth_ind short, status: 0, reason: Group key update timeout (10), rssi:-77" % stamp(11 * 3600),
               "Dec 23 04:23:30 kernel: the newest line"]
        out6, fnd6 = run(k, "\n".join(L6) + "\n", ""); o6 = out6.split("\n"); f6 = [x for x in fnd6.split("\n") if x]
        check(t + "v1.3.68: the Wi-Fi event line counts - written twice = once, both programs for one failure = once, 7 s later = again",
              "  group key change  : failed 6 time(s) in the log, 5 in the last 24 h, 3 station(s) - the router disconnects the station each time" in o6
              and "  failed=3     (24h: 3) wl0.1: " + P.lower() in o6 and "  failed=2     (24h: 2) wl1.1: " + Q.lower() in o6
              and "  failed=1     (24h: 0) wl2.1: " + R.lower() in o6, [x for x in o6 if "failed" in x])
        check(t + "v1.3.68: one finding, for the station with three in 24 h; another reason, a Disassoc line and a line with no address do not count",
              len(f6) == 1 and f6[0].startswith("  [INFO] station %s on wl0.1 failed the group key change 3 times in the last 24 h - " % P.lower())
              and Z.lower() not in out6 and "short" not in out6 and "awk:" not in out6, (f6, out6[-300:]))
    if len(kinds) == 2:
        s = lambda x: (sorted(x[0].split("\n")), sorted(x[1].split("\n")))
        check("busybox and the host's tools give the same lines and the same findings", s(res["busybox"]) == s(res["host"]))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed: no dhcp-broadcast line, and section 19b names a station that keeps asking for an address, fails the group key change or disconnects often")
