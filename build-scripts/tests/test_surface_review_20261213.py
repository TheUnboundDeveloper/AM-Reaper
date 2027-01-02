#!/usr/bin/env python3
"""Fixes of the surface review of 2026-12-13 that have no test of their own elsewhere.

WHY THIS EXISTS. Before the v4.1.0 cut everything changed since v4.0.0 was read once more for half-finished code,
waste and conflicts. What it found and what was fixed is in the maintainer's notes; the larger fixes extended the
tests they already had (test_pbr_apply_script.py, test_ssh_rekey_adopt_20261213.py, test_pipeline_gates_2026_11_30.py,
test_fieldfix_20261213.py, test_batchB_2026_11_05.py, test_gk_sinkhole.py). This file holds the rest:

- REAPER-STALL-LANKEY: the web server's slow-client count was kept per IPv6 /64. The whole LAN is one /64, so one
  slow device had every IPv6 device's connections closed on arrival. On the LAN listener a peer is its own address.
- REAPER-LL-GOODKEEP: the remembered good logins (the exemption from that count, and from the login backstop) were
  memory only and lost at every restart of the web server. They are kept in a root-only file per listener.
- REAPER-PBR-NODNS: an OpenVPN client set to use its own DNS only, whose server sent no DNS server, is marked while
  its tunnel is up; Policy Routing's lookup guard leaves its IPv4 lines out (test_pbr_apply_script.py runs that part).
- REAPER-PBR-NORELOCK: start_firewall() no longer takes its own lock a second time through the QoS rules.
- REAPER-DROPBEAR-LTCDEP: dropbear's two bundled libraries are rebuilt when their own sources change.
- and the one-line ones: a refused country list is not logged as a failed download, Gatekeeper's saved nat load,
  Alerts queued in router mode only, the Alerts test's time limit, a node's private config, iperf3, the IPv6 client
  list, the watcher's batched reads, the VPN page's restart list.

WHAT IT DOES. Three small programs built from the real functions (the stall key and table; the good-login file,
written and read back, damaged, re-owned, lapsed; the no-DNS mark), and source checks for the rest.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "httpd.c")) or not os.path.isfile(os.path.join(SRC, "rc", "reaper_pbr.c")):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))
def rd(*p):
    with open(os.path.join(SRC, *p), encoding="latin-1") as f:
        return f.read()
def func(src, sig):
    a = src.index(sig); return src[a:src.index("\n}\n", a) + 3]
def build(td, name, text):
    c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
    with open(c, "w") as f: f.write(text)
    p = subprocess.run([CC, "-std=gnu99", "-Wall", "-Werror", "-Wno-unused-function", "-o", exe, c], capture_output=True, text=True)
    return (exe if p.returncode == 0 else None), p.stderr

hc, web, pbr = rd("httpd", "httpd.c"), rd("httpd", "web.c"), rd("rc", "reaper_pbr.c")

# ================================================================ the web server: whose stall it is
check("stall key: the pool key, widened to the whole address for an IPv6 peer of a listener that is not the remote-access one",
      "static void reaper_stall_key(const usockaddr *u, unsigned char key[17])" in hc
      and "if (key[0] == 6 && !reaper_wan_listener())\n\t\tmemcpy(key + 1, u->sa_in6.sin6_addr.s6_addr, 16);" in hc
      and "unsigned char key[17];" in hc and hc.count("memcmp(e->key, k, 17)") == 1 and hc.count("memcpy(pick->key, k, 17);") == 1
      and "memcmp(e->key, k, 9)" not in hc)
g = func(hc, "static struct reaper_stall *reaper_stall_get(")
check("stall table: looked up by that key, not by the pool key", "reaper_stall_key(u, k);" in g and "reaper_pool_key(u, k);" not in g)

if not CC:
    print("note: no C compiler on this host - the three programs were not built")
else:
    with tempfile.TemporaryDirectory(prefix="rsurf_") as td:
        # ---- program 1: the stall key and its table
        stall = ("#include <stdio.h>\n#include <string.h>\n#include <time.h>\n#include <arpa/inet.h>\n#include <netinet/in.h>\n#include <sys/socket.h>\n"
                 "#define RTCONFIG_IPV6 1\n"
                 "typedef union { struct sockaddr sa; struct sockaddr_in sa_in; struct sockaddr_in6 sa_in6; } usockaddr;\n"
                 "static int WANL; static int reaper_wan_listener(void) { return WANL; }\n"
                 + func(hc, "static void reaper_pool_key(")
                 + hc[hc.index("#define REAPER_STALL_MIN_MS"):hc.index("static int reaper_ll_known_good(const usockaddr *u);")]   # 2026-12-20: was REAPER_STALL_SECS
                 + func(hc, "static void reaper_stall_key(") + g + r'''
static usockaddr mk(const char *a) {
	usockaddr u; memset(&u, 0, sizeof(u));
	if (strchr(a, ':')) { u.sa_in6.sin6_family = AF_INET6; inet_pton(AF_INET6, a, &u.sa_in6.sin6_addr); }
	else { u.sa_in.sin_family = AF_INET; inet_pton(AF_INET, a, &u.sa_in.sin_addr); }
	return u;
}
static int same(const char *a, const char *b) {
	usockaddr x = mk(a), y = mk(b);
	memset(reaper_stall_tab, 0, sizeof(reaper_stall_tab));
	return reaper_stall_get(&x, 100, 1) == reaper_stall_get(&y, 100, 1);
}
int main(void) {
	WANL = 0;
	printf("lan-same-64 %d\n", same("2001:db8:1:2::10", "2001:db8:1:2:aaaa:bbbb:cccc:dddd"));
	printf("lan-same-addr %d\n", same("2001:db8:1:2::10", "2001:db8:1:2::10"));
	printf("lan-v4 %d %d\n", same("192.0.2.7", "192.0.2.7"), same("192.0.2.7", "192.0.2.8"));
	printf("lan-mapped %d\n", same("::ffff:192.0.2.7", "192.0.2.7"));
	WANL = 1;
	printf("wan-same-64 %d\n", same("2001:db8:1:2::10", "2001:db8:1:2:aaaa:bbbb:cccc:dddd"));
	printf("wan-other-64 %d\n", same("2001:db8:1:2::10", "2001:db8:1:3::10"));
	return 0;
}
''')
        exe, err = build(td, "stall", stall)
        check("program 1 builds from the real stall key and table", exe is not None, err[-600:])
        if exe:
            o = dict(l.split(" ", 1) for l in subprocess.run([exe], capture_output=True, text=True).stdout.splitlines())
            check("LAN listener: two IPv6 devices of one /64 are two entries (one slow device no longer closes the door on the LAN)",
                  o.get("lan-same-64") == "0" and o.get("lan-same-addr") == "1", o)
            check("LAN listener: IPv4 is unchanged, and a v4-mapped peer is its IPv4 address", o.get("lan-v4") == "1 0" and o.get("lan-mapped") == "1", o)
            check("remote-access listener: an IPv6 /64 is still one entry (the block one line can hold), another /64 another",
                  o.get("wan-same-64") == "1" and o.get("wan-other-64") == "0", o)

        # ---- program 2: the remembered good logins, written and read back
        m = re.search(r"/\* reaper-ll: begin \*/\n(.*?)/\* reaper-ll: end \*/\n", hc, re.S)
        keep = hc[hc.index("#define REAPER_LL_GOODFILE"):]
        keep = keep[:keep.index("static void reaper_ll_good_load(void)")] + func(keep, "static void reaper_ll_good_load(void)")
        gdir = os.path.join(td, "g"); os.mkdir(gdir, 0o700)
        check("good logins: one file per listener in /tmp/reaper, written beside itself and renamed, never through a link",
              '#define REAPER_LL_GOODFILE\t"/tmp/reaper/httpd_good"' in keep and 'REAPER_LL_GOODFILE ".%d", http_port' in keep
              and "O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0600" in keep and "rename(tmp, path)" in keep and "O_RDONLY | O_NOFOLLOW" in keep)
        check("good logins: read back only from a plain root-owned file nobody else can write, of the exact size",
              "S_ISREG(st.st_mode) && st.st_uid == 0 && !(st.st_mode & 022)" in keep and "st.st_size == (off_t)(sizeof(h) + sizeof(t))" in keep
              and "h.magic == REAPER_LL_GOODMAGIC && h.size == sizeof(t)" in keep)
        # the test's two stand-ins: the folder, and "root" is whoever runs the test
        keep_t = keep.replace('"/tmp/reaper/httpd_good"', '"%s/httpd_good"' % gdir).replace('reaper_secure_dir("/tmp/reaper", 0700)', 'reaper_secure_dir("%s", 0700)' % gdir)
        keep_t = keep_t.replace("st.st_uid == 0", "st.st_uid == getuid()")
        check("program 2: the two stand-ins found their places", keep_t.count(gdir) == 2 and "getuid()" in keep_t and m is not None)
        good = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <unistd.h>\n#include <fcntl.h>\n#include <sys/stat.h>\n"
                "#include <sys/types.h>\n#include <arpa/inet.h>\n#include <netinet/in.h>\n"
                "#define RTCONFIG_IPV6 1\n#define DEFAULT_LOGIN_MAX_NUM 5\n#define MAX_LOGIN_BLOCK_TIME 300\n"
                "typedef struct uaddr { int family; union { struct in_addr in; struct in6_addr in6; }; } uaddr;\n"
                "static long NOW; long uptime(void) { return NOW; }\nstatic int http_port = 8443;\n"
                "static int reaper_secure_dir(const char *p, mode_t m) { mkdir(p, m); return access(p, W_OK); }\n"
                + (m.group(1) if m else "") + keep_t + r'''
static uaddr mk(const char *a) {
	uaddr u; memset(&u, 0, sizeof(u));
	if (strchr(a, ':')) { u.family = AF_INET6; inet_pton(AF_INET6, a, &u.in6); } else { u.family = AF_INET; inet_pton(AF_INET, a, &u.in); }
	return u;
}
int main(int argc, char **argv) {
	uaddr a = mk("192.0.2.7"), b = mk("2001:db8:1:2::10"), c = mk("198.51.100.9");
	NOW = atol(argv[2]);
	if (!strcmp(argv[1], "rec")) { reaper_login_src_ok(&a, 0); reaper_login_src_ok(&b, 0); reaper_login_src_ok(&c, 1); reaper_ll_good_save(); }
	else if (!strcmp(argv[1], "fail")) { reaper_ll_good_load(); reaper_login_src_fail(&a, 0); reaper_ll_good_save(); }
	else { reaper_ll_good_load();
		printf("%d %d %d %d\n", reaper_ll_good_get(&a, 0, NOW, 0) != NULL, reaper_ll_good_get(&b, 0, NOW, 0) != NULL,
		       reaper_ll_good_get(&c, 1, NOW, 0) != NULL, reaper_ll_good_get(&c, 0, NOW, 0) != NULL); }
	return 0;
}
''')
        exe, err = build(td, "good", good)
        check("program 2 builds from the real login-lock block and the two file functions", exe is not None, err[-600:])
        if exe:
            gf = os.path.join(gdir, "httpd_good.8443")
            def run(*a): return subprocess.run([exe] + list(a), capture_output=True, text=True).stdout.strip()
            TTL = int(re.search(r"#define REAPER_LL_GOOD_TTL\s+(\d+)L", hc).group(1))
            run("rec", "1000")
            st = os.stat(gf) if os.path.exists(gf) else None
            check("a login writes the file: private (0600), no temporary file left", st is not None and (st.st_mode & 0o777) == 0o600
                  and os.listdir(gdir) == ["httpd_good.8443"], os.listdir(gdir))
            check("after a restart the three sources are known again, each on its own side only", run("chk", "2000") == "1 1 1 0", run("chk", "2000"))
            check("a remembered login still lapses after a week, restart or not", run("chk", str(1000 + TTL + 1)) == "0 0 0 0")
            check("a stamp later than the router's uptime is not taken (a file that is not from this boot)", run("chk", "500") == "0 0 0 0")
            run("fail", "1500")
            check("a failed login ends what the good one earned - in the file too", run("chk", "2000") == "0 1 1 0", run("chk", "2000"))
            raw = open(gf, "rb").read()
            open(gf, "wb").write(raw[:-1])
            check("a file of another size is not read", run("chk", "2000") == "0 0 0 0")
            open(gf, "wb").write(b"XXXX" + raw[4:])
            check("a file with another mark at its head is not read", run("chk", "2000") == "0 0 0 0")
            open(gf, "wb").write(raw); os.chmod(gf, 0o666)
            check("a file others can write is not read", run("chk", "2000") == "0 0 0 0")
            os.chmod(gf, 0o600)
            check("(the same bytes, private again, are read)", run("chk", "2000") == "0 1 1 0", run("chk", "2000"))
            os.rename(gf, gf + ".real"); os.symlink(gf + ".real", gf)
            check("a link in the file's place is not followed", run("chk", "2000") == "0 0 0 0")
        check("web.c saves after a good login and after a failed one; httpd reads once, before it takes connections",
              web.count("reaper_ll_good_save();") == 2 and hc.count("reaper_ll_good_load();") == 1
              and web.index("reaper_login_src_ok(&login_uip_tmp, cur_login_ip_type ? 1 : 0);") < web.index("reaper_ll_good_save();")
              and hc.index("reaper_ll_good_load();\t/* REAPER-LL-GOODKEEP") < hc.index('strlcpy(pidfile, "/var/run/httpd.pid", sizeof(pidfile));'))

        # ---- program 3: the no-DNS mark of an OpenVPN client
        pd = os.path.join(td, "pbr"); ov = os.path.join(td, "ov")
        fn = func(pbr, "void reaper_pbr_nodns(int unit, int up)")
        fn_t = fn.replace('"/etc/openvpn/client%d/resolv.dnsmasq"', '"%s/client%%d/resolv.dnsmasq"' % ov)
        nod = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <unistd.h>\n#include <stdarg.h>\n#include <sys/stat.h>\n"
               '#define PPBR_DIR "%s"\n' % pd
               + "int nvram_get_int(const char *k) { char e[64]; const char *v; snprintf(e, sizeof(e), \"NV_%s\", k); v = getenv(e); return v ? atoi(v) : 0; }\n"
               "int f_exists(const char *p) { return access(p, F_OK) == 0; }\n"
               "int f_write_string(const char *p, const char *s, unsigned f, unsigned m) { FILE *fp = fopen(p, \"w\"); if (!fp) return -1; fputs(s, fp); fclose(fp); return 0; }\n"
               "#include <syslog.h>\n#define reaper_log(lvl, ...) logmessage(__VA_ARGS__)\n"
               "void logmessage(const char *t, const char *fmt, ...) { printf(\"LOG\\n\"); }\n"
               "void reaper_pbr_reassert(void) { printf(\"REASSERT\\n\"); }\n"
               "int reaper_secure_dir(const char *p, mode_t m) { mkdir(p, m); return access(p, W_OK); }\n"
               + fn_t + "\nint main(int argc, char **argv) { reaper_pbr_nodns(atoi(argv[1]), atoi(argv[2])); return 0; }\n")
        exe, err = build(td, "nodns", nod)
        check("program 3 builds from the real reaper_pbr_nodns()", exe is not None and fn_t != fn, err[-600:])
        if exe:
            os.makedirs(os.path.join(ov, "client2"))
            EX = dict(os.environ, NV_vpn_client2_adns="3", NV_vpn_client2_rgw="2")
            def nd(unit, up, env=EX): return subprocess.run([exe, str(unit), str(up)], capture_output=True, text=True, env=env).stdout.split()
            flag = os.path.join(pd, "nodns2")
            o = nd(2, 1)
            check("tunnel up, own DNS only, no DNS server from the server: marked, said once, the rules run again",
                  o == ["LOG", "REASSERT"] and os.path.isfile(flag), o)
            check("the same event again changes nothing and runs nothing", nd(2, 1) == [] and os.path.isfile(flag))
            open(os.path.join(ov, "client2", "resolv.dnsmasq"), "w").write("server=10.8.0.1\n")
            o = nd(2, 1)
            check("the next tunnel start brings a DNS server: the mark goes, the rules run again, nothing is logged", o == ["REASSERT"] and not os.path.exists(flag), o)
            os.unlink(os.path.join(ov, "client2", "resolv.dnsmasq"))
            nd(2, 1)
            o = nd(2, 0)
            check("tunnel down: the mark goes (the guard stands again while the tunnel is down)", o == ["REASSERT"] and not os.path.exists(flag), o)
            for what, env in (("another DNS mode", dict(EX, NV_vpn_client2_adns="2")), ("Redirect set to No", dict(EX, NV_vpn_client2_rgw="0"))):
                check("no mark with %s" % what, nd(2, 1, env) == [] and not os.path.exists(flag))
            check("no mark for a unit that is no OpenVPN client", nd(0, 1) == [] and nd(6, 1) == [] and not os.path.exists(os.path.join(pd, "nodns6")))

# ================================================================ source checks
ov_c = rd("rc", "openvpn.c")
check("tmp hardening: both new folders in /tmp are made through reaper_secure_dir, and nothing is written when it refuses",
      "if (reaper_secure_dir(PPBR_DIR, 0700) != 0)" in pbr and "mkdir(PPBR_DIR" not in pbr
      and 'if (reaper_secure_dir("/tmp/reaper", 0700) != 0)' in hc and 'mkdir("/tmp/reaper"' not in hc)
check("rc: the mark is set after the client's up handler and cleared after its down handler",
      0 < ov_c.find("ovpn_client_up_handler(unit);") < ov_c.find("reaper_pbr_nodns(unit, 1);") < ov_c.find("update_resolvconf();")
      and 0 < ov_c.find("ovpn_client_down_handler(unit);") < ov_c.find("reaper_pbr_nodns(unit, 0);"))
ra = func(pbr, "void reaper_pbr_reassert(void)")
fw = rd("rc", "firewall.c")
check("reassert: no second firewall lock from inside start_firewall()'s mangle step; the script still runs there",
      # 2026-12-14 (REAPER-PBR-ONCE): the same promise in the function's new shape - the lock is taken only when
      # the firewall build does not hold it, the script runs either way, and the held path returns before the walk
      "int reaper_fw_building = 0;" in pbr and "int lock = -1, held = reaper_fw_building, rc;" in ra
      and "\telse\n\t\tlock = file_lock(\"firewall\");" in ra and ra.count("file_lock(") == 1
      and ra.index("rc = ppbr_live_run(\"\");") < ra.index("if (held) {") < ra.index("\t\treturn;\n\t}") < ra.index("reaper_fwsim_kick(1);")
      and fw.count("reaper_fw_building = 1;") == 2 and fw.count("reaper_fw_building = 0;") == 2
      and len(re.findall(r"reaper_fw_building = 1;[^\n]*\n\t\t\tadd_iQosRules\(wan_if\);\n\t\t\treaper_fw_building = 0;", fw)) == 2)
vp = rd("www", "Reaper_VPNClient.asp")
check("VPN page: a change of a client's DNS setting also restarts vpnrouting (the lookup guard is built from it)",
      "has('vpn_clientx_eas', 'vpn_client_rgw', 'vpn_client_enforce', 'vpn_client_if', 'vpn_client_adns')) S.push('start_vpnrouting' + OU);" in vp
      and "has('wgc_enable', 'wgc_enforce', 'wgc_dns')) S.push('start_vpnrouting0');" in vp)
rw = rd("rc", "rwatch.c")
batch = rw[rw.index('"_nvq=\\"$(_nvs rwatch_review'):]
batch = batch[:batch.index("\n")]
names = ["gk_enable", "rconn_names", "rtraf_enable", "rchq_enable", "reaper_dns_v6names", "amas_bh_park", "vpn_clientx_eas"] \
    + ["vpn_client%d_%s" % (i, x) for i in range(1, 6) for x in ("adns", "rgw")] + ["wgc%d_%s" % (i, x) for i in range(1, 6) for x in ("enable", "dns")]
check("watcher: the settings its restart block and the lookup-guard check read come from the one batched read",
      all((" " + n + " ") in (batch.replace(")", " ") + " ") for n in names)
      and all('[ \\"$(_nvc %s)\\"' % n in rw and '$(_nv %s)' % n not in rw for n in names[:6]), [n for n in names if (" " + n) not in batch])
wd = rd("rc", "rwarden.c")
check("Warden: a country list refused as too wide is not also logged, and counted, as a failed download",
      '"_gwide=0\\n"\n\t  "geo_fail() {\\n"\n\t  "  if [ \\"$_gwide\\" = 1 ]; then _gwide=0; return 0; fi\\n"' in wd and 'NOT loaded\\"; _gwide=1; return 1; fi\\n"' in wd)
gk = rd("rc", "gatekeeper.c")
i_tmp = gk.find('/nat$_s.rst.tmp; fi\\n"'); i_ok = gk.find('2>&1); then if [ \\"$_t\\" = nat ]; then mv -f " GK_DIR "/nat$_s.rst.tmp " GK_DIR "/nat$_s.rst; eval \\"_gkj$_s=1\\"; fi; return 0; fi\\n"')	# 2027-01-01: the same step, inside the two tries
i_rm = gk.find('"  [ \\"$_t\\" != nat ] || rm -f " GK_DIR "/nat$_s.rst.tmp " GK_DIR "/nat$_s.rst\\n"')
check("Gatekeeper: the saved nat load takes the old one's place only after the kernel accepted it; a refused one leaves none",
      0 < i_tmp < i_ok < i_rm and gk.count('mv -f " GK_DIR "/nat$_s.rst.tmp') == 1, (i_tmp, i_ok, i_rm))
al = rd("shared", "reaper_alert.h")
check("Alerts: queued in router mode only (the sender runs there only)",
      '#define REAPER_ALERT_ON() (nvram_match("rnotify_enable", "1") && nvram_match("sw_mode", "1"))' in al
      and al.count("#define REAPER_ALERT_ON()") == 1)
# 2026-12-14 (REAPER-ALERT-JOB): the 25 s of this review were the stopgap; the test now runs in the background and
# the server waits two seconds at most for its answer (test_alerts_beta_20261214.py)
check("Alerts test: the web server no longer waits on the destination (25 s here, 45 s before)",
      "reaper_popen_bounded(cmd, 25, &st)" not in web and "reaper_popen_bounded(cmd, 45" not in web
      and "usleep(200 * 1000);\n\t\tif (ralert_job_answer(stream, id))\n\t\t\treturn;" in web)	# 2026-12-21 P-20: one look, not ten
check("AiMesh list: a node's private config is copied as it is (no percent doubling before a %s print)",
      "strlcpy(config_conv_buf, config_buf, sizeof(config_conv_buf));" in web and "escape_json_char(config_buf, config_conv_buf, 1);" not in web
      and 'websWrite(wp, "\\"config\\":%s,", strlen(config_conv_buf) ? config_conv_buf : "{}");' in web)
# 2026-12-14 REAPER-V6CL: the rewrite this stopgap waited for (httpd/reaper_v6cl.c, test_v6cl_20261214.py). What the
# stopgap promised still holds there: 1024 neighbours, and one build shared by calls less than two seconds apart.
v6h, v6c = rd("httpd", "reaper_v6cl.h"), rd("httpd", "reaper_v6cl.c")
check("IPv6 client list: 1024 neighbours, built once per request",
      re.search(r"#define RV6CL_ND_MAX\s+1024\b", v6h) is not None
      and "if (!v6cl_at || up < v6cl_at || up - v6cl_at >= 2) {" in v6c and v6c.count("reaper_nd_load(") == 1
      and "V6ALLBR_ND" not in web and "v6allbr_" not in web)
ip = rd("iperf3", "src", "iperf_api.c")
check("iperf3: the server's text output is copied only when it is a string",
      "if (j_server_output != NULL && j_server_output->valuestring != NULL) {" in ip
      and ip.index("if (j_server_output != NULL && j_server_output->valuestring != NULL) {") < ip.index("test->server_output_text = strdup(j_server_output->valuestring);"))
mk = rd("dropbear", "Makefile.in")
check("dropbear: each bundled library is rebuilt when its own sources change, and those sources are where the rule looks",
      "LTC_SRCS := $(shell find $(srcdir)/../libtomcrypt/src -name '*.[ch]' 2>/dev/null)" in mk
      and "LTM_SRCS := $(wildcard $(srcdir)/../libtommath/*.[ch])" in mk
      and "$(STATIC_LTC): $(HEADERS) $(LTC_SRCS)\n\t$(MAKE) -C libtomcrypt" in mk and "$(STATIC_LTM): $(HEADERS) $(LTM_SRCS)\n\t$(MAKE) -C libtommath" in mk
      and os.path.isfile(os.path.join(SRC, "dropbear", "libtomcrypt", "src", "pk", "ecc", "ltc_ecc_mulmod_timing.c"))
      and os.path.isdir(os.path.join(SRC, "dropbear", "src")) and os.path.isdir(os.path.join(SRC, "dropbear", "libtommath")))
nt = rd("rc", "ntpd.c")
check("NTP: the comment names the writers that share reaper_ntp_wide(), and the one that does not need it",
      "The main\n * network's IPv6 refusal in rc/firewall.c follows the two switches alone" in nt)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
