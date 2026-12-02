#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Review 2026-11-30: the twelve low findings (fixed 2026-12-01).

WHY THIS EXISTS. The adversarial review of v3.8.8 left twelve low findings on the backlog. This test runs, on the
host, what can be run of each fix and pins the rest:
  B-2 REAPER-CFGCL-ESC       the strings a mesh node reports go into the JSON reply escaped (the real escaper, run)
  B-3 REAPER-DUMP-PLAIN      the release-note and wireless-log dumps are plain text, ahead of the .asp catch-all
  A-2 REAPER-CERT-AUTH       /cert.crt asks for sign-in; the pre-sign-in hint no longer links it
  B-4 REAPER-LEASE-MACSHAPE  a lease row is written only for a MAC of the one shape (the real check, run)
  D-3 REAPER-RFLOGD-KERNEL   the firewall-log collector keeps netlink messages the kernel sent (real sockets)
  D-4 REAPER-DNSHC-MATCH     the DNS health probe waits for ITS reply (the real dns_ask against a UDP stand-in)
  D-5 REAPER-RESV-DNSMASQ    reservations are read the way dnsmasq reads them (the real reader on files)
  D-6 REAPER-RUN-NOFOLLOW    `rstore read` refuses a link, a FIFO, a hard link (the real rstore)
  E-2 REAPER-USB-NOSUID      the opt-in switch: mount flag, default, backup row, page, 25 packs
C-6 and D-2 are in test_guest_isolation.py / test_fwsim.py and test_chilli_preauth_dns.py. Exit 0 pass, 1 fail,
77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    skip("no router tree (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:500] if detail else ""))

def rd(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8", errors="surrogateescape").read()

def cut(text, start, end, include_end=True):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b + (len(end) if include_end else 0)] if 0 <= a < b else ""

tmp = tempfile.mkdtemp(prefix="rv1130l_")
def build(name, code, extra=()):
    c = os.path.join(tmp, name + ".c"); exe = os.path.join(tmp, name)
    open(c, "w").write(code)
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-O1", "-o", exe, c] + list(extra),
                       capture_output=True, text=True)
    return exe if r.returncode == 0 else (None, r.stderr[-900:])

web = rd("httpd/web.c")

# ---------------------------------------------------------------- B-2
KEYS = ("model_name", "ui_model_name", "product_id", "frs_model_name", "fwver", "newfwver", "tcode")
check("B-2: the helper is there once and all seven node strings go through it",
      web.count("static void reaper_cfgcl_kv(webs_t wp, const char *key, const char *val)") == 1
      and all(web.count('reaper_cfgcl_kv(wp, "%s", ' % k) == 1 for k in KEYS))
check("B-2: none of the seven is printed with a bare %s any more",
      not [k for k in KEYS if ('websWrite(wp, "\\"%s\\":\\"%%s\\"' % k) in web])
esc = cut(web, "static void\ngk_json_esc(FILE *stream, const char *s)\n{", "\n}\n")
kv = cut(web, "static void reaper_cfgcl_kv(webs_t wp, const char *key, const char *val)\n{", "\n}\n")
if CC and esc and kv:
    exe = build("b2", "#include <stdio.h>\n#include <string.h>\ntypedef FILE *webs_t;\n#define websWrite(wp, ...) fprintf(wp, __VA_ARGS__)\n"
                + esc + "\n" + kv + "\nint main(int argc, char **argv)\n{\n\t(void)argc;\n\tprintf(\"{\");\n"
                "\treaper_cfgcl_kv(stdout, \"fwver\", argv[1]);\n\treaper_cfgcl_kv(stdout, \"model_name\", argv[2]);\n"
                "\tprintf(\"\\\"x\\\":1}\");\n\treturn 0;\n}\n")
    check("B-2: the real escaper and helper compile on the host", isinstance(exe, str), exe)
    if isinstance(exe, str):
        import json
        hostile = 'x","online":"1","y":"<img src=x onerror=alert(1)>\\'
        out = subprocess.run([exe, hostile, 'RT-BE96U&"\x01'], capture_output=True, text=True).stdout
        try:
            j = json.loads(out)
        except Exception as e:
            j = None
        check("B-2: a node string with '\"', '\\', '<', '&' and a control byte stays one JSON value and adds no key",
              j is not None and j.get("fwver") == hostile and j.get("model_name") == 'RT-BE96U&"\x01' and "online" not in j
              and "<" not in out, out[:300])
else:
    check("B-2: the escaper and the helper can be cut from web.c", bool(esc and kv) or not CC)

# ---------------------------------------------------------------- B-3 / A-2
rows = re.findall(r'\t\{ "(release_note0\.asp|wl_log\.asp)", "text/plain; charset=utf-8", \w+, do_html_post_and_get, do_ej, do_auth \},', web)
i_rows = web.find('{ "release_note0.asp", "text/plain')
i_catch = min(x for x in (web.find('\t{ "**.xml", "text/xml"'), web.find('\t{ "**.asp*", "text/html"')) if x >= 0)
check("B-3: the two dump pages are text/plain with sign-in, ahead of the .xml / .htm / .asp catch-all rows",
      sorted(rows) == ["release_note0.asp", "wl_log.asp"] and 0 < i_rows < i_catch, (rows, i_rows, i_catch))
check("B-3: both pages really are one nvram_dump and nothing else (so plain text loses nothing)",
      all(re.fullmatch(r'\ufeff?\s*<%\s*nvram_dump\("[A-Za-z0-9_.]+",\s*""\);\s*%>\s*', rd("www/" + p)) for p in ("release_note0.asp", "wl_log.asp")))
check("B-3: the readers take the reply as text (Reaper_Firmware.asp, Reaper_WLog.asp)",
      "'/release_note0.asp?_=" in rd("www/Reaper_Firmware.asp") and "'/wl_log.asp?_=" in rd("www/Reaper_WLog.asp"))
check("A-2: /cert.crt asks for sign-in, like the three certificate rows after it",
      re.search(r'\t\{ "cert\.crt", "application/x-x509-ca-cert", \w+, NULL, do_download_cacert_cgi, do_auth \},', web) is not None)
hr = rd("www/js/https_redirect/https_redirect.js")
check("A-2: the pre-sign-in HTTPS hint no longer links the certificate (no HTTPS_Redirect_Desc2)",
      "<#HTTPS_Redirect_Desc2#>" not in hr and "$desc_block.html(`<#HTTPS_Redirect_Desc#>`);" in hr)
check("A-2: the export on Administration > System stays (signed in)", "location.href = 'cert.crt';" in rd("www/Reaper_System.asp"))

# ---------------------------------------------------------------- B-4
da = rd("httpd/data_arrays.c")
mo = cut(da, "static int rlease_mac_ok(const char *m)\n{", "\n}\n")
check("B-4: rlease_row refuses a MAC of another shape before anything is written",
      "\tif (!rlease_mac_ok(mac))	/* REAPER-LEASE-MACSHAPE */\n\t\treturn 0;\n\trdn_hostname(mac, lease_host, host, sizeof(host));" in da)
if CC and mo:
    exe = build("b4", "#include <stdio.h>\n#include <string.h>\n" + mo + "\nint main(int argc, char **argv)\n{\n\t(void)argc;\n\tprintf(\"%d\\n\", rlease_mac_ok(argv[1]));\n\treturn 0;\n}\n")
    check("B-4: the real check compiles", isinstance(exe, str), exe)
    if isinstance(exe, str):
        M = lambda s: subprocess.run([exe, s], capture_output=True, text=True).stdout.strip()
        check("B-4: six hex pairs with colons (either case) pass", M("00:00:5e:00:53:0a") == "1" and M("00:00:5E:00:53:0A") == "1")
        bad = ['"]];alert(1);;[["', "00-00-5e-00-53-0a", "00:00:5e:00:53:0", "00:00:5e:00:53:0g", "00:00:5e:00:53:0a0", "000:0:5e:00:53:0a"]
        check("B-4: the reviewer's 17-byte script and every other shape are refused", all(M(b) == "0" for b in bad), [(b, M(b)) for b in bad])

# ---------------------------------------------------------------- D-3
rfl = rd("rflogd/rflogd.c")
blk = cut(rfl, "/* REAPER-RFLOGD-KERNEL-BEGIN", "/* REAPER-RFLOGD-KERNEL-END */")
check("D-3: both reads of the collector go through the kernel-only reader",
      rfl.count("rfl_recv_kernel(fd, r, sizeof(r), 0);") == 1 and rfl.count("rfl_recv_kernel(sock[i], rb, sizeof(rb), MSG_DONTWAIT);") == 1
      and "recv(sock[i]" not in rfl and "n = recv(fd, r," not in rfl)
if CC and blk:
    code = r'''#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <syslog.h>
#include <sys/socket.h>
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
''' + blk + r'''
int main(void)
{
	unsigned char buf[8192];
	struct sockaddr_nl a = { .nl_family = AF_NETLINK }, to;
	socklen_t al = sizeof(a);
	int A, B, R;
	ssize_t r;
	struct { struct nlmsghdr h; struct rtgenmsg g; } q;

	/* a forged message: one user process to another (NETLINK_USERSOCK lets an unprivileged sender do it) */
	A = socket(AF_NETLINK, SOCK_RAW, NETLINK_USERSOCK);
	B = socket(AF_NETLINK, SOCK_RAW, NETLINK_USERSOCK);
	if (A < 0 || B < 0 || bind(A, (struct sockaddr *)&a, sizeof(a)) || getsockname(A, (struct sockaddr *)&a, &al)) { printf("nosock\n"); return 0; }
	memset(&to, 0, sizeof(to)); to.nl_family = AF_NETLINK; to.nl_pid = a.nl_pid;
	memset(&q, 0, sizeof(q)); q.h.nlmsg_len = sizeof(q); q.h.nlmsg_type = 0x401;
	if (sendto(B, &q, sizeof(q), 0, (struct sockaddr *)&to, sizeof(to)) < 0) { printf("nosend\n"); return 0; }
	usleep(50000);
	errno = 0;
	r = rfl_recv_kernel(A, buf, sizeof(buf), MSG_DONTWAIT);
	printf("forged r=%zd eagain=%d dropped=%llu\n", r, errno == EAGAIN || errno == EWOULDBLOCK, n_notkernel);
	/* a kernel message: a route dump request answered by the kernel */
	R = socket(AF_NETLINK, SOCK_RAW, NETLINK_ROUTE);
	memset(&q, 0, sizeof(q)); q.h.nlmsg_len = sizeof(q); q.h.nlmsg_type = RTM_GETLINK; q.h.nlmsg_flags = NLM_F_REQUEST | NLM_F_DUMP;
	q.g.rtgen_family = AF_UNSPEC;
	memset(&to, 0, sizeof(to)); to.nl_family = AF_NETLINK;
	if (R < 0 || sendto(R, &q, sizeof(q), 0, (struct sockaddr *)&to, sizeof(to)) < 0) { printf("noroute\n"); return 0; }
	r = rfl_recv_kernel(R, buf, sizeof(buf), 0);
	printf("kernel r=%d\n", r > 0);
	return 0;
}
'''
    exe = build("d3", code)
    check("D-3: the real reader compiles on the host", isinstance(exe, str), exe)
    if isinstance(exe, str):
        out = subprocess.run([exe], capture_output=True, text=True, timeout=20).stdout
        if "nosock" in out or "nosend" in out or "noroute" in out:
            print("note: netlink sockets not usable here (%s) - D-3 run skipped" % out.strip())
        else:
            check("D-3: a message another process sent is dropped and counted; the reader reports nothing waiting",
                  "forged r=-1 eagain=1 dropped=1" in out, out)
            check("D-3: a message the kernel sent is kept", "kernel r=1" in out, out)

# ---------------------------------------------------------------- D-4
hc = rd("rc/rdnshc.c")
dns = cut(hc, "static int dns_build(unsigned char *pkt", "static int probe_addr(", include_end=False)
check("D-4: dns_ask waits out the timeout and skips a foreign datagram (and the signature the other checks pin is kept)",
      "REAPER-DNSHC-MATCH (review 2026-11-30 D-4)" in dns
      and "static int dns_ask(const char *addr, int af, int port, const char *name, int timeout_ms, int *ancount)" in dns)
if CC and dns:
    code = r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <time.h>
#include <unistd.h>
#include <sys/socket.h>
#include <sys/select.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <arpa/inet.h>
static volatile int g_stop;
static long now_s(void) { return (long)time(NULL); }
''' + dns + r'''
int main(int argc, char **argv)
{
	struct timeval a, b;
	int an = 0, rc;

	(void)argc;
	gettimeofday(&a, NULL);
	rc = dns_ask("127.0.0.1", AF_INET, atoi(argv[1]), "probe.example", atoi(argv[2]), &an);
	gettimeofday(&b, NULL);
	printf("rc=%d an=%d ms=%ld\n", rc, an, (long)((b.tv_sec - a.tv_sec) * 1000 + (b.tv_usec - a.tv_usec) / 1000));
	return 0;
}
'''
    exe = build("d4", code)
    check("D-4: the real dns_ask compiles on the host", isinstance(exe, str), exe)
    if isinstance(exe, str):
        def qname(n):
            return b"".join(bytes([len(x)]) + x.encode() for x in n.split(".")) + b"\0\0\1\0\1"
        def serve(behave):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(("127.0.0.1", 0)); s.settimeout(3)
            port = s.getsockname()[1]
            def loop():
                try:
                    q, peer = s.recvfrom(512)
                except Exception:
                    return
                qid, qd = q[:2], q[12:]
                def rep(i, rcode=0, qdsec=qd, qdc=1, an=1):
                    rr = b"\xc0\x0c\x00\x01\x00\x01\x00\x00\x00\x3c\x00\x04\xc0\x00\x02\x01" if an else b""
                    return i + bytes([0x81, 0x80 | rcode, 0, qdc, 0, an, 0, 0, 0, 0]) + qdsec + rr
                wrong = bytes([qid[0] ^ 0x55, qid[1]])
                if behave in ("wrongthenok", "wrongonly"):
                    s.sendto(rep(wrong), peer)
                    time.sleep(0.1)
                if behave in ("ok", "wrongthenok"):
                    s.sendto(rep(qid), peer)
                if behave == "otherq":
                    s.sendto(rep(qid, qdsec=qname("other.example")), peer)
                if behave == "noq":
                    s.sendto(rep(qid, rcode=5, qdsec=b"", qdc=0, an=0), peer)
                time.sleep(1.5); s.close()
            threading.Thread(target=loop, daemon=True).start()
            return port
        def ask(behave, tmo=700):
            port = serve(behave) if behave != "closed" else None
            if port is None:
                c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); c.bind(("127.0.0.1", 0)); port = c.getsockname()[1]; c.close()
            o = subprocess.run([exe, str(port), str(tmo)], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"rc=(-?\d+) an=(\d+) ms=(\d+)", o)
            return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else (None, None, None)
        r = ask("ok"); check("D-4: our reply - its rcode and answer count", r[0] == 0 and r[1] == 1, r)
        r = ask("wrongthenok"); check("D-4: a datagram with a wrong id first, then our reply - our reply counts (was: silence)", r[0] == 0 and r[1] == 1, r)
        r = ask("wrongonly"); check("D-4: a wrong id only - silence, after the whole timeout (not at the first datagram)", r[0] == -1 and r[2] >= 600, r)
        r = ask("otherq"); check("D-4: our id but another question - skipped, silence", r[0] == -1, r)
        r = ask("noq"); check("D-4: a refusal that echoes no question still counts by its id", r[0] == 5, r)
        r = ask("closed"); check("D-4: a closed port ends the wait at once", r[0] == -1 and r[2] < 400, r)

# ---------------------------------------------------------------- D-5
resv_p = os.path.join(SRC, "shared", "reaper_resv.c")
resv = rd("shared/reaper_resv.c")
check("D-5: the reader carries the dnsmasq rules, follows folders and keeps only reading",
      "REAPER-RESV-DNSMASQ (review 2026-11-30 D-5)" in resv and "#include <dirent.h>" in resv
      and not re.search(r"O_WRONLY|O_RDWR|O_CREAT|\bfopen\s*\(|\brename\s*\(|\bunlink\s*\(", resv))
if CC:
    exe = build("d5", '#define REAPER_RESV_HOSTTEST 1\n#include "%s"\n' % resv_p.replace("\\", "/") + r'''
int main(int argc, char **argv)
{
	char mac[18], ip[16], name[64], *l;

	if (argc < 3) return 2;
	if (!strcmp(argv[1], "line")) {
		int k = reaper_resv_parse_line(argv[2], mac, ip, name, sizeof(name));
		printf("%d|%s|%s|%s\n", k, mac, ip, name);
	} else {
		l = reaper_resv_ext_from(argv[2]);
		printf("%s\n", l ? l : "(null)");
		free(l);
	}
	return 0;
}
''')
    check("D-5: the real reader compiles on the host", isinstance(exe, str), exe)
    if isinstance(exe, str):
        T = lambda *a: subprocess.run([exe] + list(a), capture_output=True, text=True).stdout.rstrip("\n")
        w = os.path.join(tmp, "d5files"); os.makedirs(w)
        def wb(rel, data):
            p = os.path.join(w, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "wb").write(data); return p
        h_nul = wb("nul.hosts", b"00:00:5e:00:53:01,192.0.2.11,a\n00:00:5e:00:53:02,192.0.2.12,b\x00junk after the NUL\n"
                               b"00:00:5e:00:53:03,192.0.2.13,c\n")
        h_multi = wb("multi.hosts", b"00:00:5e:00:53:04,00:00:5e:00:53:05,192.0.2.14,dual\n")
        os.makedirs(os.path.join(w, "dir"))
        wb("dir/b.hosts", b"00:00:5e:00:53:07,192.0.2.17\n"); wb("dir/a.hosts", b"00:00:5e:00:53:06,192.0.2.16\n")
        wb("dir/.hidden", b"00:00:5e:00:53:08,192.0.2.18\n"); wb("dir/old~", b"00:00:5e:00:53:09,192.0.2.19\n")
        wb("dir/#auto#", b"00:00:5e:00:53:0a,192.0.2.20\n")
        os.makedirs(os.path.join(w, "hdir"))
        wb("hdir/x", b"00:00:5e:00:53:0b,192.0.2.21,inhdir\n")
        h_sp = wb("with space/hosts", b"00:00:5e:00:53:0c,192.0.2.22,spaced\n")
        conf = wb("dnsmasq.conf", ("user=nobody\n"
                                   "dhcp-host=00:00:5e:00:53:10,set:00:00:5e:00:53:10,192.0.2.30,own\n"
                                   "dhcp-host = 00:00:5e:00:53:11,192.0.2.31,tv # added by the admin\n"
                                   "dhcp-hostsfile=%s\ndhcp-hostsfile=%s\ndhcp-hostsfile=%s\ndhcp-hostsdir=%s\ndhcp-hostsfile=%s\n"
                                   % (h_nul, h_multi, os.path.join(w, "dir"), os.path.join(w, "hdir"), h_sp)).encode())
        got = T("ext", conf)
        recs = re.findall(r"<([0-9A-F:]{17})>([0-9.]+)>>([^<]*)", got)
        macs = [m for m, _, _ in recs]
        check("D-5: a NUL byte ends only its own line - the lines after it are read (dnsmasq reads on)",
              "00:00:5E:00:53:03" in macs and "00:00:5E:00:53:02" in macs, got)
        check("D-5: every MAC of a line is bound to its address", ("00:00:5E:00:53:04", "192.0.2.14", "dual") in recs and ("00:00:5E:00:53:05", "192.0.2.14", "dual") in recs, got)
        check("D-5: a folder given to dhcp-hostsfile= is read file by file, in name order; dot, '~' and '#..#' files are passed over",
              macs.index("00:00:5E:00:53:06") < macs.index("00:00:5E:00:53:07")
              and not [m for m in ("00:00:5E:00:53:08", "00:00:5E:00:53:09", "00:00:5E:00:53:0A") if m in macs], got)
        check("D-5: dhcp-hostsdir= is followed", ("00:00:5E:00:53:0B", "192.0.2.21", "inhdir") in recs, got)
        check("D-5: a path with a blank in it is taken to the end of its line", ("00:00:5E:00:53:0C", "192.0.2.22", "spaced") in recs, got)
        check("D-5: an admin's dhcp-host line counts (blanks around '=', a trailing comment); the router's own (MAC repeated as set:) does not",
              ("00:00:5E:00:53:11", "192.0.2.31", "tv") in recs and "00:00:5E:00:53:10" not in macs, got)
        check("D-5: the line API keeps its answer - the first MAC of a two-MAC line", T("line", "00:00:5e:00:53:04,00:00:5e:00:53:05,192.0.2.14,dual") == "1|00:00:5E:00:53:04|192.0.2.14|dual")
        check("D-5: an 'ignore' after the address still binds nothing (and clears what was read)",
              T("line", "00:00:5e:00:53:04,192.0.2.14,ignore") == "0|||")

# ---------------------------------------------------------------- D-6
rsc = rd("wallguard/rstore.c")
wsh = rd("wallguard/wallguard.sh")
rw = rd("rc/rwarden.c")
check("D-6: Wallguard's live view and the per-instance stats read dnsmasq's run files through rstore",
      'run_cat() { for f in "$@"; do "$RS" read "$f" 4194304 2>/dev/null; done; }' in wsh
      and '"$RS" read "$f" 65536 2>/dev/null; else rm -f "$f"; fi' in wsh and 'then cat "$f"; else' not in wsh)
check("D-6: the Dreadwatch page's pending count reads the hit log through rstore",
      "P=$(${RSTORE:-/usr/sbin/rstore} read \\\"$HF\\\" 1048576 2>/dev/null | wc -l" in rw and "wc -l < \\\"$HF\\\"" not in rw)
if CC:
    rs = os.path.join(tmp, "rstore")
    r = subprocess.run([CC, "-std=gnu99", "-I", os.path.join(SRC, "shared"), '-DRSTORE_TRUST_MNT="%s"' % tmp, '-DRSTORE_TRUST_JFFS="%s"' % tmp,
                        "-DRSTORE_NEED_MOUNT=0", "-o", rs, os.path.join(SRC, "wallguard", "rstore.c")], capture_output=True, text=True)
    check("D-6: rstore builds for the host", r.returncode == 0, r.stderr[-600:])
    if r.returncode == 0:
        d = os.path.join(tmp, "run"); os.makedirs(d)
        reg = os.path.join(d, "live"); open(reg, "w").write("1 192.0.2.10 1 b ads.example\n" * 3)
        def R(p, mx="1048576"):
            t0 = time.time(); x = subprocess.run([rs, "read", p, mx], capture_output=True, text=True, timeout=10)
            return x.returncode, x.stdout, time.time() - t0
        rc_, out, _ = R(reg)
        check("D-6: a regular file is read whole", rc_ == 0 and out == "1 192.0.2.10 1 b ads.example\n" * 3, (rc_, out))
        rc_, out, _ = R(reg, "10")
        check("D-6: ...and never past the cap", rc_ == 0 and len(out) == 10, (rc_, len(out)))
        secret = os.path.join(tmp, "secret"); open(secret, "w").write("1 192.0.2.99 1 b leaked.example\n")
        ln = os.path.join(d, "lnk"); os.symlink(secret, ln)
        rc_, out, _ = R(ln); check("D-6: a link is not followed", rc_ == 1 and out == "", (rc_, out))
        ff = os.path.join(d, "fifo"); os.mkfifo(ff)
        rc_, out, dt = R(ff); check("D-6: a FIFO is refused at once - the reader does not hang", rc_ == 1 and dt < 3, (rc_, dt))
        hl = os.path.join(d, "hard")
        try:
            os.link(reg, hl); have = True
        except OSError:
            have = False
        if have:
            rc_, out, _ = R(hl); check("D-6: a file with two names (a hard link) is refused", rc_ == 1 and out == "", (rc_, out))
            os.remove(hl)
        rc_, out, _ = R(d); check("D-6: a folder is refused", rc_ == 1, rc_)
        rc_, out, _ = R(os.path.join(d, "missing")); check("D-6: a missing file is a quiet refusal", rc_ == 1 and out == "", rc_)

# ---------------------------------------------------------------- E-2
usb = rd("rc/usb.c")
check("E-2: on, every mount(2) of a USB volume carries MS_NOSUID; the HFS+ branch and the two plain fallbacks pass nosuid to mount(8)",
      usb.count('if (nvram_match("reaper_usb_nosuid", "1"))\n\t\t\t\tflags |= MS_NOSUID;') == 1
      and usb.index("flags |= MS_NOSUID;") < usb.index("ret = mount(mnt_dev, mnt_dir, type, flags,")
      and usb.count('",nosuid" + (options[0] ? 0 : 1)') == 1
      and '? "noatime,nodev,nosuid" : "noatime,nodev"' in usb and '? "nodev,nosuid" : "nodev"' in usb)
check("E-2: no 'nosuid' text goes into an ext mount's data string (the kernel would refuse the mount)",
      "user_xattr,nosuid" not in usb and not re.search(r'sprintf\(options, "user_xattr[^"]*nosuid', usb))
dfl = rd("shared/defaults.c")
check("E-2: the setting exists and is off by default", re.search(r'\{ "reaper_usb_nosuid", "0", ', dfl) is not None)
check("E-2: it travels in the settings backup (rcfg_flags)", '{ "misc",   "reaper_usb_nosuid", 2 },' in web)
sy = rd("www/Reaper_System.asp")
check("E-2: Administration > System > USB has the switch, reads, defaults, collects and maps it; no service restart",
      'id="t_reaper_usb_nosuid"' in sy and "<#RADM_87#>" in sy and "<#RADM_88#>" in sy
      and 'reaper_usb_nosuid: <% nvram_get_js("reaper_usb_nosuid"); %>,' in sy and "reaper_usb_nosuid: '0'}, k;" in sy
      and "setChk('t_reaper_usb_nosuid', isOn(NV.reaper_usb_nosuid));" in sy and "c.reaper_usb_nosuid = chk('t_reaper_usb_nosuid');" in sy
      and "reaper_usb_nosuid: 't_reaper_usb_nosuid'};" in sy and "restart_usb_nosuid" not in sy)
packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
miss = []
for p in packs:
    t = open(os.path.join(SRC, "www", p), encoding="utf-8", errors="replace").read()
    a = re.search(r"\nRADM_87=([^\n]+)\n", t); b = re.search(r"\nRADM_88=([^\n]+)\n", t)
    if not (a and b and "setuid" in a.group(1) + b.group(1)):
        miss.append(p)
check("E-2: all %d language packs carry both strings (RADM_87, RADM_88), each naming setuid" % len(packs), len(packs) == 25 and not miss, miss)

shutil.rmtree(tmp, ignore_errors=True)
if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
