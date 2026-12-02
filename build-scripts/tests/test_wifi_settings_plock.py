#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Wireless > Settings: a puncturing setting the router runs can always be switched off (REAPER-PLOCK).

WHY. Field 2026-11-30 (owner's RT-BE96U, v3.8.7): 5 GHz on Auto bandwidth and Auto channel, "Minimum width on Auto"
off, Preamble puncturing stored as Dynamic. rc keeps the minimum width while puncturing is set, whatever the box says
(rc/reaper_bwfloor.c configured(), owner 2026-10-16), so the controller went on running Dynamic - but the page asked
for the box alone, locked the puncturing row, and a locked row keeps what is stored: choosing Disable was never a
change, Apply stayed grey. Unticking the box and choosing Disable in one Apply saved the box only.

WHAT IT DOES. Source checks on www/Reaper_WiFiSettings.asp, then a node run of the page's own functions (extracted,
never copied) on the owner's cases:
  - the page's rule for "the minimum width is on" is rc's rule (pinned on both sides);
  - a row that cannot be used now but holds a stored setting is parked - it offers that setting and Disable - and
    Disable composes the empty value, a change Apply posts;
  - the Minimum-width box is display-locked while puncturing is set and is never written by that lock;
  - Apply names a change the admin made that another change then locked;
  - the five new texts are in every language pack;
  - the census of parked locks in syncLocks() is the audited one (docs/backlog note wifi-settings-locks-2026-11-30:
    every parked key but puncturing is a stock setting the driver ignores in that state, or one rc reports inactive).
Exit 0 pass, 1 fail, 77 skipped.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Reaper_WiFiSettings.asp")
if not SRC or not os.path.isfile(P):
    print("SKIP: no router source tree with www/Reaper_WiFiSettings.asp"); sys.exit(77)
page = open(P, encoding="utf-8", errors="replace").read()
www = os.path.join(SRC, "www")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# ---- the rule on both sides
bf = os.path.join(SRC, "rc", "reaper_bwfloor.c")
check("rc: the minimum width is on when its box is 1 or puncturing is set (the rule the page mirrors)",
      os.path.isfile(bf) and 'static int configured(int u) { return !strcmp(unit_get(u, "bwfloor"), "1") || unit_get(u, "punct")[0] != 0; }'
      in open(bf, encoding="utf-8", errors="replace").read())
check("page: pFloor() uses the same rule - the box, or a stored puncturing setting",
      'function pFloor(u){ return curVal(u,"bw")==="0"&&composeChanspec(u)==="0"&&(floorBox(u)==="1"||nv(u,"punct")!==""); }' in page)
check("page: the box's own value is read past its display lock",
      'function floorBox(u){ var el=q(u,"bwfloor"); return el?(el._forced?String(el._parked):getVal(el)):nv(u,"bwfloor"); }' in page)

# ---- the row: parked, not locked, when a setting is stored
check("syncLocks: the row is hard-locked only when nothing is stored; else parked with the stored mode and Disable",
      'var po=pPark?[[pSt.mode,PMLAB[pSt.mode]],["off",PMLAB.off]]:pmodeOptions(u)' in page
      and 'setHardLock(pm,pls.lock&&!pPark,undefined,!pOK?WHY.eht:WHY.pwide);' in page and "pm._park=pPark;" in page
      and 'if(!pPark&&String(pm.value)==="fixed"&&pg.cs==="0") pm.value=pg.w?"follow":"off";' in page)
check("composePunct: a parked row keeps the stored value, or composes the empty value on Disable",
      'if(pm._park) return String(pm.value)==="off"?"":nv(u,"punct");' in page)
check("the slice and Dynamic rows stay locked under a parked mode row",
      'var pmL=pm._hardLock||pPark;' in page and 'setHardLock(ps,pmL||pmv==="off"||pmv==="dynamic"' in page
      and 'var isDyn=(String(pm.value)==="dynamic"&&!pmL)' in page and "pm._hardLock?(" not in page)
check("the parked cell says why and how to remove the setting (hover title), and looks parked",
      'pcell.title=(!pOK?WHY.eht:WHY.pwide)+" "+WHY.ppark;' in page and ".cell.parked .csel{border-style:dashed}" in page
      and "pfloor:`<#RWFP_144#>`,ppark:`<#RWFP_145#>`" in page)

# ---- the Minimum-width box
check("the Minimum-width box is display-locked at on while puncturing is set (Auto bandwidth + Auto channel only)",
      'if(fb&&bw==="0"&&ch==="0"){ var pOn=composePunct(u)!==""; setHardLock(fb,pOn,pOn?"1":undefined,WHY.pfloor); fb._noHeal=pOn; }' in page)
m = re.search(r'btn\.addEventListener\("click",function\(\)\{(.*?)\n  \}\);', page, re.S)
apply = m.group(1) if m else ""
check("the apply handler is found", bool(apply))
check("...and that lock is never written: the derived-heal pass skips it",
      'if(el.closest("[hidden]")||!el._hardLock||!el._forced||el._noHeal) return;' in apply)

# ---- Apply names what it cannot save
check("a control the admin changed is marked (switch click, select change, number input)",
      'var on=t.classList.toggle("on"); t._touched=true;' in page and "var el=e.target; el._touched=true;" in page
      and 'if(e.target.classList.contains("num")){ e.target._touched=true; recount(); }' in page)
g = apply[apply.find("var lost=[];"):apply.find("/* AiMesh parity")]
check("Apply lists the changed-then-locked settings and asks before sending anything",
      "if(!el._touched||!el._hardLock||el._noHeal||el.closest(\"[hidden]\")) return;" in g
      and "var cur=el._forced?String(el._parked):getVal(el);" in g and "if(cur===el._base) return;" in g
      and 'if(lost.length && !confirm(`<#RWFP_146#>`+"\\n\\n"+lost.join("\\n"))) return;' in g
      and apply.find("var lost=[];") < apply.find('var f=document.getElementById("applyform");'))

# ---- texts
packs = [p for p in os.listdir(www) if p.endswith(".dict") and p != "temp.dict"]
missing = [p + ":" + k for p in packs for k in ("RWFP_144", "RWFP_145", "RWFP_146")
           if not re.search(r"^%s=.+$" % k, open(os.path.join(www, p), encoding="utf-8").read(), re.M)]
check("RWFP_144 / 145 / 146 are in every language pack (%d)" % len(packs), len(packs) >= 25 and not missing, missing[:6])

# ---- census of parked locks (each one audited; a new one needs the same audit before this number moves)
sl = re.search(r"\n  function syncLocks\(u\)\{(.*?)\n  var chgN=", page, re.S)
sl = sl.group(1) if sl else ""
check("syncLocks() is found", bool(sl))
check("parked locks in syncLocks(): 18 (audited 2026-11-30 - only the puncturing rows had a router side that kept running)",
      sl.count(",undefined,") == 18, sl.count(",undefined,"))

# ---- node run of the page's own functions
def fn(name):
    i = page.find("\n  function %s(" % name)
    if i < 0: return None
    j = page.find("{", i); d = 0
    for k in range(j, len(page)):
        if page[k] == "{": d += 1
        elif page[k] == "}":
            d -= 1
            if d == 0: return page[i + 1:k + 1]
    return None

NAMES = ["buildTables", "parseChanspec", "nv", "q", "curVal", "isTog", "getVal", "composeChanspec", "pBlockStart", "floorBox",
         "pFloor", "pLockState", "pLiveW", "pGeo", "pParse", "composePunct", "punctDirty"]
src = {n: fn(n) for n in NAMES}
check("the page's functions are found for the run", all(src.values()), [n for n in NAMES if not src[n]])
node = shutil.which("node")
if node and all(src.values()):
    HARNESS = r"""
var NV = {}, C = {}, TB = {}, P5_80=[36,52,100,116,132,149,165], P5_160=[36,100,149];
var RADIOS = [{unit:0,band:"2.4",ifn:"wl0"},{unit:1,band:"5",ifn:"wl1"},{unit:2,band:"6",ifn:"wl2"}];
var document = {querySelector: function(s){ var m = /data-name="([^"]+)"/.exec(s); return m ? (C[m[1]] || null) : null; }};
function ctl(v){ return {value: v, classList: {contains: function(){ return false; }}}; }
TB[1] = buildTables(["36","40","44","48","149","153","157","161","36l","40u","149l","153u","36/80","40/80","44/80","48/80",
                     "149/80","153/80","157/80","161/80","36/160","40/160"]);
TB[2] = buildTables(["6g5","6g5/80","6g5/160","6g5/320-1","6g69","6g69/80","6g69/160","6g69/320-1"]);
function setup(u, stored, be, bw, ch, box, mode){
  var p = "wl" + u + "_", d = pParse(stored);
  NV = {}; C = {}; NV[p + "punct"] = stored; NV[p + "11be"] = be; NV[p + "bwfloor"] = box;
  C[p + "bw"] = ctl(bw); C[p + "@chan"] = ctl(ch); C[p + "bw_160"] = ctl("0"); C[p + "@range"] = ctl("320-1"); C[p + "bwfloor"] = ctl(box);
  C[p + "@pmode"] = ctl(mode || d.mode); C[p + "@pslice"] = ctl(d.slice);
  C[p + "@pdyn"] = ctl(d.pre); C[p + "@psrc"] = ctl(d.src); C[p + "@pgain"] = ctl(d.gain); C[p + "@phold"] = ctl(d.hold);
}
/* what syncLocks() does with the verdict (pinned on the page source by the checks above) */
function sync(u){ var s = pLockState(u, true), pm = q(u, "@pmode"); pm._hardLock = s.lock && !s.park; pm._park = s.park; return s; }
function st(u){ var s = sync(u); return (s.lock ? (s.park ? "parked" : "locked") : "open") + " [" + composePunct(u) + "] " + (punctDirty(u) ? "dirty" : "clean"); }
var out = [];
/* A. the owner's radio: Auto / Auto, box off, Dynamic stored */
setup(1, "dyn|b|p|25|300", "1", "0", "0", "0"); out.push(st(1));
C["wl1_@pmode"].value = "off"; out.push(st(1));
/* B. box on, Dynamic stored; untick the box AND choose Disable in one go */
setup(1, "dyn|b|p|25|300", "1", "0", "0", "1"); C["wl1_bwfloor"].value = "0"; C["wl1_@pmode"].value = "off"; out.push(st(1));
/* C. nothing stored, box off: locked as before; a value left in the locked select is not a change */
setup(1, "", "1", "0", "0", "0"); out.push(st(1)); C["wl1_@pmode"].value = "dynamic"; out.push(st(1));
/* D. nothing stored, box on: open; choosing Dynamic composes the preset form */
setup(1, "", "1", "0", "0", "1", "dynamic"); out.push(st(1));
/* E. a fixed 40 MHz radio with a Follow pattern stored: parked; Disable removes it */
setup(1, "w80|0x2", "1", "2", "149", "0"); out.push(st(1)); C["wl1_@pmode"].value = "off"; out.push(st(1));
/* F. Wi-Fi 7 off on an 80 MHz radio with Dynamic stored: parked; Disable removes it */
setup(1, "dyn|c|p|0|0", "0", "3", "149", "0"); out.push(st(1)); C["wl1_@pmode"].value = "off"; out.push(st(1));
/* G. the owner's 6 GHz radio (box on, Dynamic with an idle-scan source): open and unchanged */
setup(2, "dyn|b|i|0|120", "1", "0", "0", "1"); out.push(st(2));
/* H. the box under its display lock (shows 1, own value 0) with nothing stored: the own value counts */
setup(1, "", "1", "0", "0", "0"); C["wl1_bwfloor"].value = "1"; C["wl1_bwfloor"]._forced = true; C["wl1_bwfloor"]._parked = "0"; out.push(st(1));
/* I. a Fixed pattern on a fixed 80 MHz channel: open, composed as stored */
setup(1, "149/80|0x2", "1", "3", "149", "0"); out.push(st(1));
console.log(JSON.stringify(out));
"""
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write("\n".join(src[n] for n in NAMES) + HARNESS)
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    want = ["open [dyn|b|p|25|300] clean", "open [] dirty",                 # A
            "open [] dirty",                                                # B
            "locked [] clean", "locked [] clean",                           # C
            "open [dyn|c|p|0|0] dirty",                                     # D
            "parked [w80|0x2] clean", "parked [] dirty",                    # E
            "parked [dyn|c|p|0|0] clean", "parked [] dirty",                # F
            "open [dyn|b|i|0|120] clean",                                   # G
            "locked [] clean",                                              # H
            "open [149/80|0x2] clean"]                                      # I
    check("run: the owner's radio is open and Disable is a change (A, B); nothing stored + box off stays locked (C, H); "
          "a stored setting on a radio that cannot use it is parked and Disable removes it (E, F); the rest unchanged (D, G, I)",
          got == want, "\n got %s\nwant %s\n%s" % (got, want, r.stderr[-300:]))
elif not node:
    print("note: node not found - the run of the page's functions is skipped")

if fails:
    print("\n%d FAILED" % len(fails))
    for f in fails: print("  " + f)
    sys.exit(1)
print("\nall checks passed")
