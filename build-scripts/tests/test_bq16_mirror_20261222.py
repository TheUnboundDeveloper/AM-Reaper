#!/usr/bin/env python3
"""BQ16 / BQ16 Pro (2026-12-22): four-radio models brought in line with the other two-5-GHz / two-6-GHz models.

WHAT IT CHECKS
 1. Mesh channel fit (rc/reaper_meshchan.c, REAPER-MC-5G1): a main router with two 5 GHz radios compares its LOWER
    radio with the nodes' lower radio (before: with the upper one, so nothing ever fitted and the lower radio had no
    plan). Unchanged: the upper radio, a router with one 5 GHz radio, a node with one 5 GHz radio.
 2. The AiMesh width helper starts through reaper_adtbw_start() only, honours reaper_adtbw=0, never runs on BQ16 Pro.
 3. MLO page: the two backhaul band groups of the model, default first; cancel restores; MLO off = saved, no reboot;
    a page on a model without the keys shows neither row. WPS page: the fourth radio is offered. AiMesh page: a link
    without a signal value says so.
Exit 0 pass, 1 fail, 77 skipped (a tree without these changes, or no C compiler / node).
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
rd = lambda *p: open(os.path.join(SRC, *p), encoding="utf-8", errors="replace").read()
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "reaper_meshchan.c")) or "REAPER-MC-5G1" not in rd("rc", "reaper_meshchan.c"):
    print("SKIP: no router source tree with the 2026-12-22 BQ16 changes"); sys.exit(77)
cc, node = shutil.which("gcc") or shutil.which("cc"), shutil.which("node")
if not cc or not node:
    print("SKIP: needs a host C compiler and node"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))
tmp = tempfile.mkdtemp(prefix="bq16_")
def build(name, src, *flags):
    c = os.path.join(tmp, name + ".c"); open(c, "w").write(src)
    r = subprocess.run([cc, "-Wall", "-Wno-unused-function", "-o", os.path.join(tmp, name), c, *flags], capture_output=True, text=True)
    check("builds: " + name, r.returncode == 0, r.stderr)
    return os.path.join(tmp, name)
run = lambda *a: subprocess.run(a, capture_output=True, text=True, timeout=60).stdout

# ------------------------------------------------------------------ 1. mesh fit
MC = rd("rc", "reaper_meshchan.c")
PURE = re.search(r"/\* ---- MESHCHAN_PURE_BEGIN.*?\*/\n(.*?)/\* ---- MESHCHAN_PURE_END ---- \*/", MC, re.S).group(1)
exe = build("fit", r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static size_t host_strlcat(char *d, const char *s, size_t n) { size_t dl = strlen(d), sl = strlen(s), room = n > dl ? n - dl - 1 : 0, k = sl < room ? sl : room; memcpy(d + dl, s, k); d[dl + k] = 0; return dl + sl; }
#define strlcat host_strlcat
''' + PURE + r'''
int main(int c, char **v) { static struct mc_nodes n; static char b[65536]; unsigned short o[64]; int i, k = 0; FILE *f = fopen(v[1], "r");
	b[fread(b, 1, sizeof(b) - 1, f)] = 0; if (mc_parse_json(b, &n) < 0) return 1;
	for (i = 3; i < c; i++) o[k++] = strtoul(v[i], NULL, 16);
	n.low5 = atoi(v[2]) > 1 && mc_low5(o, k); printf("low5=%d", n.low5);
	for (i = 0; i < k; i++) { int d = -1, r = mc_compat(&n, o[i], &d); printf(" %d/%d", r, d); } printf("\n"); return 0; }
''')
LO = "1 00001036 00001040 00001044 00001048 00002052 00002056 00002060 00002064 "
HI = "1 00002100 00002104 00002108 00002112 00002116 00002120 00002124 00002128 00002132 00002136 00002140 "
def js(cap5, nodes5):
    e = lambda mac, five, re_: '"%s":{"2G":{"bandwidth":3,"channel":"1 00000001 "},%s"cfg_bandnum":4,"is_re":%d}' % (mac, "".join('"%s":{"bandwidth":15,"channel":"%s"},' % (k, v) for k, v in five), re_)
    p = os.path.join(tmp, "n.json")
    open(p, "w").write("{" + ",".join([e("00:00:5E:00:53:F0", cap5, 0)] + [e("00:00:5E:00:53:%02X" % (16 + i), n, 1) for i, n in enumerate(nodes5)]) + "}")
    return p
DUAL = [("5G", LO), ("5G1", HI)]; ONE = [("5G", LO + HI[2:])]
low, high = ["0xe832", "0xe02a", "0xe03a"], ["0xe872", "0xe06a"]          # 36/160 36/80 52/80 | 100/160 100/80
j = js(DUAL, [DUAL, DUAL, DUAL])
check("two-5-GHz router, lower radio: 36/160, 36/80 and 52/80 fit three two-5-GHz nodes; DFS from its own lower list",
      run(exe, j, "2", *low) == "low5=1 1/1 1/0 1/1\n", run(exe, j, "2", *low))
check("two-5-GHz router, upper radio: unchanged", run(exe, j, "2", *high) == "low5=0 1/1 1/1\n", run(exe, j, "2", *high))
j = js(DUAL, [DUAL, [("5G", "1 00001036 00001040 "), ("5G1", HI)]])
check("a node whose lower radio lacks channels still refuses them", run(exe, j, "2", *low) == "low5=1 0/1 0/0 0/1\n", run(exe, j, "2", *low))
j = js(DUAL, [ONE])
check("a node with one 5 GHz radio is compared as before", run(exe, j, "2", *low) == "low5=1 1/1 1/0 1/1\n", run(exe, j, "2", *low))
j = js(ONE, [DUAL])
check("a router with one 5 GHz radio: the nodes' upper radio decides, as before (field 2026-10-16)",
      run(exe, j, "1", *low, *high) == "low5=0 0/1 0/0 0/1 1/1 1/1\n", run(exe, j, "1", *low, *high))
check("a single 5 GHz radio limited to channels below 100 is not taken for a lower one", run(exe, j, "1", *low).startswith("low5=0 0/"))
check("the caller asks for the lower radio only with two 5 GHz radios",
      "nds.low5 = bidx == MC_B5 && mc_radios5() > 1 && mc_low5(offer, n);" in MC)

# ------------------------------------------------------------------ 2. width helper
SV, LAN, DEF = rd("rc", "services.c"), rd("rc", "lan.c"), rd("shared", "defaults.c")
fn = SV[SV.index("void reaper_adtbw_start(void)\n{"):]; fn = fn[:fn.index("\n}\n") + 3]
check("start_amas_adtbw() is called in the helper only", len(re.findall(r"(?<!\w)start_amas_adtbw\(\);", SV)) == 1 and not re.search(r"(?<!\w)start_amas_adtbw\(\);", LAN) and "start_amas_adtbw();" in fn)
check("all three start points use the helper", SV.count("\treaper_adtbw_start();") == 2 and LAN.count("\treaper_adtbw_start();") == 1)
csrc = r'''
#include <stdio.h>
#include <string.h>
static const char *V; static int nvram_match(const char *k, const char *v) { return !strcmp(k, "reaper_adtbw") && !strcmp(V, v); }
static void start_amas_adtbw(void) { printf("start"); } static void stop_amas_adtbw(void) { printf("stop"); }
''' + fn + '\nint main(int c, char **v) { V = v[1]; reaper_adtbw_start(); return 0; }\n'
a, b = build("adt", csrc), build("adtpro", csrc, "-DBQ16_PRO")
check("BQ16: 1 and a missing key start it, 0 stops it", [run(a, x) for x in ("1", "", "0")] == ["start", "start", "stop"])
check("BQ16 Pro: never started", [run(b, x) for x in ("1", "", "0")] == ["stop", "stop", "stop"])
check("default on, only on a model with the helper", re.search(r'#if defined\(RTCONFIG_AMAS_ADTBW\) && !defined\(BQ16_PRO\)\n.*?\{ "reaper_adtbw", "1",.*?\n#endif', DEF, re.S) is not None)
check("the default band groups are untouched", '"mlo_bh_band", "98"' in DEF and '"mlo_bh_band", "28"' in DEF)

# ------------------------------------------------------------------ 3. pages
def script(page, nv):
    t = rd("www", page); s = max(re.findall(r"<script>(.*?)</script>", t, re.S), key=len)
    s = re.sub(r'<% nvram_get_js\("(\w+)"\); %>', lambda m: json.dumps(nv.get(m.group(1), "")), s)
    s = s.replace('<% nvram_char_to_ascii("","sdn_rl"); %>', nv.get("sdn_rl", "")).replace("<% get_ui_support(); %>", "{}")
    s = s.replace("<% utctimestamp(); %>", "0").replace("<% get_default_reboot_time(); %>", "90")
    s = re.sub(r"<#(\w+)#>", r"\1", s)
    assert "<%" not in s, re.findall(r"<%.*?%>", s)[:3]
    return s
DOM = r'''
const EL = {}, SENT = [], ASK = []; let ANSWER = true;
function el(id){ if (EL[id]) return EL[id]; const h = {}, e = {id, style: {display: id[1] === '_' && id[0] === 'r' ? 'none' : ''}, dataset: {}, options: [], _v: '', textContent: '', checked: false,
  addEventListener(t, f){ h[t] = f; }, fire(t){ h[t].call(e, {target: e}); }, setAttribute(){}, getAttribute(){ return null; }, focus(){},
  set innerHTML(x){ e.html = x; e.options = [...x.matchAll(/<option value="(\d+)">([^<]*)/g)].map(m => [m[1], m[2]]); }, get innerHTML(){ return e.html; },
  set value(x){ e._v = e.options.length ? (e.options.some(o => o[0] === x) ? x : '') : x; }, get value(){ return e._v; }, get selectedIndex(){ return e.options.findIndex(o => o[0] === e._v); } };
  return EL[id] = e; }
const rp = {q: el, esc: String, dec: String, sub: s => s, applying(){}, list: {
  parse: s => String(s).split('<').filter(Boolean).map(r => ({f: r.split('>')})), row: f => ({f}), ser: a => a.map(r => '<' + r.f.join('>')).join('')}};
global.top = {location: {}}; global.location = {reload(){}}; global.confirm = t => (ASK.push(t), ANSWER); global.setTimeout = () => 0; global.setInterval = () => 0;
let AG = null;
global.XMLHttpRequest = class { open(m, u){ this.u = u; this.m = m; } setRequestHeader(){} send(b){ if (this.m === 'POST') SENT.push(JSON.parse(decodeURIComponent(b)));
  else if (AG) { const d = {}; for (const m of this.u.matchAll(/nvram_char_to_ascii\((\w+),/g)) d[m[1]] = AG[m[1]] || ''; this.responseText = JSON.stringify(d); this.onload(); } } };
'''
def page(nv, ag, act):
    p = os.path.join(tmp, "p.js"); open(p, "w").write(DOM + "AG = " + json.dumps(ag) + ";\n" + script("Reaper_MLO.asp", nv) + "\n" + act)
    r = subprocess.run([node, p], capture_output=True, text=True, timeout=60)
    try: return json.loads(r.stdout)
    except ValueError: return {"error": r.stderr[-600:]}
BQ = {"mlo_bh_band": "28", "reaper_adtbw": "1", "mld_enable": "1", "wlnband_list": "5G1<5G2<6G1<2G1", "sdn_rl": "<1>MLO>1>1>1>1<2>MLO>1>2>2>2"}
PRO = {"mlo_bh_band": "98", "mld_enable": "1", "wlnband_list": "5G1<6G1<6G2<2G1"}
AG = {"apg1_mlo": "1", "apg1_enable": "1", "apg2_mlo": "2", "apg2_enable": "1"}
OUT = "console.log(JSON.stringify({o: EL.s_bands.options, v: EL.s_bands.value, bands: EL.r_bands ? EL.r_bands.style.display : 'none', adt: EL.r_adt ? EL.r_adt.style.display : 'none', sent: SENT, ask: ASK}));"
r = page(BQ, AG, OUT)
check("BQ16: both groups, default first, the stored one chosen; both rows shown",
      r.get("o") == [["28", "5 GHz-1 + 5 GHz-2 + 6 GHz (CTL_Default)"], ["25", "2.4 GHz + 5 GHz-2 + 6 GHz"]] and r["v"] == "28" and r["bands"] == "" and r["adt"] == "" and r["sent"] == [], r)
r = page(PRO, {}, OUT)
check("BQ16 Pro: its own two groups, no width row",
      r.get("o") == [["98", "5 GHz + 6 GHz-1 + 6 GHz-2 (CTL_Default)"], ["35", "2.4 GHz + 5 GHz + 6 GHz-1"]] and r["v"] == "98" and r["bands"] == "" and r["adt"] == "none", r)
r = page({"mld_enable": "1", "wlnband_list": "5G1<5G2<6G1<2G1"}, {}, OUT)
check("a model without the keys (GT-BE98) shows neither row", r.get("bands") == "none" and r.get("adt") == "none", r)
CH = "EL.s_bands.value = '25'; EL.s_bands.fire('change');"
r = page(BQ, AG, CH + OUT)
s = (r.get("sent") or [{}])[0]
check("MLO on: asks, turns the client MLO network off with it, reboots; the backhaul network stays on",
      len(r.get("sent", [])) == 1 and s.get("mlo_bh_band") == "25" and s.get("rc_service") == "reboot;" and s.get("apg2_enable") == "0"
      and "apg1_enable" not in s and "mld_enable" not in s and s.get("sdn_rl") == "<1>MLO>1>1>1>1<2>MLO>0>2>2>2" and "WiFi_mlo_config_change_Hint1" in r["ask"][0], r)
r = page(BQ, AG, "ANSWER = false;" + CH + OUT)
check("cancel: nothing sent, the choice goes back", r.get("sent") == [] and r.get("v") == "28" and len(r.get("ask", [])) == 1, r)
r = page(dict(BQ, mld_enable="0"), AG, CH + OUT)
check("MLO off: saved without a question or a reboot", r.get("sent") == [{"action_mode": "apply", "mlo_bh_band": "25"}] and r.get("ask") == [], r)
r = page(BQ, None, CH + OUT)
check("networks not read yet: nothing is sent", r.get("sent") == [] and r.get("v") == "28", r)
r = page(BQ, AG, "EL.t_adt.checked = false; EL.t_adt.fire('change');" + OUT)
check("width row: 0 and a wireless restart, no reboot", r.get("sent") == [{"action_mode": "apply", "rc_service": "restart_wireless;", "reaper_adtbw": "0"}], r)
r = page(BQ, AG, "EL.t_mlo.checked = false; EL.t_mlo.fire('change');" + OUT)
s = (r.get("sent") or [{}])[0]
check("the MLO switch still turns off as before", s.get("mld_enable") == "0" and s.get("rc_service") == "reboot;" and s.get("apg2_enable") == "0" and "mlo_bh_band" not in s, r)

W = rd("www", "Reaper_WPS.asp"); f = W[W.index("var BANDS = (function(){"):]; f = f[:f.index("})();") + 5]
wps = lambda nb: json.loads(run(node, "-e", "var NB=%s,IFN=NB.filter(Boolean);%s console.log(JSON.stringify(BANDS))" % (json.dumps(nb), f)))
check("WPS: 2.4 GHz of a four-radio model is offered, 6 GHz is not", wps(["1", "1", "4", "2"]) == [{"u": 0, "title": "5 GHz-1"}, {"u": 1, "title": "5 GHz-2"}, {"u": 3, "title": "2.4 GHz"}] and "wl3_closed:" in W, wps(["1", "1", "4", "2"]))
check("WPS: a three-radio model is as before", wps(["2", "1", "4", ""]) == [{"u": 0, "title": "2.4 GHz"}, {"u": 1, "title": "5 GHz"}])
check("AiMesh: an MLO link without a signal value reads as not connected", "n.mlo_status[k] === '' ? `<#Disconnected#>`" in rd("www", "Reaper_AiMesh.asp"))

shutil.rmtree(tmp, ignore_errors=True)
print("\n%s: %d failure(s)" % ("FAIL" if fails else "PASS", len(fails)))
for x in fails: print("  - " + x)
sys.exit(1 if fails else 0)
