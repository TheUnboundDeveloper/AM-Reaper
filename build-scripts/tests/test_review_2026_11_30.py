#!/usr/bin/env python3
"""Review 2026-11-30: the fixes built from it (web server pool and patch gates have tests of their own).

D-1  REAPER-EDNS-TRAIL       rednsd refuses a query whose option data does not walk to its end (the option that names
                             the device would otherwise sit behind leftover bytes, where dnsmasq does not find it).
E-1  REAPER-RBK-RESTORE-PW   a restore asks for the admin password, as every export does - page and server.
C-2  REAPER-FW-MAC6          a rule or egress default keyed on a MAC object is emitted for IPv6 too (one hash:mac set).
C-3  REAPER-FW-CARRY         a firewall rebuild loads its filter table with the live Reaper chains inside it.
C-4  REAPER-FW-NAT-REASSERT  the rules engine's nat chains come back after a nat-table restore.
F-7  REAPER-WARDEN-WIDE      Warden's feed filter drops a range that overlaps a reserved one, takes nothing wider than
                             /8 or /16, and does not load threat feeds that add up to more than a threat list can hold.
B-1  REAPER-AIMESH-PLAIN     the AiMesh page parses dictionary text in an inert document and substitutes names after.
B-5  REAPER-PLOCK-SLICE      Wi-Fi settings: the puncturing slice survives a list that cannot hold it.
B-6  REAPER-PLOCK-FLOORPOST  Wi-Fi settings: the Minimum width box the admin touched is posted.

Runs the emitted shell (feed filter, chain carry) and the page's slice logic on the host; pins the rest in the source.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
2026-12-11 (review 2026-12-10, REAPER-WARDEN-OCTAL and REAPER-WARDEN-WIDE2): the F-7 part follows the updater's new
helpers. A number written with a leading zero is refused (awk reads 012 as twelve, the set tool as ten, so such a
range was judged as public and loaded as a private one). A threat feed's IPv6 entries are taken from /29 on and its
IPv6 sum limit is a /20; every feed is measured alone before it joins the merged list, so one feed that is too wide
is left out and named while the others still update; a country list has a sum limit of its own. The run parts now
use the host's awk and, when it is installed, busybox awk, one after the other.
"""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwarden.c")):
    skip("no router tree with rc/rwarden.c (argv[1] or REAPER_ROUTER_SRC)")
SH = shutil.which("sh")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:900] if detail else ""))

def read(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

def c_unescape(s):
    out = []; i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append({"n": "\n", "t": "\t", '"': '"', "\\": "\\"}.get(s[i + 1], s[i + 1])); i += 2
        else:
            out.append(s[i]); i += 1
    return "".join(out)

def c_strings(block):
    """the text of the adjacent C string literals in `block` (one literal per source line)"""
    return "".join(c_unescape(m.group(1)) for m in re.finditer(r'^\s*"((?:[^"\\]|\\.)*)"', block, re.M))

def awk_dir(td):
    """a bin dir whose awk is busybox awk when the host has one (the router's awk)"""
    b = os.path.join(td, "bin"); os.makedirs(b, exist_ok=True)
    bb = shutil.which("busybox")
    if bb and subprocess.run([bb, "awk", "BEGIN{exit 0}"], capture_output=True).returncode == 0:
        p = os.path.join(b, "awk"); open(p, "w", newline="\n").write('#!/bin/sh\nexec %s awk "$@"\n' % bb); os.chmod(p, 0o755)
    return b

# ------------------------------------------------------------------ D-1
rd = read("rednsd/rednsd.c")
i = rd.find("size_t add_client_opt(")
fn = rd[i:rd.find("\n}\n", i)] if i > 0 else ""
check("D-1 rednsd: the option walk must end at the end of the option data, else the query is refused",
      bool(re.search(r"if \(\(unsigned\)i != \(unsigned\)rdlen\)\s*\n\s*return 0;", fn))
      and fn.find("i != (unsigned)rdlen") < fn.find("then insert ours at the end of the OPT RDATA"))

# ------------------------------------------------------------------ E-1
wc = read("httpd/web.c")
i = wc.find("\ndo_reaper_restore_cgi(char *url, FILE *stream)")
fn = wc[i:wc.find("\n}\n", i)] if i > 0 else ""
g = fn.find("reaper_gate_hid(rbk_up.hid)"); p = fn.find('rbk_reauth(rbk_up.admpw, "full backup restore")')
check("E-1 httpd: a restore asks the admin password right after the token gate, before the upload is looked at",
      0 < g < p < fn.find('if (rbk_up.err) RBK_FAIL("file", "magic");') and p < fn.find("rbk_unseal()"), (g, p))
check("E-1 httpd: wrong and locked are refused with their own answers; the password is wiped on every way out",
      'RBK_FAIL("pwlock", "admin")' in fn and 'RBK_FAIL("pw", "admin")' in fn
      and fn.count("OPENSSL_cleanse(rbk_up.admpw, sizeof(rbk_up.admpw));") == 2)
check("E-1 httpd: the upload half takes the field into a bounded buffer",
      'name=\\"admpw\\""' in wc and "rbk_mp_value(stream, &len, rbk_up.admpw, sizeof(rbk_up.admpw));" in wc
      and re.search(r"char admpw\[\d+\];", wc) is not None)
bp = read("www/Reaper_Backup.asp")
check("E-1 page: every restore goes through one prompt for the admin password, checked before the file is sent",
      "function rbkSendNow(f, statId, pass, admpw){" in bp and "fd.append('admpw', admpw || '');" in bp
      and re.search(r"function rbkSend\(f, statId, pass\)\{\s*if\(busy\) return;\s*askAuth\(\{[^}]*admin: 1", bp) is not None
      and bp.count("rbkSendNow(") == 2)
check("E-1 page: a refusal by the server reads as a password problem, not as a bad file",
      "ek === 'pwlock' ?" in bp and "ek === 'pw' ?" in bp)

# ------------------------------------------------------------------ C-2
fw = read("rc/reaper_fw.c")
i = fw.find("REAPER-FW-MAC6 (review 2026-11-30 C-2)")
check("C-2 rules engine: a MAC object resolves to the one hash:mac set on both passes",
      i > 0 and 'if (!strcmp(type, "mac")) {\n\t\tsnprintf(out, ol, "%s%s", RFW_SET4, name);\n\t\treturn 1;\n\t}' in fw[i:i + 900]
      and 'if (v6 && !strcmp(type, "mac")) return 0;' not in fw)
check("C-2 rules engine: the IPv6 pass no longer drops a rule with a MAC source",
      "MAC source matches IPv4 only" not in fw and "if (v6 && sobj[0] && rfw_ref_is_mac(c, sobj))" not in fw)
check("C-2 rules engine: a MAC still cannot be a destination or match WAN traffic (unchanged)",
      "MAC object cannot be a destination" in fw and "MAC source cannot match WAN traffic" in fw)

# ------------------------------------------------------------------ C-4
i = fw.find("void reaper_fw_nat_reassert(void)")
fn = fw[i:fw.find("\n}\n", i)] if i > 0 else ""
check("C-4 rules engine: the reassert runs the live script (the armed candidate while one waits) under the firewall lock, detached",
      bool(fn) and 'file_lock("firewall")' in fn and "RFW_CAND : RFW_APPLY" in fn and fn.count("fork()") == 2
      and "reaper_script_ok(live)" in fn and "setsid();" in fn)
check("C-4 rules engine: only when the script hooks a nat chain and the hook is gone",
      "-t nat -I PREROUTING -j \" RFW_CHAIN_NAT" in fn and 'iptables -t nat -C PREROUTING -j " RFW_CHAIN_NAT' in fn)
sv = read("rc/services.c")
a = sv.find("\nint start_nat_rules(void)\n")
check("C-4 services: called after the nat-table restore, beside the guest reassert",
      # 2026-12-18 (REAPER-NAT-REASSERT-WANDOWN): a second call in stop_nat_rules(), after the WAN-down redirect rules
      sv.count("reaper_fw_nat_reassert();") == 2
      and 0 < sv.find('eval("iptables-restore", NAT_RULES)', a) < sv.find("reaper_guest_nat_reassert();", a) < sv.find("reaper_fw_nat_reassert();", a) < sv.find("\nint stop_nat_rules", a))
rh = read("rc/rc.h")
check("C-4 / C-3 rc.h: prototypes", "extern void reaper_fw_nat_reassert(void);" in rh
      and "extern int reaper_fw_carry_restore(const char *bin, const char *path);" in rh)

# ------------------------------------------------------------------ C-3
fc = read("rc/firewall.c")
a = fc.find("static const char reaper_fw_carry_sh[] ="); b = fc.find("int reaper_fw_carry_restore(", a)
script = c_strings(fc[a:b]) if 0 < a < b else ""
check("C-3 firewall: the carry script is in the source", script.startswith("#!/bin/sh\n# REAPER-FW-CARRY"), script[:80])
i = fc.find("int reaper_fw_carry_restore(")
fn = fc[i:fc.find("\n}\n", i)] if i > 0 else ""
check("C-3 firewall: only the four filter-table files are carried into",
      all(('strcmp(b, "%s")' % n) in fn for n in ("filter_rules", "filter_rules_ipv6", "filter.default", "filter_ipv6.default")))
check("C-3 firewall: a layer is carried only while it is on and the tail will run its script",
      all(x in fn for x in ('nvram_match("gk_enable", "1") && f_exists("/tmp/gk/apply.sh")',
                            'nvram_match("rwarden_enable", "1") && f_exists("/tmp/rwarden/apply.sh")',
                            'nvram_match("reaper_fw_enable", "1")')))
check("C-3 firewall: a refused table is left to the caller, which loads it without the chains",
      "return ret ? 1 : 0;" in fn and "loaded without them" in fn)
check("C-3 firewall: both interim tables and the stock table go through it",
      'reaper_fw_carry_restore("iptables-restore", "/tmp/filter.default") ? eval("iptables-restore", "/tmp/filter.default") : 0;' in fc
      and 'reaper_fw_carry_restore("ip6tables-restore", "/tmp/filter_ipv6.default") ? eval("ip6tables-restore", "/tmp/filter_ipv6.default") : 0;' in fc
      and re.search(r"static int reaper_restore_rules\(const char \*bin, const char \*path, int caller_line\)\n\{[^}]*?if \(reaper_fw_carry_restore\(bin, path\) == 0\)\n\t\treturn 0;", fc, re.S) is not None)

LIVE = """# Generated
*filter
:INPUT ACCEPT [0:0]
:FORWARD ACCEPT [0:0]
:OUTPUT ACCEPT [0:0]
:REAPER_EDNS - [0:0]
:REAPER_GKF - [0:0]
:REAPER_GKI - [0:0]
:REAPER_GUI - [0:0]
:REAPER_HOOK - [0:0]
:REAPER_HOOK_F - [0:0]
:REAPER_HOOK_O - [0:0]
:REAPER_WARDEN - [0:0]
:REAPER_OLDLAYER - [0:0]
:RW_SELF - [0:0]
:logdrop - [0:0]
-A INPUT -j REAPER_HOOK
-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT
-A FORWARD -j REAPER_HOOK_F
-A OUTPUT -j REAPER_HOOK_O
-A REAPER_EDNS -p tcp -m tcp --dport 853 -j REJECT --reject-with tcp-reset
-A REAPER_GKF -m mac --mac-source 00:00:5E:00:53:01 -j RETURN
-A REAPER_GKF -j DROP
-A REAPER_GKI -p udp -m udp --dport 53 -j RETURN
-A REAPER_GUI -i br52 -j DROP
-A REAPER_HOOK -j REAPER_WARDEN
-A REAPER_HOOK -i br0 -j REAPER_GKI
-A REAPER_HOOK -j REAPER_GUI
-A REAPER_HOOK -j REAPER_OLDLAYER
-A REAPER_HOOK_F -j REAPER_WARDEN
-A REAPER_HOOK_F -i br0 -j REAPER_GKF
-A REAPER_HOOK_O -j RW_SELF
-A REAPER_WARDEN -m set --match-set rw_threat src -j logdrop
-A REAPER_WARDEN -m comment --comment "a \\"quoted\\" note" -j RETURN
-A RW_SELF -m set --match-set rw_threat dst -j DROP
-A REAPER_OLDLAYER -j DROP
COMMIT
"""
STOCK = """*filter
:INPUT ACCEPT [0:0]
:FORWARD DROP [0:0]
:OUTPUT ACCEPT [0:0]
:REAPER_EDNS - [0:0]
:logdrop - [0:0]
-A INPUT -m state --state RELATED,ESTABLISHED -j ACCEPT
-A INPUT -i br0 -m state --state NEW -j ACCEPT
-A REAPER_EDNS -p tcp -m tcp --dport 853 -j REJECT --reject-with tcp-reset
-A logdrop -j DROP
COMMIT

"""
ALL = "REAPER_HOOK|REAPER_HOOK_F|REAPER_HOOK_O|REAPER_GU[IF]|REAPER_GK[A-Z0-9_]*|REAPER_WARDEN|RW_[A-Za-z0-9_]*"
if script and SH:
    with tempfile.TemporaryDirectory() as td:
        b = awk_dir(td)
        open(os.path.join(td, "live"), "w", newline="\n").write(LIVE)
        sv_tool = os.path.join(b, "iptables-save")
        open(sv_tool, "w", newline="\n").write('#!/bin/sh\ncat "%s"\n' % os.path.join(td, "live")); os.chmod(sv_tool, 0o755)
        open(os.path.join(td, "stock"), "w", newline="\n").write(STOCK)
        sp = os.path.join(td, "carry.sh"); open(sp, "w", newline="\n").write(script)
        env = dict(os.environ, PATH=b + os.pathsep + os.environ.get("PATH", ""))
        def carry(pat, name):
            out = os.path.join(td, name)
            r = subprocess.run([SH, sp, "iptables-save", os.path.join(td, "stock"), out, pat], capture_output=True, text=True, env=env)
            return r.returncode, (open(out).read() if os.path.exists(out) else ""), r.stderr
        rc, out, err = carry(ALL, "o1")
        L = out.split("\n")
        check("C-3 carry: the script runs and writes the table", rc == 0 and out.startswith("*filter\n"), (rc, err))
        decl = [l for l in L if l.startswith(":REAPER_") or l.startswith(":RW_")]
        check("C-3 carry: the live chains are declared right after *filter, each once; a chain the stock file declares is not declared twice",
              L[1:8] == [":REAPER_GKF - [0:0]", ":REAPER_GKI - [0:0]", ":REAPER_GUI - [0:0]", ":REAPER_HOOK - [0:0]",
                         ":REAPER_HOOK_F - [0:0]", ":REAPER_HOOK_O - [0:0]", ":REAPER_WARDEN - [0:0]"]
              and decl.count(":REAPER_EDNS - [0:0]") == 1 and len(decl) == len(set(decl)), L[:12])
        check("C-3 carry: every stock line is kept, in order", [l for l in L if l in STOCK.split("\n")] == [l for l in STOCK.split("\n")][:len([l for l in L if l in STOCK.split("\n")])]
              and all(l in L for l in STOCK.split("\n") if l))
        ci = L.index("COMMIT")
        check("C-3 carry: the three front jumps go in first position, right before COMMIT",
              L[ci - 3:ci] == ["-I INPUT 1 -j REAPER_HOOK", "-I FORWARD 1 -j REAPER_HOOK_F", "-I OUTPUT 1 -j REAPER_HOOK_O"], L[ci - 4:ci + 1])
        check("C-3 carry: the layers' rules are carried as they are (a quoted comment included)",
              '-A REAPER_WARDEN -m comment --comment "a \\"quoted\\" note" -j RETURN' in L and "-A REAPER_GUI -i br52 -j DROP" in L
              and "-A REAPER_GKF -j DROP" in L and "-A RW_SELF -m set --match-set rw_threat dst -j DROP" in L)
        check("C-3 carry: a chain that is not asked for is left behind, and so is the jump to it",
              not any("REAPER_OLDLAYER" in l for l in L))
        rc, out, err = carry("REAPER_HOOK|REAPER_HOOK_F|REAPER_HOOK_O|REAPER_GU[IF]|REAPER_GK[A-Z0-9_]*", "o2")
        check("C-3 carry: a layer that is off is not carried - no Warden chain, no jump to one",
              rc == 0 and "WARDEN" not in out and "RW_" not in out and "-A REAPER_HOOK -i br0 -j REAPER_GKI" in out, out[-500:])
        open(os.path.join(td, "live"), "w", newline="\n").write("*filter\n:INPUT ACCEPT [0:0]\n-A INPUT -j ACCEPT\nCOMMIT\n")
        rc, out, err = carry(ALL, "o3")
        check("C-3 carry: nothing live to carry (first build after boot) - no file, the caller loads the table as before",
              rc != 0 and out == "" and not os.path.exists(os.path.join(td, "o3.live")), (rc, out))

# ------------------------------------------------------------------ F-7
rw = read("rc/rwarden.c")
# 2026-12-11: the helpers end with rw_geo_ok now (the wide test took two limits as arguments and got two callers)
a = rw.find('"rw_f4() {'); b = rw.find('"  rm -f $TMP.g; return 0\\n"', a); b = rw.find('"}\\n"', b) if b > 0 else -1
funcs = c_strings(rw[rw.rfind("\n", 0, a):rw.find("\n", b) + 1]) if 0 < a < b else ""
check("F-7 Warden: the filter and the wide test are in the updater", "rw_f4() { awk" in funcs and "rw_wide() {" in funcs
      and "rw_f4() { grep -vE" not in rw and "%%" not in funcs, funcs[:120])
check("F-7 Warden (2026-12-11): the wide test takes its two limits as arguments; a threat list is 2^28 IPv4 addresses and a /20 of IPv6",
      "rw_wide_n() { _w4=$1; _w6=$2; shift 2;" in funcs and 'rw_wide() { rw_wide_n 28 44 "$@"; }' in funcs
      and "END { exit !(w4 > p[a + 0] || w6 > p[b + 0]) }" in funcs, funcs[-900:])
check("F-7 Warden (2026-12-11): every threat and custom feed is filtered into a file of its own and joins the merged list through rw_take - none appends to it directly",
      rw.count("| rw_f4 > $TMP.f; rw_take $NEW \\\"%s\\\"\\n") == 3 and rw.count("| rw_f6 29 > $TMP.f; rw_take $NEW6 \\\"%s (IPv6)\\\"\\n") == 2
      and "rw_f4 >> $NEW" not in rw and "rw_f6 >> $NEW6" not in rw and ">> $NEW\\n" not in rw and ">> $NEW6\\n" not in rw,
      (rw.count("rw_take $NEW "), rw.count("rw_take $NEW6 ")))
check("F-7 Warden (2026-12-11): a country list is loaded only when its fetch worked AND its sum is inside the country limit, both families",
      rw.count('%s && rw_geo_ok 4 %s; then\\n"') == 1 and rw.count('\\"%s(v6)\\" && rw_geo_ok 6 %s; then\\n"') == 1
      and "if rw_wide_n 31 53 $TMP.g; then" in funcs, "")
i = rw.find("if rw_wide $NEW $NEW6; then")
check("F-7 Warden: threat feeds are tested before the swap, and a set already too wide is emptied",
      0 < i < rw.find('"if [ -s $NEW ]; then') and "ipset flush rw_threat 2>/dev/null; ipset flush rw_threat6 2>/dev/null" in rw
      and ': > $NEW; : > $NEW6' in rw)
# 2026-12-11: the run part once per awk - the host's own, and busybox awk (the router's) when the host has one.
# Before, busybox awk alone was used when it was there; the labels of the second pass carry "[busybox awk]".
_bb = shutil.which("busybox")
_bb_awk = bool(_bb) and subprocess.run([_bb, "awk", "BEGIN{exit 0}"], capture_output=True).returncode == 0
if funcs and SH and not _bb_awk:
    print("note: busybox awk is not installed - the Warden filters run under the host's awk only")
for _awk in ((("", False), ("[busybox awk] ", True)) if _bb_awk else (("", False),)) if (funcs and SH) else ():
    _real_check = check
    def check(name, cond, detail="", _p=_awk[0], _c=_real_check):
        _c(_p + name, cond, detail)
    with tempfile.TemporaryDirectory() as td:
        b = awk_dir(td) if _awk[1] else os.path.join(td, "nobin")
        env = dict(os.environ, PATH=b + os.pathsep + os.environ.get("PATH", ""))
        LOG = os.path.join(td, "log")
        PRE = "TMP='%s'\nlogger() { case $1 in -p) shift 2;; esac; shift 2; echo \"$*\" >> '%s'; }\n" % (os.path.join(td, "feed.tmp"), LOG)
        def sh(body, stdin=""):
            try:
                r = subprocess.run([SH, "-c", PRE + funcs + "\n" + body], input=stdin, capture_output=True, text=True, env=env, timeout=60)
            except subprocess.TimeoutExpired:
                return 124, [], "TIMEOUT"
            return r.returncode, r.stdout.strip().split("\n") if r.stdout.strip() else [], r.stderr
        def logged():
            t = open(LOG).read().splitlines() if os.path.exists(LOG) else []
            if os.path.exists(LOG):
                os.remove(LOG)
            return t
        feed = "\n".join(["198.51.100.0/24", "203.0.113.7", "128.0.0.0/1", "1.0.0.0/1", "192.0.0.0/8",
                          "100.0.0.0/8", "10.1.2.3", "192.168.1.0/24", "172.20.0.0/16", "100.64.0.0/10",
                          "169.254.1.1", "127.0.0.1", "224.0.0.0/4", "0.0.0.0/8", "37.0.0.0/8", "999.1.1.1", "198.51.100.0/33"]) + "\n"
        rc, out, err = sh("rw_f4", feed)
        check("F-7 filter IPv4: public ranges up to /8 pass; reserved ranges, anything that holds one, and anything wider than /8 are dropped",
              out == ["198.51.100.0/24", "203.0.113.7", "37.0.0.0/8"], (out, err))
        rc, out, err = sh("rw_f6", "2001:db8::/32\n8000::/1\n2000::/3\nfd00::/8\nfe80::1\nff02::1\n::1\n2001:db8:1::5\n2400::/12\n")
        check("F-7 filter IPv6: nothing wider than /16, no reserved range", out == ["2001:db8::/32", "2001:db8:1::5"], (out, err))
        f1 = os.path.join(td, "n4"); f2 = os.path.join(td, "n6")
        open(f1, "w").write("198.51.100.0/24\n203.0.113.7\n37.0.0.0/8\n"); open(f2, "w").write("2001:db8::/32\n")
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: an ordinary list is not wide", out == ["ok"], (out, err))
        open(f1, "w").write("".join("%d.0.0.0/8\n" % n for n in range(11, 30)))       # 19 x 2^24 > 2^28
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: ranges that add up to more than 1/16 of IPv4 are wide", out == ["WIDE"], (out, err))
        # 2026-12-11: the IPv6 limit of a threat list went from 2^56 /64s to 2^44 (a /20): about a hundred /16 ranges hold
        # every routed IPv6 address and passed the old limit. One /16 was "not wide" here; it is wide now, a /20 is the edge.
        open(f1, "w").write("198.51.100.0/24\n"); open(f2, "w").write("2400::/20\n")
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: one IPv6 /20 is not wide", out == ["ok"], (out, err))
        open(f2, "w").write("2400::/16\n")
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: one IPv6 /16 is wide for a threat list", out == ["WIDE"], (out, err))
        open(f2, "w").write("".join("24%02x::/16\n" % n for n in range(256)) + "2500::/16\n")   # 257 x 2^48
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: IPv6 ranges that add up to more than the limit are wide", out == ["WIDE"], (out, err))
        open(f2, "w").write("".join("2a00:%x::/32\n" % n for n in range(4096)))                        # 4096 x 2^32 = 2^44
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: 4,096 IPv6 /32 ranges (a /20 in all) are not wide", out == ["ok"], (out, err))
        open(f2, "a").write("2a01::/32\n")
        rc, out, err = sh("rw_wide %s %s && echo WIDE || echo ok" % (f1, f2))
        check("F-7 wide test: one /32 more is", out == ["WIDE"], (out, err))
        rc, out, err = sh("rw_wide %s && echo WIDE || echo ok" % os.path.join(td, "missing"))
        check("F-7 wide test: no file is not wide", out == ["ok"], (out, err))

        # ---- 2026-12-11 REAPER-WARDEN-OCTAL: a number with a leading zero is refused, not rewritten. awk reads such an
        # octet as a decimal number and judges the range by it; the tool that fills the set reads it as octal. A first
        # octet written as zero-one-two is twelve to awk (public) and ten to the set (the private 10.x range). That
        # one is put together here from parts so that no public address stands in this file; the others use the
        # documentation ranges. A lone 0 is a plain number and stays.
        z12 = "0" + str(12) + ".0.0.0/8"
        feed = "\n".join(["198.51.100.0/24", z12, z12.replace(".0.0.0/8", ".6.0.0/24"), "198.051.100.0/24", "203.0.113.007", "203.00.113.9",
                          "198.51.100.64/026", "198.51.100.8/29", "203.0.113.0/24", "203.0.113.10", "198.51.100.0/08"]) + "\n"
        rc, out, err = sh("rw_f4", feed)
        check("leading zero, IPv4: an octet or a length written with a leading zero is dropped (first octet, a middle one, the last, the length); plain entries and a lone 0 stay",
              out == ["198.51.100.0/24", "198.51.100.8/29", "203.0.113.0/24", "203.0.113.10"], (out, err))
        rc, out, err = sh("rw_f6", "2001:db8::/32\n2001:db8:1::/048\n2001:db8:2::/032\n2001:db8::5\n2001:db8:0:1::/64\n")
        check("leading zero, IPv6: a length written with a leading zero is dropped; a zero group in the address is not a length",
              out == ["2001:db8::/32", "2001:db8::5", "2001:db8:0:1::/64"], (out, err))
        # ---- REAPER-WARDEN-WIDE2: the shortest IPv6 prefix a list takes - 29 for a threat feed, 16 for a country
        v6 = "2001:db8::/32\n2400::/16\n2a00::/28\n2a00::/29\n2a10::/20\n2001:db8:1::5\n2400::/12\n"
        rc, out, err = sh("rw_f6 29", v6)
        check("threat feed, IPv6: nothing wider than /29 is taken (a /16, a /20 and a /28 are dropped; a /29, a /32 and an address stay)",
              out == ["2001:db8::/32", "2a00::/29", "2001:db8:1::5"], (out, err))
        rc, out, err = sh("rw_f6", v6)
        check("country list, IPv6: the limit stays /16 (a /12 is dropped, the /16 stays)",
              out == ["2001:db8::/32", "2400::/16", "2a00::/28", "2a00::/29", "2a10::/20", "2001:db8:1::5"], (out, err))
        allv6 = ["%x::/16" % (0x2400 + n) for n in range(101)]      # about what is routed today
        rc, out, err = sh("rw_f6 29 | wc -l", "\n".join(allv6) + "\n")
        check("threat feed, IPv6: 101 /16 ranges (about every routed address) - none is kept", [x.strip() for x in out] == ["0"], (out, err))
        # ---- one feed at a time: rw_take <merged file> <name> reads the feed's filtered entries from $TMP.f
        good = "".join("198.51.100.%d\n" % n for n in range(1, 200))
        wide8 = "".join("%d.0.0.0/8\n" % n for n in range(11, 28))       # 17 x 2^24 > 2^28
        mg = os.path.join(td, "merged")
        for order in (("good", "hostile"), ("hostile", "good")):
            open(mg, "w").close(); logged()
            body = "".join("rw_f4 < '%s' > $TMP.f; rw_take '%s' '%s feed'\n" % (os.path.join(td, n), mg, n) for n in order)
            open(os.path.join(td, "good"), "w").write(good); open(os.path.join(td, "hostile"), "w").write(wide8)
            rc, out, err = sh(body + "rw_wide '%s' && echo WIDE || echo ok; ls \"$TMP.f\" 2>/dev/null" % mg)
            lg = logged()
            check("feed by feed (%s first): the feed that is too wide by itself is left out and named in the log; the good feed's 199 entries are merged and load"
                  % order[0], out == ["ok"] and open(mg).read() == good and len(lg) == 1
                  and lg[0] == "threat feed hostile feed: its entries alone add up to more than a threat list can hold - this feed is left out", (out, lg, err))
        open(mg, "w").close(); logged()
        open(os.path.join(td, "v6feed"), "w").write("".join("2a00:%x::/32\n" % n for n in range(4097)))
        rc, out, err = sh("rw_f6 29 < '%s' > $TMP.f; rw_take '%s' 'six (IPv6)'; wc -l < '%s'" % (os.path.join(td, "v6feed"), mg, mg))
        lg = logged()
        check("feed by feed, IPv6: a feed of 4,097 /32 ranges is left out and named", [x.strip() for x in out] == ["0"] and len(lg) == 1 and "threat feed six (IPv6):" in lg[0], (out, lg, err))
        # ---- a country list: rw_geo_ok <4|6> <country> measures the fetched file $TMP; 1 = too wide, the caller keeps the last good set
        ok8 = [n for n in range(1, 224) if n not in (10, 100, 127, 169, 172, 192)]
        def geo(fam, lines):
            open(os.path.join(td, "feed.tmp"), "w").write("\n".join(lines) + "\n"); logged()
            rc, out, err = sh("rw_geo_ok %s zz; echo rc=$?; ls \"$TMP.g\" 2>/dev/null" % fam)
            return out, logged(), err
        out, lg, err = geo(4, ["%d.0.0.0/8" % n for n in ok8[:128]])
        check("country list, IPv4: 128 /8 ranges (half of all addresses, the limit itself) load, no log line", out == ["rc=0"] and not lg, (out, lg, err))
        out, lg, err = geo(4, ["%d.0.0.0/8" % n for n in ok8[:129]])
        check("country list, IPv4: 129 /8 ranges are NOT loaded, with one log line that names the country and the family",
              out == ["rc=1"] and lg == ["country list zz (IPv4): its entries add up to more than a country list can hold - NOT loaded"], (out, lg, err))
        out, lg, err = geo(4, ["%d.0.0.0/8" % n for n in range(256)])
        check("country list, IPv4: a list of every /8 is NOT loaded", out == ["rc=1"] and len(lg) == 1, (out, lg, err))
        out, lg, err = geo(4, ["198.51.100.0/24", "203.0.113.0/24", "192.0.2.7"])
        check("country list, IPv4: an ordinary list loads", out == ["rc=0"] and not lg, (out, lg, err))
        out, lg, err = geo(6, ["24%02x::/16" % n for n in range(32)])
        check("country list, IPv6: 32 /16 ranges (the limit itself) load", out == ["rc=0"] and not lg, (out, lg, err))
        out, lg, err = geo(6, ["24%02x::/16" % n for n in range(33)])
        check("country list, IPv6: 33 /16 ranges are NOT loaded, with one log line",
              out == ["rc=1"] and lg == ["country list zz (IPv6): its entries add up to more than a country list can hold - NOT loaded"], (out, lg, err))
        out, lg, err = geo(6, allv6)
        check("country list, IPv6: a list of 101 /16 ranges is NOT loaded", out == ["rc=1"] and len(lg) == 1, (out, lg, err))
        out, lg, err = geo(4, [z12, z12.replace(".0.0.0/8", ".6.0.0/24")] + ["%d.0.0.0/8" % n for n in ok8[:3]])
        check("country list: the leading-zero entries are not counted (the filter drops them before the sum)", out == ["rc=0"] and not lg, (out, lg, err))
    check = _real_check

# ------------------------------------------------------------------ B-1
am = read("www/Reaper_AiMesh.asp")
check("B-1 AiMesh page: no name is substituted before the parse any more", "plain(rep(" not in am and am.count("rep(plain(") >= 10,
      am.count("rep(plain("))
check("B-1 AiMesh page: plain() parses in an inert document, not in the page",
      "new DOMParser().parseFromString('<body>' + String(s)" in am
      and re.search(r"function plain\(s\)\{[^\n]*innerHTML", am) is None)

# ------------------------------------------------------------------ B-5 / B-6
ws = read("www/Reaper_WiFiSettings.asp")
a = ws.find("var pwant=(ps._want!==undefined)?ps._want:String(ps.value);"); b = ws.find('var sw=ps.closest(".selwrap"); if(sw&&sw._sync) sw._sync();', a)
block = ws[a:b] if 0 < a < b else ""
check("B-5 Wi-Fi settings: the slice block is in the page", bool(block))
node = shutil.which("node")
if block and node:
    js = r'''
function rebuildOptions(sel,list){ var keep=String(sel.value); if(!list.some(function(o){ return o[0]===keep; })) keep=list.length?list[0][0]:""; sel.value=keep; }
var ps={value:"0x3", _h:null, addEventListener:function(t,f){ this._h=f; }, setAttribute:function(){}, closest:function(){ return null; }};
function turn(sl,wasFixedCs){ var ssig="x"; BLOCK }
var W160=[["0x0","None"],["0x1","a"],["0x3","b"]], NARROW=[["0x0","None"]], out=[];
turn(W160,false); out.push(ps.value);            // 0x3 stays
turn(NARROW,false); out.push(ps.value);          // the list cannot hold it: None is shown
turn(W160,false); out.push(ps.value);            // back: the slice is back
ps.value="0x1"; ps._h(); turn(NARROW,false); turn(W160,false); out.push(ps.value);   // picked by hand, round trip: kept
turn(NARROW,false); ps.value="0x0"; ps._h(); turn(W160,false); out.push(ps.value);   // None picked by hand while narrow: stays None
ps.value="0x3"; ps._h(); turn(W160,true); out.push(ps.value + "/" + String(ps._want)); // a Fixed block that moved: None, forgotten
console.log(out.join(" "));
'''.replace("BLOCK", block)
    r = subprocess.run([node, "-e", js], capture_output=True, text=True)
    check("B-5 Wi-Fi settings: a bandwidth round trip puts the slice back; a slice picked by hand or a moved Fixed block forgets it",
          r.stdout.strip() == "0x3 0x0 0x3 0x1 0x0 0x0/undefined", (r.stdout, r.stderr[-400:]))
else:
    print("note: node not found - the slice logic was not run")
check("B-6 Wi-Fi settings: the display lock flag is cleared when its reason is gone",
      'fb._noHeal=pOn; }\n    else if(fb) fb._noHeal=false;' in ws)
i = ws.find("REAPER-PLOCK-FLOORPOST (review 2026-11-30 B-6): the Minimum width box is display-locked")
check("B-6 Wi-Fi settings: Apply posts the box's own value when the admin touched it, before the nothing-to-send test",
      0 < i < ws.find("if(n===0) return;", i) and 'if(!fb||!fb._noHeal||!fb._forced||!fb._touched||fb.closest("[hidden]")) return;' in ws
      and 'var own=String(fb._parked); if(own!==fb._base) add(fb.getAttribute("data-name"),own);' in ws)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
