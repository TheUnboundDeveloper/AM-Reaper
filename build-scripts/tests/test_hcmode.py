#!/usr/bin/env python3
"""High-contrast mode (REAPER-HCMODE, owner request 2026-12-31): Administration > System > Accessibility, nvram reaper_hcmode.

How it works, and what this suite pins:
  - reaper/reaper_hc.css holds the mode; every rule needs class "hc" on <html>, which a page sets from reaper_hcmode.
    It sets the colour roles of reaper_cb.css to light shades and the neutral names every page has (--bone, --line ...).
    html.hc.cb = both accessibility modes together.
  - contrast is COMPUTED here, WCAG 2.2: text 7:1 (1.4.6, AAA), control edges 3:1 (1.4.11), a focus mark of 2 px or more
    (2.4.13). Every role except the tints reaches 7:1 on black, so black text on a role-coloured button does as well.
  - greys, control edges, dimmed states and text on a coloured button are written var(--hc-<name>,<today's value>): nothing
    changes with the mode off. New page code must do the same (the scans below fail on a loose one).
  - the pages read before sign-in carry the rules inline, identical to the sheet.
  - REAPER-EDGES (2027-01-01): reaper_hcmode 2 = "Stronger borders", class "edges", the level between: colours stay, control
    edges 3:1, grey text 4.5:1. The edge of a control is var(--ctl-line,<today's value>), a divider var(--hc-div,...).
Exit 0 pass, 1 fail, 77 skipped (no router source tree)."""
import os, re, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "reaper_inject.c")):
    print("SKIP: no router source tree with httpd/reaper_inject.c (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ("" if cond or not detail else " - " + str(detail)[:700]))
    if not cond: fails.append(name)
def rd(*p):
    f = os.path.join(SRC, *p)
    return open(f, encoding="utf-8", errors="surrogateescape").read() if os.path.isfile(f) else ""
W = os.path.join(SRC, "www")

def rgb(h):
    h = h.lstrip("#"); h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
def lin(c): return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in (v / 255.0 for v in c)]
def lum(c): r, g, b = lin(c); return .2126 * r + .7152 * g + .0722 * b
def ratio(a, b):
    x, y = lum(a), lum(b); return (max(x, y) + .05) / (min(x, y) + .05)
def over(fg, bg, a): return [f * a + b * (1 - a) for f, b in zip(fg, bg)]
check("the contrast formula: black on white 21:1, #767676 on white 4.54:1", abs(ratio([0] * 3, [255] * 3) - 21) < .01 and abs(ratio(rgb("#767676"), [255] * 3) - 4.54) < .01)

# ---------------------------------------------------------------- the sheet
css = re.sub(r"/\*.*?\*/", "", rd("www", "reaper", "reaper_hc.css"), flags=re.S).strip()
check("reaper_hc.css is there", bool(css))
sel = [s.strip() for m in re.findall(r"([^{}]+)\{", css) for s in re.split(r",(?![^(]*\))", m)]
check("every rule needs class hc or edges on <html>", bool(sel) and all(re.match(r"html\.(hc|edges)\b", s) for s in sel), [s for s in sel if not re.match(r"html\.(hc|edges)\b", s)])
blocks = re.findall(r"html\.hc(\.cb)?\{([^}]*)\}", css)
pal = lambda i: dict(re.findall(r"--cb-([a-z0-9-]+):(#[0-9A-Fa-f]{6}|[\d,]+)(?=;)", blocks[i][1])) if len(blocks) > i else {}
hc, both = pal(0), dict(pal(0), **pal(1))
check("the blocks: the palette, the palette with colour-blind mode, the neutral names", [b[0] for b in blocks[:3]] == ["", ".cb", ""])
cbr = set(re.findall(r"--cb-([a-z0-9-]+):", re.search(r"html\.cb\{([^}]*)\}", rd("www", "reaper", "reaper_cb.css")).group(1)))
check("it sets every role the colour-blind palette has", cbr <= set(hc) | {"alert-wash"}, sorted(cbr - set(hc)))
for name, p in (("high contrast", hc), ("both modes", both)):
    col = dict((k, v) for k, v in p.items() if v.startswith("#"))
    check("%s: every role has a matching -rgb twin" % name, col and all(p.get(k + "-rgb") == ",".join(map(str, rgb(v))) for k, v in col.items()))
    low = [(k, round(ratio(rgb(v), [0] * 3), 1)) for k, v in col.items() if "tint" not in k and ratio(rgb(v), [0] * 3) < 7]
    check("%s: every colour is at least 7:1 on black (and black text on it)" % name, not low, low)
    low = [(k, v) for k, v in col.items() if "tint" in k and ratio(rgb("#EDEDED"), rgb(v)) < 7]
    check("%s: text stays at 7:1 on the dark tints" % name, not low, low)
neu = dict(re.findall(r"--([a-z0-9-]+):([^;}]+)", blocks[2][1])) if len(blocks) > 2 else {}
SURF = [rgb(neu.get(k, "#fff")) for k in ("bg", "panel", "panel-2", "panel-3", "raised")]
low = [(k, round(min(ratio(rgb(neu[k]), s) for s in SURF), 1)) for k in ("bone", "bone-dim", "steel", "hc-text2") if min(ratio(rgb(neu[k]), s) for s in SURF) < 7]
check("the text colours are at least 7:1 on every surface", not low, low)
low = [(k, round(min(ratio(rgb(neu[k]), s) for s in SURF), 1)) for k in ("line", "line-soft", "line2", "line-mid", "hc-line", "btn-line", "hc-div") if min(ratio(rgb(neu[k]), s) for s in SURF) < 3]
check("the edges are at least 3:1 on every surface", not low, low)
dim = float(neu.get("hc-dim", "0"))
check("a dimmed state is still 7:1", all(ratio(over(rgb(neu["steel"]), s, dim), s) >= 7 for s in SURF), dim)
check("text on a coloured button is black, coloured edges are solid", neu.get("hc-on") == "#000" and neu.get("hc-edge") == "1")
fo = re.search(r"html\.hc :focus-visible\{outline:(\d+)px solid var\(--cb-warn\)!important", css)
check("the focus mark is a solid line of 2 px or more in the warning yellow", bool(fo) and int(fo.group(1)) >= 2)

# the level between (REAPER-EDGES): measured against the standard look's own surfaces
m = re.search(r"html\.edges\{([^}]*)\}", css); edg = dict(re.findall(r"--([a-z0-9-]+):([^;}]+)", m.group(1))) if m else {}
std = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{3,6})\b", rd("www", "reaper", "rp.css")))
STD = [rgb(std[k]) for k in ("bg", "panel", "panel-2", "panel-3", "raised") if k in std]
low = [(k, round(min(ratio(rgb(edg.get(k, "#000")), s) for s in STD), 2)) for k in ("ctl-line", "hc-line", "btn-line", "btn-line-hi") if min(ratio(rgb(edg.get(k, "#000")), s) for s in STD) < 3] if len(STD) > 1 else ["no surfaces"]
check("stronger borders: the edge of a control is at least 3:1 on every surface", not low, low)
check("stronger borders: grey help text is at least 4.5:1 on every surface", len(STD) > 1 and min(ratio(rgb(edg.get("steel", "#000")), s) for s in STD) >= 4.5)
check("stronger borders: panel outlines and dividers are white 16%, no colour changes", all(edg.get(k) == "rgba(255,255,255,.16)" for k in ("line", "line-soft", "line2", "line-mid", "hc-div")) and not [k for k in edg if k.startswith("cb-") or k in ("bg", "panel", "bone", "crimson")])
fo = re.search(r"html\.edges :focus-visible\{outline:(\d+)px solid (#\w{6})!important", css)
check("stronger borders: the focus mark is a solid line of 2 px, 3:1 or more", bool(fo) and int(fo.group(1)) >= 2 and len(STD) > 1 and min(ratio(rgb(fo.group(2)), s) for s in STD) >= 3)
check("stronger borders: a field marked wrong keeps its red edge (no !important on a border)", "!important" not in "".join(re.findall(r"border[^;}]*", css[css.find("html.edges{"):])))

# with both modes on: good, warning and wrong stay apart for the two red-green types (Machado 2009, severity 1), CIE Lab distance
SIM = {"protan": ((.152286, 1.052583, -.204868), (.114503, .786281, .099216), (-.003882, -.048116, 1.051998)),
       "deutan": ((.367322, .860646, -.227968), (.280085, .672501, .047413), (-.011820, .042940, .968881))}
def lab(l):
    x = (.4124 * l[0] + .3576 * l[1] + .1805 * l[2]) / .95047; y = .2126 * l[0] + .7152 * l[1] + .0722 * l[2]; z = (.0193 * l[0] + .1192 * l[1] + .9505 * l[2]) / 1.08883
    f = lambda t: t ** (1 / 3.0) if t > .008856 else 7.787 * t + 16 / 116.0
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))
def dist(a, b, m):
    s = [lab([min(1, max(0, sum(k * v for k, v in zip(r, lin(rgb(c)))))) for r in m]) for c in (a, b)]
    return sum((p - q) ** 2 for p, q in zip(*s)) ** .5
near = [(t, a, b, round(dist(both[a], both[b], m))) for t, m in SIM.items() for a, b in (("ok", "warn"), ("ok", "alert"), ("warn", "alert")) if dist(both[a], both[b], m) < 20]
check("both modes: good / warning / wrong stay apart for red-green colour blindness", not near, near)

# ---------------------------------------------------------------- the pages
SELF = ["Main_Login.asp", "Main_Password.asp", "Logout.asp", "error_page.htm", "blocking.asp", "message.htm"]
CBL = '<script>/*REAPER-CBMODE*/if(<% nvram_get_js("reaper_cbmode"); %>==="1")document.documentElement.classList.add("cb");</script>'
ON = '<script>/*REAPER-HCMODE*/(function(m){'
INL = ON + 'if(m==="1"||m==="2")document.documentElement.classList.add(m==="1"?"hc":"edges");})(<% nvram_get_js("reaper_hcmode"); %>);</script>'
KIT = '<link rel="stylesheet" href="/reaper/reaper_hc.css">' + INL
pages = sorted(f for f in os.listdir(W) if (f.startswith("Reaper_") and f.endswith(".asp")) or f in ("Main_ReaperDash.asp", "reaper_shell.asp")) + SELF
miss, inl = [], []
flat = css.replace("\n", "")
for f in pages:
    t = rd("www", f)
    if CBL not in t: continue
    if f in SELF:
        m = re.search(r"<style>/\*REAPER-HCMODE\*/(.*?)</style>", t, re.S)
        if not m or m.group(1) != flat: inl.append(f)
        if t.count(INL) != 1: miss.append(f)
    else:
        if t.count(CBL + KIT) != 1 or t.count(ON) != 1: miss.append(f)
check("every page with colours switches the mode on from reaper_hcmode, once, right after the colour-blind line", not miss, miss)
check("the six self-contained pages carry the rules inline, identical to the sheet", not inl, inl)

# ---------------------------------------------------------------- nothing new that cannot switch
LIT = r"(#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b)"
ROLE = r"(?<!rgba\()(?:var\(--(?:crimson(?:-deep)?|red|jade|amber|danger)\)|var\(--cb-(?:acc|ok|warn|alert|data|s[1-7])(?:-deep|-hi)?,)"
grey, onc, op, knob, loose, used = [], [], [], [], [], set()
def scan(f, body, s=""):
    ds = [d.split(":", 1) for d in body.split(";") if ":" in d and not d.strip().startswith("--")]
    strong = any(p.strip().startswith("background") and re.search(ROLE, v) for p, v in ds)
    for p, v in ds:
        p, v = p.strip().lower(), v.strip()
        m = re.match(LIT, v)
        if p == "color" and strong and "--hc-on" not in v and not re.match(r"#(000|111)\b", v): onc.append((f, s[-40:], v))
        elif p in ("color", "fill", "stroke") and m:
            c = rgb(m.group(1))
            if max(c) - min(c) <= 26 and .15 < sum(c) / 765.0 < .93: grey.append((f, s[-40:], v))
        if p in ("background", "background-color") and re.search(r"(:checked|\.on\b).*(::?after|\bi|\.knob)$", s) and re.match(r"var\(--bone\)|#fff\b|#ECE7DB\b", v, re.I): knob.append((f, s[-40:], v))
        if p in ("border", "border-color") and re.search(r"(^|[\s,>+~])(input|select|textarea)(?![\w-]|\[type=(checkbox|radio|range))", s) and re.search(r"(?<!--ctl-line,)var\(--line", v): loose.append((f, s[-40:], v))
        if p == "opacity" and re.match(r"0?\.(2[5-9]|[3-6]\d?|7[0-5]?)(\s*!important)?$", v): op.append((f, s[-40:], v))
sheets = ["reaper/rp.css", "reaper/reaper_content.css", "reaper/reaper_content_aimesh.css", "reaper/reaper_content_network.css", "reaper_qis.css", "reaper/reaper_addon.css"]
for f in pages + sheets:
    t = rd("www", f); used |= set(re.findall(r"var\(--(hc-[a-z0-9]+|ctl-line)", t))
    t = re.sub(r"<style>/\*REAPER-HCMODE\*/.*?</style>", "", t, flags=re.S)
    st = [t] if f.endswith(".css") else re.findall(r"<style[^>]*>(.*?)</style>", re.sub(r"<script\b.*?</script>", "", t, flags=re.S | re.I), re.S | re.I)
    for b in st:
        b = re.sub(r"/\*.*?\*/|<%.*?%>|<#\w+#>", "", b, flags=re.S)
        for s, d in re.findall(r"([^{}]*)\{([^{}]*)\}", b):
            if re.match(r"\s*(from|to|[\d.]+%)", s) or "html.cb" in s or ".cbd" in s: continue
            # 2027-01-01 (pre-release review E-2): the Guest Portal preview is a white card that shows the real, unstyled portal
            if f == "Reaper_Network.asp" and re.match(r"\s*\.p(card|terms|pass|agree)\b", s): continue
            scan(f, d, s.strip())
check("text on a coloured background is written var(--hc-on,...)", not onc, onc[:8])
check("grey text is a name every page has, or var(--hc-text2,...)", not grey, grey[:8])
check("the knob of a switch that is on is written var(--hc-on,...) (black on the light fill)", not knob, knob[:8])
check("a dimmed state is written var(--hc-dim,...)", not op, op[:8])
check("the edge of a text box or dropdown is written var(--ctl-line,...)", not loose, loose[:8])
check("every --hc-* name in use is set by the sheet", used and used <= set(neu), sorted(used - set(neu)))

# ---------------------------------------------------------------- 2027-01-01, pre-release review E-1, E-2, E-3, E-4
def weight(selector):
    """(ids, classes / attributes / pseudo-classes, elements) of one selector"""
    a = selector.count("#")
    b_ = len(re.findall(r"\.[A-Za-z_-]|\[[^\]]*\]|:(?!not\()(?!:)[a-z-]+", selector))
    c_ = len(re.findall(r"(?:^|[\s>+~(])(?:[a-z][a-z0-9]*)", selector))
    return (a, b_, c_)
NOTF = ":not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file])"
err = re.search(r"html\.hc \.bad input" + re.escape(NOTF) + r",html\.hc input\.fbad" + re.escape(NOTF) + r",html\.hc input\.bad" + re.escape(NOTF) + r"\{border-color:var\(--cb-alert\)!important;box-shadow:0 0 0 2px var\(--cb-alert\)!important\}", css)
check("high contrast: a text box marked wrong keeps an alert edge, by a rule that outweighs the field rule's white edge",
      err is not None and weight("html.hc .bad input" + NOTF) > weight("html.hc input" + NOTF) and weight("html.hc input.fbad" + NOTF) > weight("html.hc input" + NOTF)
      and css.index("html.hc .bad input") < css.index("html.edges{"), (weight("html.hc .bad input" + NOTF), weight("html.hc input" + NOTF)))
check("both levels: the focus outline marks the box of a hidden tick box and sits inside a segment button",
      all(("html.%s input:focus-visible+.box{" % m) in css and ("html.%s .seg button:focus-visible,html.%s .rowsel button:focus-visible{outline-offset:-" % (m, m)) in css for m in ("hc", "edges")))
check("both levels: a disabled switch shows the dashed edge on its visible track",
      all(("html.%s input:disabled~.track,html.%s input:disabled~.tr,html.%s input:disabled+.trk,html.%s input:disabled+.box{border-style:dashed" % (m, m, m, m)) in css for m in ("hc", "edges")))
# second review 2027-01-01 (E2-1): how each page marks a wrong field - class bad on a container of the text box (.bad input),
# class fbad on the box, or class bad on the box itself (input.bad: RADIUS, Smart Connect). The rule must match all three.
_own = [f for f in sorted(os.listdir(W)) if f.endswith(".asp") and re.search(r"\b(?:el|bad)\.classList\.add\('bad'\)", rd("www", f))]
check("high contrast: the alert edge also where a page puts the class on the text box itself (%s)" % ", ".join(_own),
      err is not None and weight("html.hc input.bad" + NOTF) > weight("html.hc input" + NOTF) and "Reaper_RADIUS.asp" in _own and "Reaper_SmartConnect.asp" in _own,
      (_own, weight("html.hc input.bad" + NOTF)))
# E2-2: a track that is on has fill and edge in one colour; the fill must stop at the edge or the dashes have no gaps
check("both levels: the fill of a disabled switch's track stops at its edge, so the dashes show on a switch that is on too",
      all(("html.%s input:disabled~.track,html.%s input:disabled~.tr,html.%s input:disabled+.trk{background-clip:padding-box!important}" % (m, m, m)) in css for m in ("hc", "edges")))
# F2-2 (first review E-8): the Wi-Fi Settings buttons take the hover edge of every other page
_wf = rd("www", "Reaper_WiFiSettings.asp")
check("Wi-Fi Settings: the hover edge of its buttons comes from the shared name, with today's colour behind it",
      all((c + "{border-color:var(--btn-line-hi,var(--steel));box-shadow:inset 0 0 0 1px var(--btn-line-hi,var(--steel))}") in _wf for c in (".btn:hover", ".mini:hover")))
nwp = rd("www", "Reaper_Network.asp")
check("the Guest Portal preview keeps its own dark text on its white card (no contrast names in it)",
      ".pterms{font-size:7.5px;line-height:1.4;color:#393736;" in nwp and ".ppass{font-size:8px;color:#8e8e8e;border:1px solid #999;" in nwp)

# ---------------------------------------------------------------- the Wi-Fi survey report is drawn on white
wl = rd("www", "Reaper_Wireless.asp"); q = re.search(r"WHQ=[^;]*?\{([^}]*)\}:\{([^}]*)\},WAX=WHC\?\"(#\w+)\"", wl)
low = [c for c in re.findall(r"#[0-9A-Fa-f]{6}", q.group(1) + q.group(2)) + [q.group(3)] if ratio(rgb(c), [255] * 3) < 7] if q else ["not found"]
check("the survey chart and report take dark shades, 7:1 on white", not low, low)

# ---------------------------------------------------------------- the switch
sysp, web, inj = rd("www", "Reaper_System.asp"), rd("httpd", "web.c"), rd("httpd", "reaper_inject.c")
check("the switch: on the Accessibility tab, read, posted, and Apply reloads the whole window",
      re.search(r'<select id="s_reaper_hcmode"><option value="0">.*?<option value="2"><#RADM_112#></option><option value="1"><#RADM_109#></option></select>', sysp) is not None and 'reaper_hcmode: <% nvram_get_js("reaper_hcmode"); %>' in sysp and "c.reaper_hcmode = q('s_reaper_hcmode').value" in sysp
      and "reaper_hcmode: 's_reaper_hcmode'" in sysp and "has('reaper_cbmode') || has('reaper_hcmode')) top.location.reload();" in sysp)
check("off by default, carried by the settings backup", '{ "reaper_hcmode", "0",' in rd("shared", "defaults.c") and re.search(r'\{ "misc",\s+"reaper_hcmode", 2 \}', web) is not None)
check("httpd adds it to a kept stock page while the mode is on, signed-in answers only, after the colour-blind block",
      re.search(r'RP_PUT\(conn_fp, RP_CB\);\n\s*if \(reaper_req_authed && nvram_match\("reaper_hcmode", "1"\)\)[^\n]*\n\s*RP_PUT\(conn_fp, RP_HC\);', inj) is not None and 'href=\\"/reaper/reaper_hc.css\\"' in inj)
check("httpd does the same for stronger borders (reaper_hcmode 2)", re.search(r'if \(reaper_req_authed && nvram_match\("reaper_hcmode", "2"\)\)[^\n]*\n\s*RP_PUT\(conn_fp, RP_EDGES\);', inj) is not None and 'classList.add(\\"edges\\")' in inj)
packs = [f for f in sorted(os.listdir(W)) if re.fullmatch(r"[A-Z]{2}\.dict", f)]
tx = [dict(re.findall(r"^(RADM_1(?:09|1[0-3]))=(.+)$", rd("www", f), re.M)) for f in packs]
check("the five texts are in all 25 language packs, translated", len(packs) == 25 and all(len(t) == 5 for t in tx) and len({t["RADM_109"] for t in tx}) >= 24 and len({t["RADM_110"] for t in tx}) == 25 and len({t["RADM_112"] for t in tx}) >= 23 and len({t["RADM_113"] for t in tx}) == 25 if tx and all(len(t) == 5 for t in tx) else False)
print("\n%d failing" % len(fails)); sys.exit(1 if fails else 0)
