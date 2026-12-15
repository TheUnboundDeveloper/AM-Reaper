#!/usr/bin/env python3
"""Defects that could not be reached, fixed anyway (2026-12-11), and two items of the package check.

WHY THIS EXISTS. The security review of 2026-11-30 listed fourteen defects no attacker could reach on a shipped router
(section 5 of its report); the package check of 2026-12-01 left a net-snmp CVE waiting on upstream and an iperf3 NULL
check. The small, safe ones are fixed here; each would turn into a real flaw the day the code around it changes:
- REAPER-LEASES-KEYLEN: rls_key() (shared/reaper_leases.c) wrote one byte past its block for a file whose last line has
  no newline.
- REAPER-RFLOG-TSSHIFT / REAPER-RFLOG-INCOMPLETE (rflogd): a kernel time stamp shifted into the sign bit of a signed
  value; the "INCOMPLETE [n bytes]" text took n from an unsigned subtraction that could wrap.
- REAPER-RDNSMAP-QNAME (rdnsmapd): a compression pointer in the question was followed from the start of the Ethernet
  frame, not of the DNS message.
- REAPER-PBR-MACSHAPE: a Policy Routing MAC selector was checked for its characters only ("::::" passed).
- REAPER-APPGET-ARGKEY (httpd): appGet printed a hook's argument raw into the key of a text/html reply.
- REAPER-LEASE-LSEP (httpd): the lease escaper let U+2028 / U+2029 through into a script string.
- REAPER-USB-DATAPORT: the USB page put an HTML-escaped port into onclick strings (undone before the script runs).
- REAPER-WFS-MD5: the Wi-Fi setup page printed the factory password into its source to compare against; on a model
  with a label password that is the unit's own. It now compares MD5s, and loads md5.js, which httpApi.chpass() needs
  for hexMD5() when the current password is sent (it was never loaded there).
- REAPER-QIS-SSIDDECODE: the stock wizard's AP list threw on an SSID that is not UTF-8.
- REAPER-IPERF-JSONSTR: iperf3 called strdup(NULL) on a title / congestion that was not a string.
- CVE-2026-138295, net-snmp (upstream e96e212): the VACM table parsers took a length from the request and never held
  it against the OID's own length.

WHAT IT DOES. Pins each change in the source the build compiles, and runs on the host what can be cut out and built:
rls_key() with its allocation measured, the lease escaper with a guard area after its buffer, the appGet key filter,
the MAC shape test, and view_parse_oid().
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router)."""
import os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "shared", "reaper_leases.c")) or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    skip("no router tree with shared/reaper_leases.c and httpd/web.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def rd(*p):
    f = os.path.join(SRC, *p)
    return open(f, encoding="latin1").read() if os.path.isfile(f) else ""
def norm(s):
    return re.sub(r"\s+", " ", s)
def cut(text, start, end="\n}\n"):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b + len(end)] if 0 <= a < b else ""

# ------------------------------------------------------------------------------------------------ the pins
leases = rd("shared", "reaper_leases.c")
rk = cut(leases, "static char *rls_key(const char *name, const char *buf, size_t len)\n{")
check("REAPER-LEASES-KEYLEN: rls_key() allocates the length + 2 (a newline for a last line without one, and the NUL)",
      "char *k = malloc(len + 2), *o = k;" in rk and "malloc(len + 1)" not in rk, rk[:300])

rfl = rd("rflogd", "rflogd.c")
check("REAPER-RFLOG-TSSHIFT: both halves of the time stamp are shifted as unsigned",
      "pk->ts_sec = (long long)(((unsigned long long)g32(d) << 32) | g32(d + 4));" in rfl
      and "pk->ts_usec = (long long)(((unsigned long long)g32(d + 8) << 32) | g32(d + 12));" in rfl
      and "((long long)g32(d) << 32)" not in rfl)
check("REAPER-RFLOG-INCOMPLETE: the byte count of an incomplete header chain cannot wrap",
      'ap(o, "INCOMPLETE [%zu bytes] ", at < n ? n - at : (size_t)0);' in rfl
      and 'ap(o, "INCOMPLETE [%zu bytes] ", n - at);' not in rfl)

rdm = rd("rdnsmapd", "rdnsmapd.c")
check("REAPER-RDNSMAP-QNAME: the question name is read inside the DNS message and its end moved back to the frame",
      "off = rdm_readname(q, n - dns, 12, qn); if (off < 0) return; off += dns; if (off + 4 > n) return; off += 4;" in norm(rdm)
      and "rdm_readname(p, n, dns + 12, qn)" not in rdm)
check("REAPER-RDNSMAP-QNAME: q is the start of the DNS message (p + dns)", "q = p + dns;" in rdm)

pbr = rd("rc", "reaper_pbr.c")
check("REAPER-PBR-MACSHAPE: a MAC selector must pass the shape test as well as the character test",
      'if (!ppbr_ok(selval, "0123456789abcdefABCDEF:", 17) || !ppbr_mac_shape(selval)) return 0;' in pbr)

web = rd("httpd", "web.c")
call = cut(web, "static void\napp_call(char *func, FILE *stream, int first_row)\n{")
check("REAPER-APPGET-ARGKEY: app_call() prints the filtered key, never the raw argument, in the '<hook>-<arg>' form",
      "reaper_appget_key(akey, sizeof(akey), argv[0]);" in call and 'websWrite(stream,"\\"%s-%s\\":", func, akey);' in call
      and 'websWrite(stream,"\\"%s-%s\\":", func, argv[0]);' not in call, call[:200])

da = rd("httpd", "data_arrays.c")
esc_fn = cut(da, "static void lease_js_escape(char *out, size_t olen, const char *in)\n{")
check("REAPER-LEASE-LSEP: the lease escaper writes U+2028 / U+2029 as escapes and keeps room for six bytes",
      "o + 6 < olen" in esc_fn and '"\\\\u2028" : "\\\\u2029", 6);' in esc_fn, esc_fn[:300])

usb = rd("www", "Reaper_USB.asp")
check("REAPER-USB-DATAPORT: no USB disk button carries the port in an onclick string any more",
      not re.search(r"onclick=\"dk[A-Za-z]+\(", usb) and usb.count('data-port="\' + esc(port) + \'"') == 5)
check("REAPER-USB-DATAPORT: one listener on the disk box, added once, reads the action and the port back",
      "if(!box._dkWired){" in usb and "closest('button[data-dk]')" in usb
      and all(s in usb for s in ("if(act === 'scan') dkScan(port);", "else if(act === 'fmtrow') dkFmtRow(port);",
                                  "else if(act === 'eject') dkEject(port);", "else if(act === 'format') dkFormat(port);")))
check("REAPER-USB-DATAPORT: each of the four actions is still named by a button",
      all(('data-dk="%s"' % a) in usb for a in ("scan", "fmtrow", "eject", "format")))

wfs = rd("www", "Reaper_WiFiSetup.asp")
check("REAPER-WFS-MD5: the factory password is no longer printed into the Wi-Fi setup page",
      'nvram_default_get("http_passwd")' not in wfs)
check("REAPER-WFS-MD5: the page compares the new password's MD5 with the one httpd gives",
      "var DEFAULT_PW_MD5 = '<% reaper_default_pw_md5(); %>';" in wfs
      and "if(DEFAULT_PW_MD5 && hexMD5(document.form.http_passwd_x.value).toLowerCase() == DEFAULT_PW_MD5){" in wfs)
i_md5 = wfs.find('<script type="text/javascript" src="/md5.js"></script>')
i_body = wfs.find("<script>\nString.prototype.repeat")	# the page's own script (the first <script> is the colour-blind line)
check("REAPER-WFS-MD5: md5.js is loaded, before the page's own script (hexMD5 for the check and for httpApi.chpass)",
      0 < i_md5 < i_body, (i_md5, i_body))
check("REAPER-WFS-MD5: md5.js is in the source tree and still defines hexMD5()",
      "function hexMD5 (str)" in rd("www", "md5.js"))
check("REAPER-WFS-MD5: httpd still has the hook the page calls", "{ \"reaper_default_pw_md5\", ej_reaper_default_pw_md5}," in web)

plg = rd("www", "sysdep", "FUNCTION", "QIS_V3", "mobile", "js", "plugins.js")
check("REAPER-QIS-SSIDDECODE: the wizard's AP list decodes an SSID inside try / catch",
      "this.ssid = htmlEnDeCode.htmlEncode((function(s){ try{ return decodeURIComponent(s); }catch(e){ return String(s); } })(_profile[1]));" in plg
      and "htmlEncode(decodeURIComponent(_profile[1]))" not in plg)

ip = rd("iperf3", "src", "iperf_api.c")
check("REAPER-IPERF-JSONSTR: iperf3 copies title and congestion only when they are strings",
      'if ((j_p = cJSON_GetObjectItem(j, "title")) != NULL && j_p->valuestring != NULL)' in ip
      and 'if ((j_p = cJSON_GetObjectItem(j, "congestion")) != NULL && j_p->valuestring != NULL)' in ip)

vacm = rd("net-snmp-5.9.4", "agent", "mibgroup", "mibII", "vacm_vars.c")
vpo = cut(vacm, "int\nview_parse_oid(oid * oidIndex, size_t oidLen,")
check("CVE-2026-138295 (e96e212): view_parse_oid() refuses a view-name length at or past the OID's length",
      "size_t          viewNameL, subtreeL, i;" in vpo and "if (viewNameL >= oidLen) {" in vpo
      and "if (subtreeL < 0) {" not in vpo, vpo[:400])
check("CVE-2026-138295 (e96e212): access_parse_oid() and sec2group_parse_oid() hold their lengths to the OID too",
      "if (oidLen < 4 || !oidIndex) {" in vacm and "if (groupNameL >= oidLen || oidLen - groupNameL < 4) {" in vacm
      and "if (oidLen - groupNameL - 4 != contextPrefixL) {" in vacm and "if (oidLen < 2 || !oidIndex) {" in vacm
      and "if (oidLen != nameL + 2) {" in vacm)
mk = rd("Makefile")
check("CVE-2026-138295: net-snmp-5.9.4 is the folder the build compiles", "obj-$(RTCONFIG_SNMPD) += net-snmp-5.9.4" in mk)

# ------------------------------------------------------------------------------------------------ host runs
RLS_MAIN = r'''
/* argv[1]: the file name the key is for; argv[2]: the content, with \n written as | */
int main(int argc, char **argv)
{
	char buf[512], *k;
	size_t i, n;
	if (argc < 3) return 2;
	n = strlen(argv[2]);
	if (n >= sizeof(buf)) return 2;
	for (i = 0; i < n; i++) buf[i] = argv[2][i] == '|' ? '\n' : argv[2][i];
	k = rls_key(argv[1], buf, n);
	if (!k) { printf("NULL\n"); return 0; }
	printf("%s %zu %zu\n", strlen(k) + 1 <= last_alloc ? "FITS" : "OVER", strlen(k) + 1, last_alloc);
	return 0;
}
'''
RLS_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#define RLS_NAMES "names"
static size_t last_alloc;
static void *t_malloc(size_t n) { last_alloc = n; return calloc(1, n + 64); }
#define malloc t_malloc
'''
LSEP_MAIN = r'''
int main(void)
{
	const char *in = "a\xE2\x80\xA8" "b\xE2\x80\xA9" "c<'\"\\\x01" "d";
	char big[256], small[16];
	int i, ok = 1;
	lease_js_escape(big, sizeof(big), in);
	printf("[%s]\n", big);
	/* a buffer just large enough for one escape, a guard area after it */
	for (i = 7; i < 16; i++) {
		memset(small, 'Z', sizeof(small));
		lease_js_escape(small, (size_t)i, "\xE2\x80\xA8\xE2\x80\xA8");
		if (memchr(small, 0, (size_t)i) == NULL) ok = 0;
		{ int j; for (j = i; j < 16; j++) if (small[j] != 'Z') ok = 0; }
	}
	printf("%s\n", ok ? "GUARD-OK" : "GUARD-BROKEN");
	return 0;
}
'''
KEY_MAIN = r'''
int main(int argc, char **argv)
{
	char k[256];
	int i;
	for (i = 1; i < argc; i++) { reaper_appget_key(k, sizeof(k), argv[i]); printf("[%s]\n", k); }
	return 0;
}
'''
MAC_MAIN = r'''
int main(int argc, char **argv)
{
	int i;
	for (i = 1; i < argc; i++) printf("%d", ppbr_mac_shape(argv[i]));
	printf("\n");
	return 0;
}
'''
VPO_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned long oid;
#define SNMP_ERR_NOCREATION 11
#define SNMP_ERR_INCONSISTENTNAME 18
#define SNMP_ERR_RESOURCEUNAVAILABLE 13
'''
VPO_MAIN = r'''
static void t(const char *name, oid *o, size_t n)
{
	unsigned char *vn = NULL; oid *st = NULL; size_t vl = 0, sl = 0;
	int r = view_parse_oid(o, n, &vn, &vl, &st, &sl);
	printf("%s=%d", name, r);
	if (r == 0) printf(":%s/%zu/%zu", vn, vl, sl);
	printf("\n");
	if (r == 0) { free(vn); free(st); }	/* on a refusal after its mallocs the function has freed both itself */
}
int main(void)
{
	oid good[] = {3, 'a', 'b', 'c', 1, 3, 6};
	oid at_len[] = {7, 'a', 'b', 'c', 1, 3, 6};
	oid past[] = {4294967295UL, 'a', 'b'};
	oid huge[] = {(oid)-1, 'a'};
	oid byte[] = {2, 'a', 300, 1};
	t("good", good, 7);
	t("at_len", at_len, 7);
	t("past", past, 3);
	t("huge", huge, 2);
	t("byte", byte, 4);
	t("empty", good, 0);
	return 0;
}
'''
if not CC:
    print("note: no C compiler on the host - the host runs are skipped")
else:
    with tempfile.TemporaryDirectory() as td:
        def build(name, code):
            c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
            open(c, "w", encoding="latin1", newline="\n").write(code)
            r = subprocess.run([CC, "-O1", "-w", "-o", exe, c], capture_output=True, timeout=120)
            return (exe, "") if r.returncode == 0 else (None, r.stderr.decode("latin1")[-900:])
        def run(cmd):
            r = subprocess.run(cmd, capture_output=True, timeout=30)
            return r.stdout.decode("latin1").strip() if r.returncode == 0 else "exit %d" % r.returncode

        exe, err = build("rls", RLS_PRE + rk + RLS_MAIN) if rk else (None, "rls_key() not found")
        check("rls_key() can be cut out and builds", bool(exe), err)
        if exe:
            got = [run([exe, "names", "x"]), run([exe, "names", "host\tname"]), run([exe, "dnsmasq.leases", "1700000000 aa:bb:cc:dd:ee:ff"]),
                   run([exe, "dnsmasq.leases", "1700000000 x|1700000001 y|"]), run([exe, "names", "duid"])]
            check("REAPER-LEASES-KEYLEN run: every key fits its block - last lines with and without a newline, both files",
                  all(g.startswith("FITS ") for g in got), got)
            check("REAPER-LEASES-KEYLEN run: the case of the review (one name line, no tab, no newline) needs len + 2",
                  got[0] == "FITS 3 3", got[0])

        BS = chr(92)   # the expected text is built here: an escape typed into this file can come out as the real character
        LSEP_WANT = "[a" + BS + "u2028b" + BS + "u2029c" + BS + "x3c" + BS + "'" + BS + '"' + BS + BS + "d]"
        exe, err = build("lsep", "#include <stdio.h>\n#include <string.h>\n" + esc_fn + LSEP_MAIN) if esc_fn else (None, "lease_js_escape() not found")
        check("lease_js_escape() can be cut out and builds", bool(exe), err)
        if exe:
            out = run([exe]).splitlines()
            check("REAPER-LEASE-LSEP run: U+2028 / U+2029 come out as escapes; '<', quotes and backslash as before; "
                  "control bytes dropped", bool(out) and out[0] == LSEP_WANT, out)
            check("REAPER-LEASE-LSEP run: never a byte past the buffer, always a NUL inside it", out[-1:] == ["GUARD-OK"], out)

        key = cut(web, "static void reaper_appget_key(char *out, size_t olen, const char *in)\n{")
        exe, err = build("akey", "#include <stdio.h>\n#include <string.h>\n" + key + KEY_MAIN) if key else (None, "reaper_appget_key() not found")
        check("reaper_appget_key() can be cut out and builds", bool(exe), err)
        if exe:
            longarg = "x" * 300
            got = run([exe, "wl0_ssid", "wl0.1_closed", "get_wl_channel_list_2g", "a,b c:d/e=f+g@h%i-j",
                       '<img src=x onerror=alert(1)>', 'a"b\\c&d\'e', "\x7f\x01", longarg]).splitlines()
            check("REAPER-APPGET-ARGKEY run: the arguments pages send keep their key byte for byte",
                  got[:4] == ["[wl0_ssid]", "[wl0.1_closed]", "[get_wl_channel_list_2g]", "[a,b c:d/e=f+g@h%i-j]"], got[:4])
            check("REAPER-APPGET-ARGKEY run: markup, quotes, backslash, ampersand and control bytes become '_'",
                  got[4:7] == ["[_img src=x onerror=alert(1)_]", "[a_b_c_d_e]", "[__]"], got[4:7])
            check("REAPER-APPGET-ARGKEY run: a long argument is cut to the buffer, NUL-terminated", got[7:] == ["[" + "x" * 255 + "]"], got[7:])

        shape = cut(pbr, "static int ppbr_mac_shape(const char *s)\n{")
        exe, err = build("mac", "#include <stdio.h>\n#include <string.h>\n#include <ctype.h>\n" + shape + MAC_MAIN) if shape else (None, "ppbr_mac_shape() not found")
        check("ppbr_mac_shape() can be cut out and builds", bool(exe), err)
        if exe:
            CASES = [("aa:bb:cc:dd:ee:ff", "1"), ("AA:BB:CC:DD:EE:FF", "1"), ("00:00:5e:00:53:0a", "1"), ("::::", "0"),
                     (":::::::::::::::::", "0"), ("aabbccddeeff00000", "0"), ("aa:bb:cc:dd:ee:f", "0"), ("aa:bb:cc:dd:ee:fff", "0"),
                     ("aa-bb-cc-dd-ee-ff", "0"), ("aa:bb:cc:dd:eeff:", "0"), ("ga:bb:cc:dd:ee:ff", "0"), ("", "0")]
            out = run([exe] + [c[0] for c in CASES])
            check("REAPER-PBR-MACSHAPE run: six hex pairs joined by ':' pass, any other shape is refused",
                  out == "".join(c[1] for c in CASES), dict(zip([c[0] for c in CASES], out)))

        exe, err = build("vpo", VPO_PRE + vpo + VPO_MAIN) if vpo else (None, "view_parse_oid() not found")
        check("view_parse_oid() can be cut out and builds", bool(exe), err)
        if exe:
            out = run([exe]).splitlines()
            check("CVE-2026-138295 run: a good entry parses; a name length at, past or far past the OID's is refused; "
                  "a sub-identifier above 255 in the name and an empty OID too",
                  out == ["good=0:abc/3/3", "at_len=18", "past=18", "huge=18", "byte=18", "empty=18"], out)

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
