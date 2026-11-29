#!/usr/bin/env python3
"""Two page rules from field reports (2026-11-28).

REAPER-TRAF-DIR. Traffic Analyzer showed download blue / upload green in the tiles and download green / upload red in
the chart directly below, so green meant two things. One pair everywhere a direction is drawn on the page: download =
var(--cb-data,var(--s1)) (blue), upload = var(--cb-alert,var(--jade)) (green); red stays for warnings. The colour
preview on Administration > System shows the same pair.

REAPER-HEAD-SCALE. On the AiMesh and Network pages the section headings were smaller and dimmer than the text under
them. A section heading is now larger than the item names under it, in the full text colour, and starts with a short
accent bar (the accent token, so colour-blind mode recolours it). The Network page's small label class keeps its size
inside dialogs and the wizard.

Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "www", "Reaper_Traffic.asp")):
    print("SKIP: no router source tree with www/Reaper_Traffic.asp (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def px(css, selector):
    """font-size of the first rule that starts with this selector text"""
    m = re.search(re.escape(selector) + r"\{[^}]*?font-size:([0-9.]+)px", css)
    return float(m.group(1)) if m else None

# ---------------------------------------------------------------- Traffic: one colour pair for the two directions
tr = rd("www", "Reaper_Traffic.asp")
DN = "var(--cb-data,var(--s1))"; UP = "var(--cb-alert,var(--jade))"
check("tiles: download and upload take the pair", ".tile .v.up{color:%s} .tile .v.dn{color:%s}" % (UP, DN) in tr)
check("no download colour on the page falls back to anything but the tiles' blue",
      set(re.findall(r"var\(--cb-data,var\(--([a-z0-9]+)\)\)", tr)) == {"s1"}, sorted(set(re.findall(r"var\(--cb-data,[^)]*\)\)?", tr))))
check("legend: the two solid entries and the two dashed Guest Portal entries",
      '<span><i style="background:%s"></i><#RTRF_78#></span>' % DN in tr and '<span><i style="background:%s"></i><#RTRF_79#></span>' % UP in tr
      and "border-top:2px dashed %s;" % DN in tr and "border-top:2px dashed %s;" % UP in tr)
check("live chart: four traces in the pair", "new LiveChart('wanchart',[],['%s','%s','%s','%s'])" % (DN, UP, DN, UP) in tr)
check("history chart: the pair", "var series=[{data:rxbps,color:'%s'},{data:txbps,color:'%s'}];" % (DN, UP) in tr)
check("per-network arrows: the pair", '<span style="color:%s">&darr;</span>' % DN in tr and '<span style="color:%s">&uarr;</span>' % UP in tr)
check("the accent red is no direction colour any more (it stays on the 'hot' end of a meter)",
      tr.count("var(--cb-alert,var(--crimson))") == 1 and ".meter>span.hot{background:linear-gradient(90deg,var(--amber),var(--cb-alert,var(--crimson)))}" in tr,
      tr.count("var(--cb-alert,var(--crimson))"))
sysp = rd("www", "Reaper_System.asp")
check("System: the colour preview draws the same pair with the mode off",
      ".cbd polyline.dn{stroke:var(--cb-data,#3987e5)} .cbd polyline.up{stroke:var(--cb-alert,#4FB286)}" in sysp
      and ".cbd i.dn{background:var(--cb-data,#3987e5)} .cbd i.up{background:var(--cb-alert,#4FB286)}" in sysp
      and "--s1:var(--cb-s1,#3987e5)" in tr and "--jade:var(--cb-ok,#4FB286)" in tr)

# ---------------------------------------------------------------- AiMesh: heading over names over text
ai = rd("www", "Reaper_AiMesh.asp")
h, nm, cl = px(ai, ".nsec h3"), px(ai, ".node .nm b"), px(ai, ".cltitle")
check("AiMesh: a section heading is larger than a node name", h is not None and nm is not None and h > nm, (h, nm))
check("AiMesh: the heading is bold and in the full text colour",
      re.search(r"\.nsec h3\{[^}]*font-weight:700;[^}]*color:var\(--bone\);", ai) is not None)
check("AiMesh: the heading starts with a short bar in the accent token",
      '.nsec h3::before{content:"";flex:0 0 3px;height:15px;border-radius:2px;background:var(--crimson)}' in ai)
check("AiMesh: the connected-devices title follows (same size, the bar as its left border)",
      cl == h and re.search(r"\.cltitle\{[^}]*border-left:3px solid var\(--crimson\);", ai) is not None, cl)

# ---------------------------------------------------------------- Network: the list's headings only
NETP = os.path.join(SRC, "www", "Reaper_Network.asp")
if os.path.isfile(NETP):
    ne = rd("www", "Reaper_Network.asp")
    lh, base, nn = px(ne, "#list .nsec"), px(ne, "\n.nsec"), px(ne, ".ncard .nname")
    check("Network: a list section heading is larger than a card name", lh is not None and nn is not None and lh > nn, (lh, nn))
    check("Network: the heading is in the full text colour and starts with the accent bar",
          "#list .nsec{font-size:16px;letter-spacing:.06em;color:var(--bone)}" in ne
          and '#list .nsec::before{content:"";flex:0 0 3px;height:15px;border-radius:2px;background:var(--crimson)}' in ne)
    check("Network: the same label inside a dialog or the wizard keeps its small size", base is not None and base < nn, base)
    check("the two pages use one heading size and one name size", lh == h and nn == nm, (lh, h, nn, nm))
else:
    print("skip Network: this tree has no www/Reaper_Network.asp")

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
