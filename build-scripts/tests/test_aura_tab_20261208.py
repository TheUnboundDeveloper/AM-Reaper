#!/usr/bin/env python3
"""REAPER-AURA-TAB (owner 2026-12-08): Administration > System > Aura RGB.

The owner asked for a native tab, between Maintenance and Accessibility, carrying the stock light-effect page's
controls, shown only on the models ASUS gives that page on stock, with the Hardware tab's Enable LEDs row moved into it
there and no change on any other model. Stock 3006.102.39393 / 39442 / 39448 images ship the page (www/light_effect, the
LEDG set, identical on all three) on GT-BE98, GT-BE98 Pro and GT-BE19000 only; none of RT-BE96U, RT-BE86U, RT-BE88U,
BQ16, BQ16 Pro has it. ASUS's GPL GT-BE98 block sets AURALED=y AURALED_NIGHT=y, which ours had lost.

What this pins:
- target.mak: AURALED on the three Aura models (GT-BE98 now too), on no other model;
- the page: the tab between Maintenance and Accessibility, shown on ui_support "ledg" only (the firmware sets it while
  /www/light_effect/light_effect.html ships), Enable LEDs moved only there, the stock effects in the stock order, the
  apply path (set_ledg.cgi for the effect / its colour / Night Mode, as stock sends it; no night colours, which
  set_ledg.cgi ignores), the per-model presets, the schedules' rule format, overlap rule and limit;
- run under node: hue -> stored colour, the rule parser / writer round trip, the week-overlap test (past midnight,
  Saturday into Sunday), an unknown rule kept as it was;
- httpd: the two stock addresses go to the tab on a router (shipped = 1 rows, Aura builds only), the .html branch;
- the 17 new strings in all 25 language packs.
Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
P = os.path.join(SRC, "www", "Reaper_System.asp") if SRC else ""
if not P or not os.path.isfile(P):
    skip("no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
T = rd("www", "Reaper_System.asp")
INJ = rd("httpd", "reaper_inject.c")
TM = open(os.path.join(SRC, "..", "..", "src-rt", "target.mak"), encoding="utf-8").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:400] if detail else ""))

# ---------------------------------------------------------------- target.mak
def block(m):
    a = re.search(r"^export %s :=" % re.escape(m), TM, re.M)
    if not a: return ""
    b = re.search(r"^export (?!%s )[A-Z0-9_-]+ :=" % re.escape(m), TM[a.end():], re.M)
    body = TM[a.start(): a.end() + (b.start() if b else len(TM))]
    return "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("#"))
for m in ("GT-BE98", "GT-BE98_PRO", "GT-BE19000"):
    check("target.mak: %s builds the Aura lighting (AURALED=y AURALED_NIGHT=y)" % m,
          re.search(r"\bAURALED=y\b", block(m)) and re.search(r"\bAURALED_NIGHT=y\b", block(m)), m)
check("target.mak: the GT-BE98 flags carry their reason (ASUS GPL 102_39448)",
      "export GT-BE98 += AURALED=y AURALED_NIGHT=y" in TM and "REAPER-AURA-TAB" in TM)
no = [m for m in ("RT-BE96U", "RT-BE86U", "RT-BE88U", "BQ16", "BQ16_PRO", "RT-BE92U") if re.search(r"\bAURALED", block(m))]
check("target.mak: no other model builds it (no change for them)", not no, no)

# ---------------------------------------------------------------- the page
check("the tab sits between Maintenance and Accessibility, labelled with stock's Aura RGB string",
      '<button type="button" class="win" data-t="maint"><span class="cdot"></span><#RADM_75#></button>\n'
      '  <button type="button" class="win" data-t="aura"><span class="cdot"></span><#BoostKey_Aura_RGB#></button>\n'
      '  <button type="button" class="win" data-t="a11y">' in T
      and "var TABS = ['access', 'ssh', 'time', 'hw', 'maint', 'aura', 'a11y'];" in T
      and T.find('id="tab_maint"') < T.find('id="tab_aura"') < T.find('id="tab_a11y"'))
check("shown on ui_support ledg only; without it every Aura panel is off (the tab hides itself)",
      "var AURA = sup('ledg');" in T
      and "if (!AURA){ q('p_aura').classList.add('off'); q('p_aurafx').classList.add('off'); return; }" in T
      and "if (!AURA || !sup('AURA_SCHED')){ q('p_aurasched').classList.add('off'); return; }" in T)
i0 = T.find("section('p_aura', 'aura', function(){"); ini = T[i0:T.find("}, function(c){", i0)]
check("Enable LEDs moves to the Aura tab only on an Aura model, keeps its control and field, and its dot follows it",
      'id="r_allled"' in T and ini.find("if (!AURA)") < ini.find("q('p_aura').insertBefore(r, q('r_aura_on'));")
      and "if (AURA && !BROKEN.p_aura){ FIELD_TAB.AllLED = 'aura';" in T and "c.AllLED = chk('t_AllLED');" in T)
fx = re.findall(r"\['([0-9])', `<#([A-Za-z_]+)#>`, '(hue|pal|)'\]", T[T.find("var AFX = ["):T.find("var ADEF")])
check("the seven stock effects in the stock order, with their stock strings and colour controls",
      fx == [("2", "BoostKey_AURA_state_static", "hue"), ("3", "BoostKey_AURA_state_breathing", "hue"), ("6", "BoostKey_AURA_state_wave", ""),
             ("7", "AURA_Scheme_Marquee", "hue"), ("1", "AURA_Scheme_Gradient", "pal"), ("4", "AURA_Scheme_Evolution", ""),
             ("5", "BoostKey_AURA_state_rainbow", "")], fx)
check("the zone count comes from the firmware (ledg_count; 0 reads as 4, as stock)", "var AZ = parseInt(UI.ledg_count, 10) || 4;" in T)
pal = T[T.find("var APAL = "):T.find("var AU = {")]
lists = re.findall(r"'([0-9,]+)'", pal)
check("gradient presets as stock: 11 four-zone (GT-BE19000 family) and 11 three-zone (GT-BE98 family, preset 10 its own)",
      len(lists) == 23 and all(len(x.split(",")) == 12 for x in lists[:11]) and all(len(x.split(",")) == 9 for x in lists[11:21] + lists[22:])
      and "'100,0,0,120,0,30,100,0,128' : '128,0,128,128,0,50,128,0,20'" in pal, len(lists))
check("defaults from the model's own nvram defaults (Static yellow for CoBrand 20 on the GT-BE98 family, as stock)",
      all(('%d: \'<%% nvram_default_get("ledg_rgb%d"); %%>\'' % (m, m)) in T for m in (1, 2, 3, 7))
      and "if (m === '2' && COBRAND === '20' && AU_BE98) return auRep('128,90,12');" in T)
check("apply: the effect, its colour and Night Mode go to set_ledg.cgi (GET, same origin), the rest with the form",
      "x.open('GET', '/set_ledg.cgi?' + LG, true);" in T and "var lg = 'ledg_scheme=' + encodeURIComponent(sc);" in T
      and "lg += '&ledg_rgb=' + encodeURIComponent(AU.rgb[sc]);" in T and "lg += '&ledg_night_mode=' + encodeURIComponent(c.ledg_night_mode);" in T
      and "delete changed.ledg_scheme; delete changed.ledg_night_mode;" in T and "if (left) rp.post(document.form, changed, script, wait, false);" in T)
check("no night colours are posted (set_ledg.cgi never reads them)", "ledg_night_rgb=" not in T and "c.ledg_night_rgb" not in T)
check("an untouched effect stays exactly as stored (8, 9, 10 are effects the page does not list)",
      "c.ledg_scheme = AU.touched ? (q('t_aura_on').checked ? AU.mode : '0') : NV.ledg_scheme;" in T)
check("a network profile's LED effect: asked first, then ledg_sdn cleared with restart_ledg (as stock)",
      "if (!confirm(`<#RADM_102#>`)) return NOPOST;" in T and "c.ledg_sdn = '0<0<0';" in T and "if (has('ledg_sdn')) S.push('restart_ledg');" in T)
check("a manual on / off while a schedule is in force asks first, naming the next change",
      "NV.aura_off_sched_in_effect === '1' || NV.aura_night_sched_in_effect === '1'" in T and "AU_NEXT = [<% get_led_aura_next_sched(); %>][0] || {};" in T)
check("schedules: rule format, limit, new rules type M, saved without a service, untouched lists kept verbatim",
      "var ASCH = {off: [], night: [], led: [], touched: {}}, AMAX = parseInt(UI.MaxRule_AURA_SCHED, 10) || 5;" in T
      and "{t: 'M', en: true, d: 127, sh: 22, sm: 0, eh: 7, em: 0}" in T
      and "c.aura_sched = ASCH.touched.off ? schSer(ASCH.off) : NV.aura_sched;" in T
      and "restart_aura" not in T)
check("an overlapping active rule of another schedule (other Aura one or the LED one) asks, then is turned off",
      "if (!confirm(`<#RADM_100#>`.replace('%1', ASCH_NAME[other]))) return NOPOST;" in T and "ASCH[other][o].en = false;" in T
      and "led: `<#Schedule_LED_Offline#>`" in T)
check("validate() stays as it was; the Aura checks run from Apply", "  err = auValidate(c);" in T
      and "auValidate" not in T[T.find("function validate(c){"):T.find("\n}\n", T.find("function validate(c){"))])
check("?tab= opens a tab (the stock page's address lands on ?tab=aura)", "rp.tabFirst('rsys_tab', /(^|[?&])tab=([a-z0-9]+)/, 'access')" in T)
check("no literal colour in the page's style block (LED colours are set from the script; colour-blind gate)",
      not re.search(r"#[0-9a-fA-F]{6}\b|rgba?\(\s*\d", T[T.find("/* REAPER-AURA-TAB (owner 2026-12-08): the Aura RGB tab"):T.find("/* REAPER-PHONEFIT-BEGIN")]))
check("phone layout: effect, zone, swatch and rule boxes wrap and shrink",
      ".fxgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr))" in T and ".rule{display:flex;flex-wrap:wrap;" in T
      and ".hueline{display:flex;gap:12px;align-items:center;width:100%;max-width:520px}" in T)
check("the page stays plain ASCII", all(ord(c) < 127 for c in T))

# ---------------------------------------------------------------- the logic, run under node
node = shutil.which("node")
if not node:
    print("note: node not found - the run checks are skipped")
else:
    def fn(name):
        i = T.find("function %s(" % name); j = T.find("\n}\n", i)
        if T[i:T.find("\n", i)].rstrip().endswith("}"):   # one-line function
            return T[i:T.find("\n", i)]
        return T[i:j + 2]
    src = "var AZ = 3;\n" + "\n".join(fn(n) for n in ("auRep", "auHalfOfHue", "auHueOf", "p2", "schParse", "schSer", "schSlots", "schHit")) + r"""
var out = {};
out.h0 = auHalfOfHue(0); out.h120 = auHalfOfHue(120); out.h240 = auHalfOfHue(240);
out.rep = auRep(auHalfOfHue(0));
out.hue = [auHueOf('128,0,0,128,0,0'), auHueOf('0,128,0'), auHueOf('0,0,128'), auHueOf('')];
var s = 'M17F22000700<M03E01000600<X9ZZ';
out.round = schSer(schParse(s));
var R = schParse('M17F22000700<M00206000800<M00208000900<M14023000100<M10100300045');
out.hitNight = schHit(R[0], R[1]);   /* every day 22:00-07:00 vs Monday 06:00-08:00 */
out.missDay = schHit(R[0], R[2]);    /* vs Monday 08:00-09:00 */
out.wrapWeek = schHit(R[3], R[4]);   /* Saturday 23:00-01:00 vs Sunday 00:30-00:45 */
out.newRule = schSer([{t: 'M', en: true, d: 127, sh: 22, sm: 0, eh: 7, em: 0}]);
console.log(JSON.stringify(out));
"""
    d = tempfile.mkdtemp(prefix="aura_")
    try:
        f = os.path.join(d, "t.js"); open(f, "w").write(src)
        r = subprocess.run([node, f], capture_output=True, text=True, timeout=30)
        import json
        o = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
        check("node: hue -> the half-scale colour the router stores (red, green, blue)",
              o.get("h0") == "128,0,0" and o.get("h120") == "0,128,0" and o.get("h240") == "0,0,128", (o, r.stderr[-300:]))
        check("node: one colour repeated for every zone", o.get("rep") == "128,0,0,128,0,0,128,0,0", o.get("rep"))
        check("node: the hue slider starts at the stored colour's hue", o.get("hue") == [0, 120, 240, 0], o.get("hue"))
        check("node: rules parse and write back unchanged; an unknown rule is kept as it was",
              o.get("round") == "M17F22000700<M03E01000600<X9ZZ", o.get("round"))
        check("node: a rule past midnight overlaps the next morning's rule", o.get("hitNight") is True)
        check("node: rules that only touch do not overlap", o.get("missDay") is False)
        check("node: Saturday past midnight overlaps early Sunday (the week wraps)", o.get("wrapWeek") is True)
        check("node: a new rule is type M, on, every day (7F), 22:00 to 07:00", o.get("newRule") == "M17F22000700", o.get("newRule"))
    finally:
        shutil.rmtree(d, ignore_errors=True)

# ---------------------------------------------------------------- httpd
check("httpd: the stock page's two addresses go to the tab on a router (shipped = 1 rows, Aura builds only)",
      re.search(r'#if defined\(RTCONFIG_AURALED\)\n(?:\t/\*.*?\*/\n)?\t\{ "router_light_effect\.asp", "Reaper_System\.asp\?tab=aura", 1 \},\n'
                r'\t\{ "light_effect\.html", "Reaper_System\.asp\?tab=aura", 1 \},\n#endif', INJ, re.S) is not None)
out = INJ[INJ.find("void reaper_output("):]
check("httpd: the .html branch comes after the .asp block, on a router only, before the inject decision",
      0 < out.find('if (ext && !strcasecmp(ext, ".asp")) {') < out.find('else if (ext && !strcasecmp(ext, ".html") && !reaper_is_node()) {')
      < out.find("mode = reaper_should_inject(handler, file);"))
# run it: reaper_inject.c on the host with stub headers (as test_inject_pieces.py), with and without RTCONFIG_AURALED
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not sys.platform.startswith("linux"):
    print("note: no host compiler - the httpd run checks are skipped")
else:
    work = tempfile.mkdtemp(prefix="aurainj_")
    here = os.getcwd()
    try:
        inc = os.path.join(work, "inc"); os.makedirs(inc)
        open(os.path.join(inc, "bcmnvram.h"), "w").write("char *nvram_get(const char *n);\nint nvram_match(const char *n, const char *v);\n")
        open(os.path.join(inc, "httpd.h"), "w").write(
            "#include <stdio.h>\nstruct mime_handler { char *pattern; char *mime_type; char *extra_header;\n"
            "  void (*input)(char *, FILE *, int, char *); void (*output)(char *, FILE *); void (*auth)(char *, char *, char *); };\n")
        shutil.copy(os.path.join(SRC, "httpd", "reaper_inject.h"), inc)
        open(os.path.join(work, "h.c"), "w").write(r'''
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "httpd.h"
#include "reaper_inject.h"
char *nvram_get(const char *n) { (void)n; return ""; }
int nvram_match(const char *n, const char *v) { const char *e = getenv("NODE"); return !strcmp(n, "re_mode") && e && !strcmp(e, "1") && !strcmp(v, "1"); }
int reaper_req_authed = 1;
static void out(char *file, FILE *f) { (void)file; fputs("<html><head></head><body>STOCK</body></html>", f); }
int main(int argc, char **argv) { struct mime_handler h = { "*.html", "text/html", NULL, NULL, out, NULL }; if (argc < 2) return 2; reaper_output(&h, argv[1], stdout); return 0; }
''')
        exes = {}
        for tag, defs in (("aura", ["-DRTCONFIG_AURALED"]), ("plain", [])):
            exe = os.path.join(work, "h_" + tag)
            b = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-Wno-unused-parameter"] + defs +
                               ["-I", inc, "-o", exe, os.path.join(work, "h.c"), os.path.join(SRC, "httpd", "reaper_inject.c")], capture_output=True, text=True)
            check("httpd: reaper_inject.c compiles on the host %s RTCONFIG_AURALED (-Werror)" % ("with" if defs else "without"), b.returncode == 0, b.stderr[-600:])
            exes[tag] = exe if b.returncode == 0 else None
        os.chdir(work)
        os.makedirs("light_effect"); os.makedirs("device-map")
        for f in ("light_effect/light_effect.html", "device-map/router_light_effect.asp", "other.html"):
            open(f, "w").write("x")
        def serve(tag, f, node=False):
            if not exes.get(tag): return ""
            e = dict(os.environ); e["NODE"] = "1" if node else "0"
            return subprocess.run([exes[tag], f], capture_output=True, text=True, env=e).stdout
        STUB = 'top.location.replace("/reaper_shell.asp#Reaper_System.asp?tab=aura"'
        check("httpd run: on an Aura model, light_effect.html and router_light_effect.asp go to the Aura tab",
              STUB in serve("aura", "light_effect/light_effect.html") and STUB in serve("aura", "device-map/router_light_effect.asp"),
              serve("aura", "light_effect/light_effect.html")[:200])
        check("httpd run: an AiMesh node still serves the stock page", "STOCK" in serve("aura", "light_effect/light_effect.html", node=True))
        check("httpd run: any other .html is served as before", "STOCK" in serve("aura", "other.html"))
        check("httpd run: a model without Aura lighting is unchanged (no row, the file is served)",
              "STOCK" in serve("plain", "light_effect/light_effect.html") and STUB not in serve("plain", "device-map/router_light_effect.asp"))
    finally:
        os.chdir(here); shutil.rmtree(work, ignore_errors=True)

mk = rd("www", "Makefile")
check("www/Makefile still installs the light-effect set for the three models (ui_support ledg depends on it)",
      re.search(r"GT-BE98 GT-BE98_PRO .*\n?.*GT-BE19000", mk) is not None and "cp $(TOP)/www/sysdep/FUNCTION/LIGHT_EFFECT/LEDG $(INSTALLDIR)/www/light_effect -rf" in mk)

# ---------------------------------------------------------------- strings
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
en = {}
for line in rd("www", "EN.dict").splitlines():
    if "=" in line: k, v = line.split("=", 1); en[k] = v
miss = []
for p in packs:
    d = {}
    for line in rd("www", p).splitlines():
        if "=" in line: k, v = line.split("=", 1); d[k] = v
    for n in range(89, 106):
        k = "RADM_%d" % n
        if not d.get(k) or (("%1" in en.get(k, "")) != ("%1" in d[k])):
            miss.append("%s:%s" % (p, k))
check("RADM_89..RADM_105 in all 25 language packs, %1 kept where English has it", len(packs) == 25 and not miss, miss[:10])
used = set(re.findall(r"<#([A-Za-z0-9_]+)#>", T))
check("every string the page names is in EN.dict (the stock ones included)", not [u for u in used if u not in en], [u for u in used if u not in en])

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: the Aura RGB tab matches the stock page on the three models and leaves every other model alone")
