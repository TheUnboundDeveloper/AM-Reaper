#!/usr/bin/env python3
"""AiMesh node clients: Gatekeeper / Devices no longer call them Wired; the Wireless Log node cards show what the node
reports and nothing else.

Owner 2026-12-08 (Lab read of the RT-BE96U): two iPhones on the RT-AX92U node read "Wired" on Gatekeeper and Devices.
gkd scan_wl() swept the ROUTER's radios only, so every node client (it reaches br0 through a mesh backhaul port) was
"online, on no wl BSS, no band" = wired for good; httpd relabelled it only while it was in the node's live report, and a
dozing iPhone drops out of it. The stock Wi-Fi client tracker /jffs/wlcnt.json (wlc_monitor) holds every Wi-Fi client
of the mesh - start / end / alive - router and node alike.

  REAPER-GK-MESHBAND (gkd/gkd.c): each sweep also reads cfg_mnt's live list (band from the key's leading digit, the
    station key or its mld_mac) and the tracker (alive = Wi-Fi); our own radios first, the node's wired list wins.
  REAPER-WLOG-NODECOLS (httpd/web.c + www/Reaper_WLog.asp, 2026-12-09): node cards are name / address / MAC / signal.
    No Rx / Tx Mbps column (the node never sends a link rate) and no Connected column: test images _r5.._r7 filled it
    from the tracker's start, which is when the new-device notifier first counted the device as present, not when it
    associated (owner's node: 207 h to 1258 h for devices that had joined minutes before). The endpoint no longer
    carries the tracker; legend RLOG_112 is the committed wording without "(shown as -)", in 25 packs.

The gkd part is lifted from the tree and compiled on the host with the tree's own json-c sources.
Exit 0 pass, 1 fail, 77 skipped (no router source tree; the compiled parts need gcc, the page part node).
"""
import glob, json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "gkd", "gkd.c")):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
def read(rel): return open(os.path.join(SRC, rel), encoding="utf-8", errors="replace").read()
G, W, P = read("gkd/gkd.c"), read("httpd/web.c"), read("www/Reaper_WLog.asp")
GM, RM = read("gkd/Makefile"), read("Makefile")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# ---------------------------------------------------------------- gkd: source shape
check("gkd links json-c (include path, library, build order after json-c)",
      "CFLAGS\t+= -I$(TOP)/json-c" in GM and "LDFLAGS += -L$(TOP)/json-c/.libs -ljson-c" in GM
      and "gkd: nvram$(BCMEX)$(EX7) shared json-c\n" in RM and "#include <json.h>" in G)
check("gkd: the mesh pass runs after our own radios' sweep, before the wired derivation, which now also spares mesh_hit",
      G.find("\tclosedir(dh);\n\tscan_mesh();") > 0
      and "if (devs[i].online && !devs[i].wl_hit && !devs[i].mesh_hit && !devs[i].band[0])" in G
      and "devs[i].wl_hit = devs[i].mesh_hit = 0;" in G)
check("gkd: cfg_mnt's own lock names and paths (allwevent, wiredclientlist), the tracker read without a lock",
      'gk_json_file(GK_ALLW_JSON, "allwevent")' in G and 'gk_json_file(GK_WIRED_JSON, "wiredclientlist")' in G
      and "gk_json_file(GK_WLCNT_JSON, NULL)" in G and '"/tmp/allwclientlist.json"' in G and '"/jffs/wlcnt.json"' in G)

CC = shutil.which("gcc") or shutil.which("cc")
JC = os.path.join(SRC, "json-c")
jsrc = [f for f in sorted(glob.glob(os.path.join(JC, "*.c"))) if os.path.basename(f) != "libjson.c"]
work = tempfile.mkdtemp(prefix="meshcl_")
try:
    if CC and jsrc:
        # ---- gkd mesh pass, lifted
        ty = re.search(r"\ntypedef struct \{\n\tchar mac\[18\];.*?\n\} dev_t_gk;\n", G, re.S)
        vm = re.search(r"\nstatic int valid_mac\(const char \*m\)\n\{.*?\n\}\n", G, re.S)
        fd = re.search(r"\nstatic dev_t_gk \*find_dev\(const char \*mac\)\n\{.*?\n\}\n", G, re.S)
        mb = re.search(r"/\* REAPER-GK-MESHBAND begin.*?/\* REAPER-GK-MESHBAND end \*/\n", G, re.S)
        check("gkd: the struct, valid_mac, find_dev and the mesh block can be cut out", all((ty, vm, fd, mb)))
        if all((ty, vm, fd, mb)):
            allw = os.path.join(work, "allw.json"); wired = os.path.join(work, "wired.json"); cnt = os.path.join(work, "wlcnt.json")
            h = ('#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <strings.h>\n#include <ctype.h>\n#include <json.h>\n'
                 '#define GK_ALLW_JSON "%s"\n#define GK_WIRED_JSON "%s"\n#define GK_WLCNT_JSON "%s"\n#define MAX_DEV 32\n'
                 'static int locks; static int file_lock(char *t){ (void)t; return ++locks; } static void file_unlock(int l){ (void)l; }\n'
                 % (allw, wired, cnt)) + ty.group(0) + "static dev_t_gk devs[MAX_DEV];\nstatic int ndev = 0;\n" + vm.group(0) + fd.group(0) + mb.group(0) + r'''
int main(int argc, char **argv){
	int i;
	for (i = 1; i < argc; i++) {	/* MAC[=band[=wired[=wlhit]]] */
		char *e = strchr(argv[i], '='), *f;
		dev_t_gk *d = &devs[ndev++];
		memset(d, 0, sizeof(*d)); d->online = 1;
		snprintf(d->mac, sizeof(d->mac), "%.*s", e ? (int)(e - argv[i]) : (int)strlen(argv[i]), argv[i]);
		if (e) { f = strchr(e + 1, '='); snprintf(d->band, sizeof(d->band), "%.*s", f ? (int)(f - e - 1) : (int)strlen(e + 1), e + 1);
			if (f) { d->wired = f[1] == '1'; if (f[2] == '=') d->wl_hit = f[3] == '1'; } }
	}
	scan_mesh();
	for (i = 0; i < ndev; i++) {
		dev_t_gk *d = &devs[i];
		int wired = d->wired || (d->online && !d->wl_hit && !d->mesh_hit && !d->band[0]);	/* the derivation scan_wl runs next */
		printf("%s%s|%s|%d|%d\n", i ? "" : "", d->mac, d->band, wired, d->mesh_hit);
	}
	return 0;
}
'''
            cp = os.path.join(work, "g.c"); bp = os.path.join(work, "g"); open(cp, "w").write(h)
            r = subprocess.run([CC, "-w", "-I" + JC, "-o", bp, cp] + jsrc, capture_output=True, text=True)
            check("gkd mesh pass compiles on the host with the tree's json-c", r.returncode == 0, r.stderr[-500:])
            if r.returncode == 0:
                N = "00:00:5E:00:53:10"; CAP = "00:00:5E:00:53:F0"
                json.dump({CAP: {"5G_1": {"00:00:5E:00:53:A1": {"ts": 1}}, "6G_1": {"00:00:5E:00:53:A2": {"ts": 1, "mld_mac": "00:00:5E:00:53:A3"}}},
                           N: {"2G": {"00:00:5E:00:53:A4": {"ts": 1}}, "5G": {"00:00:5E:00:53:A5": {"ts": 1}, "00:00:5E:00:53:A6": {"ts": 1}},
                               "junk": {"AA:AA:AA:AA:AA:AA": {}}, "5G1": "notanobject"}}, open(allw, "w"))
                json.dump({N: {"00:00:5E:00:53:A6": {"ip": "x"}}}, open(wired, "w"))
                json.dump({"00:00:5E:00:53:A7": {"start": 1796730251, "end": 0, "alive": 1},
                           "00:00:5E:00:53:A8": {"start": 1796725939, "end": 1796746279, "alive": 0},
                           "bad-mac": {"alive": 1}, "11:22:33:44:55:66": "x"}, open(cnt, "w"))
                def run(*devs):
                    o = subprocess.run([bp] + list(devs), capture_output=True, text=True).stdout.split()
                    return {l.split("|")[0]: l.split("|")[1:] for l in o}
                o = run("00:00:5E:00:53:A5", "00:00:5E:00:53:A4", "00:00:5E:00:53:A7==1", "00:00:5E:00:53:A8==1",
                        "00:00:5E:00:53:A6", "00:00:5E:00:53:A1=6=0=1", "00:00:5E:00:53:A3", "AA:AA:AA:AA:AA:AA", "00:00:5E:00:53:A9")
                check("node clients take the node's band (5 GHz watch, 2.4 GHz dryer) and are no longer wired",
                      o.get("00:00:5E:00:53:A5") == ["5", "0", "1"] and o.get("00:00:5E:00:53:A4") == ["2.4", "0", "1"], o)
                check("an iPhone the tracker holds alive (dozing, not in the node report) loses its stored Wired, band still unknown",
                      o.get("00:00:5E:00:53:A7") == ["", "0", "1"], o.get("00:00:5E:00:53:A7"))
                check("one the tracker says has left keeps its stored verdict", o.get("00:00:5E:00:53:A8") == ["", "1", "0"], o.get("00:00:5E:00:53:A8"))
                check("the node's wired list wins over its wireless list", o.get("00:00:5E:00:53:A6") == ["", "1", "0"], o.get("00:00:5E:00:53:A6"))
                check("our own radios' sweep wins over the mesh list (6 stays 6, not the list's 5)",
                      o.get("00:00:5E:00:53:A1") == ["6", "0", "0"], o.get("00:00:5E:00:53:A1"))
                check("an MLO client matched by its mld_mac", o.get("00:00:5E:00:53:A3") == ["6", "0", "1"], o.get("00:00:5E:00:53:A3"))
                check("an unknown band key and a cabled device the lists never name: untouched (wired by the derivation)",
                      o.get("AA:AA:AA:AA:AA:AA") == ["", "1", "0"] and o.get("00:00:5E:00:53:A9") == ["", "1", "0"], o)
                for f in (allw, wired, cnt): open(f, "w").write("[1,2")
                o = run("00:00:5E:00:53:A5", "00:00:5E:00:53:A7==1")
                check("unparsable lists: no pass runs, nothing changes, nothing crashes",
                      o.get("00:00:5E:00:53:A5") == ["", "1", "0"] and o.get("00:00:5E:00:53:A7") == ["", "1", "0"], o)
                for f in (allw, wired, cnt): open(f, "w").write("[1,2]")
                o = run("00:00:5E:00:53:A5")
                check("a list that parses but is not an object is refused (the foreach would dereference NULL)",
                      o.get("00:00:5E:00:53:A5") == ["", "1", "0"], o)

    else:
        print("note: no gcc or no json-c sources - the compiled parts are skipped")

    # ---------------------------------------------------------------- httpd + page: the tracker is NOT a connected time
    # 2026-12-09 (owner, on _r7): node cards read 207 h to 1258 h for devices that had joined the node minutes before.
    # The tracker's start is when the stock new-device notifier first counted the device as present; it carries over
    # reboots, roams and reconnects. REAPER-WLOG-NODECOLS: no tracker times in the endpoint, no Connected column.
    check("httpd: the status endpoint carries no tracker times (no reader of /jffs/wlcnt.json, plain write of the object)",
          "reaper_wlcnt_emit" not in W and "/jffs/wlcnt.json\"" not in W and '"wlcnt"' not in W
          and 'reaper_wl_json(txt, out) == 0)\n\t\tret = websWrite(wp, "%s", out);\n\telse\n\t\tret = websWrite(wp, "{}");' in W)
    nh = P[P.find("function nodeHtml"):P.find("function draw()")]
    nc = P[P.find("function nodeClients"):P.find("var SORT = ")]
    check("node cards: columns are name / address / MAC / signal - no Rx / Tx Mbps, no Connected",
          "var NCOLS = COLS.filter(function(c){ return /^(name|ip|mac|rssi)$/.test(c.k); });" in P
          and "hx((r.rx || '-') + ' / ' + (r.tx || '-'))" not in nh and "r.conn" not in nh and "c.time" not in nh
          and "hx(isNaN(r.rssi) ? '-' : r.rssi + ' dBm') + '</td></tr>';" in nh)
    check("node rows carry no rate or connected-time fields; nothing on the page reads the tracker",
          "curTx" not in nc and "wlConnectTime" not in nc and "own:" not in nc
          and "wlcnt" not in P.replace("/jffs/wlcnt.json start", "") and "DATA.w" not in P and "function hms(" not in P)
    check("parse() returns the three stock arrays only",
          "return {d: by('dataarray'), c: by('wificlients'), f: by('dfs_statusarray')};" in P)
    www = os.path.join(SRC, "www")
    packs = [f for f in os.listdir(www) if f.endswith(".dict") and f != "temp.dict"]
    txt = {p: open(os.path.join(www, p), encoding="utf-8").read() for p in packs}
    bad = [p for p in packs if not re.search(r"^RLOG_112=.{60,}$", txt[p], re.M)
           or re.search(r"^RLOG_112=.*-\s*[)）][.。]?$", txt[p], re.M)]
    en = re.search(r"^RLOG_112=(.*)$", txt.get("EN.dict", ""), re.M)
    check("legend RLOG_112: band and signal from the node, no link rate or connected time, no tracker, no '(shown as -)', 25 packs",
          len(packs) == 25 and not bad and en and "tracker" not in en.group(1)
          and en.group(1).endswith("The node sends each device's band and signal, not its link rate or connected time."), bad)
finally:
    shutil.rmtree(work, ignore_errors=True)

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: AiMesh node clients are Wi-Fi on Gatekeeper / Devices; node cards show only what the node reports")
