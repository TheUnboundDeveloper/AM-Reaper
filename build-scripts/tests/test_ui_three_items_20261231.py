#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Three page items from the owner (2026-12-30), built 2026-12-31.

WHY THIS EXISTS.
  1. Dashboard: the Internet connection switch was grey when ON. Every other Reaper switch is ON = filled jade, OFF = a
     hollow outline (REAPER-TOGGLE-JADE, so the state reads without colour); this one had been left out.
  2. Dark buttons with light text (System Log: New preset, Check now) had a 1 px edge of white at 6 percent - hard to
     see. REAPER-BTN-LINE: a clearer neutral, 2 px wide to the eye - the 1 px border plus a 1 px inset line of the same
     colour - so no button changes size. Hover brightens both; a red button draws no inset line. The kit and every page
     with a dark button rule of its own carry the same declarations; --line-soft itself (panels, tables, inputs) is
     untouched.
  3. Wireless Log: the explanations at the bottom were loose lines on the page frame, outside any section. They are one
     section now, each line's term set apart (REAPER-WLOG-LEGEND). The texts in the 25 packs are unchanged.

WHAT IT DOES. Reads the style rules out of the pages, and runs the Wireless Log's real legendLine() under node on the
five texts of every language pack.
Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
WWW = os.path.join(SRC, "www") if SRC else ""
if not SRC or not os.path.isfile(os.path.join(WWW, "reaper", "rp.css")):
    print("SKIP: no router source tree with www/reaper/rp.css (argv[1] or REAPER_ROUTER_SRC)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:500] if detail else ""))
def rd(*p): return open(os.path.join(WWW, *p), encoding="utf-8", errors="surrogateescape").read()
def rule(css, sel):
    """the declarations of every rule whose selector is exactly sel, in order"""
    return [m.group(1) for m in re.finditer(r"(?:^|[}\n])\s*" + re.escape(sel) + r"\{([^}]*)\}", css)]

# ---------------------------------------------------------------- 1. the Dashboard's Internet switch
D = rd("Main_ReaperDash.asp")
on, knob = rule(D, ".wsw .wtr"), rule(D, ".wsw .wtr i")
off, offk = rule(D, '.wsw[aria-checked="false"] .wtr'), rule(D, '.wsw[aria-checked="false"] .wtr i')
check("Dashboard switch: ON = the track filled jade (the colour-blind role), as the kit's switch",
      len(on) == 1 and "background:var(--jade);border:1px solid var(--jade)" in on[0] and "--jade:var(--cb-ok,#4FB286)" in D
      and "input:checked ~ .track{background:var(--jade);border-color:var(--jade)}" in rd("reaper", "rp.css"), on)
check("Dashboard switch: OFF = a hollow outline with the knob on the left (reads without colour)",
      len(off) == 1 and "background:transparent" in off[0] and "border-color:var(--hc-line,#5d6268)" in off[0]
      and len(offk) == 1 and "left:2px" in offk[0] and len(knob) == 1 and "left:20px" in knob[0], (off, offk, knob))
check("Dashboard switch: the grey ON look is gone, and no rule paints it red",
      "rgba(236,231,219,.22)" not in D and not [r for r in on + off if "crimson" in r or "danger" in r or "--cb-alert" in r])
check("Dashboard switch: the label still says OFF in the alert colour", '.wsw[aria-checked="false"] .wsl{color:var(--danger)}' in D)

# ---------------------------------------------------------------- 2. dark buttons
C = "var(--btn-line,rgba(255,255,255,.26))"
LINE = "border:1px solid " + C + ";box-shadow:inset 0 0 0 1px " + C
KIT = rd("reaper", "rp.css")
check("kit: the dark button's edge is the clearer neutral, border + inset line of the same colour", LINE in "".join(rule(KIT, ".btn")), rule(KIT, ".btn"))
check("kit: --line-soft itself is untouched (panels, tables and inputs use it)",
      "--line-soft:rgba(255,255,255,.06)" in KIT and "var(--btn-line" not in "".join(rule(KIT, ".panel")))
check("kit: the padding did not move (no button changes size)", "padding:9px 18px" in "".join(rule(KIT, ".btn")) and rule(KIT, ".btn.small") == ["padding:6px 12px;font-size:12px"])
# (file, dark selector, its hover selector or None, the red variants that inherit from it)
PAGES = [("reaper/rp.css", ".btn", ".btn:hover", [".btn.primary"]), ("Reaper_Advisor.asp", ".btn", ".btn:hover", [".btn.primary"]),
         ("Reaper_ModeSetup.asp", ".btn", ".btn:hover", [".btn.primary"]), ("Reaper_Traffic.asp", ".btn", ".btn:hover", [".btn.primary"]),
         ("Reaper_Survey.asp", ".btn", ".btn:hover", [".btn.hot"]), ("Reaper_Wireless.asp", ".btn", ".btn:hover", [".btn.hot"]),
         ("Main_ReaperDash.asp", ".btn", ".btn:hover", [".btn.crit"]), ("reaper_shell.asp", ".btn", ".btn:hover", [".btn.crit"]),
         ("Reaper_About.asp", ".btn", ".btn:hover", [".btn.primary"]), ("Reaper_Backup.asp", ".btn", ".btn:hover", [".btn.hot", ".btn.doom"]),
         ("Reaper_Failover.asp", ".btn", ".btn:hover", [".btn.hot"]), ("Reaper_WANPorts.asp", ".btn", ".btn:hover", [".btn.hot"]),
         ("Reaper_WiFiSettings.asp", ".btn", ".btn:hover", []), ("Reaper_WiFiSettings.asp", ".mini", ".mini:hover", []),
         ("Reaper_Analytics.asp", ".btn.ghost", ".btn.ghost:hover", []), ("Reaper_Firewall.asp", ".btn.ghost", ".btn.ghost:hover", []),
         ("Reaper_Storage.asp", ".btn.ghost", None, []), ("Reaper_Devices.asp", ".btng", ".btng:hover", []),
         ("Reaper_Dreadwatch.asp", ".btng", ".btng:hover", []), ("Reaper_GK.asp", ".btng", ".btng:hover", []),
         ("Reaper_Warden.asp", ".btng", ".btng:hover", []), ("Reaper_VPNRouting.asp", ".btng", ".btng:hover", [])]
def decl(r):
    """one rule's declarations as a dict (no value here holds a semicolon)"""
    return dict(x.split(":", 1) for x in r.strip().strip(";").split(";") if ":" in x)
INSET = "inset 0 0 0 1px "
bad = []
for f, sel, hov, reds in PAGES:
    t = rd(*f.split("/")); base = [r for r in rule(t, sel) if "border" in r]      # a rule that only lays the button out is not one
    if not base or not all(("solid " + C in r or "border-color:" + C in r) and "box-shadow:" + INSET + C in r for r in base):
        bad.append((f, sel, "base", base)); continue
    if hov:
        h = [decl(r) for r in rule(t, hov)]
        if len(h) != 1 or not h[0].get("border-color") or h[0].get("box-shadow") != INSET + h[0]["border-color"] or h[0]["border-color"] == C:
            bad.append((f, hov, "hover: border and inset line must change together, to another colour", h))
    for r in reds:
        v = rule(t, r)
        if not v or decl(v[0]).get("box-shadow") != "none": bad.append((f, r, "a red button draws no inset line", v))
        elif hov and t.find(r + "{") < t.find(hov + "{"): bad.append((f, r, "must stand after the hover rule (same weight: the later rule wins)"))
check("every dark button rule (kit + %d page rules): border and inset line in the new colour, hover moves both, red variants draw none" % (len(PAGES) - 1), not bad, bad)
left = []
for f in sorted(os.listdir(WWW)):
    if not re.match(r"(Reaper_\w+|Main_ReaperDash|reaper_shell)\.asp$", f): continue
    t = rd(f)
    for sel in (".btn", ".btng", ".btn.ghost", ".mini"):
        for r in rule(t, sel):
            if re.search(r"border(?:-color)?:(?:1px solid )?(?:var\(--line-soft\)|var\(--line2\)|var\(--line-mid\)|rgba\(255,255,255,\.1[0-9]\))", r): left.append((f, sel))
check("no Reaper page keeps a dark button rule with the old faint edge", not left, left)

# ---------------------------------------------------------------- 3. the Wireless Log's explanations
W = rd("Reaper_WLog.asp")
check("Wireless Log: the explanations are one section inside the frame, not loose lines",
      "h += '<div class=\"panel wlegend\">' + [`<#RLOG_85#>`, `<#RLOG_109#>`, `<#RLOG_113#>`, `<#RLOG_111#>`].concat(nodes.length ? [`<#RLOG_112#>`] : [])" in W
      and 'class="legend"' not in W and "class=\\\"legend\\\"" not in W and ".legend{" not in W and ".wlegend .hint:first-child{margin-top:0}" in W)
check("Wireless Log: the kit's text style (.hint) carries the lines; the page links the kit", ".hint{font-size:12px;color:var(--steel);line-height:1.55" in rd("reaper", "rp.css") and "/reaper/rp.css" in W)
fn = re.search(r"\nfunction legendLine\(t\)\{.*?\n\}\n", W, re.S)
check("legendLine() found", fn is not None)
NODE = shutil.which("node")
KEYS = ("RLOG_85", "RLOG_109", "RLOG_113", "RLOG_111", "RLOG_112")
packs = sorted(p for p in os.listdir(WWW) if re.fullmatch(r"[A-Z]{2}\.dict", p))
texts = {}
for p in packs:
    t = rd(p)
    texts[p[:2]] = [(re.search(r"^%s=(.*)$" % k, t, re.M) or [None, ""])[1].rstrip("\r") for k in KEYS]
check("the five texts are in all 25 packs", len(packs) == 25 and all(all(v) for v in texts.values()))
if fn and NODE:
    fd, jp = tempfile.mkstemp(suffix=".js"); os.close(fd)
    open(jp, "w", encoding="utf-8").write(
        "function hx(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\"/g,'&quot;'); }\n"
        + fn.group(0) + "var T = " + json.dumps(texts) + ", o = {};\nObject.keys(T).forEach(function(p){ o[p] = T[p].map(legendLine); });\n"
        "o.x = [legendLine('a<b: c<d'), legendLine(': starts with it'), legendLine('no colon here'), legendLine('1234567890123456789012345678901: late')];\n"
        "console.log(JSON.stringify(o));\n")
    r = subprocess.run([NODE, jp], capture_output=True, text=True, timeout=30); os.unlink(jp)
    try: got = json.loads(r.stdout)
    except ValueError: got = None
    check("legendLine() runs under node", got is not None, r.stderr[-300:])
    if got:
        esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        strip = lambda h: re.sub(r"</?b>", "", h)
        lost = [p for p in texts if [strip(x) for x in got[p]] != ['<div class="hint">' + esc(t) + "</div>" for t in texts[p]]]
        check("no pack loses or changes a character of a text (the pieces add up to the escaped text)", not lost, lost)
        noterm = [(p, KEYS[i]) for p in texts for i in (0, 1, 3, 4) if not re.match(r'<div class="hint"><b>[^<]{1,30}</b>[:\uff1a]', got[p][i])]
        check("the term of Flags / retries / Dropped / AiMesh Node cards is set apart in every pack", not noterm, noterm)
        plain = [p for p in texts if "<b>" in got[p][2]]
        check("the long Rx line has no short term and stays plain in every pack", not plain, plain)
        check("markup in a text is escaped; a colon at the start, none, or one past 30 characters = plain",
              got["x"] == ['<div class="hint"><b>a&lt;b</b>: c&lt;d</div>', '<div class="hint">: starts with it</div>',
                           '<div class="hint">no colon here</div>', '<div class="hint">1234567890123456789012345678901: late</div>'], got["x"])
elif not NODE:
    print("note: node not found - the legendLine() run is skipped")

print("\n%d failure(s)" % len(fails) if fails else "\nall checks passed")
if fails:
    print("\n".join(fails)); sys.exit(1)
