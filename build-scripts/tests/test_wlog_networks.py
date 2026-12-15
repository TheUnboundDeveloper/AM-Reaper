#!/usr/bin/env python3
"""Wireless Log: one box per network inside each radio (owner, 2026-10-26).

WHY. Testers read the one mixed client table of a radio as one network: main and guest clients sat together, told
apart only by a Network column, and the main network was never named. On this firmware the primary BSS wlN is the
hidden AiMesh backhaul carrier (it beacons a hashed SSID), wlN.1 is the main network and wlN.2 / wlN.3 the guests;
get_wl_status tags a client "" (wlN.1), "Main BSS" (wlN) or the guest SSID.

WHAT IT DOES. Source checks on Reaper_WLog.asp: the names are read through nvram_char_to_ascii (an SSID may hold
' or \\), the Network column is gone, the guest chip uses the stock Guest_Network key (in every pack). Then a node run
of the page's own nets() (extracted, never copied): box order main / guests / backhaul, client placement, the
BSSID going to the box the radio SSID names, wlN.1 off (the primary is then the main network), and no boxes in a
mode that serves no clients.

2026-10-30 (field, GT-BE98 v3.6.2): a box other than the main network is labelled with its Guest Network Pro type
(sdn_rl + apg<idx>_ssid -> Guest / IoT / Kids ...), not "Guest Network" for every one (a main + guest + IoT router read
as two guest networks); without profiles the stock slots wlN.2 / wlN.3 stay guest networks. Device names: your name
(custom_clientlist / the live list, by MAC then IP) first, the DHCP lease hostname after, "*" is none - the native page
had shown only the lease hostname. Both run under node from the page's own source.
Same day, the reporter's screenshot: on a box whose main network is not yet a MAINFH profile (sdn_rl without MAINFH
rows) the main network is the primary wlN and the others start at wlN.1 - the page had titled the guest as main,
called the IoT network a guest and filed the main network's clients under the backhaul. The layout now follows
MIGRATED; the cases below cover both, plus a scheduled network that is off.
2026-12-01 (owner, REAPER-WLOG-NODES): a card per AiMesh node after the radios (the dashboard counted 16 devices, the
page 8 - a device on a node was never listed). The node parser, nodeClients() and nodeTitle() run under node with
node data shaped like the owner's; the packs carry RLOG_112 in line lockstep.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "www", "Reaper_WLog.asp")):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

www = os.path.join(SRC, "www")
W = open(os.path.join(www, "Reaper_WLog.asp"), encoding="utf-8").read()
reads = re.findall(r'nvram_char_to_ascii\("","wl([0-3])\.([1-3])_(ssid|bss_enabled)"\)', W)
check("the 24 network names and switches are read through nvram_char_to_ascii",
      len(set(reads)) == 24 and not re.search(r'nvram_get\("wl[0-3]\.[1-3]_', W), len(set(reads)))
check("the Network column is gone; each box carries its own name", "k: 'net'" not in W and "RLOG_76" not in W)
# 2026-10-30 (field, GT-BE98: main + guest + IoT): a box is labelled with its Guest Network Pro type, not "Guest
# Network" for every network; the labels are the stock keys sdn.js uses, read from sdn_rl + apg<idx>_ssid
TYPEKEYS = ["Guest_Network", "GuestNetwork_Employee", "GuestNetwork_Portal", "GuestNetwork_Kid", "GuestNetwork_IoT",
            "GuestNetwork_VPN", "GuestNetwork_Customized", "WiFi_mlo_title", "GuestNetwork_Gaming"]
check("the type labels are the stock keys, in backticks", all(("`<#%s#>`" % k) in W for k in TYPEKEYS))
check("the profile list is read: sdn_rl and apg1..16 SSIDs through nvram_char_to_ascii",
      'nvram_char_to_ascii("","sdn_rl")' in W and len(set(re.findall(r'nvram_char_to_ascii\("","apg(\d+)_ssid"\)', W))) == 16)
check("the box shows its type tag, coloured by its type (CHIP); no blanket guest chip",
      "(n.type ? '<span class=\"tag' + (CHIP[n.tk] ? ' ' + CHIP[n.tk] : '') + '\">' + hx(n.type) + '</span>' : '')" in W
      and "(n.kind === 'guest'" not in W)
# 2026-11-11 (owner): readable chips - main = jade (tag good, as QoS "Accel on"), Customized = amber (tag warn, as QoS
# "Upload only"), Guest Network / Guest Portal = blue (the --ice tone #7EA6C9 of the Connections / Wi-Fi Settings pages)
check("chip colours (owner 2026-11-11): main good, Guest + Portal blue, Customized amber; the blue class is on the page",
      "var CHIP = {Guest: 'guest', Portal: 'guest', Customized: 'warn'};" in W
      and ".tag.guest{color:#7EA6C9;border-color:rgba(126,166,201,.4)}" in W
      and "'<span class=\"tag good\">' + hx(`<#RLOG_79#>`) + '</span>'" in W)
# 2026-11-11 (field report): the profile parser - MAINFH names the main network(s); a type sdn.js does not know is
# Customized (as sdn.js sdn_type); LEGACY is a guest network; MAINBH and disabled rows are skipped
pp = re.search(r"\nvar CHIP = .*?\nSDN_RL\.split\('<'\)\.forEach\(function\(r\)\{.*?\n\}\);\n", W, re.S)
check("profile parser found", pp is not None)
if pp and shutil.which("node"):
    PJS = ("var TYPE_TXT = {Guest: 'G', Portal: 'P', IoT: 'I', Customized: 'C'};\n"
           "var APG_SSID = ['', 'Home', 'Free WiFi', 'Things', 'Lab', 'Old', 'Off', 'BH'];\n"
           "var SDN_RL = '<1>MAINFH>1>0>0>1<2>Portal>1>2>2>2<3>IoT>1>3>3>3<4>MyStuff>1>4>4>4<5>LEGACY>1>5>5>5<6>Guest>0>6>6>6<7>MAINBH>1>7>7>7';\n"
           + pp.group(0) +
           "console.log(JSON.stringify([NETTYPE, NETKEY, MAINSSID, HAS_MAIN, HAS_PROF]));\n")
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(PJS)
    rp_ = subprocess.run([shutil.which("node"), jp], capture_output=True, text=True); os.unlink(jp)
    try: po = json.loads(rp_.stdout)
    except ValueError: po = None
    check("profile parser: main from MAINFH; Portal/IoT typed; an unknown type is Customized; LEGACY is Guest; disabled and MAINBH skipped",
          po == [{"Free WiFi": "P", "Things": "I", "Lab": "C", "Old": "G"},
                 {"Free WiFi": "Portal", "Things": "IoT", "Lab": "Customized", "Old": "Guest"}, {"Home": 1}, True, True],
          (po, rp_.stderr[-200:]))
packs = [f for f in os.listdir(www) if f.endswith(".dict") and f != "temp.dict"]
bad = [f + ":" + k for f in packs for k in TYPEKEYS
       if not re.search(r"(?m)^%s=\S" % k, open(os.path.join(www, f), encoding="utf-8", errors="replace").read())]
check("all 25 packs carry every type label", len(packs) == 25 and not bad, bad[:6])
# 2026-10-30 (field, GT-BE98 v3.6.2): the device name - yours first, the lease hostname after ("*" is none)
check("names resolve through ReaperNames with custom_clientlist, refreshed with the log (once a minute)",
      "name: nameOf(r[0], r[1], r[2], r[14])" in W and 'nvram_char_to_ascii("", "custom_clientlist")' in W
      and "ReaperNames.refresh(CUSTOM_CL" in W and "function load(){\n  names();" in W)
nm = re.search(r"\nfunction nameOf\(mac, ip, lease, node\)\{.*?\n\}\n", W, re.S)
check("nameOf() found", nm is not None)
# 2026-11-07 (owner): an AiMesh node's backhaul station read "-" - no lease, no name of its own. httpd puts the node's
# LAN MAC on the row (15th field, from cfg_mnt's shared table: sta2g/5g/6g -> realMacAddr) and the page names the
# row as the Devices page names the node
WB = open(os.path.join(SRC, "httpd", "sysdeps", "web-broadcom-am.c"), encoding="utf-8").read()
WC = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8").read()
check("httpd: reaper_node_of_sta() walks the node table (station MACs -> the node's LAN MAC), with a no-cfgsync stub",
      "int reaper_node_of_sta(const char *mac, char *out, size_t n)\n{" in WC and "memcmp(tbl->sta6g[i], mb, 6) == 0) {" in WC
      and "int reaper_node_of_sta(const char *mac, char *out, size_t n) { (void)mac; if (n) out[0] = '\\0'; return 0; }" in WC)
check("page (owner, 2026-11-07): a node row keeps its node; its empty IP cell says 'AiMesh Node' (the stock token, every pack), a device's address is shown as before",
      "node: r[14] || ''," in W and "(r.ip ? hx(r.ip) : r.node ? '<span class=\"tag\">' + hx(`<#AiMesh_Node#>`) + '</span>' : '-')" in W
      and "hx(r.ip || '-')" not in W)
check("httpd: every client row ends with the node field (the four closers), from the station MAC as associated",
      WB.count('\\"%s\\",%s],", nodemac, rtx);') == 3 and '"\\"%d\\",\\"%s\\",%s],", guestvlan, nodemac, rtx);' in WB
      and '"\\"\\",\\"%s\\",%s],", nodemac, rtx);' in WB and "strlcpy(rawea, ea, sizeof(rawea));" in WB
      and "if (!reaper_node_of_sta(rawea, nodemac, sizeof(nodemac)) && strcmp(rawea, ea))" in WB
      and '"\\"\\",\\"\\"],"' not in WB and '"\\"Main BSS\\",\\"\\"],"' not in WB)
if nm and shutil.which("node"):
    NJS = nm.group(0) + r"""
var ReaperNames = {byMac: function(m, fb){ return ({'00:00:5e:00:53:01': 'Attic node', '00:00:5e:00:53:10': 'Phone'})[String(m).toLowerCase()] || fb; },
                   byIp: function(ip, fb){ return ({'192.0.2.7': 'By address'})[ip] || fb; }};
console.log(JSON.stringify([nameOf('00:00:5e:00:53:22', '', '*', '00:00:5E:00:53:01'), nameOf('00:00:5e:00:53:10', '', 'lease', '00:00:5E:00:53:01'),
  nameOf('00:00:5e:00:53:23', '192.0.2.7', '*', ''), nameOf('00:00:5e:00:53:24', '', 'host', ''), nameOf('00:00:5e:00:53:25', '', '*', ''), nameOf('00:00:5e:00:53:26', '', '*', undefined)]));
"""
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(NJS)
    rn = subprocess.run([shutil.which("node"), jp], capture_output=True, text=True); os.unlink(jp)
    try:
        on = json.loads(rn.stdout)
    except Exception:
        on = None
    check("nameOf (node): a backhaul station takes its node's name; a device's own name wins; address, lease, none, no field",
          on == ["Attic node", "Phone", "By address", "host", "", ""], (rn.stderr[-200:], on))

m = re.search(r"\nvar RANK = .*?\n}\n(?=function netHtml\()", W, re.S)
check("nets() found", m is not None)
node = shutil.which("node")
if m and node:
    CASES = r"""
var out = {};
function cl(name, tag, vlan){ return {name: name, tag: tag, vlan: vlan || ''}; }
function view(ns){ return ns.map(function(n){ return [n.kind, n.name, n.type, n.vlan, n.bssid, n.list.map(function(c){ return c.name; })]; }); }
var VSSID = [["Home's \\", 'Guests', 'Old'], ['Home5', 'IoT', ''], ['', '', '', ''], ['Main3', 'Guests', 'Things']];
var VON = [['1', '1', '0'], ['1', '1', ''], ['0', '', ''], ['1', '1', '1']];
/* a migrated box: the main network is a MAINFH profile on wlN.1, wlN the hidden backhaul carrier */
var SDN_RL = '<3>MAINFH>1>0>0>1', NETTYPE = {}, HAS_PROF = false, MIGRATED = true, PSSID = ['', '', '', ''];
var NETKEY = {}, MAINSSID = {}, HAS_MAIN = false;
var HASH = '6b1c2a0f9e8d7c6b5a4f3e2d1c0b9a88';
out.ap = view(nets(0, [HASH, '0', '0', '-92', '6/20', 'AA:00', '12', 'AP'],
  [cl('node', 'Main BSS'), cl('phone', ''), cl('visitor', 'Guests', '52'), cl('tv', 'Lab', '60')]));
out.same = view(nets(1, ['Home5', '0', '0', '-92', '36/160', 'BB:00', '3', 'AP'], []));
out.off = view(nets(2, ['Primary', '0', '0', '-92', '37/320', 'CC:00', '1', 'AP'], [cl('phone', 'Main BSS')]));
out.bridge = view(nets(1, ['Upstream', '-60', '30', '-95', '36/160', 'BB:00', '3', 'Media Bridge'], []));
out.rep = view(nets(1, ['Upstream', '-60', '30', '-95', '36/160', 'BB:00', '3', 'Repeater ( SSID local: Home5 )'], [cl('phone', '')]));
/* a router with Guest Network Pro profiles: main + guest + IoT (the field case); a client on an unprofiled name */
SDN_RL = '<1>Guest>1>2>2>1<2>IoT>1>3>3>2<3>MAINFH>1>0>0>1'; NETTYPE = {Guests: 'GUEST', Things: 'IOT'}; HAS_PROF = true;
out.sdn = view(nets(3, ['Main3', '0', '0', '-92', '36/160', 'DD:00', '3', 'AP'], [cl('cam', 'Things', '53'), cl('x', 'Other')]));
/* 2026-11-11 (field: a Guest Portal network shown as "Main network"): the main network (MAINFH "Main3") does not use
   radio 2; the portal took that radio's wlN.1, so httpd tags its clients "" - its box is the portal's, not a main box */
var SV = [VSSID[2], VON[2], NETTYPE, NETKEY];
VSSID[2] = ['Free WiFi', '', '']; VON[2] = ['1', '', '']; NETTYPE = {Guests: 'GUEST', Things: 'IOT', 'Free WiFi': 'PORTAL'};
NETKEY = {Guests: 'Guest', Things: 'IoT', 'Free WiFi': 'Portal'}; MAINSSID = {Main3: 1}; HAS_MAIN = true;
out.portal = view(nets(2, ['Free WiFi', '0', '0', '-92', '6g69/320', 'EE:00', '1', 'AP'], [cl('guestphone', '')]));
out.portalkey = nets(2, ['Free WiFi', '0', '0', '-92', '6g69/320', 'EE:00', '1', 'AP'], []).map(function(n){ return n.tk; });
/* the main radio is unchanged: its wlN.1 is the MAINFH network */
out.mainstill = view(nets(3, ['Main3', '0', '0', '-92', '36/160', 'DD:00', '3', 'AP'], [cl('phone', '')]));
VSSID[2] = SV[0]; VON[2] = SV[1]; NETTYPE = SV[2]; NETKEY = SV[3]; MAINSSID = {}; HAS_MAIN = false;
/* NOT migrated (no MAINFH row - the field GT-BE98): main on the primary wlN, guest on wlN.1, IoT on wlN.2; httpd reads
   the radio SSID / BSSID from wlN.1 (the guest) and tags wlN's clients "Main BSS", wlN.1's "" */
MIGRATED = false; SDN_RL = '<1>Guest>1>2>2>1<2>IoT>1>3>3>2'; NETTYPE = {'Home-Guest': 'GUEST', 'Home-IoT': 'IOT'}; HAS_PROF = true;
PSSID = ['Home', '', '', '']; VSSID[0] = ['Home-Guest', 'Home-IoT', '']; VON[0] = ['1', '1', '0'];
out.un = view(nets(0, ['Home-Guest', '0', '0', '-92', '6/20', 'GG:00', '12', 'AP'], [cl('phone', 'Main BSS'), cl('tablet', '', '52'), cl('cam', 'Home-IoT', '53')]));
/* the IoT network on a schedule, off right now (wlN.2 disabled): no IoT box, nothing shifts */
VON[0] = ['1', '0', '0'];
out.sched = view(nets(0, ['Home-Guest', '0', '0', '-92', '6/20', 'GG:00', '12', 'AP'], [cl('phone', 'Main BSS')]));
/* not migrated and no profile list: everything from wlN.1 up is a guest network (the stock layout) */
NETTYPE = {}; HAS_PROF = false; VON[0] = ['1', '1', '0'];
out.unbare = view(nets(0, ['Home-Guest', '0', '0', '-92', '6/20', 'GG:00', '12', 'AP'], []));
console.log(JSON.stringify(out));
"""
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(m.group(0) + CASES)
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try:
        o = json.loads(r.stdout)
    except ValueError:
        o = {}
        check("nets() runs", False, r.stderr[-300:])
    if o:
        G = "<#Guest_Network#>"   # the token as the page source holds it (the dict fills it in on the router)
        check("AP: main (wlN.1 name) first, then the other networks in slot order, then a client-only network, backhaul last",
              o["ap"] == [["main", "Home's \\", "", "", "", ["phone"]], ["net", "Guests", G, "52", "", ["visitor"]],
                          ["net", "Lab", "", "60", "", ["tv"]], ["bh", "", "", "", "AA:00", ["node"]]], o["ap"])
        check("AP: the main box and an enabled network show with no clients; the radio BSSID goes to the main box it names",
              o["same"] == [["main", "Home5", "", "", "BB:00", []], ["net", "IoT", G, "", "", []]], o["same"])
        check("wlN.1 off: the primary is the main network (its clients, its name, its BSSID)",
              o["off"] == [["main", "Primary", "", "", "CC:00", ["phone"]]], o["off"])
        check("Media Bridge: no boxes", o["bridge"] == [], o["bridge"])
        check("Repeater: the local network (wlN.1) is the main box; no BSSID moved out of the radio facts",
              o["rep"] == [["main", "Home5", "", "", "", ["phone"]], ["net", "IoT", G, "", "", []]], o["rep"])
        check("profiles: main + guest + IoT each get their own box and label; an unprofiled name gets no guest label",
              o["sdn"] == [["main", "Main3", "", "", "DD:00", []], ["net", "Guests", "GUEST", "", "", []],
                           ["net", "Things", "IOT", "53", "", ["cam"]], ["net", "Other", "", "", "", ["x"]]], o["sdn"])
        check("field 2026-11-11: a portal on a radio the main network does not use (its wlN.1) is the portal's box with "
              "its type, not 'Main network'; its chip key is Portal (blue)",
              o["portal"] == [["net", "Free WiFi", "PORTAL", "", "EE:00", ["guestphone"]]] and o["portalkey"] == ["Portal"], (o["portal"], o.get("portalkey")))
        check("...and the main network's own radio still shows its main box",
              o["mainstill"] == [["main", "Main3", "", "", "DD:00", ["phone"]], ["net", "Guests", "GUEST", "", "", []],
                                 ["net", "Things", "IOT", "", "", []]], o["mainstill"])
        check("not migrated (field GT-BE98): main is the primary wlN by its own name, then the guest on wlN.1, the IoT on "
              "wlN.2; the BSSID goes to the guest box whose SSID httpd read; no backhaul box",
              o["un"] == [["main", "Home", "", "", "", ["phone"]], ["net", "Home-Guest", "GUEST", "52", "GG:00", ["tablet"]],
                          ["net", "Home-IoT", "IOT", "53", "", ["cam"]]], o["un"])
        check("a scheduled network that is off has no box; the others keep their places",
              o["sched"] == [["main", "Home", "", "", "", ["phone"]], ["net", "Home-Guest", "GUEST", "", "GG:00", []]], o["sched"])
        check("not migrated, no profile list: wlN.1 and up are guest networks",
              o["unbare"] == [["main", "Home", "", "", "", []], ["net", "Home-Guest", G, "", "GG:00", []],
                              ["net", "Home-IoT", G, "", "", []]], o["unbare"])
    if nm and node:
        NAMES = r"""
var N = {'00:00:5e:00:53:01': 'Kitchen speaker'}, I = {'192.168.50.9': 'Office PC'};
var ReaperNames = {byMac: function(m, fb){ return N[String(m).toLowerCase()] || fb; }, byIp: function(ip, fb){ return I[ip] || fb; }};
console.log(JSON.stringify([nameOf('00:00:5E:00:53:01', '192.168.50.8', 'esp-1a2b'), nameOf('00:00:5e:00:53:02', '192.168.50.9', 'android-77'),
  nameOf('00:00:5e:00:53:03', '192.168.50.10', 'android-77'), nameOf('00:00:5e:00:53:04', '', '*'), nameOf('00:00:5e:00:53:05', '', '')]));
"""
        fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
        open(jp, "w", encoding="utf-8").write(nm.group(0) + NAMES)
        r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
        try: got = json.loads(r.stdout)
        except ValueError: got = None
        check("names: your name over the device's own, by MAC then IP; the lease hostname only as the fallback; '*' is no name",
              got == ["Kitchen speaker", "Office PC", "android-77", "", ""], got or r.stderr[-200:])
elif not node:
    print("note: node not found - nets() run skipped")
# 2026-11-27 (owner, REAPER-WLRETRY): the retry column. httpd adds four driver counters after the node field (frames
# sent, their retransmissions, unicast frames received, those with the retry bit; empty without SCB stats) and the
# page shows Rx / Tx retries as a share of the frames. Tx is of every transmission (first tries + retries) because
# the driver counts each retransmission - retries alone can pass the frames sent.
# 2026-11-30 (owner, REAPER-WLDROP): a fifth counter, the frames given up on after every retry failed
# (tx_pkts_retry_exhausted). On the owner's mesh backhaul the retry share read 80% while 30% of the frames never
# arrived - the share alone does not say that. Five 10-digit fields need more than the old 64-byte buffer.
check("httpd: five counters follow the node field (retries x4 + frames given up on); five empty fields without SCB stats",
      'sta->tx_pkts_total, sta->tx_pkts_retries, sta->rx_ucast_pkts, sta->rx_pkts_retried,' in WB
      and 'sta->tx_pkts_retry_exhausted);' in WB
      and '"\\"%u\\",\\"%u\\",\\"%u\\",\\"%u\\",\\"%u\\""' in WB and 'strlcpy(rtx, "\\"\\",\\"\\",\\"\\",\\"\\",\\"\\"", sizeof(rtx));' in WB
      and '#if (WL_STA_VER >= 4)' in WB and 'char rtx[96];' in WB)
check("page: Rx / Tx retries column (sorts by the Tx share, worst first) and its legend line, keys in every pack",
      "{k: 'retry', h: `<#RLOG_108#>`, t: 'num'}" in W and "rtx: txPct(r[15], r[16]), rrx: rxPct(r[17], r[18])" in W
      and "hx(pctTxt(r.rrx) + ' / ' + pctTxt(r.rtx))" in W and "`<#RLOG_109#>`" in W
      and "k === 'retry' ? -1 : 1" in W
      and all(re.search(r"^RLOG_108=.+$", open(os.path.join(www, p), encoding="utf-8").read(), re.M)
              and re.search(r"^RLOG_109=.+$", open(os.path.join(www, p), encoding="utf-8").read(), re.M)
              for p in os.listdir(www) if p.endswith(".dict") and p != "temp.dict"))
fx = [m.group(0) for m in re.finditer(r"^function (txPct|rxPct|pctTxt)\(.*$", W, re.M)]
check("retry helpers found", len(fx) == 3, len(fx))
if node and len(fx) == 3:
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write("\n".join(fx) + r"""
var c = [['1475','1525','1036','213'], ['13126','1583','13673','306'], ['', '', '', ''], ['0','0','0','0'], ['10','0','5','9'],
         ['266841','93841','1201','1249'], ['474828','40613','135663','1531'], ['100','0','50','50']];
console.log(JSON.stringify(c.map(function(x){ return pctTxt(rxPct(x[2], x[3])) + ' / ' + pctTxt(txPct(x[0], x[1])); })));
""")
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    # 2026-12-08 (owner's AiMesh node): the 2.4 GHz backhaul row read Rx 100% - 1249 frames with the retry bit against
    # 1201 unicast frames. The retry-bit count takes in keep-alive / management frames and dropped duplicates, the
    # unicast count only delivered data: more retried than delivered is no share and reads '-' (legend RLOG_113).
    check("retry shares: lab rows 21% / 51% and 2.2% / 11%; no counters or no frames = '-'; more Rx retried than "
          "received = '-' (owner's node rows: - / 26% on 2.4 GHz, 1.1% / 7.9% on 5 GHz); equal counts = 100%",
          got == ["21% / 51%", "2.2% / 11%", "- / -", "- / -", "- / 0.0%", "- / 26%", "1.1% / 7.9%", "100% / 0.0%"], got or r.stderr[-200:])
check("page: the Rx '-' legend line between the retry and dropped lines, key in every pack on the line after RLOG_112",
      "hx(`<#RLOG_109#>`) + '</div><div class=\"legend\">' + hx(`<#RLOG_113#>`) + '</div><div class=\"legend\">' + hx(`<#RLOG_111#>`)" in W
      and "|| got <= 0 || retr > got ? NaN : 100 * retr / got; }" in W
      and all((lambda L: any(L[i].startswith("RLOG_112=") and L[i + 1].startswith("RLOG_113=") and len(L[i + 1]) > 60
                             for i in range(len(L) - 1)))(open(os.path.join(www, p), encoding="utf-8").read().split("\n"))
              for p in packs))
check("page: the dropped share under the retry shares (from 0.1%), its legend line, both keys in every pack",
      "rtx: txPct(r[15], r[16]), rrx: rxPct(r[17], r[18]), drop: dropPct(r[15], r[19])};" in W
      and "(r.drop >= 0.1 ? '<span class=\"sub2 drop\">' + hx(`<#RLOG_110#>` + ' ' + pctTxt(r.drop)) + '</span>' : '') +" in W
      and "<div class=\"legend\">' + hx(`<#RLOG_111#>`) + '</div>';" in W and ".rtab td .sub2.drop{color:var(--amber)}" in W
      and all(re.search(r"^RLOG_110=.+$", open(os.path.join(www, p), encoding="utf-8").read(), re.M)
              and re.search(r"^RLOG_111=.+$", open(os.path.join(www, p), encoding="utf-8").read(), re.M)
              for p in os.listdir(www) if p.endswith(".dict") and p != "temp.dict"))
dx = [m.group(0) for m in re.finditer(r"^function (dropPct|pctTxt)\(.*$", W, re.M)]
check("dropped helper found", len(dx) == 2, len(dx))
if node and len(dx) == 2:
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write("\n".join(dx) + r"""
var c = [['139137','40088'], ['13126','0'], ['100000','40'], ['', ''], ['0','0'], ['10','25'], ['5000', undefined]];
console.log(JSON.stringify(c.map(function(x){ var d = dropPct(x[0], x[1]); return pctTxt(d) + (d >= 0.1 ? ' shown' : ''); })));
""")
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    check("dropped share: the owner's backhaul row reads 29%; none or under 0.1% is not shown; no counter (an older row) = '-'; capped at 100%",
          got == ["29% shown", "0.0%", "0.0%", "-", "-", "100% shown", "-"], got or r.stderr[-200:])
# 2026-12-01 (owner, REAPER-WLOG-NODES): the dashboard counted 16 devices and this page 8 - the radios here are the
# router's own, so a device on an AiMesh node never showed. A card per node after the radios, one box per band, from the
# live list the names already read (get_clientlist: amesh_papMac = the node, isWL = the band, rssi = what the node
# reports). The node sends no link rate or connected time (no column for either). The node's model / address: cfg_device_list.
check("nodes: the live list feeds the node cards (the names' own request, every 30 s); node table from cfg_device_list",
      "ReaperNames.refresh(CUSTOM_CL, function(cl){ if (cl) NODECL = nodeClients(cl); draw(); });" in W
      and "if (Date.now() - NAMES_AT < 30000) return;" in W
      and "U('<% nvram_char_to_ascii(\"\",\"cfg_device_list\"); %>')" in W and 'nvram_get_js("lan_hwaddr")' in W)
check("nodes: cards after the radios, none before the first live list; a device a radio lists is not repeated; the "
      "count includes node devices; the legend line only with nodes",
      "list.forEach(function(c){ seen[String(c.mac).toUpperCase()] = 1; });" in W
      and "if (NODECL) nodes = NODE_ORDER.concat(" in W
      and "var l = (NODECL[m] || []).filter(function(c){ return !seen[c.mac]; });" in W
      and "q('count').textContent = (total + nn) + ' ' + `<#RLOG_86#>`;" in W
      and "if (nodes.length) h += '<div class=\"legend\">' + hx(`<#RLOG_112#>`) + '</div>';" in W)
nh = re.search(r"\nfunction nodeHtml\(m, list\)\{.*?\n\}\n", W, re.S)
check("nodeHtml() found", nh is not None)
if nh:
    raw = re.findall(r"\+ (?:r|x|c)\.(?!length\b|k\b)\w+|\+ (?:r|x)\[\d\]|\+ NODE_\w+\[", nh.group(0))
    check("nodes: every value a node or the live list supplies goes through hx() (no raw cell text)",
          not raw and "hx(`<#AiMesh_Node#>` + ': ' + nodeTitle(m))" in nh.group(0) and "(r.ip ? hx(r.ip) : '-')" in nh.group(0), raw)
    check("nodes: the stock tokens for the title / address / MAC / empty / band count (every pack carries them)",
          all(t in nh.group(0) for t in ("`<#AiMesh_Node#>`", "`<#RLOG_51#>`", "`<#RLOG_52#>`", "`<#RLOG_84#>`", "`<#RLOG_86#>`")))
lock = []
for p in packs:
    L = open(os.path.join(www, p), encoding="utf-8").read().split("\n")
    i1 = [i for i, s in enumerate(L) if s.startswith("RLOG_111=")]; i2 = [i for i, s in enumerate(L) if s.startswith("RLOG_112=")]
    if len(i1) != 1 or len(i2) != 1 or i2[0] != i1[0] + 1 or len(L[i2[0]]) < 30: lock.append(p)
check("RLOG_112 in all 25 packs, on the line right after RLOG_111 (packs stay in line lockstep)", len(packs) == 25 and not lock, lock[:6])
nb = re.search(r"\nvar NODE_MODEL = .*?\n\}\);\n", W, re.S)
nc = re.search(r"\nvar MACRE = [^\n]*\n", W)
nf = re.search(r"\nvar WLBAND = .*?\n  return by;\n\}\n", W, re.S)
nt = re.search(r"\nfunction nodeTitle\(m\)\{.*?\n\}\n", W, re.S)
sc = re.search(r"^function secs\(.*$", W, re.M)
check("node helpers found (cfg_device_list parser, MACRE, nodeClients, nodeTitle, secs)", all((nb, nc, nf, nt, sc)))
if node and all((nb, nc, nf, nt, sc)):
    parser = re.sub(r"U\('<% nvram_char_to_ascii\(\"\",\"cfg_device_list\"\); %>'\)", "CFGDL", nb.group(0))
    NJS = ("var LANMAC = '00:00:5E:00:53:F0';\n" + nc.group(0) + sc.group(0) + "\n"
           "var CFGDL = '<RT-AX58U>192.0.2.202>00:00:5E:00:53:10>0<RT-BE96U>192.0.2.1>00:00:5e:00:53:f0>1<junk<RP-BE58>192.0.2.9>00:00:5e:00:53:10>1';\n"
           + parser + nf.group(0) + nt.group(0) + r"""
var P = '00:00:5E:00:53:10';
function d(mac, o){ var r = {mac: mac, ip: '', isWL: '2', rssi: '', amesh_isReClient: '1', amesh_papMac: P, isOnline: '1', curTx: '', curRx: '', wlConnectTime: ''}; for (var k in o) r[k] = o[k]; return r; }
var L = [d('00:00:5E:00:53:A1', {ip: '192.0.2.8', isWL: '1', rssi: '-51'}),
  d('00:00:5E:00:53:A2', {ip: '192.0.2.109', rssi: '0', curTx: '0', curRx: '0.0'}),
  d('00:00:5e:00:53:a3', {ip: '192.0.2.36', isWL: '4', rssi: '-73', curTx: '433', curRx: '650', wlConnectTime: '01:02:03'}),
  d('00:00:5E:00:53:A4', {amesh_papMac: '00:00:5e:00:53:f0'}),
  d('00:00:5E:00:53:A5', {isWL: '0'}), d('00:00:5E:00:53:10', {amesh_isRe: '1'}), d('00:00:5E:00:53:A6', {isOnline: '0'}),
  d('00:00:5E:00:53:A7', {amesh_papMac: 'node'}), d('00:00:5E:00:53:A8', {amesh_isReClient: undefined}), d('not-a-mac', {}),
  d('00:00:5E:00:53:A9', {isWL: '9'})];
var cl = {maclist: L.map(function(x){ return x.mac; })}; L.forEach(function(x){ cl[x.mac] = x; });
var by = nodeClients(cl), out = {};
Object.keys(by).forEach(function(k){ out[k] = by[k].map(function(c){ return [c.mac, c.ip, c.band, isNaN(c.rssi) ? null : c.rssi, Object.keys(c).sort().join(',')]; }); });
var ReaperNames = {byMac: function(m, fb){ return ({'00:00:5e:00:53:10': 'Attic', '00:00:5e:00:53:b1': 'RT-AX58U'})[String(m).toLowerCase()] || fb; }};
NODE_MODEL['00:00:5E:00:53:B1'] = 'RT-AX58U';
console.log(JSON.stringify({by: out, order: NODE_ORDER, model: NODE_MODEL[P], ip: NODE_IP[P], none: nodeClients(null), bad: nodeClients({maclist: 'x'}),
  titles: [nodeTitle(P), nodeTitle('00:00:5E:00:53:B1'), nodeTitle('00:00:5E:00:53:B2')]}));
""")
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(NJS)
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    check("cfg_device_list: the node's model and address; this router's own row, a broken row and a repeated MAC skipped",
          got is not None and got["order"] == ["00:00:5E:00:53:10"] and got["model"] == "RT-AX58U" and got["ip"] == "192.0.2.202",
          got or r.stderr[-300:])
    # 2026-12-08 (owner): no link-rate fields on a node row (the node never sends one; the column is gone).
    # 2026-12-09 (owner, REAPER-WLOG-NODECOLS): no connected-time fields either - a row is mac / ip / band / rssi only
    check("nodeClients (shaped like the owner's node, 2026-12-01): band from isWL, the node's rssi, an upper-case MAC; rssi 0 = "
          "none; a row holds mac / ip / band / rssi and nothing else; this router's own devices, wired, the node "
          "itself, offline, a bad node MAC, no node mark, a bad MAC and an unknown band are all left out",
          got is not None and got["by"] == {"00:00:5E:00:53:10": [
              ["00:00:5E:00:53:A1", "192.0.2.8", "2.4 GHz", -51, "band,ip,mac,rssi"],
              ["00:00:5E:00:53:A2", "192.0.2.109", "5 GHz", None, "band,ip,mac,rssi"],
              ["00:00:5E:00:53:A3", "192.0.2.36", "6 GHz", -73, "band,ip,mac,rssi"]]}
          and got["none"] == {} and got["bad"] == {}, got or r.stderr[-300:])
    check("node title: your name with the model when they differ, the name alone when it is the model, the MAC when unknown",
          got is not None and got["titles"] == ["Attic (RT-AX58U)", "RT-AX58U", "00:00:5E:00:53:B2"], got and got.get("titles"))
print("%d failure(s)" % len(fails))
for f in fails: print("  " + f)
sys.exit(1 if fails else 0)
