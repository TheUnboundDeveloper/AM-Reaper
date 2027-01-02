#!/usr/bin/env python3
"""Fixes for the medium findings of the check of 2026-12-20 (v4.2.0). One section per finding; sections are added as
the fixes are built.
(F-5 / F-6 are gates of this repository: their section needs no router tree beyond the argument that selects it.)

A-2  REAPER-SESSION-LAYOUT (httpd/httpd.c). reaper_session_valid() walks the web server's session list. Its record
     has two forms: GT-BE19000, BQ16 and BQ16 Pro are built from an older ASUS release with a shorter address field.
     Read with the wrong form, the walk left the record - before any login. The reader has a record type per build.
     WHAT IT DOES. (1) source checks; (2) builds the reader, text unchanged, as ARM32 for both forms and runs it
     under qemu against records that end at a no-access page, so any read past a record faults - and as a control
     builds the WRONG pairing, which must fault.

Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
Parts that need the ARM compiler or qemu-arm-static are left out with a note when those are absent (the public build
has neither)."""
import glob, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
HC = os.path.join(SRC, "httpd", "httpd.c") if SRC else ""
if not HC or not os.path.isfile(HC):
    skip("no router tree with httpd/httpd.c (argv[1] or REAPER_ROUTER_SRC)")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:700] if detail else ""))
def note(msg):
    print("note: " + msg)

TC = os.environ.get("REAPER_ARM_CC", "")
if not TC:
    c = glob.glob("/opt/toolchains/crosstools-arm-gcc-*/usr/bin/arm-buildroot-linux-gnueabi-gcc")
    TC = c[0] if c else ""
QEMU = shutil.which("qemu-arm-static")

src = open(HC, encoding="latin1").read()
hdr = open(os.path.join(SRC, "httpd", "httpd.h"), encoding="latin1").read()

# ====================================================================== A-2
print("-- A-2 session record layout")
a = src.find("/* REAPER-SESSION-LAYOUT")
b = src.find("static int reaper_session_valid(const char *cookies, const char *peer)")
e = src.find("/* REAPER-STALL-SESSION: end */")
check("A-2 the layout block sits right above the reader", 0 < a < b < e)
blk = src[a:e] if 0 < a < e else ""
check("A-2 a legacy-blob build has its own record: 16-byte address field, 1,180 bytes, next at 1,176",
      "#ifdef RTCONFIG_REAPER_LEGACY_BLOBS" in blk and "char ipaddr[16];" in blk
      and re.search(r"#define REAPER_SESS_SIZE\s+1180\n#define REAPER_SESS_NEXT\s+1176", blk) is not None)
check("A-2 the other builds read httpd.h's record: 1,228 bytes, next at 1,224",
      "typedef asus_token_t reaper_sess_t;" in blk
      and re.search(r"#define REAPER_SESS_SIZE\s+1228\n#define REAPER_SESS_NEXT\s+1224", blk) is not None)
check("A-2 size and offset are pinned at compile time for the target",
      "_Static_assert(sizeof(reaper_sess_t) == REAPER_SESS_SIZE && offsetof(reaper_sess_t, next) == REAPER_SESS_NEXT" in blk)
check("A-2 the walk uses the build's record type, never asus_token_t",
      "const reaper_sess_t *t;" in blk and "for (t = (const reaper_sess_t *)head, steps = 0; t && steps < 256; t = t->next, steps++)" in blk
      and "\tasus_token_t *t;" not in blk)
check("A-2 nothing else in the web server walks the session list",
      len(re.findall(r"extern\s+asus_token_t\s*\*\s*head\s*;", src)) == 1)

HARNESS_TAIL = r'''
#include <sys/mman.h>
#include <unistd.h>
#include <signal.h>
/* a record in the form of THIS run (L_SIZE, L_NEXT from the command line), ending at
 * a page with no access: a read past the record faults */
static char *rec(const char *token, const char *ip)
{
	long pg = sysconf(_SC_PAGESIZE);
	char *m = mmap(NULL, 2 * pg, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0), *e;
	if (m == MAP_FAILED) _exit(9);
	mprotect(m + pg, pg, PROT_NONE);
	e = m + pg - L_SIZE;
	memset(e, 0, L_SIZE);
	strcpy(e, "Mozilla/5.0 (X11; Linux) a browser");
	strncpy(e + 1024, token, 32);
	strncpy(e + 1057, ip, 15);
	return e;
}
static void segv(int s) { (void)s; if (write(1, "FAULT\n", 6)) {} _exit(3); }
int main(int argc, char **argv)
{
	char *a, *b; int mode = argc > 1 ? atoi(argv[1]) : 0;
	signal(SIGSEGV, segv); signal(SIGBUS, segv);
	a = rec("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "192.0.2.10");
	b = rec("BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB", "192.0.2.11");
	memcpy(a + L_NEXT, &b, sizeof(b));
	head = (asus_token_t *)a;
	if (mode == 0) printf("R %d\n", reaper_session_valid("asus_token=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "192.0.2.10"));
	if (mode == 1) printf("R %d\n", reaper_session_valid("x=1; asus_token=BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB", "192.0.2.11"));
	if (mode == 2) printf("R %d\n", reaper_session_valid("asus_token=zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz", "192.0.2.99"));
	if (mode == 3) printf("R %d\n", reaper_session_valid("asus_token=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA", "192.0.2.77"));
	return 0;
}
'''
if not (TC and QEMU and blk):
    note("A-2 behaviour run left out (needs the ARM compiler and qemu-arm-static)")
else:
    try:
        st = hdr[hdr.index("typedef struct asus_token_table asus_token_t;"):]
        st = st[:st.index("};") + 2]
    except ValueError:
        st = ""
    check("A-2 httpd.h still declares the session record", bool(st))
    tmp = tempfile.mkdtemp(prefix="rv1220_a2_")
    prog = ("#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n#include <time.h>\n" + st
            + "\nasus_token_t *head;\n" + blk + HARNESS_TAIL)
    open(os.path.join(tmp, "h.c"), "w", encoding="latin1").write(prog)
    def build(name, legacy_reader, lsize, lnext):
        out = os.path.join(tmp, name)
        cmd = [TC, "-static", "-O2", "-w", "-DL_SIZE=%d" % lsize, "-DL_NEXT=%d" % lnext, "-o", out, os.path.join(tmp, "h.c")]
        if legacy_reader: cmd.insert(1, "-DRTCONFIG_REAPER_LEGACY_BLOBS")
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        return out if r.returncode == 0 else None, r.stderr
    def run(exe, mode):
        r = subprocess.run([QEMU, exe, str(mode)], capture_output=True, text=True, timeout=30)
        return r.stdout.strip()
    for label, legacy, lsize, lnext in (("older form (GT-BE19000, BQ16, BQ16 Pro)", True, 1180, 1176),
                                         ("current form (the other five)", False, 1228, 1224)):
        exe, err = build("ok_%d" % lsize, legacy, lsize, lnext)
        check("A-2 %s: the reader builds for ARM32 (the layout pin holds)" % label, exe is not None, err)
        if exe:
            got = [run(exe, m) for m in range(4)]
            check("A-2 %s: first session's cookie is recognised, the second one too, a made-up cookie and a "
                  "cookie from another address are not - and nothing is read past a record" % label,
                  got == ["R 1", "R 1", "R 0", "R 0"], got)
    # control: the reader of the current form over records of the OLDER form is the defect; it must show
    exe, err = build("ctl", False, 1180, 1176)
    if exe:
        got = [run(exe, m) for m in (1, 2)]
        check("A-2 control: the wrong pairing reads past the record (so this test can see the defect)",
              all(g == "FAULT" for g in got), got)
    shutil.rmtree(tmp, ignore_errors=True)

# ====================================================================== D-1, M-1, E-1
print("-- D-1 no secret on a process command line; M-1 curl's call log; E-1 /etc/server.pem")
def rdsrc(*p):
    try: return open(os.path.join(SRC, *p), encoding="latin1").read()
    except OSError: return ""
bbc = rdsrc("busybox", "config_base")
check("D-1 the shell has echo, printf and test built in (they were programs: every use showed its arguments)",
      all(("CONFIG_ASH_BUILTIN_%s=y\n" % o) in bbc for o in ("ECHO", "PRINTF", "TEST")))
rn, wg = rdsrc("wallguard", "rnotify.sh"), rdsrc("wallguard", "wallguard.sh")
for nm, t in (("rnotify.sh", rn), ("wallguard.sh", wg)):
    check("D-1 %s writes a secret-bearing line through a function and a here-document (wl), and decodes the same way" % nm,
          "wl() {\n  cat <<WLEOF\n$1\nWLEOF\n}\n" in t and "<<PDEOF\n$1\nPDEOF\n" in t and "printf '%s' \"$1\" | awk 'function hv" not in t)
    # the key as an argument of that very command: from the command word to the next ; & | or )
    bad = [l for l in t.split("\n") if re.search(r"(^|[\s;&|(])(printf|echo|\[|test)\s[^;&|)]*\$\{?_k\b", l)
           and not l.lstrip().startswith("#")]
    check("D-1 %s: no printf / echo / [ takes the key variable as an argument" % nm, not bad, bad[:3])
check("D-1 rnotify.sh: the ntfy topic, the bot token, the mail password, the webhook address and its Authorization "
      "value each go through wl",
      all(x in rn for x in ('wl "url = \\"https://$_s/$_t\\""', 'wl "header = \\"Authorization: Bearer $_k\\""',
                            'wl "url = \\"https://api.telegram.org/bot$_k/sendMessage\\""',
                            'wl "user = \\"$(cq "$_u"):$(cq "$_k")\\""', 'wl "url = \\"$_s\\""',
                            'wl "header = \\"Authorization: $(cq "$_k")\\""',
                            'wl "url = \\"https://api.telegram.org/bot$_k/getUpdates?offset=-100\\""')))
check("D-1 wallguard.sh: an own source's key header goes through wl",
      'case "$_h" in ?*) wl "header = \\"$_h: $_k\\"" >> "$_cf" ;; esac' in wg)

FS = os.path.normpath(os.path.join(SRC, "..", "..", "src-rt-5.04behnd.4916", "targets", "96813GW", "fs"))
BB = os.path.join(FS, "bin", "busybox")
if not (QEMU and os.path.isfile(BB) and rn):
    note("D-1 run under the shipped shell left out (needs the staged filesystem and qemu-arm-static)")
else:
    # Every program the shell starts through PATH is a wrapper that writes its arguments down first: that list is
    # what /proc/<pid>/cmdline showed on a router. curl, nvram, cru and logger are stand-ins; nothing can reach a
    # network. The secrets are canary words.
    T = tempfile.mkdtemp(prefix="rv1220_d1_")
    for d in ("bb", "stub", "d", "j", "nv", "cap", "x"): os.mkdir(os.path.join(T, d))
    os.chmod(os.path.join(T, "d"), 0o700)
    for a in ("awk tr cut date ls wc head tail cat rm mv cp mkdir printf echo grep sed sleep kill test [ md5sum ln "
              "usleep flock sort sh").split():
        w = os.path.join(T, "bb", a)
        open(w, "w").write("#!/bin/bash\n{ printf '%%s' '%s'; for x in \"$@\"; do printf '\\t%%s' \"$x\"; done; printf '\\n'; } "
                           ">> \"$RN_CAP/exec.log\"\nexec %s -L %s %s '%s' \"$@\"\n" % (a, QEMU, FS, BB, a))
        os.chmod(w, 0o755)
    stubs = {
        "nvram": '#!/bin/bash\n[ "$1" = get ] && [ -f "$RN_NV/$2" ] && cat "$RN_NV/$2"\nexit 0\n',
        "cru": "#!/bin/bash\nexit 0\n", "logger": "#!/bin/bash\nexit 0\n",
        "curl": ('#!/bin/bash\nn=$(cat "$RN_CAP/n" 2>/dev/null); n=$((n + 1)); echo "$n" > "$RN_CAP/n"\n'
                 'printf \'%s\\n\' "$@" > "$RN_CAP/$n.argv"\ncfg=; out=; w=\n'
                 'while [ $# -gt 0 ]; do case "$1" in -K) cfg=$2; shift ;; -o) out=$2; shift ;; -w) w=$2; shift ;; '
                 '--max-time) shift ;; esac; shift; done\n'
                 '[ -n "$cfg" ] && [ -f "$cfg" ] && cp "$cfg" "$RN_CAP/$n.cfg"\n'
                 'if [ -n "$out" ] && [ "$out" != /dev/null ]; then if [ -f "$RN_CAP/next.reply" ]; then '
                 'cp "$RN_CAP/next.reply" "$out"; else : > "$out"; fi; fi\n[ -n "$w" ] && printf 200\nexit 0\n'),
    }
    for k, v in stubs.items():
        open(os.path.join(T, "stub", k), "w").write(v); os.chmod(os.path.join(T, "stub", k), 0o755)
    nv = {"rnotify_enable": "1", "sw_mode": "1", "rnotify_detail": "1", "ntp_ready": "1", "lan_hostname": "Router-1",
          "rnotify_ch": "ntfy:1:1,tg:1:1,mail:1:1,hook:1:1",
          "rnotify_ev": "review-change,login-lock,login-fail,login-new,fw-apply,watch-critical,setting-change,new-device,boot"}
    for k, v in nv.items(): open(os.path.join(T, "nv", k), "w").write(v)
    open(os.path.join(T, "j", "dest"), "w").write(
        "ntfy server=ntfy.example.org topic=CANARYtopic token=CANARYntfy\n"
        "tg token=123456%3ACANARYtg chat=-1001\n"
        "mail host=smtp.example.org port=465 sec=tls user=u%40example.org pass=CANARY%22mail%5Cpass from=r%40example.org to=a%40example.org\n"
        "hook url=https%3A%2F%2Fhook.example.org%2FCANARYhook fmt=json auth=Bearer%20CANARYauth\n")
    shutil.copy(os.path.join(SRC, "wallguard", "rnotify.sh"), os.path.join(T, "rnotify.sh"))
    def rnrun(args, now, up=None):
        env = {"PATH": os.path.join(T, "stub") + ":" + os.path.join(T, "bb"), "HOME": T, "RN_NV": os.path.join(T, "nv"),
               "RN_CAP": os.path.join(T, "cap"), "RNOTIFY_DIR": os.path.join(T, "d"), "RNOTIFY_JFFS": os.path.join(T, "j"),
               "RNOTIFY_NVRAM": os.path.join(T, "stub", "nvram"), "RNOTIFY_CURL": os.path.join(T, "stub", "curl"),
               "RNOTIFY_CRU": os.path.join(T, "stub", "cru"), "RNOTIFY_BLOCKS": os.path.join(T, "x", "blocks.sh"),
               "RNOTIFY_FWLOG": os.path.join(T, "x", "fwlog"), "RNOTIFY_SYSLOG": os.path.join(T, "x", "syslog"),
               "RNOTIFY_DCJ": os.path.join(T, "x", "dc"), "RNOTIFY_DCT": os.path.join(T, "x", "dct"), "RNOTIFY_NOW": str(now)}
        if up: env["RNOTIFY_UP"] = str(up)
        try:
            return subprocess.run([QEMU, "-L", FS, BB, "ash", os.path.join(T, "rnotify.sh")] + args, env=env,
                                  capture_output=True, text=True, timeout=240).returncode
        except subprocess.TimeoutExpired:
            return 124
    rnrun(["emit", "login-lock", "5 failed logins from 192.0.2.7"], 1700000000)
    rnrun(["run"], 1700000060, 5000)
    open(os.path.join(T, "cap", "next.reply"), "w").write(
        '{"ok":true,"result":[{"update_id":1,"message":{"message_id":1,"from":{"id":7,"first_name":"A"},'
        '"chat":{"id":4242,"first_name":"A","type":"private"},"date":1,"text":"123456"}}]}')
    rnrun(["tgpair", "123456"], 1700000120)
    os.remove(os.path.join(T, "cap", "next.reply"))
    for c in ("ntfy", "tg", "mail", "hook"): rnrun(["test", c], 1700000180)
    try: log = open(os.path.join(T, "cap", "exec.log"), encoding="latin1").read()
    except OSError: log = ""
    cfgs = "".join(open(f, encoding="latin1").read() for f in glob.glob(os.path.join(T, "cap", "*.cfg")))
    check("D-1 the sender ran under the shipped shell and handed curl its config files (send, pairing, four tests)",
          len(glob.glob(os.path.join(T, "cap", "*.cfg"))) >= 9 and log.count("\n") > 50, (len(cfgs), log.count("\n")))
    check("D-1 every secret still reaches curl, inside the config file",
          all(c in cfgs for c in ("CANARYtopic", "Bearer CANARYntfy", "bot123456:CANARYtg/", 'CANARY\\"mail\\\\pass',
                                  "hook.example.org/CANARYhook", "Authorization: Bearer CANARYauth")),
          [c for c in ("CANARYtopic", "Bearer CANARYntfy", "bot123456:CANARYtg/", 'CANARY\\"mail\\\\pass',
                       "hook.example.org/CANARYhook", "Authorization: Bearer CANARYauth") if c not in cfgs])
    hit = [l for l in log.split("\n") if "CANARY" in l]
    check("D-1 no program the shell started had a secret among its arguments (send, pairing, four tests)", not hit,
          [h[:160] for h in hit[:4]])
    shutil.rmtree(T, ignore_errors=True)

# ---- M-1
tm = rdsrc("curl", "src", "tool_main.c")
def live_text(t):
    """the text with every `#if 0` block (to its matching #endif, nesting followed) taken out"""
    out, skip = [], 0
    for l in t.split("\n"):
        s = l.strip()
        if skip:
            if re.match(r"#\s*if", s): skip += 1
            elif re.match(r"#\s*endif", s): skip -= 1
            continue
        if re.match(r"#\s*if\s+0\b", s):
            skip = 1; continue
        out.append(l)
    return "\n".join(out)
check("M-1 curl: every block that writes /jffs/curllst is switched off (nothing outside an `#if 0` names the file)",
      tm.count("REAPER-CURL-NOLOG") >= 2 and "#if 1//def ASUSWRT" not in tm and "curllst" in tm
      and "curllst" not in live_text(tm).replace("REAPER-CURL-NOLOG", "").replace("to /jffs/curllst (0644", ""))
ini = rdsrc("rc", "init.c")
check("M-1 rc removes what an earlier version left (/jffs/curllst and .1) at boot",
      'unlink("/jffs/curllst");\n\t\t\tunlink("/jffs/curllst.1");' in ini)
CURLBIN = os.path.join(FS, "usr", "sbin", "curl")
if os.path.isfile(CURLBIN):
    blob = open(CURLBIN, "rb").read()
    if b"/jffs/curllst" in blob:
        note("M-1 the STAGED curl still names /jffs/curllst - the staged filesystem is older than this source "
             "(the image marker in verify_markers.txt is what pins the built file)")
check("M-1 wallguard.sh asks curl for --proto-redir once per boot, not at every start",
      "REAPER-CURL-PROBE" in wg and "if [ -f /tmp/reaper/.curl_protoredir ] || curl --proto-redir =https --version" in wg)

# ---- E-1
mc, gc = rdsrc("shared", "misc.c"), rdsrc("httpd", "gencert.sh")
check("E-1 libshared no longer joins the key and the certificate into /etc/server.pem at boot",
      "REAPER-NO-CERTKEY" in mc and re.search(r"system\([^;\n]*LIGHTTPD_CERTKEY", mc) is None
      and re.search(r">\s*\"?\s*/etc/server\.pem", mc) is None)
check("E-1 gencert.sh no longer makes server.pem either (and removes one it finds)",
      "REAPER-NO-CERTKEY" in gc and re.search(r">\s*server\.pem", gc) is None and "rm -f server.pem" in gc)
sv = rdsrc("rc", "services.c")
check("E-1 nothing in rc reads /etc/server.pem (the portal server's TLS lines stay commented out)",
      not [l for l in sv.split("\n") if "server.pem" in l and not l.lstrip().startswith("//")
           and "check_if_file_exist" not in l and 'system("cat /etc/key.pem' not in l])

# ====================================================================== E-5
# envrams (the closed factory data server, port 5152, no authentication) is started by closed code at boot and
# cannot be kept from running; every local process reaches it over loopback. REAPER-ENVFENCE: /usr/sbin/envrams is
# a launcher that starts the unmodified program with a library in front of accept(): a connection opened by a local
# process is served only when that process is root (owner read from /proc/net/tcp).
print("-- E-5 the fence in front of the factory data server")
ef, el, mk = rdsrc("reaper_envfence", "envfence.c"), rdsrc("reaper_envfence", "envrams_launch.c"), rdsrc("Makefile")
check("E-5 the library stands in front of accept() and accept4(), and serves a local connection for root only",
      "REAPER-ENVFENCE" in ef and "int accept(int s, struct sockaddr *addr, socklen_t *alen)" in ef
      and "int accept4(int s, struct sockaddr *addr, socklen_t *alen, int flags)" in ef
      and re.search(r"#define REAPER_ENVFENCE_UID\s+0\b", ef) is not None and "if (uid == REAPER_ENVFENCE_UID)\n\t\treturn 1;" in ef)
check("E-5 it reads no setting and starts no program (it must not hold up closed code that waits for a factory value)",
      not re.search(r"\b(nvram_|system\(|popen\(|fork\(|exec[lv])", ef))
check("E-5 the launcher starts the real program from /usr/libexec/reaper with the library preloaded, and still "
      "starts it (with a System Log line) when the library is missing",
      '#define REAL\t"/usr/libexec/reaper/envrams"' in el and '#define FENCE\t"/usr/lib/libreaper_envfence.so"' in el
      and 'setenv("LD_PRELOAD", FENCE, 1);' in el and "execv(REAL, argv);" in el and "syslog(LOG_ERR" in el)
i = mk.find("else ifeq ($(HND_ROUTER_BE_4916),y)\n", mk.find("envram_bin-install:"))
rule = mk[i:mk.find("\nelse\n", i)] if i > 0 else ""
check("E-5 the install rule puts the real program under /usr/libexec/reaper, the launcher at /usr/sbin/envrams and "
      "the library in /usr/lib - and removes an older real program left at /usr/sbin/envrams by a warm tree",
      "rm -f $(INSTALLDIR)/usr/sbin/envrams\n" in rule
      and "$(INSTALLDIR)/usr/libexec/reaper/envrams\n" in rule
      and "install -D reaper_envfence/envrams_launch $(INSTALLDIR)/usr/sbin/envrams\n" in rule
      and "install -D reaper_envfence/libreaper_envfence.so $(INSTALLDIR)/usr/lib/libreaper_envfence.so\n" in rule
      and rule.find("rm -f $(INSTALLDIR)/usr/sbin/envrams") < rule.find("envrams_launch $(INSTALLDIR)/usr/sbin/envrams"), rule[:300])
check("E-5 the package is built before envram_bin and has no install of its own",
      0 < mk.find("obj-y += reaper_envfence\nobj-y += envram_bin\n") and "reaper_envfence-install:\n\t@true\n" in mk)
check("E-5 the firewall's drop for port 5152 from outside stays",
      rdsrc("rc", "firewall.c").count("-A INPUT ! -i lo -p tcp --dport 5152 -j") >= 3)
HCC = shutil.which("cc") or shutil.which("gcc")
if not (HCC and ef):
    note("E-5 behaviour run left out (no C compiler on the host)")
else:
    import socket, time
    T = tempfile.mkdtemp(prefix="rv1220_e5_")
    efp = os.path.join(SRC, "reaper_envfence", "envfence.c")
    # the owner lookup against a table in the kernel's format (a router's rows: 127.0.0.1 is 0100007F)
    open(os.path.join(T, "tbl"), "w").write(
        "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
        "   0: 00000000:1420 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 3391 1 0000000000000000 100 0 0 10 0\n"
        "   1: 0100007F:D431 0100007F:1420 01 00000000:00000000 00:00000000 00000000 65534        0 9001 1 0000000000000000 20 4 30 10 -1\n"
        "   2: 0100007F:C350 0100007F:1420 01 00000000:00000000 00:00000000 00000000     0        0 9002 1 0000000000000000 20 4 30 10 -1\n"
        "   3: 0132A8C0:9C40 0132A8C0:1420 01 00000000:00000000 00:00000000 00000000 65534        0 9003 1 0000000000000000 20 4 30 10 -1\n")
    open(os.path.join(T, "own.c"), "w").write(
        '#include <stdio.h>\n#include <stdlib.h>\nlong reaper_envfence_owner(const char *, unsigned int, unsigned int, unsigned int);\n'
        'int main(int c, char **v) { (void)c; printf("%ld\\n", reaper_envfence_owner(v[1], strtoul(v[2], 0, 16), atoi(v[3]), atoi(v[4]))); return 0; }\n')
    r = subprocess.run([HCC, "-O1", "-w", "-o", os.path.join(T, "own"), os.path.join(T, "own.c"), efp, "-ldl"], capture_output=True, text=True)
    check("E-5 the library builds on the host", r.returncode == 0, r.stderr)
    if r.returncode == 0:
        def own(addr, port, ours):
            return subprocess.run([os.path.join(T, "own"), os.path.join(T, "tbl"), addr, str(port), str(ours)],
                                  capture_output=True, text=True).stdout.strip()
        check("E-5 owner lookup: a nobody process on loopback, root on loopback, a nobody process using the router's "
              "own LAN address, and a peer that is not local",
              [own("0100007F", 0xD431, 5152), own("0100007F", 0xC350, 5152), own("0132A8C0", 0x9C40, 5152),
               own("0A00A8C0", 40000, 5152), own("0100007F", 0xD431, 80)] == ["65534", "0", "65534", "-1", "-1"])
    # the fence itself, on this machine's kernel: a small server that calls accept() as envrams does
    open(os.path.join(T, "srv.c"), "w").write(
        "#define _GNU_SOURCE\n#include <stdlib.h>\n#include <string.h>\n#include <unistd.h>\n#include <sys/socket.h>\n#include <netinet/in.h>\n"
        "int main(int argc, char **argv) { struct sockaddr_in a; int s = socket(AF_INET, SOCK_STREAM, 0), one = 1, c;\n"
        " setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one)); memset(&a, 0, sizeof(a)); a.sin_family = AF_INET;\n"
        " a.sin_port = htons(atoi(argv[1])); if (bind(s, (struct sockaddr *)&a, sizeof(a)) || listen(s, 8)) return 2; alarm(6);\n"
        " for (;;) { c = argc > 2 ? accept4(s, NULL, NULL, 0) : accept(s, NULL, NULL); if (c < 0) return 3;\n"
        "  if (write(c, \"served\\n\", 7)) {} close(c); } }\n")
    ok = subprocess.run([HCC, "-O1", "-w", "-o", os.path.join(T, "srv"), os.path.join(T, "srv.c")], capture_output=True).returncode == 0
    me = os.getuid()
    libs = {}
    for name, uid in (("root", 0), ("me", me)):
        lp = os.path.join(T, "f_%s.so" % name)
        if subprocess.run([HCC, "-Os", "-w", "-fPIC", "-shared", "-DREAPER_ENVFENCE_UID=%d" % uid, "-o", lp, efp, "-ldl"],
                          capture_output=True).returncode == 0:
            libs[name] = lp
    def served(lib, four=False, host="127.0.0.1"):
        s0 = socket.socket(); s0.bind(("127.0.0.1", 0)); port = s0.getsockname()[1]; s0.close()
        env = dict(os.environ);
        if lib: env["LD_PRELOAD"] = lib
        p = subprocess.Popen([os.path.join(T, "srv"), str(port)] + (["4"] if four else []), env=env)
        got = None
        try:
            for _ in range(40):
                try:
                    c = socket.create_connection((host, port), timeout=3); break
                except OSError:
                    time.sleep(0.05)
            else:
                return None
            c.settimeout(3)
            try: got = c.recv(32)
            except OSError: got = b""
            c.close()
        finally:
            p.kill(); p.wait()
        return got == b"served\n"
    if not (ok and len(libs) == 2):
        check("E-5 the test server and both builds of the library compile", False)
    elif me == 0:
        note("E-5 the refusal run needs a user that is not root - left out")
    else:
        check("E-5 control: without the library a local connection is served", served(None) is True)
        check("E-5 a local process that is not root is NOT served (accept and accept4)",
              served(libs["root"]) is False and served(libs["root"], four=True) is False)
        check("E-5 the one permitted owner is served through the same code", served(libs["me"]) is True)
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.connect(("192.0.2.1", 9)); mine = u.getsockname()[0]; u.close()
        except OSError:
            mine = ""
        if mine and not mine.startswith("127."):
            check("E-5 using the machine's own LAN address instead of loopback does not get around it",
                  served(libs["root"], host=mine) is False and served(libs["me"], host=mine) is True)
        else:
            note("E-5 no LAN address on this machine - the own-address case is left out")
    shutil.rmtree(T, ignore_errors=True)

# ====================================================================== A-1 (+ A-B3)
# The slow-client guard counted a hold only from 4 whole seconds on: one address stalling each request for under
# 4 s kept the web server and was never refused. A full table also gave up a refusal that was still running.
# (The attack itself is run by test_httpd_headgate.py's loop harness and by the review's stall_attack.py:
# 0 of 5 normal requests answered before, 30 of 32 after, with the refusal logged.)
print("-- A-1 the slow-client guard")
check("A-1 a hold is measured in milliseconds on the monotonic clock and counted from 250 ms on",
      re.search(r"#define REAPER_STALL_MIN_MS\s+250\b", src) is not None and "REAPER_STALL_SECS" not in src
      and "clock_gettime(CLOCK_MONOTONIC, &ts)" in src
      and "long long ms = reaper_ms() - reaper_stall_ms0;" in src
      and "if (signed_in || ms < REAPER_STALL_MIN_MS || reaper_ll_known_good(u))" in src)
check("A-1 the clock is started where a request or a handshake begins to be served",
      "\t\t\t\tt0 = uptime();\n\t\t\t\treaper_stall_ms0 = reaper_ms();" in src)
check("A-1 the budget is still 12 s within 60 s, kept in milliseconds",
      re.search(r"#define REAPER_STALL_BUDGET\s+12\b", src) is not None and "unsigned int held;" in src
      and "e->held += ms > 100000 ? 100000 : (unsigned int)ms;\n\tif (e->held < REAPER_STALL_BUDGET * 1000)" in src)
i = src.find("REAPER-STALL-KEEP")
check("A-1 a refusal that is still running is never given up for a newcomer; a full table of refusals records nobody new",
      i > 0 and "if (now < e->until)\n\t\t\tcontinue;\n\t\tif (!pick || e->last < pick->last)\n\t\t\tpick = e;\n\t}\n\tif (!pick)\n\t\treturn NULL;" in src[i:i + 900]
      and re.search(r"#define REAPER_STALL_SLOTS\s+128\b", src) is not None)
check("A-1 the exemptions are unchanged: a signed-in request, a remembered good login, a router not set up yet",
      "reaper_stall_after(&item->usa, t0, reaper_req_authed || reaper_req_session || !x_Setting);" in src
      and src.count("reaper_stall_after(&item->usa, t0, !x_Setting);") == 2)
check("A-B3 the head gate searches everything that has arrived for the empty line and never calls a head without "
      "one ready",
      "REAPER-GATE-WHOLEHEAD" in src and "\tfor (i = 0; i < got; i++) {\n" in src
      and "head = REAPER_GATE_HEAD - 1;" not in src
      and "if (got >= sizeof(buf) - 1)\n\t\t\treturn -1;" in src and "if (need > sizeof(buf) - 1)\n\t\tneed = sizeof(buf) - 1;" in src)

# ====================================================================== F-5, F-6 (release pipeline, this repository)
# F-5: the overlay gate said "identity only" for a line added to the sign-in page as long as a banner file name stood
# in it, and for a symbolic link named like a banner image (served without a login). F-6: a patch could carry a
# source file as a 'GIT binary patch' block, which no gate and no reader looks into.
print("-- F-5 / F-6 the overlay gate and binary blocks")
BS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(BS)
OVD, GATE = os.path.join(REPO, "overlays"), os.path.join(BS, "ci", "check_overlays.py")
if not (os.path.isfile(GATE) and os.path.isfile(os.path.join(OVD, "GT-BE98.patch"))):
    note("F-5 / F-6 left out (no overlays beside this test)")
else:
    sys.path.insert(0, BS)
    import reaper_patchpaths as rpp
    def gate(d, *models):
        r = subprocess.run([sys.executable, GATE, d] + list(models), capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr
    T = tempfile.mkdtemp(prefix="rv1220_f5_")
    def fresh():
        d = os.path.join(T, "ov"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        for f in os.listdir(OVD):
            if f.endswith(".patch") or f == "identity-pins.txt": shutil.copy(os.path.join(OVD, f), d)
        return d
    def edit(d, model, fn):
        pp = os.path.join(d, "%s.patch" % model); t = open(pp, encoding="utf-8", errors="replace").read()
        t2 = fn(t); assert t2 != t, "doctoring changed nothing"
        open(pp, "w", encoding="utf-8", newline="\n").write(t2)
    rc, out = gate(OVD)
    check("F-5 the real overlays pass, with their banner images pinned", rc == 0 and "overlay shape gate: pass" in out
          and "_REAPER_Header" in open(os.path.join(OVD, "identity-pins.txt"), encoding="utf-8").read(), out[-400:])
    IMG = "release/src/router/www/images/"
    # (1) script on a banner page, with the banner name in the same line
    d = fresh()
    def add_script(t):
        i = t.index("diff --git a/release/src/router/www/Main_Login.asp")
        m = re.search(r"\n(\+[^\n]*GT-BE98_REAPER_Header[^\n]*)", t[i:])
        j = i + m.start(1) + len(m.group(1))
        return t[:j] + '<script src="https://attacker.example/k.js"></script>' + t[j:]
    edit(d, "GT-BE98", add_script)
    rc, out = gate(d, "GT-BE98")
    check("F-5 script added to the sign-in page in a line that also names the banner is refused (not a pure swap)",
          rc == 1 and "Main_Login.asp: its changed lines are not a pure banner-name swap" in out, out[-500:])
    # (2) a symbolic link named like a banner image
    d = fresh()
    link = ("diff --git a/%sZz_REAPER_Header.png b/%sZz_REAPER_Header.png\nnew file mode 120000\nindex 0000000..1111111\n"
            "--- /dev/null\n+++ b/%sZz_REAPER_Header.png\n@@ -0,0 +1 @@\n+/jffs/syslog.log\n\\ No newline at end of file\n" % (IMG, IMG, IMG))
    edit(d, "GT-BE98", lambda t: t.rstrip("\n") + "\n" + link)
    rc, out = gate(d, "GT-BE98")
    check("F-5 a symbolic link named like a banner image is refused", rc == 1 and "a symbolic link named like a banner image" in out, out[-500:])
    # (3) a banner-named file that is neither this model's nor the canon's
    d = fresh()
    blob = ("diff --git a/%sZz_REAPER_Header.webp b/%sZz_REAPER_Header.webp\nnew file mode 100755\n"
            "index 0000000000000000000000000000000000000000..1111111111111111111111111111111111111111\n"
            "GIT binary patch\nliteral 1\nIcmZpX000310RR91\n\nliteral 0\nHcmV?d00001\n\n" % (IMG, IMG))
    edit(d, "GT-BE98", lambda t: t.rstrip("\n") + "\n" + blob)
    rc, out = gate(d, "GT-BE98")
    check("F-5 a banner-named file that is neither the model's own nor the canon's is refused",
          rc == 1 and "neither GT-BE98's own (GT-BE98) nor the canon's" in out, out[-500:])
    # (4) the model's own banner with other content
    d = fresh()
    edit(d, "GT-BE98", lambda t: re.sub(r"(GT-BE98_REAPER_Header\.webp\nnew file mode 100644\nindex 0+\.\.)([0-9a-f])",
                                         lambda m: m.group(1) + ("1" if m.group(2) != "1" else "2"), t, count=1))
    rc, out = gate(d, "GT-BE98")
    check("F-5 the model's banner image with other content fails its pin",
          rc == 1 and "GT-BE98_REAPER_Header.webp: identity content CHANGED from its pin" in out, out[-500:])
    shutil.rmtree(T, ignore_errors=True)
    # F-6
    MAIL = ("From 0000000000000000000000000000000000000000 Mon Sep 17 00:00:00 2001\nFrom: someone <someone@example.com>\n"
            "Subject: [PATCH] a change\n\n---\n x | Bin 1 -> 2 bytes\n 1 file changed, 0 insertions(+), 0 deletions(-)\n\n"
            "diff --git a/%s b/%s\nindex 1111111111111111111111111111111111111111..2222222222222222222222222222222222222222 100644\n"
            "GIT binary patch\ndelta 5\nMcmZpX0RR91000310RR91\n\ndelta 5\nMcmZpX0RR91000310RR91\n\n-- \n2.25.1\n\n")
    def probs(path): return [w for _, w in rpp.strict_parse((MAIL % (path, path)).encode(), "am")[1]]
    pc, pi, pp_ = probs("release/src/router/rc/services.c"), probs("release/src/router/www/images/x.png"), probs("release/src/router/rc/prebuild/RT-BE96U/x.o")
    check("F-6 a binary block for a source file is refused by the one shared reader (so by every gate that uses it)",
          any("a text file changed as a binary block" in w and "rc/services.c" in w for w in pc), pc)
    check("F-6 a binary block for an image and for a closed object is still accepted", not pi and not pp_, (pi, pp_))
    check("F-6 names: scripts, pages, make files and extension-less files outside the closed-program folders are text",
          not any(rpp.binary_name_ok(x) for x in ("a/b/x.sh", "www/Main_Login.asp", "www/state.js", "rc/Makefile", "src-rt/target.mak", "x.dict", "rc/init.c.png.c"))
          and all(rpp.binary_name_ok(x) for x in ("a/libnvram.so", "a/libx.so.6", "a/prebuild/M/dropbox_client", "a/airiq/prebuilt/airiq_service", "f/inter-400.woff2", "po/cs.gmo")))

# ====================================================================== E-2 (image 2)
# Full-backup restore judged the /jffs archive by the TEXT of `tar -tvzf`; a link member whose name holds " -> " and
# a link at a path longer than 255 bytes both got a write outside /jffs past it. The headers are read now.
print("-- E-2 full-backup restore reads the tar headers")
webc = rdsrc("httpd", "web.c")
a = webc.find("/* REAPER-RBK-TARHDR"); z = webc.find("\n/* GET/POST /REAPER_<model>_<ver>_settings.rbk", a)
blk2 = webc[a:z] if 0 < a < z else ""
check("E-2 the check reads the archive through gzip -dc, no longer through a tar listing",
      bool(blk2) and 'snprintf(cmd, sizeof(cmd), "gzip -dc %s 2>/dev/null", path);' in blk2 and "tar -tvzf" not in blk2.split("*/", 1)[1])
check("E-2 the restore still refuses when the check says no, before anything is unpacked",
      'if (!rbk_tar_links_ok(RBK_UPLOAD_JFFS)) RBK_FAIL("file", "jffslink");' in webc
      and webc.find('rbk_tar_links_ok(RBK_UPLOAD_JFFS)') < webc.find('rbk_jffs_wipe();', webc.find('rbk_tar_links_ok(RBK_UPLOAD_JFFS)')))
if not (HCC and blk2):
    note("E-2 behaviour run left out (no C compiler on the host)")
else:
    import tarfile, io as _io
    T = tempfile.mkdtemp(prefix="rv1220_e2_")
    open(os.path.join(T, "t.c"), "w", encoding="latin1").write(
        "#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n"
        "#define logmessage(tag, ...) (fprintf(stderr, __VA_ARGS__), fputc('\\n', stderr))\n" + blk2 +
        "\nint main(int c, char **v) { (void)c; printf(\"%d\\n\", rbk_tar_links_ok(v[1])); return 0; }\n")
    r = subprocess.run([HCC, "-O1", "-Wall", "-Werror", "-o", os.path.join(T, "t"), os.path.join(T, "t.c")], capture_output=True, text=True)
    check("E-2 the reader builds on the host without a warning", r.returncode == 0, r.stderr[-600:])
    def mk(name, members, fmt=tarfile.GNU_FORMAT):
        pth = os.path.join(T, name + ".tgz")
        with tarfile.open(pth, "w:gz", format=fmt) as tf:
            for m in members:
                ti = tarfile.TarInfo(m[1]); ti.mode = 0o644
                if m[0] == "f": ti.size = len(m[2]); tf.addfile(ti, _io.BytesIO(m[2]))
                elif m[0] == "d": ti.type = tarfile.DIRTYPE; ti.mode = 0o755; tf.addfile(ti)
                elif m[0] == "l": ti.type = tarfile.SYMTYPE; ti.linkname = m[2]; tf.addfile(ti)
                elif m[0] == "h": ti.type = tarfile.LNKTYPE; ti.linkname = m[2]; tf.addfile(ti)
                elif m[0] == "c": ti.type = tarfile.CHRTYPE; tf.addfile(ti)
        return pth
    def verdict(pth):
        r = subprocess.run([os.path.join(T, "t"), pth], capture_output=True, text=True, timeout=60)
        return r.stdout.strip(), r.stderr
    if r.returncode == 0:
        long = "/".join(["d" * 50] * 6)          # 305 bytes: a GNU long name
        cases = [
            ("a plain backup: files, a folder, a link nothing is written through", "1",
             [("d", "scripts"), ("f", "scripts/a.sh", b"#!/bin/sh\n"), ("l", "addons/box", "/opt/box"), ("f", "x" * 150 + "/y" * 40, b"z")]),
            ("a member written through a symbolic link (the old control)", "0",
             [("l", "lnk", "/tmp/out"), ("f", "lnk/planted", b"x")]),
            ("the first way round: a link whose own name holds ' -> '", "0",
             [("l", "p -> q", "/data"), ("f", "p -> q/x", b"x")]),
            ("the second way round: a link at a 305-byte path", "0",
             [("l", long, "/data"), ("f", long + "/x", b"x")]),
            ("the member first, the link of that name after it", "0",
             [("f", "d/x", b"x"), ("l", "d", "/data")]),
            ("a member under a HARD link", "0", [("f", "real", b"x"), ("h", "hl", "real"), ("f", "hl/x", b"x")]),
            ("a hard link that points outside", "0", [("h", "hl", "../../etc/passwd")]),
            ("a name that climbs through ..", "0", [("f", "a/../../x", b"x")]),
            ("an absolute name", "0", [("f", "/etc/x", b"x")]),
            ("a name with a line break", "0", [("f", "a\nb", b"x")]),
            ("a device node", "0", [("c", "dev0")]),
        ]
        for label, want, members in cases:
            got, err = verdict(mk("c%d" % cases.index((label, want, members)), members))
            check("E-2 %s: %s" % (label, "passes" if want == "1" else "REFUSED"), got == want, (got, err[-200:]))
        got, err = verdict(mk("pax", [("f", "y" * 300, b"x")], tarfile.PAX_FORMAT))
        check("E-2 an archive with extended (pax) headers, which the router's tar never writes: REFUSED", got == "0", (got, err[-200:]))
        open(os.path.join(T, "junk.tgz"), "wb").write(b"\x1f\x8b" + b"not a gzip stream at all" * 40)
        got, err = verdict(os.path.join(T, "junk.tgz"))
        check("E-2 a file that is no archive names no member (the unpacking step fails on it by itself)", got == "1", (got, err[-200:]))
        if QEMU and os.path.isfile(BB):
            src_d = os.path.join(T, "jffs"); os.makedirs(os.path.join(src_d, "scripts")); os.makedirs(os.path.join(src_d, ".cert"))
            open(os.path.join(src_d, "scripts", "nat-start"), "w").write("#!/bin/sh\n")
            deep = os.path.join(src_d, *(["n" * 40] * 4)); os.makedirs(deep); open(os.path.join(deep, "file"), "w").write("x")
            os.symlink("/tmp/mnt/usb/entware", os.path.join(src_d, "opt")); os.symlink("nat-start", os.path.join(src_d, "scripts", "alias"))
            real = os.path.join(T, "real.tgz")
            r2 = subprocess.run([QEMU, "-L", FS, BB, "tar", "-czf", real, "-C", src_d, "."], capture_output=True, text=True, timeout=120)
            got, err = verdict(real) if r2.returncode == 0 else ("tar failed", r2.stderr)
            check("E-2 a backup made by the SHIPPED tar from a /jffs with links and long paths passes", got == "1", (got, err[-300:]))
        else:
            note("E-2 the shipped-tar round trip left out (needs the staged filesystem and qemu-arm-static)")
    shutil.rmtree(T, ignore_errors=True)

# ====================================================================== G-4 (image 2)
print("-- G-4 a unit that does not route")
fw, rw = rdsrc("rc", "firewall.c"), rdsrc("rc", "rwatch.c")
i = fw.find("if (!is_routing_enabled()) {", fw.find("\nstart_firewall(") if "\nstart_firewall(" in fw else 0)
check("G-4 the non-routing return of start_firewall() switches reverse-path filtering on first",
      "REAPER-RPF-NONROUTING" in fw and "\t\treaper_socket_ceilings();\n\t\treaper_nonrouting_rpf();\n\t\treturn -1;\n" in fw)
j = fw.find("static void reaper_nonrouting_rpf(void)")
body = fw[j:fw.find("\n}\n", j)] if j > 0 else ""
check("G-4 it writes rp_filter for every interface and for `default` (a bridge made later inherits it), and arp_ignore 1",
      '"/proc/sys/net/ipv4/conf/%s/rp_filter"' in body and 'strcmp(e->d_name, "all") == 0 ? "-1" : "1"' in body
      and 'f_write_string("/proc/sys/net/ipv4/conf/all/arp_ignore", "1", 0, 0);' in body)
check("G-4 the watcher says so, once, when a bridge of a non-routing unit has no reverse-path filter",
      "# 3g3) a unit that does not route" in rw and 'for _d in /proc/sys/net/ipv4/conf/br*; do' in rw
      and "reverse-path filtering is off on:$_rb" in rw and "$RV_TMP/rpf.said" in rw)

# ====================================================================== F-1 (image 2)
# Every WAN-up asked public STUN servers for the outside address, with no switch. It is the setting reaper_realip
# now (DDNS page, off by default).
print("-- F-1 the outside address (STUN) lookup is a setting, off by default")
dfl, wanc, svc, gsh = rdsrc("shared", "defaults.c"), rdsrc("rc", "wan.c"), rdsrc("rc", "services.c"), rdsrc("rom", "apps_scripts", "getrealip.sh")
check("F-1 the setting exists, is 0 by default and is in the backup table",
      re.search(r'\{ "reaper_realip", "0", CKN_STR1', dfl) is not None and '{ "dns",    "reaper_realip", 2 },' in webc)
i = wanc.find('char *getip[] = {"getrealip.sh", NULL};')
blk = wanc[i:wanc.find("#endif", i)] if i > 0 else ""
check("F-1 WAN-up starts the lookup only while the setting is on, and drops a stored answer while it is off",
      'if (nvram_get_int("reaper_realip"))\n\t\t\t_eval(getip, ">>/dev/null", 0, &pid);' in blk
      and blk.count("_eval(getip") == 1 and 'nvram_set(strcat_r(rp_pfx, "realip_state", rp_tmp), "0");' in blk)
check("F-1 DDNS: with the lookup off it goes on with the WAN interface's address (no endless wait for an outside "
      "address); switched on with no answer yet, it asks once",
      "static int reaper_realip_want(const char *prefix)" in svc
      and '\t\tif (!reaper_realip_want(prefix)) {\n' in svc and '\t\t} else\n\t\tif (nvram_get_int(strcat_r(prefix, "realip_state", tmp)) == 2) {' in svc
      and 'eval("getrealip.sh");' in svc)
check("F-1 the UPnP config does not wait 5 s for a lookup that is off, and never writes a stale outside address",
      'if (nvram_get_int("reaper_realip") && nvram_get_int(tmp) != 2)' in svc and 'if (nvram_get_int("reaper_realip") && nvram_get_int(tmp) == 2)' in svc)
check("F-1 the rc service obeys the switch, and the stock page hook that started the lookup is gone with its page",
      'if (nvram_get_int("reaper_realip"))\t/* REAPER-REALIP-SWITCH */\n\t\t\t\t_eval(getip' in svc
      and "ej_get_realip" not in webc and '"get_realip"' not in webc)
check("F-1 the script sends nothing while the setting is off and never asks the host compiled into ministun",
      '[ "$(nvram get reaper_realip)" = "1" ] || exit 0\n' in gsh and re.search(r'^servers="default ', gsh, re.M) is None
      and gsh.find('|| exit 0') < gsh.find('servers="'))
wmk, inj = rdsrc("www", "Makefile"), rdsrc("httpd", "reaper_inject.c")
check("F-1 the stock helper page that started the lookup when opened is out of the image and its address is answered "
      "like the other removed pages", "\trm -f $(INSTALLDIR)/www/get_real_ip.asp\n" in wmk
      and '{ "get_real_ip.asp", "Reaper_DDNS.asp", 0 },' in inj)
pg = rdsrc("www", "Reaper_DDNS.asp")
check("F-1 the DDNS page has the switch (label in a child span), loads it, saves it whether or not DDNS is on, and "
      "restarts DDNS when it changes",
      '<div class="frow" id="r_realip"><div class="fl"><span><#RDDN_60#></span></div>' in pg and 'id="t_realip"' in pg
      and "reaper_realip: U('<% nvram_char_to_ascii(\"\",\"reaper_realip\"); %>')" in pg
      and "q('t_realip').checked = NV.reaper_realip === '1';" in pg
      and pg.find("c.reaper_realip = chk('t_realip');") < pg.find("if (!q('t_ddns').checked) return;") and "c.reaper_realip = chk('t_realip');" in pg
      and "if (changed.reaper_realip !== undefined) ddns = true;" in pg and "reaper_realip: 1};" in pg)
check("F-1 the page says so when DDNS is on, the WAN address is private and the lookup is off",
      '<div class="hint warn off" id="h_realip"' in pg and re.search(r'id="h_realip"[^>]*display:\s*none', pg) is None and "show('h_realip', q('t_ddns').checked && !q('t_realip').checked && ddnsWanPrivate());" in pg
      and "function ddnsWanPrivate(){" in pg)
wwwd = os.path.join(SRC, "www")
packs = sorted(f for f in os.listdir(wwwd) if re.match(r"^[A-Z]{2}\.dict$", f)) if os.path.isdir(wwwd) else []
rows = {}
for f in packs:
    L = open(os.path.join(wwwd, f), encoding="utf-8", errors="replace").read().split("\n")
    # 2026-12-20 (T1): later texts are appended after these three; the block is found where it sits, at the same
    # line in every pack
    at = next((i for i, l in enumerate(L) if l.startswith("RDDN_60=")), -1)
    last = L[at:at + 3] if at >= 0 else []
    rows[f] = (at, [l.split("=", 1)[0] for l in last], [l.split("=", 1)[1] if "=" in l else "" for l in last],
               sum(1 for l in L if re.match(r"^RDDN_6[012]=", l)))
en = rows.get("EN.dict", (0, [], [], 0))
# new texts are APPENDED: two Alerts tests pin the line numbers of older texts, and an insert in the middle moves them
check("F-1 the three texts are three lines in a row at the same line of all %d packs (appended, nothing above them moved), once each" % len(packs),
      len(packs) == 25 and all(r[0] == en[0] and r[1] == ["RDDN_60", "RDDN_61", "RDDN_62"] and r[3] == 3 for r in rows.values()),
      {f: (r[0], r[1], r[3]) for f, r in rows.items() if (r[0], r[1], r[3]) != (en[0], ["RDDN_60", "RDDN_61", "RDDN_62"], 3)})
same = [f for f, r in rows.items() if f != "EN.dict" and len(r[2]) == 3 and r[2][1] == en[2][1]]
check("F-1 every pack carries its own translation (none is the English text), each naming STUN, DDNS and UPnP",
      not same and all(len(r[2]) == 3 and all(w in r[2][1] for w in ("STUN", "DDNS", "UPnP")) for r in rows.values()), same)

if fails:
    print("\n%d FAILED" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
