#!/usr/bin/env python3
"""REAPER-DASH-WIFINETS (2026-12-08, field suggestion 2026-12-06): the dashboard's Security Posture Wi-Fi row reads
the networks on the air.

The row read wlX_auth_mode_x / wlX_radio. On a model whose networks are Network-page profiles that radio-level BSS is
a hidden internal one (closed, 32-hex name); the networks people join are its VIFs. The owner's RT-BE96U (Lab read
2026-12-08): wl0/wl1/wl2 closed + 32-hex (psk2sae/psk2sae/sae), the main network on wl0.1/wl1.1/wl2.1 (psk2sae PMF
capable, 6 GHz sae PMF required), a WPA2-only PMF-off profile network on wl0.2/wl1.2, and wl0.4 = the AiMesh
onboarding BSS (obvif_cap_subunit 4, 32-hex name). The row said WPA2/WPA3 everywhere and never showed the WPA2-only
network or PMF. Now www/Main_ReaperDash.asp wifiNets() lists every enabled VIF except the onboarding one and any
32-hex-named BSS, plus the radio level where it is a visible network; one entry per name + mode + PMF with its bands;
nothing found = the radio-level reading as before. The VIF keys come through refreshPosture's appGet (the name via
nvram_char_to_ascii), which now also runs at load.

Exit 0 pass, 1 fail, 77 skipped (no router source tree; the run part needs node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Main_ReaperDash.asp") if SRC else ""
if not P or not os.path.isfile(P):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
D = open(P, encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

check("WL rows carry each radio's PMF, hidden flag and VIF list (wl0..wl3)",
      all(('mfp:<%% nvram_get_js("wl%d_mfp"); %%>, closed:<%% nvram_get_js("wl%d_closed"); %%>, vifs:<%% nvram_get_js("wl%d_vifs"); %%>' % (u, u, u)) in D
          for u in range(4)))
check("the onboarding subunit comes from obvif_cap_subunit; VIFD starts null",
      'var OBVIF = <% nvram_get_js("obvif_cap_subunit"); %>, VIFD = null;' in D)
i_r = D.find("function refreshPosture(){"); rp = D[i_r:D.find("\n}\n", i_r)]
check("refreshPosture asks for each VIF's enabled / mode / PMF and its name URL-encoded (nvram_char_to_ascii)",
      "hook.push('nvram_get('+v+'_bss_enabled)'); hook.push('nvram_get('+v+'_auth_mode_x)'); hook.push('nvram_get('+v+'_mfp)');" in rp
      and "hook.push('nvram_char_to_ascii(WLANConfig11b,'+v+'_ssid)');" in rp and "if(!/^wl[0-9]\\.[0-9]+$/.test(v)) return;" in rp
      and "sv=decodeURIComponent(sv||'')" in rp and "VIFD=vd;" in rp)
check("no password or profile security string is read (only mode, PMF, enabled and the name)",
      not re.search(r"wpa_psk|_security|_crypto|apg[0-9N]|apm[0-9N]", rp + D[D.find("function wifiNets("):D.find("function wifiNets(") + 2500]))
check("a failed first read lets the row fall back (VIFD = {}), a later failure keeps the last paint",
      "if(!ok){ if(VIFD===null){ VIFD={}; paintPosture(); } return; }" in rp)
check("refreshPosture also runs at load, right after the first paint",
      "    paintPosture();\n    refreshPosture();" in D)
check("the paint: one entry per network (name, bands, mode, PMF in the stock words), radios that are off, worst mode wins",
      "wn=wifiNets(WL, VIFD, OBVIF);" in D and "encParts.push((g.s?g.s+' ':'')+g.bands+' '+einf.t+(p?', PMF '+p:''));" in D
      and "`<#WLANConfig11b_x_mfp_opt2#>`" in D and "`<#WLANConfig11b_x_mfp_opt1#>`" in D and "`<#WLANConfig11b_WirelessCtrl_buttonname#>`" in D
      and "wn.off.forEach(function(l){ encParts.push(l+` <#RDSH_49#>`); });" in D
      and "for(var wi=0; wi<WL.length; wi++){" not in D[D.find("function paintPosture"):D.find("function paintPosture") + 6000])
# the hover title (reaperTips: a native title on an .rtip that is clipped) was fitted on load and resize only; the
# line is now filled after load by the async VIF read, so the paint re-fits it - and reaperTips is a declaration in
# the SAME script block, so the call during the first (parse-time) paint cannot throw
i_p, i_t = D.find("function paintPosture(){"), D.find("\nfunction reaperTips(){")
check("the Wi-Fi paint re-fits the hover title; reaperTips sits in the same script block as paintPosture",
      "encWorst);\n        reaperTips();" in D and 0 <= i_p < i_t and "</script>" not in D[i_p:i_t])
www = os.path.join(SRC, "www")
packs = [f for f in os.listdir(www) if f.endswith(".dict") and f != "temp.dict"]
check("the three stock PMF words are in every pack",
      len(packs) == 25 and all(all(re.search(r"^%s=.+$" % k, open(os.path.join(www, p), encoding="utf-8").read(), re.M)
                                   for k in ("WLANConfig11b_x_mfp_opt1", "WLANConfig11b_x_mfp_opt2", "WLANConfig11b_WirelessCtrl_buttonname"))
                               for p in packs))

m = re.search(r"\nfunction wifiNets\(wl, vifd, obvif\)\{.*?\n\}\n", D, re.S)
check("wifiNets() found", m is not None)
node = shutil.which("node")
if m and node:
    H = "0123456789abcdef0123456789ABCDEF"
    js = m.group(0) + r"""
var H = '%s';
function R(label, radio, auth, mfp, closed, ssid, vifs){ return {label: label, radio: radio, auth: auth, mfp: mfp, closed: closed, ssid: ssid, vifs: vifs}; }
function V(en, a, m, s){ return {en: en, a: a, m: m, s: s}; }
var owner = [R('2.4 GHz','1','psk2sae','1','1',H,'wl0.1 wl0.2 wl0.4'), R('5 GHz','1','psk2sae','1','1',H,'wl1.1 wl1.2'), R('6 GHz','1','sae','2','1',H,'wl2.1')];
var ovd = {'wl0.1': V('1','psk2sae','1','Home'), 'wl0.2': V('1','psk2','0','IoT01'), 'wl0.4': V('1','psk2','0',H),
           'wl1.1': V('1','psk2sae','1','Home'), 'wl1.2': V('1','psk2','0','IoT01'), 'wl2.1': V('1','sae','2','Home')};
function flat(r){ return r === null ? null : {nets: r.nets.map(function(g){ return [g.s, g.a, g.m, g.bands]; }), off: r.off}; }
var out = {};
out.owner = flat(wifiNets(owner, ovd, '4'));
out.pending = flat(wifiNets(owner, null, '4'));
out.failed = flat(wifiNets(owner, {}, '4'));
out.legacy = flat(wifiNets([R('2.4 GHz','1','psk2','0','0','HomeNet',''), R('5 GHz','0','psk2','0','0','HomeNet','')], null, ''));
out.openguest = flat(wifiNets([R('2.4 GHz','1','psk2sae','1','0','HomeNet','wl0.1 wl0.2')],
                     {'wl0.1': V('1','open','0','Guest'), 'wl0.2': V('0','open','0','Off')}, '4'));
out.obvifnamed = flat(wifiNets([R('2.4 GHz','1','psk2sae','1','1',H,'wl0.1 wl0.4')],
                      {'wl0.1': V('1','sae','2','Home'), 'wl0.4': V('1','open','0','Onboard')}, '4'));
out.dual5 = flat(wifiNets([R('5 GHz','1','sae','2','1',H,'wl1.1'), R('5 GHz (2)','1','sae','2','1',H,'wl2.1')],
                 {'wl1.1': V('1','sae','2','Home'), 'wl2.1': V('1','sae','2','Home')}, ''));
console.log(JSON.stringify(out));
""" % H
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(js)
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: o = json.loads(r.stdout)
    except ValueError: o = None
    check("wifiNets ran", o is not None, r.stderr[-400:])
    if o:
        check("owner's layout, weakest first: IoT01 2.4/5 GHz WPA2 PMF off, Home 2.4/5 GHz WPA2/WPA3 PMF capable, Home 6 GHz "
              "WPA3 PMF required; the hidden radio level and the onboarding BSS left out",
              o["owner"] == {"nets": [["IoT01", "psk2", "0", "2.4/5 GHz"], ["Home", "psk2sae", "1", "2.4/5 GHz"],
                                      ["Home", "sae", "2", "6 GHz"]], "off": []}, o["owner"])
        check("before the VIF read answers the row waits (null)", o["pending"] is None, o["pending"])
        check("a failed VIF read on a profile model falls back to the radio level (the old reading, no name)",
              o["failed"] == {"nets": [["", "psk2sae", "", "2.4/5 GHz"], ["", "sae", "", "6 GHz"]], "off": []}, o["failed"])
        check("a model without VIFs: the visible radio level with its name; a radio that is off is listed off",
              o["legacy"] == {"nets": [["HomeNet", "psk2", "0", "2.4 GHz"]], "off": ["5 GHz"]}, o["legacy"])
        check("an open guest network on a VIF shows first (and would set the red tag); a disabled VIF does not",
              o["openguest"] == {"nets": [["Guest", "open", "0", "2.4 GHz"], ["HomeNet", "psk2sae", "1", "2.4 GHz"]], "off": []}, o["openguest"])
        check("the onboarding subunit is left out whatever its name", o["obvifnamed"] == {"nets": [["Home", "sae", "2", "2.4 GHz"]], "off": []}, o["obvifnamed"])
        check("two radios on one band keep their own labels", o["dual5"] == {"nets": [["Home", "sae", "2", "5 GHz/5 GHz (2)"]], "off": []}, o["dual5"])
elif m:
    print("note: node not found - the run part is skipped")

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: the Wi-Fi posture row reads the networks on the air")
