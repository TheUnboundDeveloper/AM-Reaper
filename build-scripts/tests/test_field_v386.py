#!/usr/bin/env python3
"""Field feedback on v3.8.6 (2026-11-29): DDNS waits for the clock; an add-on's DHCP page has a file to mount over.

WHY THIS EXISTS.
1. REAPER-DDNS-CLOCK. wan_up() restarts DDNS as soon as the WAN is up. On some boots that is before the first time
   sync: the clock reads the factory date, the provider's certificate is "not yet valid", and the update went out
   anyway because start_ddns() wrote "broken-rtc = true" for inadyn (which then skips the date check). start_ddns()
   now returns until the clock is set (one log line per wait); the time-sync hook in rc/ntpd.c starts DDNS then.
2. REAPER-ADDON-MOUNT. An add-on that brings its own DHCP page (YazDHCP) mounts it over Advanced_DHCP_Content.asp.
   /www is read-only and that page no longer ships, so the mount had nothing to land on: no add-on page, nothing in
   the menu. The image now leaves a one-line stand-in at that address (httpd still answers it with the bounce to
   Reaper_LAN.asp - test_inject_pieces.py runs that). The add-on writes no menu entry for such a page, so httpd
   names the mounted-over pages (hook reaper_overlays) and the shell and the dashboard list them under Add-ons. The
   add-on may keep the manual assignments in its own files: Reaper_LAN.asp says so above its own list.

Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "services.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))
def rd(*p):
    return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def nocomment(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)

# ---------------------------------------------------------------- 1. DDNS waits for the clock
svc = rd("rc", "services.c")
a = svc.find("\nstart_ddns(char *caller, int isAidisk)\n")
b = svc.find("\nstop_ddns(", a + 1)
fn = nocomment(svc[a:b]) if 0 <= a < b else ""
check("start_ddns() found", bool(fn))
GATE = ('\t\tif (!nvram_get_int("ntp_ready")) {\n'
        '\t\t\tif (!nvram_match("ddns_clock_wait", "1")) {\n'
        '\t\t\t\treaper_log(LOG_INFO, log_title, "the clock is not set yet - the update starts as soon as it is");\n'
        '\t\t\t\tnvram_set("ddns_clock_wait", "1");\n'
        '\t\t\t}\n'
        '\t\t\treturn -1;\n'
        '\t\t}\n'
        '\t\tnvram_unset("ddns_clock_wait");\n')
check("the clock gate is there, once: return until ntp_ready, one log line per wait", fn.count(GATE) == 1)
g = fn.find(GATE)
check("the gate comes after the 'DDNS is off' return and before anything is reset or sent",
      0 <= fn.find('if (!nvram_get_int("ddns_enable_x")) {') < g < fn.find('nvram_set("ddns_check_retry", "10");')
      and g < fn.find("rwarden_ddns_seed();") and g < fn.find('killall_tk("inadyn")'))
check("inadyn is never told to skip the certificate date check (no broken-rtc line)", "broken-rtc" not in fn)
ntpd = nocomment(rd("rc", "ntpd.c"))
check("the time-sync hook still starts DDNS (the start the gate defers to)",
      re.search(r"stop_ddns\(\);\s*start_ddns\(NULL, 0\);", ntpd) is not None)
wd = nocomment(rd("rc", "watchdog.c"))
check("the watchdog's DDNS retry still stands down until the clock is set",
      'if (nvram_get_int("ntp_ready") != 1) {\n\t\tlogmessage("watchdog", "NTP time not sync, exit DDNS Retry.\\n");\n\t\treturn;' in wd)

# ---------------------------------------------------------------- 2. the stand-in and the add-on page
mk = rd("www", "Makefile")
RM = "\trm -f $(INSTALLDIR)/www/Advanced_DHCP_Content.asp\n"
PUT = "\tprintf '%s\\n' '<!DOCTYPE html><title>DHCP</title>' > $(INSTALLDIR)/www/Advanced_DHCP_Content.asp\n"
check("www/Makefile: the stock DHCP page is still removed, then a one-line stand-in is written at its address",
      mk.count(RM) == 1 and mk.count(PUT) == 1 and mk.find(PUT) > mk.find(RM))
check("www/Makefile: nothing removes the stand-in afterwards",
      "Advanced_DHCP_Content.asp" not in mk[mk.find(PUT) + len(PUT):])
check("the stand-in has no closing head tag and no script (httpd answers its address itself)",
      "</head>" not in PUT and "<script" not in PUT)

web = rd("httpd", "web.c")
check("httpd: hook reaper_overlays is registered and hands over to reaper_inject.c",
      web.count('\t{ "reaper_overlays", ej_reaper_overlays},') == 1
      and "static int ej_reaper_overlays(int eid, webs_t wp, int argc, char_t **argv)\n{\n\treturn reaper_overlay_names(wp);\n}" in web)
check("httpd: reaper_inject.h declares it", "int reaper_overlay_names(FILE *fp);" in rd("httpd", "reaper_inject.h"))

util = rd("www", "reaper_util.js")
check("reaper_util.js: ReaperAddons.setOverlays keeps page names only and fromText() lists them with the menu's add-ons",
      "function setOverlays(names, labels){" in util and "if(PAGE.test(String(names[i]))) OVL.push(String(names[i]));" in util
      and "e = entry({ url: OVL[oi], tabName: ovlLabel(OVL[oi]) }, []);" in util and "setOverlays: setOverlays };" in util
      and util.find("OVL[oi]") < util.find("return out.length ? { entries: out } : null;"))
CALL = "ReaperAddons.setOverlays([<% reaper_overlays(); %>], {'advanced_dhcp_content.asp': `<#menu5_2_2#>`});"
for page in ("reaper_shell.asp", "Main_ReaperDash.asp"):
    s = rd("www", page)
    check("%s hands the mounted-over pages to the Add-ons list before it reads the menu file" % page,
          s.count(CALL) == 1 and s.find(CALL) < s.rfind("/require/modules/menuTree.js"))

lan = rd("www", "Reaper_LAN.asp")
check("Reaper_LAN.asp: a notice above the manual assignments, hidden unless an add-on's DHCP page is mounted, with a link to it",
      lan.count('<div class="hint warn" id="resaddon" style="display:none"><#RLAN_59#> '
                '<a href="/reaper_shell.asp#Advanced_DHCP_Content.asp" target="_top"><#RLAN_60#></a></div>') == 1
      and "var DHCP_ADDON = false; try { DHCP_ADDON = [<% reaper_overlays(); %>].some(" in lan
      and "q('resaddon').style.display = DHCP_ADDON ? '' : 'none';" in lan
      and lan.find('id="resaddon"') < lan.find('id="r_static"'))
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if f.endswith(".dict") and f != "temp.dict")
bad = []
for f in packs:
    t = open(os.path.join(SRC, "www", f), "rb").read().decode("utf-8", "replace")
    for k in ("RLAN_59", "RLAN_60"):
        m = re.findall(r"^%s=(.+)$" % k, t, re.M)
        if len(m) != 1 or not m[0].strip():
            bad.append(f + ":" + k)
check("the two notice texts are in every language pack (%d packs)" % len(packs), len(packs) >= 20 and not bad, bad)

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
