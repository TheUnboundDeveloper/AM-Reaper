#!/usr/bin/env python3
"""System Info › Capabilities by name (owner, 2026-11-05).

WHY. The card printed the router's raw rc_support tokens: build markers (bcmhnd, nandflash, ...) and tokens for things
Reaper does not offer - the ASUS app, telemetry, EULA and ASUS-update hooks the firmware still sets for closed programs.
The owner: "things still shown that we have removed". The page now names the features Reaper offers and nothing else;
rc_support itself is untouched (AiMesh and closed programs read it).

WHAT IT CHECKS. The page maps tokens to names (CAPN) and shows only mapped ones, one chip per name, Wi-Fi 6 only on a
router that is not Wi-Fi 7; the removed tokens have no entry; every menu string the map reuses exists in all 25
language packs and is safe inside a JS template literal.
Exit 0 pass, 1 fail, 77 skipped.
"""
import os, re, sys
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Reaper_Sysinfo.asp")
if not SRC or not os.path.isfile(P):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
page = open(P, encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

m = re.search(r"  var CAPN=\{\n(.*?)\n  \};\n", page, re.S)
check("the page has the token -> name map", m)
body = m.group(1) if m else ""
keys = set(re.findall(r"(?:^|[\s,])'?([A-Za-z0-9_-]+)'?:", body))
for t in ("app", "appnet", "analytics", "eula", "update", "nordvpn", "bcmhnd", "nandflash", "no_finiwl"):
    check("no chip for '%s'" % t, t not in keys)
check("only mapped tokens are shown, one chip per name",
      "Object.prototype.hasOwnProperty.call(CAPN,c)" in page and "if(n && !seen[n]){ seen[n]=1; caps.push(n); }" in page
      and "caps.map(function(c){return '<span>'+esc(c)+'</span>';})" in page)
check("Wi-Fi 6 only where the router is not Wi-Fi 7", "if(tok.indexOf('wifi7')<0) CAPN['11AX']='Wi-Fi 6';" in page)
check("the raw token chips are gone", "split(/\\s+/).filter(Boolean).sort();" not in page)
check("page: plain ASCII", all(ord(c) < 0x7f for c in page))
# REAPER-SYSINFO-CAPS (owner 2026-12-12, "Package List = Capabilities"): Hardware QoS by its token; Reaper's own later
# features named by the page (built into every image), not by new rc_support tokens (the nvram wall: an over-long
# add_rc_support() fails silently and drops every later token); Aura only in a build with Aura lighting (httpd's
# reaper_aura hook since 2026-12-31, REAPER-AURA-ANCHOR; it was ui_support "ledg").
check("Hardware QoS: the token Reaper sets (hwqos_classful) has a name", "hwqos_classful:`<#RQOS_75#>`" in body)
bm = re.search(r"var BUILTIN=\[(.*?)\];", page)
builtin = re.findall(r"`<#([A-Za-z0-9_]+)#>`", bm.group(1)) if bm else []
check("built-in features: rules engine, Policy Routing, Wallguard, Dreadwatch, Alerts, Encrypted DNS",
      builtin == ["RFW_167", "RVR_00", "RSHD_00", "RDWT_00", "RALR_0", "RENC_00"], builtin)
check("Aura RGB only in a build with Aura lighting (the reaper_aura hook, not ui_support ledg)",
      "var rau={}; try{ rau=[<% reaper_aura(); %>][0]||{}; }catch(e){}" in page
      and "if(rau.on) BUILTIN.push(`<#BoostKey_Aura_RGB#>`);" in page and "ui.ledg" not in page)
check("built-in features only on a Reaper image, one chip per name",
      "if(tok.indexOf('reaper')>=0) BUILTIN.forEach(function(b){ var n=String(b).trim(); if(n && !seen[n]){ seen[n]=1; caps.push(n); } });" in page)
check("no page global for the ui_support reading (rp kit shadow trap): it lives inside the caps function",
      re.search(r"^var ui\b", page, re.M) is None)
init = ""
ip = os.path.join(SRC, "rc", "init.c")
if os.path.isfile(ip):
    init = open(ip, encoding="latin1").read()
check("rc_support does not grow for them (nvram wall): no add_rc_support for the built-in features",
      not re.search(r'add_rc_support\("(reaper_fw|reaper_pbr|wallguard|dreadwatch|reaper_alerts|ralerts|rednsd|reaper_aura)"\)', init))
used = sorted(set(re.findall(r"`<#([A-Za-z0-9_]+)#>`", body)) | set(builtin) | {"BoostKey_Aura_RGB"})
www = os.path.join(SRC, "www")
packs = sorted(f for f in os.listdir(www) if re.fullmatch(r"[A-Z]{2}\.dict", f))
bad = {}
for pk in packs:
    d = {}
    for l in open(os.path.join(www, pk), encoding="utf-8", errors="replace"):
        if "=" in l:
            k, v = l.rstrip("\n").split("=", 1); d.setdefault(k, v)
    for k in used:
        if k not in d or not d[k].strip() or "`" in d[k] or "${" in d[k]:
            bad.setdefault(pk, []).append(k)
check("every reused menu string (%d) is in all %d packs and safe in a template literal" % (len(used), len(packs)),
      len(packs) == 25 and not bad, bad)
print("%d failure(s)" % len(fails))
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
