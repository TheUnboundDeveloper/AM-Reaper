#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The fixes from the BQ16 Pro field report of 2026-12-16 (v4.0.0, 13 findings).

WHY THIS EXISTS. Five findings were real and still there: the last name of Dreadwatch's never-block list ran into the first
custom source's host name (the page saves the list without a line end), so neither was exempt; a provider that drops ICMPv6
made a working IPv6 line read as down; a country taken off Warden's selection kept its address sets loaded; the router's own
connections showed as a bare address in Top talkers; the Advisor's get_traffic said only "(unavailable)".
The ICMPv6 one is NOT fixed here: its fix opened a TCP connection to two outside addresses, a new outbound request the owner
does not allow (2026-12-19); it was taken out before v4.2.0, and this test now guards that section 1c stays ping-only.

WHAT IT DOES. Runs the generated shell of the first three under sh and BusyBox ash with stand-ins for ipset, ping6 and curl;
builds rtrafd's top_note() and the Advisor's two tools on the host with stubs and reads what they write; runs the Traffic
page's two functions under node when there is one. A LAN device without a MAC must never be called the router, and a country
set that a rule still uses must stay.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no sh / gcc)."""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
CC, SH, BB = shutil.which("gcc") or shutil.which("cc"), shutil.which("sh"), shutil.which("busybox")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")) or not CC or not SH or os.name == "nt":
    print("SKIP: no router tree (argv[1] or REAPER_ROUTER_SRC), no host C compiler or no sh"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)
        if detail != "": print("       " + str(detail)[:700])
def rd(*p): return open(os.path.join(SRC, *p), encoding="utf-8", errors="surrogateescape").read()
def cfun(src, sig):
    """a C function (or table) from its first line to the closing brace in column 0"""
    i = src.find("\n" + sig)
    if i < 0: return ""
    j = src.find("\n}", i); return src[i:src.index("\n", j + 1) + 1]
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
def unc(s): return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s)
def shell(text):
    """the shell inside C string lines; C comments and macros between them are left out"""
    return "".join(unc(x) for l in re.sub(r"(?m)^\s*/\*.*?\*/\s*$", "", text, flags=re.S).split("\n") if l.lstrip().startswith('"') for x in LIT.findall(l))
tmp = tempfile.mkdtemp(prefix="bq16_")
shells = [("sh", [SH])] + ([("ash", [BB, "ash"])] if BB else [])
def runsh(cmd, text, **env):
    p = os.path.join(tmp, "t.sh"); open(p, "w").write(text)
    r = subprocess.run(cmd + [p], capture_output=True, text=True, env=dict(os.environ, **env), cwd=tmp, timeout=30)
    return r.stdout, r.stderr
def build(name, text, *inc):
    c, x = os.path.join(tmp, name + ".c"), os.path.join(tmp, name); open(c, "w", encoding="utf-8", errors="surrogateescape").write(text)
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Werror", "-Wno-unused-function", "-Wno-unused-variable", "-Wno-format-truncation", "-o", x, c], capture_output=True, text=True)
    check("%s builds on the host" % name, r.returncode == 0, r.stderr); return x if r.returncode == 0 else ""
try:
    rw, wt, rt, mc, tp = rd("rc", "rwarden.c"), rd("rc", "rwatch.c"), rd("rtrafd", "rtrafd.c"), rd("rmcpd", "rmcpd.c"), rd("www", "Reaper_Traffic.asp")

    # ---- R-01: Dreadwatch's never-block names
    i = rw.find('"rw_dexempt() {\\n"'); fn = shell(rw[i:rw.find('"}\\n"', i) + 5])
    check("rw_dexempt is there", fn.startswith("rw_dexempt() {") and fn.rstrip().endswith("}"), fn[-80:])
    open(os.path.join(tmp, "allow"), "w").write("first.example threatview.example last.example")	# as the page saves it: no line end
    open(os.path.join(tmp, "f.cs"), "w").write("custom1 https://cdn.source.example/list.txt\ncustom2 https://two.source.example/\n")
    names = "last.example\nsub.last.example\ncdn.source.example\ntwo.source.example\nthreatview.example\nbad.example\n"
    for tag, cmd in shells:
        out, err = runsh(cmd, "_nv() { :; }\nTMP=%s/f; RW_DNSA=%s/allow; DALW=''; DF=''\n%s\nprintf '%s' | rw_dexempt\n" % (tmp, tmp, fn, names.replace("\n", "\\n")))
        check("[%s] the last never-block name and the first custom source are both exempt, a listed name is not" % tag, out.split() == ["bad.example"], (out, err))
    open(os.path.join(tmp, "allow"), "w").write("one.example\n"); os.unlink(os.path.join(tmp, "f.cs"))
    out, err = runsh([SH], "_nv() { :; }\nTMP=%s/f; RW_DNSA=%s/allow; DALW=''; DF=''\n%s\nprintf 'one.example\\nbad.example\\n' | rw_dexempt; cat $TMP.ex\n" % (tmp, tmp, fn))
    check("no custom source, a list with a line end: as before, and no empty name in the set", out.split() == ["bad.example", "arpa", "lan", "local", "one.example"] and "\n\n" not in out, (out, err))

    # ---- R-04: countries no longer selected
    g = cfun(rw, "static void rw_emit_geo_clean(FILE *f)"); vc = cfun(rw, "static int rw_valid_cc(")
    check("rw_emit_geo_clean is there, after the rules in apply.sh and ahead of the updater's save",
          bool(g) and rw.count("\trw_emit_geo_clean(f);") == 2 and rw.find("\trw_emit_geo_clean(f);") > rw.find("fprintf(f, REAPER_HOOK_RUN);")
          and 0 < rw.rfind("\trw_emit_geo_clean(f);") < rw.find('"SVT=$TMP.sets; : > $SVT\\n"'))   # 2026-12-20: the copy is put together in RAM first
    if g:
        x = build("geoclean", "#define _GNU_SOURCE\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <ctype.h>\nstatic char *V;\nstatic char *nvram_safe_get(const char *k) { (void)k; return V; }\n"
                  + vc + g + "int main(int c, char **v) { V = c > 1 ? v[1] : \"\"; rw_emit_geo_clean(stdout); return 0; }\n")
        STUB = r'''
ipset() { case "$1" in
  list) cat sets ;;
  destroy) case " $USED " in *" $2 "*) echo "in use" >&2; return 1 ;; esac; grep -vx "$2" sets > sets.n; mv sets.n sets ;;
  *) echo "UNEXPECTED $*" ;; esac; }
logger() { echo "LOG $*"; }
'''
        ALL = ["rw_allow", "rw_ban", "rw_threat", "rw_threat6", "rw_g_va", "rw_g6_va", "rw_g_us", "rw_g6_us", "rw_g_de_t", "rwfw_office", "rw_geo_x"]
        def clean(cmd, sel, used=""):
            open(os.path.join(tmp, "sets"), "w").write("\n".join(ALL) + "\n")
            out, err = runsh(cmd, STUB + subprocess.run([x, sel], capture_output=True, text=True).stdout, USED=used)
            return [s for s in ALL if s not in open(os.path.join(tmp, "sets")).read().split()], out.strip(), err.strip()
        for tag, cmd in shells if x else []:
            check("[%s] one country taken off: its two sets go, the selected one's and all other sets stay" % tag, clean(cmd, "US") == (["rw_g_va", "rw_g6_va"], "LOG -p user.info -t rwarden countries no longer selected: 2 address set(s) removed", ""), clean(cmd, "US"))
            check("[%s] none selected: every country set goes, a set in the middle of an update stays" % tag, clean(cmd, "")[0] == ["rw_g_va", "rw_g6_va", "rw_g_us", "rw_g6_us"], clean(cmd, ""))
            r = clean(cmd, "us", "rw_g_va")
            check("[%s] a set a rule still uses stays, without an error" % tag, r[0] == ["rw_g6_va"] and r[2] == "", r)
            check("[%s] both selected: nothing removed, nothing logged" % tag, clean(cmd, "VA,us") == ([], "", ""), clean(cmd, "VA,us"))
            check("[%s] junk in the setting selects nothing and runs nothing" % tag, clean(cmd, "u$(reboot) v'a us")[0] == ["rw_g_va", "rw_g6_va"], clean(cmd, "u$(reboot) v'a us"))

    # ---- R-02: IPv6 behind a provider that drops ICMPv6 - the TCP probe was held out of v4.2.0 (owner 2026-12-19: the
    # router makes no new outbound request by itself). Section 1c stays ping-only and reports the fault as before.
    # review 2026-12-20 (E-6, X24): the ping itself now needs reaper_v6probe on (off at factory)
    i = wt.find('"  if [ \\"$(_nvc reaper_v6probe)\\" = 1 ] && ! ping6 -c1 -W3 2606:4700:4700::1111'); blk = shell(wt[i:wt.find('"# 2) loopback DNS', i)])
    check("section 1c is there, and pings only with reaper_v6probe on", i > 0 and "wan6-internet" in blk)
    check("section 1c makes no TCP or HTTPS connection (no curl, no nc, no wget): no new outbound request",
          not re.search(r"\b(curl|nc|wget)\b", blk) and "TCPPROBE" not in wt, blk[:400])
    check("section 1c: no ping answer = the wan6-internet fault, as in v4.1.0", 'FAIL=\\"$FAIL wan6-internet\\"' in wt[i:i + 400], wt[i:i + 400])
    # ---- R-05: whose connection is it
    st = re.search(r"\ntypedef struct \{[^}]*\} top_t;", rt); pr = re.search(r'\t\tfprintf\(o, "%s\{\\"src\\".*?;\n', rt, re.S)
    x = build("toptalk", "#include <stdio.h>\n#include <stdint.h>\n#include <string.h>\n#include <arpa/inet.h>\n#define NTOP 8\n#define strlcpy(d, s, n) snprintf(d, n, \"%s\", s)\n"
              "static long ct_iv_ms = 1000; static uint32_t lan_ip = 0xC0A83201u;\n"
              "static int is_self6(const unsigned char *a) { unsigned char s[16]; inet_pton(AF_INET6, \"2001:db8::1\", s); return !memcmp(a, s, 16); }\n"
              "static int arp_mac(const char *ip, char *o, size_t n) { if (strcmp(ip, \"192.168.50.20\")) return 0; snprintf(o, n, \"02:00:5E:00:53:01\"); return 1; }\n"
              "static const char *jesc(const char *s, char *b, size_t n) { (void)b; (void)n; return s; }\n"
              + (st.group(0) if st else "") + "\nstatic top_t top[NTOP]; static int ntop;\n" + cfun(rt, "static int top_is_self(const char *ip)") + cfun(rt, "static void top_note(const char *src")
              + '''int main(void) { FILE *o = stdout; int i; char eb[80], eb2[80], eb3[80];
	top_note("192.168.50.1", "192.168.50.30", 5201, 6, 900, 100, NULL);
	top_note("2001:db8::1", "2001:db8:ffff::9", 443, 6, 800, 100, NULL);
	top_note("192.168.50.20", "192.0.2.9", 443, 6, 700, 100, NULL);
	top_note("192.168.50.77", "192.0.2.9", 443, 6, 600, 100, NULL);	/* a device without an ARP entry */
	printf("["); for (i = 0; i < ntop; i++) {
''' + (pr.group(0) if pr else "") + '\t} printf("]\\n"); return 0; }\n')
    o = json.loads(subprocess.run([x], capture_output=True, text=True).stdout) if x else []
    check("the router's own rows are marked, over IPv4 and IPv6", [t.get("self") for t in o[:2]] == [1, 1], o)
    check("a device is not, with or without a MAC", len(o) == 4 and all("self" not in t for t in o[2:]) and o[2]["smac"] and not o[3]["smac"], o)
    NODE = shutil.which("node") or shutil.which("nodejs")
    check("page: Top talkers uses the mark, never an empty MAC", "'+talkerCell(t)+'" in tp and "devCell(t.src,t.smac)+'" not in tp)
    if NODE and "function talkerCell" in tp:
        en = dict(re.findall(r"^(\w+)=(.*)$", rd("www", "EN.dict"), re.M))
        js = lambda sig, end="\n}\n": re.sub(r"<#(\w+)#>", lambda m: en.get(m.group(1), "?" + m.group(1)), tp[tp.index(sig):tp.index(end, tp.index(sig))] + ("\n}\n" if end == "\n}\n" else "\n"))
        prog = "function esc(s){return String(s);} function devCell(a,b){return 'DEV '+a;}\n" + js("function talkerCell(t){") + r'''
var E={}; var document={getElementById:function(i){return E[i]=E[i]||{style:{}};},querySelector:function(){return {textContent:'24 hours'};}};
var curWin='live', gated=false, nodata=false, stalled=false, curStore='RAM';
''' + js("function setPill", "\nfunction setStalled") + r'''
var out=[talkerCell({src:'192.0.2.1',self:1}),talkerCell({src:'192.0.2.2',smac:''})];
setPill(); out.push(E.winnote.style.display); curWin='m5'; setPill(); out.push(E.winnote.style.display, E.winnote.textContent);
curStore='USB'; setPill(); out.push(E.winnote.textContent); gated=true; setPill(); out.push(E.winnote.style.display);
console.log(JSON.stringify(out));'''
        p = subprocess.run([NODE, "-e", prog], capture_output=True, text=True); o = json.loads(p.stdout or "[]")
        check("page (node): 'This router' with its address, a device as before", len(o) == 7 and "This router" in o[0] and "192.0.2.1" in o[0] and o[1] == "DEV 192.0.2.2", (o, p.stderr[-300:]))
        check("page (node): the note stands under the history windows only, with the RAM sentence only while there is no storage",
              len(o) == 7 and o[2] == "none" and o[3] == "" and o[4] == en["RTRF_106"] + " " + en["RTRF_107"] and o[5] == en["RTRF_106"] and o[6] == "none", o)

    # ---- R-13: the Advisor's two tools
    wl = mc[mc.index("\nstatic const char *NV_WHITELIST[]"):]; wl = wl[:wl.index("};") + 2]
    body = cfun(mc, "static int nv_whitelisted(") + cfun(mc, "static void sb_nv_pair(") + cfun(mc, "static void tool_wireless(") + cfun(mc, "static void tool_traffic(").replace("/tmp/rtraf/", tmp + "/rtraf/") + cfun(mc, "static void tool_nvram(")
    x = build("advisor", r'''#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
typedef struct { int x; } sbuf_t;
static void sb_puts(sbuf_t *s, const char *t) { (void)s; fputs(t, stdout); }
static void sb_json_str(sbuf_t *s, const char *t) { (void)s; printf("\"%s\"", t); }
static void sb_addfile(sbuf_t *s, const char *p, size_t c) { FILE *f = fopen(p, "r"); int k; (void)s; (void)c; if (!f) { fputs("(unavailable)", stdout); return; } while ((k = fgetc(f)) != EOF) putchar(k); fclose(f); }
static int key_is_secret(const char *k) { (void)k; return 0; }
static char *nvram_safe_get(const char *k) { char *v = getenv(k); return v ? v : ""; }
static int nvram_match(const char *k, const char *v) { return !strcmp(nvram_safe_get(k), v); }
''' + wl + body + '''
int main(int c, char **v) { sbuf_t s; if (!strcmp(v[1], "t")) tool_traffic(&s, c > 2 ? v[2] : NULL); else if (!strcmp(v[1], "w")) tool_wireless(&s); else tool_nvram(&s); return 0; }
''')
    def adv(*a, **e):
        t = subprocess.run([x] + list(a), capture_output=True, text=True, env=dict(os.environ, **e)).stdout if x else ""
        try: return json.loads(t)
        except ValueError: return t
    os.makedirs(os.path.join(tmp, "rtraf")); open(os.path.join(tmp, "rtraf", "live.json"), "w").write('{"wan":{}}')
    o = adv("t", rtraf_enable="0"); check("get_traffic, Analyzer off: says so, even with an old file there", isinstance(o, dict) and o.get("error") == "traffic_analyzer_off" and "turn it on" in o.get("hint", ""), o)
    o = adv("t", "day", rtraf_enable="1"); check("get_traffic, on but no data for the window yet: says that", isinstance(o, dict) and o.get("error") == "no_data_yet", o)
    check("get_traffic, on: the data as it is", adv("t", rtraf_enable="1") == {"wan": {}})
    W = {"sdn_rl": "<1>MAINBH>1>0>0>1>0<3>MAINFH>1>0>0>3>0<4>MAINFH>1>0>0>4>0", "apm3_ssid": "Home", "apm4_ssid": "Back", "apm4_hide_ssid": "1", "apm3_security": "<3>psk2sae>aes>SECRETKEY>0", "apm4_security": "<3>sae>aes>SECRETKEY>0",
         "wl0_closed": "1", "wl3_channel": "37", "wl3_bw": "6"}
    o = adv("w", **W)
    check("get_wireless_status: hidden per network of the user's, the internal network's flag is gone, no key in it",
          isinstance(o, dict) and [(n["ssid"], n["auth"], n.get("hidden")) for n in o["networks"]] == [("Home", "psk2sae", False), ("Back", "sae", True)] and not any("closed" in k for k in o["radios"]) and "SECRETKEY" not in json.dumps(o), o)
    check("three radios: no fourth one, although the defaults carry its settings", isinstance(o, dict) and not any(k.startswith("wl3_") for k in o["radios"]), o)
    o = adv("w", wl3_ifname="wl3", **W); check("four radios: the fourth one is there", isinstance(o, dict) and o["radios"].get("wl3_channel") == "37" and o["radios"].get("wl3_bw") == "6", o)
    o = adv("n", **W); check("get_nvram: the same two rules", isinstance(o, dict) and not any(k.startswith("wl3_") or k.endswith("_closed") for k in o), o)
    cat = mc[mc.index("static const char *TOOLS_CATALOG"):]; cat = "".join(unc(y) for l in cat[:cat.index(";\n")].split("\n") if l.startswith('"') for y in LIT.findall(l))
    check("the tool list is still JSON and names the requirement", '"name":"get_traffic"' in cat and "Needs the Traffic Analyzer to be switched on" in cat and bool(json.loads(re.sub(r",\s*\]?$", "", cat.strip()) + "]" if not cat.strip().endswith("]") else cat)))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("\n%s" % ("all checks passed" if not fails else "%d check(s) failed" % len(fails)))
sys.exit(1 if fails else 0)
