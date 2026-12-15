#!/usr/bin/env python3
"""The stock settings doors of the web server (review 2026-12-10: A-1, A-2, A-3, A-9 and the rows found with them).

WHY.
  A-3  An upload half told its reply half "file taken / refused" through fcntl(F_SETOWN / F_GETOWN) on the
       connection's descriptor. Over HTTPS the stream has no descriptor, the store failed, and the reply half took
       every request - a GET, a refused file, a body that was cut off - as an accepted upload. (REAPER-UPLOAD-STATUS)
  A-9  Two upload loops never ended when the body was shorter than its announced length. (REAPER-UPLOAD-EOF)
  A-1  upload.cgi, the stock settings restore, ran on a signed-in session alone: no token, no admin password. It is
       served only on a router that is not set up: x_Setting 0 and the factory-default password. (REAPER-STOCKRESTORE-GATE)
  A-2  "**.CFG" handed out the whole settings store on a session alone. Its row is gone, and with it the rows that
       did the same or the reverse through closed code: save_all_profile.cgi, backup_cfg_cntrl.cgi,
       upload_cfg_cntrl.cgi, upload_config_sync.cgi, upload_blacklist_config.cgi, start_config_sync.cgi. (REAPER-STOCKDOORS)

WHAT IT DOES. Cuts do_upload_post() / do_upload_cgi() and do_upload_server_ovpn_cert_post() out of httpd/web.c, builds
them on the host with stubs and drives them twice: over a stream with a descriptor (plain HTTP) and over a cookie
stream without one (how HTTPS reaches them). Then the static checks on the handler table.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc)."""
import os, re, shutil, struct, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
WC = os.path.join(SRC, "httpd", "web.c") if SRC else ""
HC = os.path.join(SRC, "httpd", "httpd.c") if SRC else ""
if not WC or not os.path.isfile(WC) or not os.path.isfile(HC):
    skip("no router tree with httpd/web.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("cc") or shutil.which("gcc")
if not CC:
    skip("no C compiler on the host")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

web = open(WC, encoding="latin1").read()
hc = open(HC, encoding="latin1").read()

def cut_func(head):
    a = web.find("static void\n" + head)
    if a < 0:
        return ""
    return web[a:web.find("\n}\n", a) + 3]

# ------------------------------------------------------------------------------------------------ static
def table_rows():
    m = re.search(r"struct mime_handler mime_handlers\[\] =\s*\{(.*?)\n\};", web, re.S)
    txt = re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', lambda x: x.group(0) if x.group(0).startswith('"') else " ",
                 m.group(1), flags=re.S) if m else ""
    return re.findall(r'^\s*\{\s*"([^"]+)"\s*,', txt, re.M)
rows = table_rows()
check("web.c: mime_handlers[] found", len(rows) > 200, len(rows))
GONE = ["**.CFG", "save_all_profile.cgi*", "backup_cfg_cntrl.cgi*", "upload_cfg_cntrl.cgi*", "upload_config_sync.cgi*",
        "upload_blacklist_config.cgi*", "start_config_sync.cgi*"]
left = [g for g in GONE if g in rows]
check("the seven stock settings doors have no row left in mime_handlers[]", not left, left)
check("no handler row names sys_download's stock caller (prf_file / do_prf_file are gone)",
      not re.search(r"^(do_)?prf_file\(", web, re.M) and "do_prf_file, do_auth" not in web)
check("the only callers of the nvram tool's save are the password-guarded exports (rbk_make_cfg)",
      len(re.findall(r"\bsys_download(?:_ap|_fb|_rp_2g|_rp_5g|_rp_5g2)?\s*\(\s*[^f]", web)) == 1 and
      "static int rbk_make_cfg(const char *path)\n{" in web and web.count("\tsys_download((char *)path);") == 1,
      re.findall(r"\bsys_download\w*\s*\([^)]*\)", web))
check("the archive unpacker of the closed web library has no caller left in httpd (upload_jffs_profile, gen_jffs_backup_profile)",
      not re.search(r"\b(upload_jffs_profile|gen_jffs_backup_profile)\s*\(", web))
check("upload.cgi keeps its row (the kept set-up wizard posts it) and carries the gate tag",
      "upload.cgi*" in rows and web.count("REAPER-STOCKRESTORE-GATE") >= 3)
tm = re.search(r"reaper_removed_addr\[\] = \{(.*?)\n\};", hc, re.S)
tab = ["".join(p) for p in re.findall(r'\{ "([^"]*)", "([^"]*)" \}', re.sub(r"/\*.*?\*/", "", tm.group(1), flags=re.S))] if tm else []
check("the removed-address log knows the seven names (while that safety net exists)",
      not tm or all(g in tab for g in GONE), [g for g in GONE if g not in tab])
# REAPER-STOCKDOORS2: six more stock addresses that no shipped page or program asks for and that acted or handed
# something out on a session alone (the last of them printed the IPsec server profile with its pre-shared key)
GONE2 = {"uploadIconFile.tar": "do_uploadIconFile_file", "modemlog.txt*": "do_modemlog_cgi", "change_lang.cgi*": "do_lang_cgi",
         "change_location.cgi*": "do_change_location_cgi", "get_ipsec_profile.cgi*": "do_get_ipsec_profile_cgi",
         "clean_offline_clientlist.cgi": "do_clean_offline_clientlist_cgi"}
left = [g for g in GONE2 if g in rows]
check("the six further stock addresses have no row left in mime_handlers[]", not left, left)
left = [f for f in list(GONE2.values()) + ["do_lang_post"] if re.search(r"^%s\(" % f, web, re.M)]
check("their handler functions are gone with the rows", not left, left)
check("the removed-address log knows the six names too", not tm or all(g in tab for g in GONE2), [g for g in GONE2 if g not in tab])
check("no row is left that names a function this change removed",
      not [f for f in GONE2.values() if re.search(r",\s*%s\s*," % f, web)])

# ------------------------------------------------------------------------------------------------ cut and build
a = web.find("/* REAPER-UPLOAD-STATUS (review 2026-12-10 A-3)")
b = web.find("static void\ndo_upload_post(char *url, FILE *stream, int len, char *boundary)\n{")
status = web[a:b] if 0 <= a < b else ""
check("the status of an upload half is a variable (REAPER-UPLOAD-STATUS), not a descriptor flag",
      bool(status) and "static int reaper_up_status = EINVAL;" in status)
up_post = cut_func("do_upload_post(char *url, FILE *stream, int len, char *boundary)\n{")
up_cgi = cut_func("do_upload_cgi(char *url, FILE *stream)\n{")
ov_post = cut_func("do_upload_server_ovpn_cert_post(char *url, FILE *stream, int len, char *boundary)\n{")
check("the three functions can be cut out of web.c", bool(up_post and up_cgi and ov_post))
for name, fn in (("do_upload_cgi", "do_upload_cgi(char *url, FILE *stream)\n{"), ("do_vpnupload_cgi", "do_vpnupload_cgi(char *url, FILE *stream)\n{"),
                 ("do_upload_wgc_config_cgi", "do_upload_wgc_config_cgi(char *url, FILE *stream)\n{")):
    body = cut_func(fn)
    check("%s reads the status from the variable (no F_GETOWN)" % name, bool(body) and "F_GETOWN" not in body and "reaper_up_take()" in body)

PRE = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/stat.h>
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#define PROFILE_HEADER "HDR1"
#define PROFILE_HEADER_NEW "HDR2"
#define RTCONFIG_HTTPS 1
#define cprintf(...) do { } while (0)
#define _dprintf(...) do { } while (0)
#define OPENVPN_UPLOAD_FLODER "."
static int do_ssl, ssl_stream_fd = -1, t_xset, t_defpw;
static long uptime(void) { return 100; }
static const char *rbk_peer(void) { return "192.0.2.9"; }
static void logmessage(const char *t, const char *f, ...) { (void)t; (void)f; printf("LOG\n"); }
static int nvram_get_int(const char *k) { return strcmp(k, "x_Setting") ? 0 : t_xset; }
static int is_passwd_default(void) { return t_defpw; }
static int nvram_set(const char *k, const char *v) { printf("NVRAM %s=%s\n", k, v); return 0; }
static int check_if_dir_exist(const char *d) { (void)d; return 1; }
static int do_upload_config(void) { printf("CONFIG\n"); return 0; }
static void websApply(FILE *s, const char *page) { (void)s; printf("PAGE %s\n", page); }
static int waitfor(int fd, int sec)
{
	fd_set r; struct timeval tv = { sec, 0 };
	if (fd < 0) return 1;
	FD_ZERO(&r); FD_SET(fd, &r);
	return select(fd + 1, &r, NULL, NULL, &tv);
}
'''
MAIN = r'''
static ssize_t ck_read(void *c, char *b, size_t n) { return read(*(int *)c, b, n); }
static ssize_t ck_write(void *c, const char *b, size_t n) { (void)c; (void)b; return n; }
static int ck_close(void *c) { (void)c; return 0; }
/* argv: plain|cookie  upload|ovpn  <body file>  <announced length>  <x_Setting>  <default password 0|1>  <stage path> */
int main(int argc, char **argv)
{
	static cookie_io_functions_t io = { ck_read, ck_write, NULL, ck_close };
	static char body[70000];
	int sv[2], n, len = atoi(argv[4]);
	FILE *in = fopen(argv[3], "rb"), *stream;

	(void)argc;
	t_xset = atoi(argv[5]); t_defpw = atoi(argv[6]);
	(void)argv[7];
	n = in ? (int)fread(body, 1, sizeof(body), in) : 0;
	if (socketpair(AF_UNIX, SOCK_STREAM, 0, sv)) return 2;
	if (n && write(sv[1], body, n) != n) return 2;
	shutdown(sv[1], SHUT_WR);			/* the client has sent what it is going to send */
	if (!strcmp(argv[1], "cookie")) {		/* HTTPS: a cookie stream (mssl.c), the socket beside it */
		do_ssl = 1; ssl_stream_fd = sv[0];
		stream = fopencookie(&sv[0], "r+", io);
	} else
		stream = fdopen(sv[0], "r+");
	if (!strcmp(argv[2], "ovpn")) {
		do_upload_server_ovpn_cert_post("upload_server_ovpn_cert.cgi", stream, len, "B");
		printf("RETURNED\n");
	} else {
		do_upload_post("upload.cgi", stream, len, "B");
		do_upload_cgi("upload.cgi", stream);
	}
	return 0;
}
'''

def part(data, name="file"):
    return b'--B\r\nContent-Disposition: form-data; name="' + name.encode() + b'"; filename="x"\r\n\r\n' + data + b'\r\n--B--\r\n'

GOOD = b"HDR1" + struct.pack("<I", 64) + b"k=v\0" * 14
CASES = {  # name: (body sent, announced length or None = len(body))
    "get": (b"", 0),
    "badhdr": (part(b"XXXX" + b"A" * 60), None),
    "short": (part(GOOD)[:60], 400),
    "good": (part(GOOD), None),
    # A-9: the part the handler looks for, its blank line, ten bytes of a body announced as far longer, then the end
    "ovshort": (part(b"C" * 300, "import_cert_file")[:len(part(b"", "import_cert_file")) - len(b"\r\n--B--\r\n") + 10], 5000),
}

if up_post and up_cgi and ov_post:
    with tempfile.TemporaryDirectory() as td:
        stage = os.path.join(td, "settings_u.prf")
        ovf = os.path.join(td, "ovpn.bin")
        src = (PRE + status + up_post.replace('"/tmp/settings_u.prf"', '"%s"' % stage) + up_cgi +
               ov_post.replace("OPENVPN_UPLOAD_FILE", '"%s"' % ovf) + MAIN)
        c = os.path.join(td, "doors.c"); exe = os.path.join(td, "doors")
        open(c, "w", encoding="latin1").write(src)
        r = subprocess.run([CC, "-O1", "-w", "-o", exe, c], capture_output=True, text=True)
        check("the cut functions build on the host", r.returncode == 0, r.stderr[-900:])

        def run(mode, what, case, xset=0, defpw=1, timeout=6):
            body, ann = CASES[case]
            bf = os.path.join(td, "body.bin"); open(bf, "wb").write(body)
            if os.path.exists(stage):
                os.remove(stage)
            try:
                o = subprocess.run([exe, mode, what, bf, str(len(body) if ann is None else ann), str(xset), str(defpw),
                                    stage if what == "upload" else os.path.join(td, "ovpn.bin")],
                                   capture_output=True, text=True, timeout=timeout).stdout
            except subprocess.TimeoutExpired:
                o = "TIMEOUT"
            return o

        if r.returncode == 0:
            for mode, label in (("plain", "plain HTTP"), ("cookie", "HTTPS (a stream without a descriptor)")):
                for case, what in (("get", "a GET"), ("badhdr", "a file with a wrong header"), ("short", "a body cut off before its length")):
                    o = run(mode, "upload", case)
                    check("upload.cgi over %s: %s is refused - no restore, the error page" % (label, what),
                          "CONFIG" not in o and "PAGE UploadError.asp" in o, o)
                o = run(mode, "upload", "good")
                check("upload.cgi over %s, router not set up: a sound settings file is taken (the wizard's case)" % label,
                      "CONFIG" in o and "PAGE Uploading.asp" in o, o)
                for xs, dp, why in ((1, 1, "x_Setting is 1"), (0, 0, "the admin password is no longer the default"), (1, 0, "the router is set up")):
                    o = run(mode, "upload", "good", xs, dp)
                    check("upload.cgi over %s, %s: a sound settings file is REFUSED and nothing is staged" % (label, why),
                          "CONFIG" not in o and "PAGE UploadError.asp" in o and not os.path.exists(stage), o)
                o = run(mode, "ovpn", "ovshort", timeout=5)
                check("upload_server_ovpn_cert.cgi over %s: a body shorter than its length ends the loop (5 s limit)" % label,
                      "RETURNED" in o and "NVRAM upload_server_ovpn_cert_temp=0" in o and "TIMEOUT" not in o, o[-200:])

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
