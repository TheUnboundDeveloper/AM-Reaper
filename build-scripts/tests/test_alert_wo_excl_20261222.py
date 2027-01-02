#!/usr/bin/env python3
"""REAPER-ALERT-WOEXCL (review 2026-12-20 O4, owner D11): devices left out of the "a device tried to reach a blocked
address" alert.

WHY. A torrent client that meets blocked countries all day raised that alert every hour, so the alert said nothing any
more. A listed device is still blocked, logged and counted; only the alert's own sum leaves it out.

WHAT IT DOES. Builds Warden's counter scripts on the host and runs them against a stand-in iptables: the outbound count
for the alert leaves the excluded packets out, the statistics keep them, over a bank and a rebuild. Runs the real
rnotify.sh (sh and busybox ash): the device named as "most" is never an excluded one, by hardware address, IPv4 or IPv6;
the record of an older firmware still matches. Compiles the page's validator from httpd/web.c. Checks the rule order, the
page and the 25 packs.

2026-12-31 REAPER-WARDEN-NOLOG (field request): a switch under the list keeps the same devices out of the firewall log. Their
own DROP then stands ahead of the log rule, so they are blocked and counted as before; the log collector's own count of
lines held back (rflogd, compiled here) must not mistake them for lost lines. Exit 0 pass, 1 fail, 77 skipped."""
import os, re, shutil, subprocess, sys, tempfile
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no cc"); sys.exit(77)
fails = []
def check(n, c, d=""):
    print(("ok   " if c else "FAIL ") + n + (" :: " + str(d)[:600] if d and not c else ""))
    if not c: fails.append(n)
def rd(r): return open(os.path.join(SRC, r), encoding="utf-8", errors="surrogateescape").read()
def wr(p, s, x=False):
    open(p, "w").write(s)
    if x: os.chmod(p, 0o755)
rw, web, sh, page = rd("rc/rwarden.c"), rd("httpd/web.c"), rd("wallguard/rnotify.sh"), rd("www/Reaper_Firewall.asp")
def fn(t, sig):
    a = t.index(sig); return t[a:t.index("\n}\n", a) + 3]
W = tempfile.mkdtemp(prefix="woex-")
try:
    # ---------------------------------------------------------------- the rules
    ga = fn(rw, "static void rw_gen_apply(void)")
    for i in ("iptables", "ip6tables"):
        a, b, c = (ga.find(x) for x in ('rfl_sh_rule(f, "%s -A RW_ODROP"' % i, 'rw_noalert_rule(f, "%s")' % i, '"%s -A RW_ODROP -j DROP' % i))
        check("%s: logged first, then the excluded devices' own DROP, then everybody's" % i, 0 < a < b < c, (a, b, c))
        d = ga.find('rw_nolog_rule(f, "%s")' % i)
        check("%s: with the switch on, the devices kept out of the log are dropped before the log rule, and only where there is one" % i,
              0 < d < a and 'if (nvram_match("rwarden_log", "1")) {\n\t\t\trw_nolog_rule(f, "%s");\n\t\t\trfl_sh_rule(f, "%s -A RW_ODROP"' % (i, i) in ga, (d, a))
    check("the second set is made with the first, and its rule is written only when it is there",
          0 < ga.find("ipset create rw_nolog hash:mac -exist") < ga.find("rw_nolog_rule(f,") and "ipset list -n rw_nolog >/dev/null 2>&1 && %s -A RW_ODROP -m set --match-set rw_nolog src -j DROP" in rw)
    check("the set is there before any rule names it, and a rule is written only when it is",
          0 < ga.find("ipset create rw_noalert hash:mac -exist") < ga.find("rw_noalert_rule(f,") and "ipset list -n rw_noalert >/dev/null 2>&1 && %s -A" in rw)
    check("the set is never copied to flash with the feeds (a restore would bring back a device taken off the list), and is made whether or not outbound blocking is on",
          "grep -E '^rw_' | grep -vE '_(t|tmp)$|^rw_no(alert|log)$'" in rw and '\n\tfputs("ipset create rw_noalert' in ga)
    check("a Save fills the set without a firewall build", "rw_noalert_sync();" in fn(rd("rc/rnotify.c"), "void start_rnotify(void)"))

    # ---------------------------------------------------------------- the counters
    rt, jf, bi, cn = (os.path.join(W, x) for x in ("rwarden", "jffs", "bin", "cnt"))
    for x in (rt, jf, bi, cn): os.mkdir(x)
    defs = "\n".join(re.findall(r'^#define RW_\w+\s+(?:"|RW_)[^\n]*', rw, re.M)) + "\n" + re.search(r"#define RW_SH_CTR \\\n(?:.*\\\n)*.*\n", rw).group(0)
    na = re.search(r"#define RW_SH_NOALERT \\\n(?:.*\\\n)*.*\n", rw).group(0)
    c = ('#include <stdio.h>\n#include <stdlib.h>\n#include <unistd.h>\n#include <sys/stat.h>\n#include "reaper_nv.h"\n' + defs + "\n" + na
         + fn(rw, "static void rw_gen_fold(void)\n{") + fn(rw, "static void rw_gen_blocks(void)\n{") + fn(rw, "void rw_noalert_sync(void)")
         + "int main(int c, char **v) { (void)v; if (c > 1) { rw_noalert_sync(); return 0; } rw_gen_fold(); rw_gen_blocks(); return 0; }\n")
    wr(W + "/g.c", c.replace("/tmp/rwarden", rt).replace("/jffs/rwarden", jf))
    r = subprocess.run([CC, "-w", "-iquote", os.path.join(SRC, "rc"), "-iquote", os.path.join(SRC, "shared"), "-o", W + "/g", W + "/g.c"], capture_output=True, text=True)
    check("the script writers build on the host", r.returncode == 0, r.stderr)
    subprocess.run([W + "/g"])
    ANY = {"iptables": "0.0.0.0/0            0.0.0.0/0", "ip6tables": "::/0                 ::/0"}
    wr(bi + "/iptables", """#!/bin/sh
f=${0##*/}; n() { cat "%s/$f.$1" 2>/dev/null || echo 0; }
case $f in iptables) A='%s' ;; *) A='%s' ;; esac
[ "$1" = -nvxL ] || exit 0
echo "Chain RW_DROP (1 references)"; echo "    $(n d) 60 DROP all -- * * $A"
echo "Chain RW_ODROP (1 references)"; echo "    pkts bytes target prot"
echo "    $(n l) 60 DROP all -- * * $A match-set rw_nolog src"
echo "    9 60 NFLOG all -- * * $A limit: avg 1/sec"
echo "    $(n x) 60 DROP all -- * * $A match-set rw_noalert src"; echo "    $(n o) 60 DROP all -- * * $A"
echo "Chain RW_SDROP (1 references)"; echo "    $(n s) 60 DROP all -- * * $A"
""" % (cn, ANY["iptables"], ANY["ip6tables"]), True)
    shutil.copy(bi + "/iptables", bi + "/ip6tables")
    wr(bi + "/nvram", '#!/bin/sh\n[ "$1" = get ] && cat "%s/nv.$2" 2>/dev/null\nexit 0\n' % W, True)
    wr(bi + "/logger", "#!/bin/sh\nexit 0\n", True); wr(bi + "/usleep", "#!/bin/sh\nexit 0\n", True)
    wr(bi + "/ipset", '#!/bin/sh\necho "$*" >> "%s/ipset.log"\n[ "$1" = list ] && [ -f "%s/noset" ] && exit 1\nexit 0\n' % (W, W), True)
    wr(bi + "/ip", '#!/bin/sh\necho "2001:db8::20 dev br0 lladdr aa:bb:cc:00:00:20 REACHABLE"\necho "fe80::21 dev br0 lladdr aa:bb:cc:00:00:21 STALE"\n', True)
    env = dict(os.environ, PATH=bi + os.pathsep + os.environ["PATH"])
    def cset(**k):
        for a, v in k.items(): wr(os.path.join(cn, a.replace("v4_", "iptables.").replace("v6_", "ip6tables.")), str(v))
    def out(*a): return subprocess.run(["sh", rt + "/blocks.sh"] + list(a), capture_output=True, text=True, env=env).stdout.strip()
    def bank(*a): subprocess.run(["sh", rt + "/fold.sh"] + list(a), env=env, capture_output=True)
    cset(v4_o=10, v4_x=500, v6_o=1, v6_x=40, v4_s=3, v4_d=7)
    check("the alert's outbound count leaves the excluded packets out, both IP families", out() == "3 11", out())
    bank(); b1 = out(); store = open(rt + "/" + [x for x in os.listdir(rt) if x.startswith("counters")][0]).read()
    check("... after a bank as well", b1 == "3 11", b1)
    check("the statistics still count them", "TOTAL 561" in store and "\nOUT 551" in store and "OUTX" not in store and out("win").split()[0] == "551", (store, out("win")))
    cset(v4_x=900); check("more from the excluded device alone: the alert's count does not move", out() == "3 11", out())
    bank(); cset(v4_o=12); check("... and another device's packets still do", out() == "3 13", out())
    bank(); w0 = int(out("win").split()[0]); cset(v4_l=300, v6_l=7)
    check("devices kept out of the log: still not in the alert's count, still in the statistics", out() == "3 13" and int(out("win").split()[0]) == w0 + 307, (out(), w0, out("win")))
    bank(); cset(v4_l=0, v6_l=0, v4_o=0, v4_x=0, v4_s=0, v4_d=0); bank("rebuilt"); cset(v4_o=2, v4_x=5); check("a rebuild in between loses and repeats nothing", out() == "3 15", out())

    # ---------------------------------------------------------------- the set
    log = W + "/ipset.log"
    def sync(v, nl="0"):
        wr(W + "/nv.rnotify_wo_nolog", nl); wr(W + "/nv.rnotify_wo_excl", v); wr(log, ""); subprocess.run([W + "/g", "sync"], env=env, cwd=W); return [l for l in open(log).read().split("\n") if l and not l.startswith("list")]
    M1, M2 = "AA:BB:CC:00:00:20", "AA:BB:CC:00:00:21"
    o = sync(M1 + "," + M2); check("a Save empties and fills the set", o == ["flush rw_noalert", "flush rw_nolog", "add rw_noalert %s -exist" % M1, "add rw_noalert %s -exist" % M2], o)
    o = sync(M1, "1"); check("switch on: the same devices go into the second set too", o == ["flush rw_noalert", "flush rw_nolog", "add rw_noalert %s -exist" % M1, "add rw_nolog %s -exist" % M1], o)
    o = sync(M1, ""); check("a setting that could not be read: the devices are logged", not any("add rw_nolog" in l for l in o), o)
    o = sync("$(touch PWN),*;`touch PWN`"); check("text that is no address reaches no command", not os.path.exists(W + "/PWN") and not any("touch" in l or "*" in l for l in o), o)
    wr(W + "/noset", ""); o = sync(M1); check("no set (Warden off): nothing is done", o == [], o)

    # ---------------------------------------------------------------- the log collector's count of lines held back
    rf = rd("rflogd/rflogd.c")
    sup = rf[rf.index("#define RFL_SUPK 24"):rf.index("/* lines lost before this message:")]
    wr(W + "/s.c", "#include <stdio.h>\n#include <string.h>\n" + "\n".join(re.findall(r"^#define RFL_G_\w+[^\n]*", rd("shared/reaper_fwlog.h"), re.M)) + "\n" + sup
       + 'int main(int c, char **v) { char b[4096]; size_t n = fread(b, 1, sizeof(b) - 1, stdin); (void)c; (void)v; b[n] = 0; rfl_counters_parse("4", b); printf("%llu", rfl_suppressed(0)); return 0; }\n')
    r = subprocess.run([CC, "-w", "-o", W + "/s", W + "/s.c"], capture_output=True, text=True)
    def held(first, log, xd, d):
        t = "[%d:1] -A RW_ODROP -m set --match-set rw_nolog src -j DROP\n[%d:1] -A RW_ODROP -j NFLOG --nflog-group 41\n[%d:1] -A RW_ODROP -m set --match-set rw_noalert src -j DROP\n[%d:1] -A RW_ODROP -j DROP\n" % (first, log, xd, d)
        return subprocess.run([W + "/s"], input=t, capture_output=True, text=True).stdout
    check("lines left out on purpose are not reported as lines held back", r.returncode == 0 and held(100000, 5, 0, 5) == "0", (r.stderr, held(100000, 5, 0, 5)))
    # 2027-01-01 (pre-release review F-1): the check above read 0 whatever the numbers were. Two cases that must give a
    # number, so a change to the counting is seen: a chain without a set rule after the log rule, and the quiet devices'
    # rule put AFTER the log rule by mistake (its packets would then be counted as lines held back).
    def held2(text):
        return subprocess.run([W + "/s"], input=text, capture_output=True, text=True).stdout
    check("the counter can count: 1,000 dropped, 5 logged, no set rule between = 995 held back",
          held2("[5:1] -A RW_ODROP -j NFLOG --nflog-group 41\n[1000:1] -A RW_ODROP -j DROP\n") == "995", held2("[5:1] -A RW_ODROP -j NFLOG --nflog-group 41\n[1000:1] -A RW_ODROP -j DROP\n"))
    check("the quiet devices' rule after the log rule WOULD be counted as lines held back (why it stands in front of it)",
          held2("[5:1] -A RW_ODROP -j NFLOG --nflog-group 41\n[100000:1] -A RW_ODROP -m set --match-set rw_nolog src -j DROP\n[5:1] -A RW_ODROP -j DROP\n") == "99995")

    # ---------------------------------------------------------------- the device the message names
    pro = sh[sh.index("# blk_skip: log lines"):sh.index("# blk_dtop <old>")]
    wr(W + "/arp", "IP address HW type Flags HW address Mask Device\n192.168.50.20 0x1 0x2 %s * br0\n192.168.50.21 0x1 0x2 %s * br0\n" % (M1.lower(), M2.lower()))
    L4 = "2026-12-22T10:00:00 REAPER-WARDEN-OUT IN=br0 OUT=eth0 %sSRC=%s DST=203.0.113.1 LEN=60\n"
    lines = L4 % ("", "192.168.50.20") * 5 + L4 % ("", "2001:0db8:0000:0000:0000:0000:0000:0020") * 5 + L4 % ("MAC=11:22:33:44:55:66:aa:bb:cc:00:00:20:08:00 ", "10.9.9.9") * 5 + L4 % ("", "192.168.50.21") * 2 + L4 % ("", "192.168.50.22")
    wr(W + "/fw", lines)
    BB = shutil.which("busybox")
    for label, s in (("sh", ["sh"]),) + ((("ash", [BB, "ash"]),) if BB else ()):
        e2 = dict(env)
        if label == "ash":      # the router's awk is busybox's
            wr(bi + "/awk", '#!/bin/sh\nexec %s awk "$@"\n' % BB, True)
        IPF = 'ip() { "%s/ip" "$@"; }' % bi      # busybox's own shell would take its own ip before the stand-in
        def top(x, key="SRC", pre="REAPER-WARDEN-OUT", n=8):
            p = subprocess.run(s + ["-c", "BLK_LOG=%s/fw; BLK_SYS=/none; RNOTIFY_ARP=%s/arp; XO='%s'\n%s\n%s\nblk_top %s %s %d" % (W, W, x, IPF, pro, pre, key, n)], capture_output=True, text=True, env=e2)
            return p.stdout + p.stderr
        check("[%s] nobody excluded: as before" % label, top("") == "10.9.9.9 (5)", top(""))
        check("[%s] an excluded device is not named - not by IPv4, not by IPv6, not by a hardware address in the line" % label, top(M1.lower()) == "192.168.50.21 (2)", top(M1.lower()))
        check("[%s] two excluded" % label, top((M1 + "," + M2).lower()) == "192.168.50.22 (1)", top((M1 + "," + M2).lower()))
        check("[%s] the router's own blocks are not filtered" % label, top(M1.lower(), "DST", "REAPER-WARDEN-SELF") == "")
        sig = fn(sh, "seen_sig() {").replace("$J/dest", "/none")
        def seen(x): return subprocess.run(s + ["-c", "EN=1; CHS=ntfy:1:1; EVR=boot; XO='%s'\n%s\nseen_sig" % (x, sig)], capture_output=True, text=True, env=e2).stdout.strip()
        check("[%s] the settings record: the old form while nobody is excluded (no false notice after the update), a change of the list shows" % label,
              seen("") == "1|ntfy:1:1|boot|-" and seen(M1.lower()) == "1|ntfy:1:1|boot|-|" + M1.lower(), (seen(""), seen(M1.lower())))

    # ---------------------------------------------------------------- httpd
    wr(W + "/v.c", "#include <ctype.h>\n#include <stdio.h>\n" + fn(web, "static int ralert_xo_ok(const char *v)") + "int main(int c, char **v) { (void)c; printf(\"%d\", ralert_xo_ok(v[1])); return 0; }\n")
    r = subprocess.run([CC, "-Wall", "-Werror", "-fsanitize=address", "-o", W + "/v", W + "/v.c"], capture_output=True, text=True)
    if r.returncode: r = subprocess.run([CC, "-Wall", "-Werror", "-o", W + "/v", W + "/v.c"], capture_output=True, text=True)
    def ok(v): return subprocess.run(["setarch", "-R", W + "/v", v], capture_output=True, text=True).stdout
    check("the validator: empty, one, sixteen", r.returncode == 0 and [ok(x) for x in ("", M1, ",".join([M1] * 16))] == ["1"] * 3, r.stderr)
    bad = [M1 + ",", "," + M1, M1[:-1], M1 + "0", ",".join([M1] * 17), "192.168.50.20", "ZZ:BB:CC:00:00:20", M1 + " " + M2, M1 + ">1"]
    check("the validator refuses everything else", all(ok(x) == "0" for x in bad), [(x, ok(x)) for x in bad if ok(x) != "0"])
    check("a settings file goes through the same check; a tab from before the update keeps the list",
          "return ralert_xo_ok(v) ? 0 : -1;" in web and 'if (!xo)' in web and '{ "alerts", "rnotify_wo_excl", 512 }' in web)
    check("the switch: 0 or 1 only, from the page and from a settings file; a tab from before the update keeps it; saved, reported and exported",
          '|| (xl && strcmp(xl, "0") && strcmp(xl, "1"))) {' in web and 'if (!strcmp(nv, "rnotify_wo_nolog"))\n\t\treturn (!strcmp(v, "0") || !strcmp(v, "1")) ? 0 : -1;' in web
          and "nolog = xl ? *xl == '1' : nvram_match(\"rnotify_wo_nolog\", \"1\") != 0;" in web and '|| nolog != (nvram_match("rnotify_wo_nolog", "1") != 0);' in web
          and 'nvram_set("rnotify_wo_nolog", nolog ? "1" : "0");\n\t\tnvram_commit();' in web and '",\\"xl\\":%d"' in web and '{ "alerts", "rnotify_wo_nolog", 2 }' in web)
    check("the switch is off by default", '{ "rnotify_wo_nolog", "0", ' in rd("shared/defaults.c"))
    check("the Security Review watches the list", "rnotify_ch rnotify_wo_excl'" in rd("rc/rwatch.c"))

    # ---------------------------------------------------------------- the page
    check("page: under its switch, filled and sent with the tab", "if(ev.id==='warden-out')eb.appendChild(alXoBuild());" in page and "'&xo='+encodeURIComponent(alXo.join(','))" in page and "alXo=(j.xo?" in page)
    check("page: the switch is filled from the router and sent with the tab", "alTg($('al_xl'),j.xl===1);" in page and "'&xl='+(alOn('al_xl')?'1':'0')+'&d='" in page)
    node = shutil.which("node") or shutil.which("nodejs")
    if node:
        js = r"""
function El(t){this.t=t;this.kids=[];this.a={};this.value='';this._t='';}
El.prototype={appendChild:function(k){this.kids.push(k);return k;},setAttribute:function(k,v){this.a[k]=v;},addEventListener:function(){},get textContent(){return this._t+this.kids.map(function(k){return k.textContent;}).join('');},set textContent(v){this._t=v;this.kids=[];}};
var ids={},marks=0,alerts=[];function alert(x){alerts.push(x);}
function find(e,id){if(e.id===id)return e;for(var i=0;i<e.kids.length;i++){var r=find(e.kids[i],id);if(r)return r;}return null;}
var root=null;function $(id){return root?find(root,id):null;}
function alEl(t,c,x){var e=new El(t);if(x!=null)e._t=x;return e;} function alMark(){marks++;} function alSw(i,l){var w=new El('span'),t=new El('span');t.id=i;w.appendChild(t);return w;} function alGuard(){} function alTyped(){} function alVal(e,v){e.value=v;}
var ReaperNames={refresh:function(a,f){},byMac:function(m,d){return m==='aa:bb:cc:00:00:20'?'NAS':d;},macs:function(){return ['aa:bb:cc:00:00:20','aa:bb:cc:00:00:21'];}};
""" + re.sub(r"<%.*?%>", "", re.sub(r"<#(\w+)#>", r"\1", page[page.index("var alXo=[];"):page.index("function alBuild(){")])) + r"""
root=alXoBuild();alXoPaint();var add=root.kids.filter(function(k){return find(k,'al_xosel');})[0],inp=$('al_xomac'),b=add.kids[2],o=[];
o.push($('al_xo').textContent,$('al_xosel').kids.length);
inp.value='nonsense';b.onclick();o.push(alerts.length,alXo.length);
inp.value='aa-bb-cc-00-00-20';b.onclick();inp.value='AA:BB:CC:00:00:20';b.onclick();o.push(alXo.join(),marks,$('al_xo').textContent,$('al_xosel').kids.length);
$('al_xo').kids[0].kids[2].onclick();o.push(alXo.length,marks);
for(var i=10;i<27;i++){inp.value='AA:BB:CC:00:00:'+i;b.onclick();}o.push(alXo.length,alerts.length);
o.push(!!$('al_xl'));console.log(JSON.stringify(o));"""
        p = subprocess.run([node, "-e", js], capture_output=True, text=True)
        check("page: add by address, no doubles, a bad one refused, remove, sixteen at most", p.stdout.strip() == '["RALR_101",3,1,0,"AA:BB:CC:00:00:20",1,"NASAA:BB:CC:00:00:20btn_remove",2,0,2,16,2,true]', p.stdout + p.stderr[-500:])
    packs = [x for x in sorted(os.listdir(os.path.join(SRC, "www"))) if re.fullmatch(r"[A-Z]{2}\.dict", x)]
    t = {x: dict(re.findall(r"^(RALR_(?:99|10[0-3]))=(.+)$", rd("www/" + x), re.M)) for x in packs}
    check("25 language packs carry the five texts, translated", len(packs) == 25 and all(len(v) == 5 for v in t.values()) and all(len({v[k] for v in t.values()}) == 25 for k in ("RALR_99", "RALR_100", "RALR_101", "RALR_102", "RALR_103")))
finally:
    shutil.rmtree(W, ignore_errors=True)
print("\n%d failure(s)" % len(fails)); sys.exit(1 if fails else 0)
