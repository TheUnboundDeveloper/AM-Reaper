#!/usr/bin/env python3
"""Reaper_System.asp - Administration > System on the Reaper kit (Reaper-native UI wave 1, 2026-10-22).

WHY. The page replaces Advanced_System_Content.asp (51 posted settings, the credential flow, the certificate
buttons, the time-zone table). This pins what the parity harness cannot see: every hidden nvram input the
parity file calls "covered" exists on the form, every dict token the page uses exists, tokens sit only inside
backticks in JS (rule 29), the time-zone table was copied whole, the page is ASCII, its script parses, the
kit's rp.md5 is a correct MD5 (the /chpass.cgi contract), and the stock page is redirected + unlinked.

WHAT IT DOES. Source checks on www/Reaper_System.asp, www/reaper/rp.js, www/reaper/menu.js,
www/Main_ReaperDash.asp, www/reaper_shell.asp, httpd/reaper_inject.c; `node --check` on the page script and a
node run of rp.md5 against RFC 1321 vectors.
"""
import json, os, re, shutil, subprocess, sys, tempfile

SRC = os.environ.get("REAPER_SRC", "/home/reaper/asuswrt-be96u/release/src/router")
www = os.path.join(SRC, "www")
P = os.path.join(www, "Reaper_System.asp")
if not os.path.exists(P):
    print("SKIP: Reaper_System.asp not found"); sys.exit(0)
rd = lambda p: open(p, encoding="utf-8", errors="surrogateescape").read()
t = rd(P)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:300] if detail else ""))

check("ASCII only", not any(ord(c) > 127 for c in t))
check("on the kit: rp.css + rp.js, reaper-native meta, no jQuery / httpApi / state.js",
      '<link rel="stylesheet" href="/reaper/rp.css">' in t and '<script src="/reaper/rp.js"></script>' in t
      and '<meta name="reaper-native" content="1">' in t and not re.search(r'src="/(js/jquery|js/httpApi|state)\.js"', t))

# every covered field of the parity file is a hidden input, disabled (changed-fields-only pattern)
par = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_parity", "Advanced_System_Content.json"), encoding="utf-8"))
covered = [k for k, v in par["fields"].items() if v == "covered"]
missing = [k for k in covered if not re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(k), t[t.rfind("<script>"):])]
check("every covered setting is named in the page script, rp.changed posts it (%d)" % len(covered), not missing, missing)
# second review 2027-01-01 (F2-2; first review E-9): the Contrast panel is headed by its own text, not by the colour-blind one
check("the Contrast panel has its own heading", '<div class="panel" id="p_hc">\n    <h2><#RADM_111#></h2>' in t and '<h2><#RADM_82#></h2>' not in t[t.index('id="p_hc"'):t.index('id="p_hc"') + 200])
check("the form posts to start_apply.htm with its own page name", 'name="current_page" value="Reaper_System.asp"' in t and 'name="next_page" value="Reaper_System.asp"' in t)
check("only changed settings are posted (rp.post with the diff) and the script is built per change",
      "rp.post(document.form, changed, script, wait, false)" in t and "if (has('ntpd_enable')) S.push('restart_dnsmasq');" in t
      and "S.push('restart_leds')" in t and "S.push('restart_usb_idle')" in t and "S.push('restart_httpd'); if (FTP_TLS) S.push('restart_ftpd');" in t
      and "var script = S.length ? S.join(';') : 'saveNvram'" in t)
check("credentials: the stock apply (saveNvram;restart_chpass) then rp.chpass against the current session (rule 28)",
      "f.action_script.value = 'saveNvram;restart_chpass'; f.action_wait.value = '0'; f.submit();" in t and "var rc = rp.chpass(post);" in t
      and "if (!IS_DEFAULT_PW){ post.cur_username = NV.http_username; post.cur_passwd = cur; }" in t)
check("access list: stock format <enable>ip>type, 4 entries, legacy http_client/http_clientlist kept in step",
      "return ACL.map(function(r){ return '<' + r.en + '>' + r.ip + '>' + r.type; }).join('');" in t
      and "if (ACL.length >= 4)" in t and "c.http_clientlist = ACL.map(function(r){ return '<' + r.ip; }).join('');" in t
      and "c.http_client = c.enable_acc_restriction;" in t)
check("time zone: the stock table copied whole (select + 100 zones), DST rule built as Mm.w.d/h,Mm.w.d/h, presets from /ajax/tz_db.json",
      len(re.findall(r'^\s+\["[A-Za-z0-9_.+-]+",\s*`', t, re.M)) >= 100 and '["select", `<#Select_menu_default#>`]' in t
      and "return 'M' + q('dst_start_m').value + '.' + q('dst_start_w').value" in t and "x.open('GET', '/ajax/tz_db.json', true);" in t)
check("reboot schedule: 7 day flags + HHMM, the V2 monthly form DDHHMM; like stock, only a type change resets the other field",
      "c.reboot_schedule_month = ('0' + q('s_rbmonthday').value).slice(-2) + hh + mm;" in t
      and "if (type !== NV.reboot_schedule_type){ if (type === '0') c.reboot_schedule_month = '000300'; else c.reboot_schedule = '00000000300'; }" in t)
check("SSH keys: one per line in the box, '>'-joined in nvram (what rc/ssh.c splits on)",
      "q('ta_sshd_authkeys').value = NV.sshd_authkeys.replace(/>/g, '\\n')" in t and ".filter(function(l){ return l; }).join('>');" in t)
check("shell timeout shown in minutes, stored in seconds; an untouched value keeps its exact seconds",
      "String((parseInt(m, 10) || 0) * 60)" in t and "? NV.shell_timeout :" in t)
check("mode gates: remote access, access list + WAN-down redirect router mode only; NTP server rows router/WISP; WAN SSH option dropped outside router mode",
      "if (!ROUTER){ q('p_remote').classList.add('off'); return; }" in t and "if (!ROUTER){ q('p_acl').classList.add('off'); return; }" in t
      and "show('r_natredir', ROUTER)" in t and "var ntpd = sup('ntpd') && ROUTING;" in t and "if (!ROUTER) q('o_ssh_wan').remove();" in t)
check("support gates: captcha, HTTPS, ssh, plc, dualwan, boostkey, pwrsave, pcache_ratio, hdspindown, usb3, reboot_schedule, REBOOT_SCHED_V2",
      all(("sup('%s')" % f) in t for f in ("captcha", "HTTPS", "ssh", "plc", "dualwan", "boostkey", "pwrsave", "pcache_ratio", "hdspindown", "usb3", "reboot_schedule", "REBOOT_SCHED_V2")))
check("certificate buttons follow le_enable / casignedcert / http_enable like the stock page; renew polls httpd_check.xml",
      "if (LE === '1'){ root = false; nsrv = false; nroot = false; }" in t and "else if (LE === '2'){ nroot = false; if (CAS !== '1'){ nsrv = false; root = false; } }" in t
      and "clear_file.cgi?clear_file_name=" in t and "/httpd_check.xml?_=" in t)
check("?af= deep links honoured (http_passwd2, reboot_schedule_enable_x)", "if (AF === 'http_passwd2'){ credOpen(); }" in t and "AF === 'reboot_schedule_enable_x'" in t)
check("after a protocol/port change the page follows the web interface to its new address",
      "top.location.href = base + '/reaper_shell.asp#Reaper_System.asp';" in t)
check("one-line clipped message surface with a title when clipped (rule 41)", "m.setAttribute('title', t)" in t and ".msg{font-size:12.5px;color:var(--amber);white-space:nowrap;overflow:hidden;text-overflow:ellipsis" in t)
# r20 (2026-10-22): the r19 page declared a top-level `var esc = rp.esc`, which replaced reaper_util.js's window.esc;
# rp.esc delegated to window.esc and recursed forever, init() died at the first time-zone option, and every select
# filled after it (zone, DST, reboot day) stayed empty, so Apply refused with "Fields cannot be blank".
js_all = t[t.rfind("<script>"):]
check("the page script runs in a closure and declares no globals (a top-level var can shadow reaper_util.js's window.esc)",
      js_all.startswith("<script>\n(function(){\n'use strict';") and js_all.rstrip().endswith("boot();\n})();\n</script>\n</body>\n</html>")
      and js_all.count("<script>") == 1 and "onclick=" not in t)
check("each section initialises in its own guard; a section that failed to load is left out of Apply, not posted blank",
      "BROKEN[s.panel] = 1;" in t and "if (!BROKEN[s.panel]) s.collect(c);" in t and t.count('<div class="secerr"><#RADM_78#></div>') >= 12)
check("five tabs, empty ones hidden; a validation error opens the field's tab and marks the row",
      all(('data-t="%s"' % x) in t and ('id="tab_%s"' % x) in t for x in ("access", "ssh", "time", "hw", "maint"))
      and "w.classList.toggle('gone', !any);" in t and "if (t) showTab(t);" in t and "row.classList.add('bad');" in t)
check("access-list switch shows nvram's state (r19 handed setChk a boolean that never equalled '1')",
      "setChk('t_acl', isOn(NV.enable_acc_restriction) || isOn(NV.http_client));" in t and "setChk = rp.setChk" in t
      and "rp.setChk = function(id, on){ rp.q(id).checked = !!on; };" in rd(os.path.join(www, "reaper", "rp.js")))
check("hidden rows post nothing: the WPS-button row only when shown; an unset switch is not an edit",
      "if (shown('r_wpsbtn')){" in t and "if (was === '' && c[k] === '0' && (/^t_/.test(FIELD_CTL[k] || '') || k === 'reaper_hcmode')) continue;" in t)   # 2027-01-01: the Contrast selector too

# tokens
en = rd(os.path.join(www, "EN.dict"))
toks = sorted(set(re.findall(r"<#([A-Za-z0-9_]+)#>", t)))
miss = [k for k in toks if ("\n%s=" % k) not in en]
check("every dict token the page uses exists in EN.dict (%d tokens)" % len(toks), not miss, miss)
js = t[t.rfind("<script>"):]
js_wo = re.sub(r"`[^`]*`", "", js)
check("tokens inside the script only within backticks (rule 29)", "<#" not in js_wo, [m.group(0) for m in re.finditer(r".{0,40}<#[A-Za-z0-9_]+#>", js_wo)][:3])
PACKS = "EN DE FR ES BR IT NL DA NO SV FI PL CZ SL HU RO RU UK TR MS TH JP KR CN TW".split()
# RADM_43 was never used and was pruned with the review 2026-10-24 dictionary sweep (Q-C2-9)
missing_packs = [p for p in PACKS if not all(("\nRADM_%02d=" % k) in rd(os.path.join(www, p + ".dict")) for k in range(1, 81) if k != 43)]
check("RADM_01-80 in all 25 packs (43 pruned as unused)", not missing_packs, missing_packs)
check("RADM_ does not collide with Sysinfo's RSYS_ family", "RSYS_" not in t)

# wiring
menu = rd(os.path.join(www, "reaper", "menu.js")); dash = rd(os.path.join(www, "Main_ReaperDash.asp")); shell = rd(os.path.join(www, "reaper_shell.asp"))
inj = rd(os.path.join(SRC, "httpd", "reaper_inject.c")); rpjs = rd(os.path.join(www, "reaper", "rp.js")); rpcss = rd(os.path.join(www, "reaper", "rp.css"))
check("menu model, shell fallback rail and dashboard rows point at Reaper_System.asp; nothing Reaper-owned links the stock page",
      "T('Reaper_System.asp', `<#menu5_6_2#>`)" in menu and "Advanced_System_Content" not in menu
      and dash.count('data-go="Reaper_System.asp"') == 4 and "Advanced_System_Content" not in dash and "Advanced_System_Content" not in shell)
check("httpd sends the stock page's address to Reaper_System.asp and keeps the query (?af=) - the gone-page stub (stage 5)",
      '{ "advanced_system_content.asp", "Reaper_System.asp", 0 }' in inj
      and "strchr(to, '?') ? \"&\" : \"?\"" in inj   # 2026-10-24: & after a ?tab= target
      and 'top.location.replace(\\"/reaper_shell.asp#%s\\"+(q?\\"%s\\"+q:\\"\\"));' in inj)
# 2026-10-23: r19/r20 were missing from reaper_native[], so httpd injected the stock skin (reaper_content.css)
# and its .tab rules drew a red border and a red hover fill on the page's tab containers.
check("httpd treats the page as native (bounce, no stock reaper_content.css)", '\t"Reaper_System.asp",' in inj
      and inj.index('\t"Reaper_System.asp",') > inj.index("static const char *reaper_native[]"))
# 7 tab bodies since 2026-12-08: Aura RGB (REAPER-AURA-TAB; hidden on models without Aura lighting)
check("each tab body sits in the kit's static frame (.rframe; quiet since 2026-11-28: a trace of the accent, the kit's line), with no hover state",
      t.count('<div class="tab rframe" id="tab_') == 7 and ".rframe{background:rgba(255,255,255,.022);border:1px solid var(--line)}" in rpcss
      and not re.search(r"\.(tab|rframe)(\.on)?:hover\s*[,{]", t + rpcss))
unlisted = sorted(f for f in os.listdir(www) if f.endswith(".asp") and '<meta name="reaper-native" content="1">' in rd(os.path.join(www, f))
                  and ('"%s"' % f) not in inj)
check("every page with the reaper-native meta is on an httpd inject list (else it gets the stock skin)", not unlisted, unlisted)
check("rp.js carries rp.md5 and rp.chpass (hexMD5 current, base64 new, http_id, POST body, synchronous)",
      "rp.md5 = function(s){" in rpjs and "rp.chpass = function(post){" in rpjs and "p.http_id = <% nvram_get_js(\"http_id\"); %>" in rpjs
      and "x.open('POST', '/chpass.cgi', false);" in rpjs and "p.new_passwd = btoa(p.new_passwd);" in rpjs)
check("rp.esc delegates to reaper_util.js's ReaperEsc and never to window.esc (a page global could point that back at rp.esc)",
      "var f = window.ReaperEsc; return (typeof f === 'function' && f !== rp.esc) ? f(s)" in rpjs and "window.esc(s)" not in rpjs)

# ---------------------------------------------------------------------------------------------------------------------
# reaper 2026-11-16 (bug review A2 item 1): with Access Restrictions on, the firewall drops EVERY IPv6 client from the
# web interface and SSH (stock behaviour, and the safe one: the list takes IPv4 only, and an open IPv6 side would let
# any client walk round it). The page now says so, and asks before it cuts off a page that is open over IPv6.
packs25 = sorted(f for f in os.listdir(www) if f.endswith(".dict") and f != "temp.dict")
pv = {}
for p in packs25:
    d = open(os.path.join(www, p), encoding="utf-8").read()
    for k in ("RADM_23", "RADM_81"):
        m = re.findall(r"^%s=(.*)$" % k, d, re.M)
        if len(m) == 1 and m[0].strip() and not any(c in m[0] for c in ('"', "`", "${", "<", ">")): pv[(p, k)] = m[0]
e23, e81 = pv.get(("EN.dict", "RADM_23"), ""), pv.get(("EN.dict", "RADM_81"), "")
check("EN RADM_23 says that IPv6 access is blocked while the restriction is on (and keeps the lock-out warning)",
      e23.endswith(" IPv6 access to the web interface and SSH is blocked while this is on.") and "or you lock yourself out." in e23, e23)
check("EN RADM_81 is the confirm; both EN strings plain ASCII",
      e81 == "You are connected over IPv6 and will lose this page when this is applied. Continue?" and all(31 < ord(c) < 127 for c in e23 + e81), e81)
check("RADM_23 and RADM_81 once in all %d packs, every pack names IPv6 in both" % len(packs25),
      len(packs25) == 25 and len(pv) == 50 and all("IPv6" in v for v in pv.values()),
      sorted(set((p, k) for p in packs25 for k in ("RADM_23", "RADM_81")) - set(k for k, v in pv.items() if "IPv6" in v))[:6])
check("RADM_81 has no ASCII apostrophe and is translated in every other pack",
      not [p for p in packs25 if "'" in pv.get((p, "RADM_81"), "") or (p != "EN.dict" and pv.get((p, "RADM_81")) == e81)])
ACLQ = ("  if (ROUTER && c.enable_acc_restriction === '1' && (c.enable_acc_restriction !== NV.enable_acc_restriction || c.restrict_rulelist !== NV.restrict_rulelist)\n"
        "      && String(location.hostname).indexOf(':') >= 0 && !confirm(`<#RADM_81#>`)) return NOPOST;\n")
v0 = t.find("function validate(c){\n"); v1 = t.find("\n}\n", v0)
VAL = t[v0:v1 + 3] if v0 > 0 else ""
# REAPER-APP-OPTIN (2026-11-28): one more question follows it - switching the ASUS Router app exemption ON
APPQ = ("  /* REAPER-APP-OPTIN: switching the app exemption ON is asked in so many words; off needs no question */\n"
        "  if (c.reaper_app_allow === '1' && !isOn(NV.reaper_app_allow) && !confirm(`<#RAPP_8#>`)) return NOPOST;\n")
check("validate(): a page open over IPv6 (':' in location.hostname) asks RADM_81 before the restriction is turned on or its list changes",
      ACLQ in VAL and VAL.rstrip().endswith(ACLQ.rstrip() + "\n" + APPQ + "  return '';\n}"), VAL[-700:])
check("Cancel posts nothing and shows no error",
      "var NOPOST = '\\x01';" in t and "  var c = collect(), err = validate(c), changed, n, k;\n  if (err){ if (err !== NOPOST) msg(err); return; }\n" in t
      and t.count("NOPOST") == 8)	# the definition, applyAll (twice), the IPv6 question, the app opt-in question, and
				# (REAPER-AURA-TAB, 2026-12-08) the Aura tab's three: schedule overlap, schedule in force, profile LED effect
fwc = rd(os.path.join(SRC, "rc", "firewall.c"))
f0 = fwc.find("void write_access_restriction(FILE *fp_ipv4, FILE *fp_ipv6)\n{"); f1 = fwc.find("\n}\n", f0)
FWA = fwc[f0:f1] if f0 > 0 else ""
check("firewall.c unchanged in substance: ONE count shared by both families gates the IPv6 DROP (an IPv4-only list still closes IPv6)",
      FWA.count("int  cnt = 0;") == 1 and FWA.count("cnt++;") == 1 and len(re.findall(r"\bint\s+cnt\w*\b", FWA)) == 1
      and 'if(cnt && fp_ipv6) {\n\t\t\tfprintf(fp_ipv6, "-A ACCESS_RESTRICTION -j DROP\\n");' in FWA
      and 'if(cnt && fp_ipv4) {\n\t\t\tfprintf(fp_ipv4, "-A ACCESS_RESTRICTION -j DROP\\n");' in FWA
      and FWA.index("cnt++;") > FWA.index("if (strchr(srcip, ':')) {") and "reaper 2026-11-16" not in FWA)

node = shutil.which("node")
if node and ACLQ in VAL:
    # the confirm statement itself, run with a stand-in page state
    stmt = ACLQ.replace("`<#RADM_81#>`", "'RADM_81'")
    hj = ("var NOPOST = '\\x01', ROUTER = true, NV, location, ASKED, ANSWER;\nfunction confirm(m){ ASKED.push(m); return ANSWER; }\n"
          "function v(c){\n" + stmt + "  return '';\n}\n"
          "function run(host, nvOn, nvList, cOn, cList, answer, router){ ASKED = []; ANSWER = answer; ROUTER = router !== false; location = {hostname: host};\n"
          "  NV = {enable_acc_restriction: nvOn, restrict_rulelist: nvList};\n"
          "  var r = v({enable_acc_restriction: cOn, restrict_rulelist: cList}); return [r === NOPOST ? 'stop' : r === '' ? 'go' : '?', ASKED.length]; }\n"
          "var L1 = '<1>192.0.2.10>3', L2 = '<1>192.0.2.10>3<1>192.0.2.11>1';\n"
          "console.log(JSON.stringify({on_v6_cancel: run('[2001:db8::1]', '0', L1, '1', L1, false), on_v6_ok: run('[2001:db8::1]', '0', L1, '1', L1, true),\n"
          "  bare_v6: run('2001:db8::1', '', '', '1', L1, false), list_v6: run('[2001:db8::1]', '1', L1, '1', L2, false), same_v6: run('[2001:db8::1]', '1', L1, '1', L1, false),\n"
          "  off_v6: run('[2001:db8::1]', '1', L1, '0', L1, false), on_v4: run('192.0.2.1', '0', L1, '1', L1, false), on_name: run('router.example', '0', L1, '1', L1, false),\n"
          "  apmode: run('[2001:db8::1]', '0', L1, '1', L1, false, false)}));\n")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(hj); jp = f.name
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}
    check("node: over IPv6, turning it on asks once - Cancel stops (nothing posted), OK goes on",
          o.get("on_v6_cancel") == ["stop", 1] and o.get("on_v6_ok") == ["go", 1] and o.get("bare_v6") == ["stop", 1], (r.stderr[-300:], o))
    check("node: over IPv6, a changed list while on asks; an unchanged one, or turning it off, does not",
          o.get("list_v6") == ["stop", 1] and o.get("same_v6") == ["go", 0] and o.get("off_v6") == ["go", 0], o)
    check("node: over IPv4 or a host name nothing is asked; outside router mode nothing is asked",
          o.get("on_v4") == ["go", 0] and o.get("on_name") == ["go", 0] and o.get("apmode") == ["go", 0], o)

if node:
    s = re.findall(r"<script>(.*?)</script>", t, re.S)[-1]
    s = re.sub(r"<%.*?%>", "0", re.sub(r"<%\s*nvram_get_js\([^%]*%>", '""', s)); s = re.sub(r"<#[A-Za-z0-9_-]+#>", "X", s)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(s); jp = f.name
    r = subprocess.run([node, "--check", jp], capture_output=True, text=True); os.unlink(jp)
    check("page script parses (node --check)", r.returncode == 0, r.stderr[-400:])
    # rp.md5 against RFC 1321 vectors, rp.js run under node with a stub DOM
    harness = ("var window = {}; var document = {readyState: 'complete', addEventListener: function(){}, querySelectorAll: function(){ return []; },"
               " getElementById: function(){ return null; }, body: {appendChild: function(){}} }; window.addEventListener = function(){};"
               " var XMLHttpRequest = function(){};\n" + re.sub(r"<%.*?%>", "", re.sub(r"<%\s*nvram_get_js\([^%]*%>", '""', rpjs))
               + "\nconsole.log(JSON.stringify([window.rp.md5(''), window.rp.md5('abc'), window.rp.md5('message digest'), window.rp.md5('The quick brown fox jumps over the lazy dog')]));\n")
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(harness); jp = f.name
    r = subprocess.run([node, jp], capture_output=True, text=True); os.unlink(jp)
    want = ["d41d8cd98f00b204e9800998ecf8427e", "900150983cd24fb0d6963f7d28e17f72", "f96b697d7cb7938d525a2f31aaf161d0", "9e107d9d372bb6826bd81d3542a419d6"]
    got = []
    try: got = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: pass
    check("rp.md5 matches the RFC 1321 vectors under node", got == want, (r.stderr[-300:] or got))
else:
    print("note: node not found - syntax and md5 checks skipped")

if fails:
    print("\n%d FAILED:" % len(fails))
    for x in fails: print("  - " + x)
    sys.exit(1)
print("\nall checks passed")
