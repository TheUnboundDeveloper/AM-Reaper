#!/usr/bin/env python3
"""v4.2.2 phase C (T3), first part: REAPER-WARDEN-PREARM (owner 2026-12-22) and the lows A-3, B-1, D-5, F-8, G-3.

WHY.
  Warden's rules come with the first firewall build after a start and pass established connections: a device that was
  quicker could reach a blocked country unseen. prearm.sh names each such device once per start: address, packets,
  countries. The lows: a page name taken from the query, a frame that took any page name, DNS replies believed from any
  LAN device, downloads into RAM without a limit, a weaker password rule on some models.

WHAT IT DOES. Takes prearm.sh out of rc/rwarden.c and runs it (sh, and busybox ash + awk when installed) against a made-up
connection table and sets; compiles reaper_page_name() and rdm_in_ok() lifted from the source; runs frameUrl() under
node when installed; runs the download limit under sh. Exit 0 pass, 1 fail, 77 skipped.
"""
import ast, os, re, shutil, subprocess, sys, tempfile
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC or not shutil.which("sh"):
    print("SKIP: no cc / sh"); sys.exit(77)
fails = []
def check(n, c, d=""):
    print(("ok   " if c else "FAIL ") + n + (" :: " + str(d)[:700] if d and not c else ""))
    if not c: fails.append(n)
def read(r): return open(os.path.join(SRC, r), encoding="utf-8", errors="surrogateescape").read()
def lift(t, head):
    a = t.index(head); return t[a:t.index("\n}\n", a) + 3]
W = tempfile.mkdtemp()
def wr(n, s):
    p = os.path.join(W, n); open(p, "w", newline="\n").write(s); os.chmod(p, 0o755); return p

# ---- prearm.sh
rw = read("rc/rwarden.c")
body = lift(rw, "static void rw_gen_prearm(void)")
lits = re.findall(r'^\t  ("(?:[^"\\]|\\.)*")', body, re.M)
wr("prearm.sh", "".join(ast.literal_eval(x) for x in lits))
os.mkdir(W + "/bin"); os.mkdir(W + "/d")
wr("bin/iptables", "#!/bin/sh\n[ \"$1\" = -C ] && exit 0\necho '-A RW_OUT -s 192.0.2.9/32 -p udp -m udp --dport 53 -m set ! --match-set rw_threat dst -j RETURN'\n")
wr("bin/ipset", "#!/bin/sh\ncat %s/sets\n" % W)
wr("bin/logger", "#!/bin/sh\necho \"$*\" >> %s/log\n" % W)
wr("bin/conntrack", """#!/usr/bin/env python3
import sys, os
a = sys.argv[1:]; W = "%s"; open(W + "/cuts", "a").write(" ".join(a) + "\\n")
if os.path.exists(W + "/nocut"): sys.exit(1)
g = lambda k: a[a.index(k) + 1] if k in a else None
keep = []
for l in open(W + "/ct"):
    f = l.split(); one = lambda k: next((x[len(k):] for x in f if x.startswith(k)), None)
    hit = f[0] == g("-f") and one("src=") == g("-s") and one("dst=") == g("-d") and g("-p") in (None, f[2]) and g("--dport") in (None, one("dport="))
    if not hit: keep.append(l)
open(W + "/ct", "w").writelines(keep)
""" % W)
wr("bin/fc", "#!/bin/sh\nexit 0\n")
wr("bin/ip", "#!/bin/sh\necho '9: br0    inet 192.0.2.1/24 x'\necho '4: eth0    inet 100.96.3.4/22 x'\n")
wr("sets", "create rw_g_ie hash:net\nadd rw_g_ie 100.64.0.0/13\nadd rw_g_ru 100.80.0.0/19\nadd rw_threat 100.90.148.3\nadd rw_threat 100.80.1.1\n"
   "add rw_allow 100.65.9.9\nadd rw_ban 100.99.99.99\nadd rw_g6_cn 3fff:0200::/32\nadd rw_g_us 100.96.0.0/16\nadd other 100.100.8.8\n")
def fl(s, d, dp, n, st="ESTABLISHED", un=""):
    return "ipv4     2 tcp      6 43 %s src=%s dst=%s sport=4 dport=%s packets=%d bytes=9 %ssrc=%s dst=100.96.3.4 sport=%s dport=4 packets=77 bytes=5 mark=0 use=2\n" % (st, s, d, dp, n, un, d, dp)
wr("ct", fl("192.0.2.23", "100.66.1.1", 443, 1188) + fl("192.0.2.23", "100.71.255.255", 443, 5, un="[UNREPLIED] ") + fl("192.0.2.23", "100.64.0.7", 443, 2, st="TIME_WAIT")
   + fl("192.0.2.23", "100.72.0.1", 443, 900) + fl("192.0.2.40", "100.90.148.3", 80, 7) + fl("192.0.2.41", "100.65.9.9", 443, 50)
   + fl("192.0.2.42", "100.99.99.99", 22, 3) + fl("192.0.2.9", "100.80.2.2", 53, 11) + fl("192.0.2.9", "100.80.1.1", 53, 13)
   + fl("100.96.3.4", "100.80.2.2", 443, 500) + fl("100.80.2.2", "100.96.3.4", 22, 600) + fl("192.0.2.43", "100.100.8.8", 443, 9)
   + "ipv6     10 tcp      6 300 ESTABLISHED src=2001:0db8:0001:0000:0000:0000:0000:0044 dst=3fff:0200:0000:0000:0000:0000:0000:0001 sport=1 dport=443 packets=21 bytes=3 src=x dst=y packets=4 bytes=3 use=2\n")
CT0 = open(W + "/ct").read()
shells = [("sh", ["sh"])]
bb = shutil.which("busybox")
if bb:
    for a in ("awk", "sed", "sort", "cut", "head", "wc"): os.symlink(bb, W + "/bin/bb_" + a)
    shells.append(("busybox tools", ["sh"]))	# not its shell: a stand-alone build runs its own ip and logger, not the stand-ins
for name, sh in shells:
    for a in ("awk", "sed", "sort", "cut", "head", "wc"):
        p = W + "/bin/" + a
        if os.path.lexists(p): os.unlink(p)
        if name != "sh": os.symlink(bb, p)
    wr("ct", CT0)
    for f in ("log", "mark", "cuts"):
        if os.path.exists(W + "/" + f): os.unlink(W + "/" + f)
    env = dict(os.environ, PATH=W + "/bin:" + os.environ["PATH"], RW_PA_MARK=W + "/mark", RW_PA_CT=W + "/ct", RW_PA_DIR=W + "/d")
    run = lambda: subprocess.run(sh + [W + "/prearm.sh"], env=env, capture_output=True, text=True, timeout=60)
    r = run(); log = open(W + "/log").read() if os.path.exists(W + "/log") else ""; L = log.splitlines()
    check(name + ": runs clean", r.returncode == 0 and not r.stderr, r.stderr)
    check(name + ": five devices, busiest first", len(L) == 6 and "192.0.2.23 sent 1195 packet(s)" in L[0], log)
    check(name + ": country, connections, open ones, top address", L and "(IE 1195) on 3 connection(s), 1 of them answered and still open; most to 100.66.1.1 port 443" in L[0], log)
    check(name + ": IPv6", "0044 sent 21 packet(s) to blocked addresses (CN 21)" in log, log)
    check(name + ": the resolver's DNS is exempt from countries, not from the threat list", "192.0.2.9 sent 13 packet(s)" in log, log)
    check(name + ": ban list and threat list named", "(ban-list 3)" in log and "(threat-list 7)" in log, log)
    check(name + ": allowed, unlisted, the router's own and inbound ones left out", not re.search(r"192\.0\.2\.4[13] |: 81\.2\.3\.4 |: 5\.8\.2\.2 ", log), log)
    left = open(W + "/ct").read().splitlines(); cuts = open(W + "/cuts").read()
    check(name + ": closed after they are logged, all seven, and said so", L and "those 7 connection(s) are closed" in L[-1] and len(left) == len(CT0.splitlines()) - 7, (log, left))
    check(name + ": nothing else is closed (allowed, unlisted, the router's, inbound, the resolver's exempt DNS)",
          all(any(k in x for x in left) for k in ("dst=100.72.0.1", "dst=100.65.9.9", "src=100.96.3.4 dst=100.80.2.2", "src=100.80.2.2", "dst=100.100.8.8", "src=192.0.2.9 dst=100.80.2.2")), left)
    check(name + ": by protocol, addresses and port", "-D -f ipv4 -s 192.0.2.40 -d 100.90.148.3 -p tcp --dport 80" in cuts and "-D -f ipv6 " in cuts and " -p  " not in cuts, cuts)
    run(); check(name + ": once per start, nothing left behind", open(W + "/log").read() == log and not os.listdir(W + "/d") and not os.path.exists(W + "/mark.lock"))
    os.unlink(W + "/log"); os.unlink(W + "/mark"); wr("ct", CT0); wr("nocut", ""); run(); os.unlink(W + "/nocut")
    log = open(W + "/log").read()
    check(name + ": a close that does not work is said, as an error", "user.err" in log and "7 of those 7 connection(s) could not be closed" in log and "are closed" not in log, log)
check("prearm.sh changes no rule and no set", not re.search(r"ipset (add|del|create|flush|swap|destroy)|conntrack -F|iptables -[AIDFX]", body))
check("started by apply.sh, in the background, outbound only", re.search(r'if \(do_out\)\n\t\tfputs\("\[ -f /tmp/reaper/\.warden_prearm \].*&\s*\}', rw) and "rw_gen_prearm();" in rw)

# ---- A-3 and D-5: lifted C
inj, rdm = read("httpd/reaper_inject.c"), read("rdnsmapd/rdnsmapd.c")
wr("a.c", "#include <stdio.h>\n#include <string.h>\n#include <stdint.h>\n" + lift(inj, "static size_t reaper_page_name(")
   + "#define RDM_SRC_MAX 32\n" + rdm[rdm.index("struct rdm_src {"):rdm.index("};", rdm.index("struct rdm_src {")) + 3]
   + lift(rdm, "static int rdm_src_has4(") + lift(rdm, "static int rdm_src_has6(") + lift(rdm, "static int rdm_in_ok(")
   + r'''int main(void){ const char *t[]={"QIS_wizard.htm?x=/Reaper_Log.asp","a/b/Main.asp?q","x.asp","dir/","?a/b.asp"}; char n[16]; int i;
for(i=0;i<5;i++){ size_t r=reaper_page_name(t[i],n,sizeof n); printf("%s|", r?n:"-"); }
struct rdm_src s; memset(&s,0,sizeof s); uint8_t p[64]={0}; p[12]=8; p[26]=192;p[27]=0;p[28]=2;p[29]=9; memcpy(&s.res4[0],p+26,4); s.nres4=1;
printf("%d",rdm_in_ok(&s,p,64)); p[29]=10; printf("%d",rdm_in_ok(&s,p,64)); p[26]=8; printf("%d%d",rdm_in_ok(&s,p,64),rdm_in_ok(&s,p,20));
p[12]=0x86;p[13]=0xdd; memset(p+22,7,16); printf("%d",rdm_in_ok(&s,p,64)); memcpy(s.res6[0],p+22,16); s.nres6=1; printf("%d\n",rdm_in_ok(&s,p,64)); return 0; }''')
r = subprocess.run([CC, "-Wall", "-Werror", "-o", W + "/a", W + "/a.c"], capture_output=True, text=True)
o = subprocess.run([W + "/a"], capture_output=True, text=True).stdout.strip() if r.returncode == 0 else r.stderr
check("A-3 names from the path; D-5 only a known resolver comes in", o == "QIS_wizard.htm|Main.asp|x.asp|-|-|100001", o)
check("A-3: both readers use it", inj.count("reaper_page_name(file, name, sizeof(name))") == 2)
check("D-5: asked for incoming bridge frames", "lanv == 1 && from.sll_pkttype != PACKET_OUTGOING && !rdm_in_ok(&rdm_src, buf, n)" in rdm)

# ---- B-1
sh_ = read("www/reaper_shell.asp"); fu = lift(sh_, "function frameUrl(page){")
if shutil.which("node"):
    js = "var DEFAULT_PAGE='D.asp';function inMenu(b){return b==='Addon_X.asp';}\n" + fu + """
console.log(['Reaper_Log.asp?tab=2','user3.asp','Addon_X.asp','Advanced_DHCP_Content.asp','SDN.asp','QIS_wizard.asp','AiMesh_Node_FirmwareUpgrade.asp','start_apply.htm','//x.y/Reaper_Log.asp','user3.asp?x=1','userx.asp'].map(frameUrl).join(' '))"""
    o = subprocess.run(["node", "-e", js], capture_output=True, text=True); o = o.stdout.strip() or o.stderr
    check("B-1 frame list", o == "/Reaper_Log.asp?tab=2 /user3.asp /Addon_X.asp /Advanced_DHCP_Content.asp /SDN.asp" + " /D.asp" * 6, o)
else: check("B-1 frame list (text)", "REAPER-FRAME-LIST" in fu and "!inMenu(m[1])" in fu)

# ---- F-8
up, ug, nt = (read("rom/webs_scripts/reaper_webs_%s.sh" % x) for x in ("update", "upgrade", "note"))
check("F-8: every live download is capped", "( ulimit -c 0; ulimit -f 128; exec /usr/sbin/wget" in up and "ulimit -f $(( (${size:-125829120} + 511) / 512 )); exec /usr/sbin/wget" in ug
      and len(re.findall(r"(?m)^[^#\n]*/usr/sbin/wget", nt)) == 1 and "ulimit -f 512" in nt)
for name, sh in shells:
    r = subprocess.run(sh + ["-c", "( ulimit -c 0; ulimit -f 2; exec dd if=/dev/zero of=%s/big bs=512 count=9 ) 2>/dev/null; echo $?; ( ulimit -f 2; exec dd if=/dev/zero of=%s/ok bs=512 count=2 ) 2>/dev/null; echo $?" % (W, W)], capture_output=True, text=True)
    v = r.stdout.split(); check(name + ": past the cap fails, at the cap passes", len(v) == 2 and v[0] != "0" and v[1] == "0", r.stdout)

# ---- G-3
mp, ws, sy, df = read("www/Main_Password.asp"), read("www/Reaper_WiFiSetup.asp"), read("www/Reaper_System.asp"), read("shared/defaults.c")
check("G-3: one password rule", "var strictPw = true;" in mp and "var secure_default = true;" in ws and "!pwOk(p1, true) ? `<#RWFS_14#>`" in sy and "<#RADM_07#>" not in sy)
check("G-3: HTTP + HTTPS by default everywhere", re.findall(r'\{ "http_enable", "(\d)"', df) and set(re.findall(r'\{ "http_enable", "(\d)"', df)) == {"2"})
shutil.rmtree(W, ignore_errors=True)
print("%d failure(s)" % len(fails)); sys.exit(1 if fails else 0)
