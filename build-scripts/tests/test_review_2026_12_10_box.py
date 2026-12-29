#!/usr/bin/env python3
"""Small fixes on the box (review 2026-12-10: F-4, F-5, D-7, D-10, D-8, D-9, E-3).

WHY.
  F-4   WireGuard keys were made by a generated script that ran "nvram set <name>=`cat priv.key`": the private key
        and the pre-shared key were arguments of a program, readable by every user while it ran. (REAPER-WG-KEYGEN)
  F-5   The update download was pinned to the release channel by a prefix test, so an address with a ".." segment
        passed it and was folded into another repository by the download tool. (REAPER-FWUPD-URLSHAPE)
  D-7   IPv6 device names: the MAC check of a dhcp-host line wrote while it read - a 17-character host name that
        starts with two hex digits replaced the first octet of the line's MAC. (REAPER-V6N-MACTMP)
  D-10  IPv6 device names: a lease was matched to a neighbour by MAC alone across every network, so a guest that
        asked for a lease with a main-network device's MAC chose that device's name. (REAPER-V6N-LEASE-NET)
  D-8   Security Review adopted any appended allow-list entry that an unwatched marker file named. An entry now
        also has to be one of the firmware's own constants. (REAPER-REVIEW-SEEDS-CONST)
  D-9   Seven Reaper daemons were started once and never again after a crash. (REAPER-DAEMON-KEEP)
  E-3   Time Machine used a text built from the disk name as a log format; two functions nobody calls copied USB
        folder names into small buffers. (REAPER-TM-FMT, REAPER-TM-DEAD)

WHAT IT DOES. Cuts the key functions out of rc/wireguard.c and runs them against a stand-in for the wg tool that
records every command line it sees. Cuts the address checks out of the two update scripts, the seed rule and the
daemon-keeping block out of the script rc/rwatch.c generates, and runs them under sh and, when it is installed, under
busybox ash. Builds shared/reaper_v6names.c and the lease reader of rc/rv6names.c on the host and asks them about the
hostile lines and lease files. Cuts the new rc service out of rc/services.c and runs it over its conditions.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router - or no cc / sh)."""
import hashlib, os, re, shutil, subprocess, sys, tempfile

def skip(msg):
    print("SKIP: " + msg); sys.exit(77)

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "rc", "rwatch.c")) or not os.path.isfile(os.path.join(SRC, "rc", "wireguard.c")):
    skip("no router tree with rc/rwatch.c (argv[1] or REAPER_ROUTER_SRC)")
CC = shutil.which("gcc") or shutil.which("cc")
SH = shutil.which("dash") or shutil.which("sh")
BB = shutil.which("busybox")
if not CC or not SH:
    skip("no C compiler or no POSIX sh on the host")
SHELLS = [("sh", [SH])] + ([("busybox ash", [BB, "ash"])] if BB else [])
if not BB:
    print("note: busybox is not installed - the script parts run under sh only")

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:600] if detail else ""))

def rd(*rel):
    p = os.path.join(SRC, *rel)
    return open(p, encoding="latin1").read() if os.path.isfile(p) else ""
def cut(text, start, end="\n}\n"):
    a = text.find(start)
    b = text.find(end, a + len(start)) if a >= 0 else -1
    return text[a:b + len(end)] if 0 <= a < b else ""
def run(cmd, timeout=20, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, timeout=timeout, **kw)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, b"TIMEOUT", b"TIMEOUT")
def out_of(cmd, **kw):
    return run(cmd, **kw).stdout.decode("latin1")
def wr(path, text, mode=None):
    with open(path, "w", encoding="latin1", newline="\n") as f:
        f.write(text)
    if mode:
        os.chmod(path, mode)

def c_unescape(s):
    out, i = [], 0
    table = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "'": "'"}
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append(table.get(s[i + 1], "\\" + s[i + 1])); i += 2
        else:
            out.append(s[i]); i += 1
    return "".join(out)
def lift(csrc, first, last):
    """the shell text of the C string literals from the line that starts with `first` to the one that starts with `last`"""
    out, on = [], False
    for line in csrc.split("\n"):
        m = re.match(r'^\s*"((?:[^"\\]|\\.)*)"\s*$', line)
        if not m:
            continue
        s = c_unescape(m.group(1))
        if s.startswith(first):
            on = True
        if on:
            out.append(s)
            if s.startswith(last):
                return "".join(out)
    return ""

rwatch = rd("rc", "rwatch.c")
rwarden = rd("rc", "rwarden.c")
services = rd("rc", "services.c")
wg = rd("rc", "wireguard.c")
tm = rd("rc", "timemachine.c")

# ------------------------------------------------------------------------------------------------ E-3: static
def live(text):
    """the text without what stands inside #if 0 ... #endif"""
    out, depth, dead = [], 0, 0
    for line in text.split("\n"):
        s = line.strip()
        if re.match(r"#\s*if", s):
            depth += 1
            if not dead and re.match(r"#\s*if\s+0\b", s):
                dead = depth
            continue
        if re.match(r"#\s*else", s):
            if dead == depth:
                dead = 0
            continue
        if re.match(r"#\s*endif", s):
            if dead == depth:
                dead = 0
            depth -= 1
            continue
        if not dead:
            out.append(line)
    return "\n".join(out)
tml = live(tm)
stm = cut(tm, "int start_timemachine()\n{")
check("E-3: start_timemachine() logs its two texts built from the disk name as data (\"%s\"), never as the format",
      stm.count('logmessage("Timemachine", "%s", test_log);') == 2 and 'logmessage("Timemachine", test_log)' not in stm, stm.count("test_log);"))
check("E-3: no log call of the compiled Time Machine code has a format that is not a literal",
      bool(tml) and not re.findall(r'logmessage\(\s*"[^"]*"\s*,\s*[^"\s]', re.sub(r"//[^\n]*", "", tml)),
      re.findall(r'logmessage\(\s*"[^"]*"\s*,\s*[^"\s][^\n]*', tml))
check("E-3: the two functions nobody calls are compiled out (#if 0 ... #endif REAPER-TM-DEAD), with their sprintf() copies",
      "void find_tokenfile_partition()" in tm and "void find_backup_mac_date(char *mpname)" in tm
      and "find_tokenfile_partition()\n{" not in tml and "find_backup_mac_date(char *mpname)\n{" not in tml
      and "#endif\t/* REAPER-TM-DEAD */" in tm and '"mac_name = %s"' in tm and '"mac_name = %s"' not in tml and '"dir_path = %s"' not in tml)
rc_c = "".join(re.sub(r"//[^\n]*|/\*.*?\*/", " ", live(open(os.path.join(SRC, "rc", f), encoding="latin1").read()), flags=re.S)
               for f in sorted(os.listdir(os.path.join(SRC, "rc"))) if f.endswith(".c"))
check("E-3: no compiled rc code calls either of them, and rc.h no longer declares one",
      not re.search(r"\bfind_(tokenfile_partition|backup_mac_date)\s*\(", rc_c) and "find_backup_mac_date" not in rd("rc", "rc.h"))

# ------------------------------------------------------------------------------------------------ F-4: static
wgc = re.sub(r"/\*.*?\*/", " ", wg, flags=re.S)	# the comment that tells the story quotes the old line
check("F-4: wireguard.c writes no key script any more (no 'nvram set <name>=`cat ...`', no ckey.sh / pkey.sh / key.sh)",
      bool(wgc) and "nvram set %spriv" not in wgc and "nvram set %spsk" not in wgc and "`cat " not in wgc
      and not re.search(r'"%s/c?p?key\.sh"', wgc))
check("F-4: the key tool is run directly - the sub-command is its only argument",
      'execl("/usr/sbin/wg", "wg", sub, (char *)NULL);' in wg and wg.count("reaper_wg_key(") == 4)

# ------------------------------------------------------------------------------------------------ D-8: static
def macros_of(text):
    m = {}
    for line in text.replace("\\\n", " ").splitlines():
        mm = re.match(r'\s*#define\s+([A-Za-z_]\w*)\s+("(?:[^"\\]|\\.)*"(?:\s*"(?:[^"\\]|\\.)*")*)\s*(?:/\*.*)?$', line)
        if mm:
            m[mm.group(1)] = "".join(c_unescape(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', mm.group(2)))
    return m
RW = macros_of(rwarden)
M_ALLOW = ["RW_GEO_HOST_IP", "RW_ABUSECH_IPS", "RW_LE_IPS", "RW_LISTSRC_IPS"]
M_NAMES = ["RW_DNSALLOW_SEED", "RW_LISTSRC_NAMES"]
FW_ALLOW = " ".join(RW.get(k, "") for k in M_ALLOW)
FW_NAMES = " ".join(RW.get(k, "") for k in M_NAMES)
tok = cut(rwarden, "const char *rwarden_seed_tokens(int which)\n{")
check("D-8: rwarden_seed_tokens() is the firmware's seed constants joined per list",
      re.sub(r"\s+", " ", tok).find('return which == 0 ? %s : %s;' % (' " " '.join(M_ALLOW), ' " " '.join(M_NAMES))) > 0, tok)
seeds = re.findall(r'rw_seed_one\("(allow|dnsallow)",\s*(\w+),', rwarden)
missing = [s for s in seeds if s[1] not in (M_ALLOW if s[0] == "allow" else M_NAMES)]
check("D-8: every entry a seed can add (each rw_seed_one call) is in that function's list for the same file",
      len(seeds) >= 6 and not missing, missing or seeds)
check("D-8: the constants hold addresses and names only - nothing that could end the quotes rc puts around them",
      len(FW_ALLOW) > 40 and len(FW_NAMES) > 10 and re.fullmatch(r"[0-9A-Za-z.: -]+", FW_ALLOW + " " + FW_NAMES) is not None)
check("D-8: rc writes the two lists at the top of the generated script, right after the interpreter line",
      0 < rwatch.find('fputs("#!/bin/sh\\n", f);')
      < rwatch.find("fprintf(f, \"RV_SEED_ALLOW='%s'\\nRV_SEED_DNSALLOW='%s'\\n\", rwarden_seed_tokens(0), rwarden_seed_tokens(1));")
      < rwatch.find('"# generated by start_rwatch - do not edit\\n"'))
rv_seeds = lift(rwatch, "_rv_seeds() {", "}\n")
check("D-8: the seed rule can be lifted out of rwatch.c", rv_seeds.startswith("_rv_seeds() {\n") and rv_seeds.endswith("}\n"), rv_seeds[:80])
rv_say = lift(rwatch, "_rv_say() {", "}\n")	# review 2026-12-20 (O1): the seeds log through _rv_say
check("O1: the log helper can be lifted out of rwatch.c", rv_say.startswith("_rv_say() {\n") and rv_say.endswith("}\n"), rv_say[:80])
rv_seeds = rv_say + rv_seeds

# ------------------------------------------------------------------------------------------------ D-9: static
keep = lift(rwatch, "_dk() {", "_dk amaspark ")
KEEP = [("gkd", "start_gkd"), ("rflogd", "start_rflog"), ("rdnsmapd", "start_rdnsmap"), ("rtrafd", "start_rtraf"),
        ("rchqd", "start_rchqd"), ("rv6names", "start_rv6names"), ("amaspark", "start_amaspark")]
calls = re.findall(r"^_dk (\w+) (\w+) \$_k '[^']+'( alert)?$", keep, re.M)
check("D-9: the generated script keeps seven daemons, each through its own rc service; only Gatekeeper's raises an alert",
      [(c[0], c[1]) for c in calls] == KEEP and [c[2] for c in calls] == [" alert"] + [""] * 6, calls)
check("D-9: rmcpd is not kept (it runs for an armed session and ends itself)", bool(keep) and "rmcpd" not in keep)
check("D-9: every one of those services is one rc knows",
      all(services.count('strcmp(script, "%s") == 0' % s[6:]) == 1 for d, s in KEEP), [s for d, s in KEEP])
check("D-9: the block stands after the boot-grace value and the helpers it uses (HEALGRACE, _nv, _ntf)",
      0 < rwatch.find('"HEALGRACE=300\\n"') < rwatch.find('"_dk() {\\n"'))
_a = services.find('\telse if (strcmp(script, "gkd") == 0)')
_b = services.find('\n\telse if (strcmp(script, ', _a + 10) if _a >= 0 else -1
gkd = services[_a:_b] if 0 <= _a < _b else ""
check("D-9: the new rc service 'gkd' can be cut out of services.c", bool(gkd), "")

# ------------------------------------------------------------------------------------------------ D-10 / D-7: static
rv6 = rd("rc", "rv6names.c")
rl = cut(rv6, "static void read_leases(int *n4, int *n6)\n{")
check("D-10: read_leases() asks lease_file_br() for the bridge of each lease file and keeps it with every lease",
      "lease_file_br(e->d_name, fbr, sizeof(fbr));" in rl and "strlcpy(v4[*n4].br, fbr, sizeof(v4[*n4].br));" in rl)
check("D-10: a neighbour is matched to a lease of its own bridge (the one caller passes the neighbour's bridge)",
      "lease_of(nd[i].mac, nd[i].br, n4)" in rv6 and "lease_of(nd[i].mac, n4)" not in rv6)

WG_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <stdarg.h>
#include <sys/wait.h>
#include <sys/stat.h>
#define WG_KEY_SIZE %d
#define WG_TAG "WireGuard"
#define WG_DIR_CONF "%s"
static char store[16][2][200]; static int ns, quiet;
static int nvram_pf_set(const char *p, const char *k, const char *v)
{
	if (ns < 16) { snprintf(store[ns][0], 200, "%%s%%s", p, k); snprintf(store[ns][1], 200, "%%s", v); ns++; }
	if (!quiet) printf("NV %%s%%s=%%s\n", p, k, v);
	return 0;
}
static char *nvram_pf_safe_get(const char *p, const char *k)
{
	char n[200]; int i;
	snprintf(n, sizeof(n), "%%s%%s", p, k);
	for (i = 0; i < ns; i++) if (!strcmp(store[i][0], n)) return store[i][1];
	return "";
}
static int nvram_pf_get_int(const char *p, const char *k) { (void)p; return !strcmp(k, "psk"); }
#include <syslog.h>
#define reaper_log(lvl, ...) logmessage(__VA_ARGS__)
static void logmessage(const char *t, const char *f, ...) { (void)t; printf("LOG %%s\n", f); }
/* the reviewed code ran a generated script: it is run here the same way, with the stand-in tools first on PATH */
static int t_eval(const char *p) { char c[700]; snprintf(c, sizeof(c), "/bin/sh '%%s'", p); return system(c); }
#define eval(p) t_eval(p)
'''
WG_MAIN = r'''
/* argv[1]: fresh | have (every key is there already) */
int main(int argc, char **argv)
{
	if (argc > 1 && !strcmp(argv[1], "have")) {
		quiet = 1;
		nvram_pf_set("wgs1_", "priv", "x"); nvram_pf_set("wgs1_", "pub", "x");
		nvram_pf_set("wgs1_c1_", "priv", "x"); nvram_pf_set("wgs1_c1_", "pub", "x"); nvram_pf_set("wgs1_c1_", "psk", "x");
		quiet = 0;
	}
	_wg_server_gen_keys((char *)"wgs1_");
	_wg_server_gen_client_keys((char *)"wgs1_", (char *)"wgs1_c1_");
	printf("DONE\n");
	return 0;
}
'''
WG_TOOL = r'''#!/bin/sh
# a stand-in for the wg tool: it records its own command line, and what it was given on stdin for "pubkey"
echo "CMD wg $*" >> "$WGLOG"
[ "$#" = 1 ] || echo "ARGC $#" >> "$WGLOG"
if [ "$1" = pubkey ]; then IFS= read -r k; echo "STDIN $k" >> "$WGLOG"; fi
case "$WGMODE:$1" in
	ok:genkey|nopub:genkey) printf '%s\n' "$WGPRIV" ;;
	ok:pubkey) printf '%s\n' "$WGPUB" ;;
	ok:genpsk|nopub:genpsk) printf '%s\n' "$WGPSK" ;;
	nopub:pubkey) exit 1 ;;
	crlf:genkey) printf '%s\r\n' "$WGPRIV" ;;
	crlf:pubkey) printf '%s\r\n' "$WGPUB" ;;
	crlf:genpsk) printf '%s\r\n' "$WGPSK" ;;
	empty:*) ;;
	*) printf '%s\n' "$WGBAD" ;;
esac
exit 0
'''
NV_TOOL = '#!/bin/sh\necho "CMD nvram $*" >> "$WGLOG"\nexit 0\n'

V6_MAIN = r'''
#include <stdio.h>
#include <string.h>
#include "reaper_v6names.h"
/* argv: one dnsmasq configuration line, then triples <name> <mac> <ipv4> to ask about */
int main(int argc, char **argv)
{
	struct rv6n_prot pr[16];
	int n, i;

	if (argc < 2) return 2;
	memset(pr, 'Z', sizeof(pr));
	n = rv6n_prot_conf_line(argv[1], pr, 0, 16);
	for (i = 0; i < n; i++) {
		pr[i].mac[sizeof(pr[i].mac) - 1] = '\0';
		printf("entry|%s|%s|%s\n", pr[i].name, pr[i].mac, pr[i].ip4);
	}
	printf("ok|");
	for (i = 2; i + 2 < argc; i += 3) printf("%d", rv6n_prot_ok(pr, n, argv[i], argv[i + 1], argv[i + 2]));
	printf("\n");
	return 0;
}
'''
LS_PRE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <dirent.h>
#include "reaper_v6names.h"
#define RTCONFIG_MULTILAN_CFG 1
#define V6N_LEASE_MAX 512
static size_t strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; } return l; }
static char *nvram_safe_get(const char *k) { return !strcmp(k, "lan_ifname") ? "br0" : ""; }
/* the networks of the fixture: the main one, and one guest network with index 3 on bridge br52 */
typedef struct { struct { int sdn_idx; } sdn_t; struct { char ifname[16]; } nw_t; } MTLAN_T;
static void *INIT_MTLAN(size_t sz) { return calloc(4, sz); }
static void get_mtlan(MTLAN_T *p, size_t *n)
{
	p[0].sdn_t.sdn_idx = 0; strcpy(p[0].nw_t.ifname, "br0");
	p[1].sdn_t.sdn_idx = 3; strcpy(p[1].nw_t.ifname, "br52");
	*n = 2;
}
#define FREE_MTLAN(p) free(p)
'''
LS_MAIN = r'''
static struct v4name v4[V6N_LEASE_MAX];
static char v6names[V6N_LEASE_MAX][RV6N_NAME_MAX];
%s
#ifdef OLDSIG
#define LEASE_OF(mac, br, n) lease_of(mac, n)
#else
#define LEASE_OF(mac, br, n) lease_of(mac, br, n)
#endif
/* argv: pairs <mac> <bridge of the neighbour> */
int main(int argc, char **argv)
{
	int n4 = 0, n6 = 0, i, li;

	read_leases(&n4, &n6);
	printf("n4=%%d", n4);
	for (i = 1; i + 1 < argc; i += 2) {
		li = LEASE_OF(argv[i], argv[i + 1], n4);
		printf(" %%s", li < 0 ? "-" : v4[li].name);
	}
	printf("\n");
	return 0;
}
'''
GKD_C = r'''
#include <stdio.h>
#include <string.h>
#define RC_SERVICE_STOP 1
#define RC_SERVICE_START 2
static int t_route, t_gk, t_pending, t_running;
static int is_routing_enabled(void) { return t_route; }
static int nvram_match(const char *k, const char *v) { return !strcmp(k, "gk_enable") && !strcmp(v, "1") && t_gk; }
static int f_exists(const char *p) { return !strcmp(p, "/jffs/reaper/restore_pending.json") && t_pending; }
static int pids(const char *n) { return !strcmp(n, "gkd") && t_running; }
#define xstart(a) printf("X:%%s", a)
#define stop_gk() printf("STOPGK")
#define start_gk() printf("STARTGK")
static void handle(const char *script, int action)
{
	if (0) { }
%s
	else printf("?");
}
/* argv: <action> <router mode> <gk_enable> <restore pending> <running>, five digits each */
int main(int argc, char **argv)
{
	int i;
	for (i = 1; i < argc; i++) {
		t_route = argv[i][1] - '0'; t_gk = argv[i][2] - '0'; t_pending = argv[i][3] - '0'; t_running = argv[i][4] - '0';
		printf("[");
		handle("gkd", argv[i][0] - '0');
		printf("]");
	}
	return 0;
}
'''

with tempfile.TemporaryDirectory() as td:
    def build(name, code, extra=(), flags=("-O1", "-w")):
        c = os.path.join(td, name + ".c"); exe = os.path.join(td, name)
        wr(c, code)
        r = run([CC] + list(flags) + ["-o", exe, c] + list(extra), timeout=120)
        return (exe, "") if r.returncode == 0 else (None, r.stderr.decode("latin1")[-900:])

    # -------------------------------------------------------------------------------------------- F-4: run
    a = wg.find("static int reaper_wg_key(const char *sub, const char *in, char *out, size_t outsz)\n{")
    if a < 0:
        a = wg.find("static void _wg_server_gen_client_keys(char* s_prefix, char* c_prefix)\n{")
    b = wg.find("static void _wg_server_gen_keys(char* prefix)\n{")
    b = wg.find("\n}\n", b) + 3 if b > 0 else -1
    bind = os.path.join(td, "bin"); conf = os.path.join(td, "wgconf"); os.makedirs(bind); os.makedirs(conf)
    tool = os.path.join(bind, "wg")
    wr(tool, WG_TOOL, 0o755); wr(os.path.join(bind, "nvram"), NV_TOOL, 0o755)
    ksz = re.search(r"#define WG_KEY_SIZE\s+(\d+)", wg)
    body = wg[a:b].replace('"/usr/sbin/wg"', '"%s"' % tool) if 0 <= a < b else ""
    exe, err = build("wgk", WG_PRE % (int(ksz.group(1)) if ksz else 64, conf) + body + WG_MAIN) if body else (None, "functions not found")
    check("F-4: the key functions can be cut out of wireguard.c and build on the host", bool(exe), err)
    if exe:
        PRIV = "PRIV" * 10 + "PRI="; PUB = "PUBK" * 10 + "PUB="; PSK = "PSKY" * 10 + "PSK="	# 44 characters, the shape of a key
        wglog = os.path.join(td, "wg.log")
        def wgrun(mode, arg="fresh", bad="", tool_there=True):
            if os.path.exists(wglog):
                os.remove(wglog)
            if not tool_there:
                os.rename(tool, tool + ".off")
            env = dict(os.environ)
            env.update({"WGLOG": wglog, "WGMODE": mode, "WGPRIV": PRIV, "WGPUB": PUB, "WGPSK": PSK, "WGBAD": bad,
                        "PATH": bind + os.pathsep + env.get("PATH", "")})
            try:
                r = run([exe, arg], env=env, cwd=td)
            finally:
                if not tool_there:
                    os.rename(tool + ".off", tool)
            o = r.stdout.decode("latin1").split("\n")
            log = open(wglog).read().split("\n") if os.path.exists(wglog) else []
            return ([l[3:] for l in o if l.startswith("NV ")], [l[4:] for l in o if l.startswith("LOG ")],
                    [l[4:] for l in log if l.startswith("CMD ")], [l for l in log if l and not l.startswith("CMD ")], r.returncode, "DONE" in o)
        nv, logs, cmds, other, rc, done = wgrun("ok")
        check("F-4 run: a server key pair, a peer key pair and a pre-shared key are made and stored",
              done and nv == ["wgs1_priv=" + PRIV, "wgs1_pub=" + PUB, "wgs1_c1_priv=" + PRIV, "wgs1_c1_pub=" + PUB, "wgs1_c1_psk=" + PSK] and not logs,
              (nv, logs, rc))
        check("F-4 run: no private or pre-shared key is on any command line - of the key tool or of any other program",
              len(cmds) >= 5 and not [c for c in cmds if PRIV in c or PSK in c or "PRIV" in c or "PSKY" in c], cmds)
        check("F-4 run: the key tool is run five times with its sub-command alone; the private key reaches 'pubkey' on stdin",
              cmds == ["wg genkey", "wg pubkey", "wg genkey", "wg pubkey", "wg genpsk"] and other == ["STDIN " + PRIV] * 2, (cmds, other))
        check("F-4 run: nothing is left on disk (no script, no key file)", os.listdir(conf) == [], os.listdir(conf))
        nv, logs, cmds, other, rc, done = wgrun("ok", "have")
        check("F-4 run: keys that are there are not made again", done and not nv and not cmds and not logs, (nv, cmds, logs))
        BADS = [("43 characters", "A" * 42 + "="), ("44 characters that do not end as a key does", "A" * 44),
                ("a character no key holds", "A" * 20 + ";" + "A" * 22 + "="), ("300 characters", "A" * 299 + "="),
                ("two lines", PRIV + "\n" + PRIV)]
        for what, badv in BADS:
            nv, logs, cmds, other, rc, done = wgrun("bad", bad=badv)
            check("F-4 run: the tool answers %s - nothing is stored, one log line for each key that could not be made" % what,
                  done and not nv and sorted(logs) == ["a key pair could not be made"] * 2 + ["a pre-shared key could not be made"], (nv, logs))
        nv, logs, cmds, other, rc, done = wgrun("empty")
        check("F-4 run: the tool answers nothing - nothing is stored", done and not nv and len(logs) == 3, (nv, logs))
        nv, logs, cmds, other, rc, done = wgrun("nopub")
        check("F-4 run: the public key cannot be made - the private key is not stored either (both or neither)",
              done and nv == ["wgs1_c1_psk=" + PSK] and logs == ["a key pair could not be made"] * 2, (nv, logs))
        nv, logs, cmds, other, rc, done = wgrun("crlf")
        check("F-4 run: a line end of either kind after the key is not part of it", done and len(nv) == 5 and nv[0] == "wgs1_priv=" + PRIV, nv)
        nv, logs, cmds, other, rc, done = wgrun("ok", tool_there=False)
        check("F-4 run: the tool is missing - three log lines, nothing stored, rc goes on",
              done and rc == 0 and not nv and len(logs) == 3, (nv, logs, rc))

    # -------------------------------------------------------------------------------------------- F-5: run
    up = rd("rom", "webs_scripts", "reaper_webs_upgrade.sh")
    ud = rd("rom", "webs_scripts", "reaper_webs_update.sh")
    m = re.search(r"^\t(https://github\.com/[^/\s]+/[^/\s]+/)\*\) ;;", up, re.M)
    CH = m.group(1) if m else ""
    a = up.find('case "$url" in\n\thttps://github.com/'); b = up.find("\n# model guard", a)
    pe = cut(ud, "parse_entry() {\n")
    check("F-5: the address checks can be cut out of the two update scripts", bool(CH) and 0 <= a < b and bool(pe), (bool(CH), a, b, bool(pe)))
    if CH and 0 <= a < b and pe:
        f_up = os.path.join(td, "f5_up.sh"); f_ud = os.path.join(td, "f5_ud.sh")
        wr(f_up, 'fail() { echo "REFUSED $1"; exit 1; }\nfor url in "$@"; do (\n' + up[a:b] + "\necho ACCEPTED\n); done\n")
        wr(f_ud, pe + 'for u in "$@"; do if parse_entry "RT-TEST#A#9.9.9#$u#' + "a" * 64 + '#1000"; then echo ACCEPTED; else echo REFUSED; fi; done\n')
        IMG = "RT-TEST_3006_102.10_Reaper_v9.9.9_nand_squashfs.pkgtb"
        GOOD = ["releases/download/v9.9.9-RT-TEST/" + IMG, "releases/download/v9.9.9/" + IMG]
        DOTS = ["../../other/repo/releases/download/v9/" + IMG, "releases/download/v9/../../../../../other/repo/releases/download/v9/" + IMG,
                "./releases/download/v9/" + IMG, "/releases/download/v9/" + IMG, "releases/download/v9/..", "releases/download/v9/.",
                "releases/download//" + IMG, "releases/download/v9//" + IMG, "releases/./download/v9/" + IMG]
        SHAPE = ["releases/download/v9/sub/" + IMG, "archive/refs/heads/main/" + IMG, "releases/download/v9/", "releases/download/v9",
                 "releases/download/" + IMG, "raw/main/" + IMG, "releases/latest/download/" + IMG, ""]
        for label, sh in SHELLS:
            def ask(script, rels):
                return [l.split(" ")[0] for l in out_of(sh + [script] + [CH + r for r in rels]).split("\n") if l]
            g_up, g_ud = ask(f_up, GOOD), ask(f_ud, GOOD)
            check("F-5 run (%s): a release download address is accepted by the update check and by the upgrade" % label,
                  g_up == ["ACCEPTED"] * len(GOOD) and g_ud == ["ACCEPTED"] * len(GOOD), (g_up, g_ud))
            d_up, d_ud = ask(f_up, DOTS), ask(f_ud, DOTS)
            check("F-5 run (%s): an address with a '.' or '..' segment or an empty one is refused by both (%d shapes)" % (label, len(DOTS)),
                  d_up == ["REFUSED"] * len(DOTS) and d_ud == ["REFUSED"] * len(DOTS), dict(zip(DOTS, zip(d_up, d_ud))))
            s_up = ask(f_up, SHAPE)
            check("F-5 run (%s): the upgrade takes nothing of the channel but releases/download/<tag>/<file> (%d other shapes refused)" % (label, len(SHAPE)),
                  s_up == ["REFUSED"] * len(SHAPE), dict(zip(SHAPE, s_up)))
            o = out_of(sh + [f_up, "https://example.com/x/y/releases/download/v9/" + IMG, CH.replace("https://", "http://") + GOOD[0]]).split("\n")
            check("F-5 run (%s): the channel pin itself still stands (another host, plain http)" % label,
                  [l.split(" ")[0] for l in o if l] == ["REFUSED", "REFUSED"], o)

    # -------------------------------------------------------------------------------------------- D-7: run
    exe, err = build("v6n", V6_MAIN, [os.path.join(SRC, "shared", "reaper_v6names.c"), "-I", os.path.join(SRC, "shared")],
                     ("-std=gnu99", "-O1", "-Wall", "-Wextra"))
    check("D-7: shared/reaper_v6names.c builds on the host", bool(exe), err)
    if exe:
        def v6(line, *asks):
            o = out_of([exe, line] + list(asks)).split("\n")
            return [l.split("|")[1:] for l in o if l.startswith("entry|")], "".join(l[3:] for l in o if l.startswith("ok|"))
        # the MAC the reviewed code made of such a line: the first two letters of the host name in place of the first octet
        MIXED = "dads-macbook-pro1"[:2] + "00:00:5e:00:53:04"[2:]
        MIXED2 = "cafe-espresso-pi3"[:2] + "00:00:5e:00:53:30"[2:]
        ent, ok = v6("dhcp-host=00:00:5e:00:53:04,dads-macbook-pro1,192.0.2.14",
                     "dads-macbook-pro1", "00:00:5e:00:53:04", "192.0.2.14",    # the device the line names
                     "dads-macbook-pro1", "00:00:5e:00:53:99", "192.0.2.77",    # another device, the same name
                     "dads-macbook-pro1", MIXED, "192.0.2.78")                  # a device that took the mixed-up MAC
        check("D-7 run: a 17-character host name that starts with two hex digits leaves the line's MAC as it is",
              ent == [["dads-macbook-pro1", "00:00:5e:00:53:04", "192.0.2.14"]], ent)
        check("D-7 run: so the device the line names may publish that name, and a device with the mixed-up MAC may not", ok == "100", ok)
        ent, ok = v6("dhcp-host=00:00:5e:00:53:04,dads-macbook-pro,192.0.2.14", "dads-macbook-pro", "00:00:5e:00:53:04", "192.0.2.14",
                     "dads-macbook-pro", MIXED, "192.0.2.78")
        check("D-7 run: a 16-character name behaves the same (control)", ent == [["dads-macbook-pro", "00:00:5e:00:53:04", "192.0.2.14"]] and ok == "10", (ent, ok))
        ent, ok = v6("dhcp-host=cafe-espresso-pi3,192.0.2.30", "cafe-espresso-pi3", "00:00:5e:00:53:30", "192.0.2.30",
                     "cafe-espresso-pi3", "00:00:5e:00:53:31", "192.0.2.31", "cafe-espresso-pi3", MIXED2, "192.0.2.32")
        check("D-7 run: a line with no MAC and such a name gets no MAC at all - the entry is decided by its IPv4 address",
              ent == [["cafe-espresso-pi3", "", "192.0.2.30"]] and ok == "100", (ent, ok))
        ent, ok = v6("dhcp-host=00:00:5e:00:53:01,00:00:5E:00:53:02,laptop,192.0.2.20", "laptop", "00:00:5e:00:53:01", "192.0.2.21",
                     "laptop", "00:00:5e:00:53:02", "192.0.2.22", "laptop", "00:00:5e:00:53:03", "192.0.2.23")
        check("D-7 run: a line with two MAC addresses (dnsmasq takes several for one host) lets both publish, and no third",
              ent == [["laptop", "00:00:5e:00:53:01", "192.0.2.20"], ["laptop", "00:00:5e:00:53:02", "192.0.2.20"]] and ok == "110", (ent, ok))
        ent, ok = v6("dhcp-host=00:00:5E:00:53:01,set:00:00:5E:00:53:01,nas,192.0.2.10", "nas", "00:00:5e:00:53:01", "192.0.2.10",
                     "nas", "00:00:5e:00:53:99", "192.0.2.10")
        check("D-7 run: a one-MAC line gives the table it always gave", ent == [["nas", "00:00:5e:00:53:01", "192.0.2.10"]] and ok == "10", (ent, ok))

    # -------------------------------------------------------------------------------------------- D-10: run
    vt = re.search(r"^struct v4name \{[^\n]*\};", rv6, re.M)
    lfb = cut(rv6, "static void lease_file_br(const char *fname, char *br, size_t len)\n{")
    # 2026-12-14 (REAPER-V6N-MTLONCE): read_leases() leaves the network list for lease_file_br() in two file statics
    _mt = re.search(r"#ifdef RTCONFIG_MULTILAN_CFG\nstatic MTLAN_T \*v6n_mtl;\nstatic size_t v6n_mtl_sz;\n#endif\n", rv6)
    lfb = (_mt.group(0) if _mt else "") + lfb
    lo = cut(rv6, "static int lease_of(")
    old_sig = "static int lease_of(const char *mac, int n4)" in lo
    code = (LS_PRE + (vt.group(0) if vt else "") + "\n" + LS_MAIN % (lfb + "\n" + rl.replace('"/var/lib/misc', '"leases') + "\n" + lo)) if vt and rl and lo else ""
    exe, err = build("lease", code, [os.path.join(SRC, "shared", "reaper_v6names.c"), "-I", os.path.join(SRC, "shared")],
                     ("-O1", "-w") + (("-DOLDSIG",) if old_sig else ())) if code else (None, "functions not found")
    check("D-10: the lease reader of rv6names.c can be cut out and builds on the host", bool(exe), err)
    if exe:
        ld = os.path.join(td, "leases"); os.makedirs(ld)
        X = "00:00:5e:00:53:10"
        wr(os.path.join(ld, "dnsmasq.leases"), "86400 %s 192.0.2.10 nas 01:00\n86400 00:00:5e:00:53:11 192.0.2.11 desk *\n" % X)
        wr(os.path.join(ld, "dnsmasq-3.leases"), "86400 %s 198.51.100.10 printer *\n86400 00:00:5e:00:53:20 198.51.100.20 phone *\n" % X)
        wr(os.path.join(ld, "dnsmasq-9.leases"), "86400 00:00:5e:00:53:30 203.0.113.30 ghost *\n")
        wr(os.path.join(ld, "dnsmasq-guest.leases"), "86400 00:00:5e:00:53:31 203.0.113.31 stray *\n")
        wr(os.path.join(ld, "dnsmasq-3x.leases"), "86400 00:00:5e:00:53:32 203.0.113.32 odd *\n")
        wr(os.path.join(ld, "other.leases"), "86400 00:00:5e:00:53:33 203.0.113.33 none *\n")
        ASK = [(X, "br0", "nas"), (X, "br52", "printer"), (X.upper(), "br0", "nas"), ("00:00:5e:00:53:11", "br0", "desk"),
               ("00:00:5e:00:53:11", "br52", "-"), ("00:00:5e:00:53:20", "br52", "phone"), ("00:00:5e:00:53:20", "br0", "-"),
               ("00:00:5e:00:53:30", "br0", "-"), ("00:00:5e:00:53:30", "br52", "-"), ("00:00:5e:00:53:31", "br0", "-"),
               ("00:00:5e:00:53:32", "br52", "-"), (X, "", "-"), (X, "br9", "-")]
        got = out_of([exe] + [v for q in ASK for v in q[:2]], cwd=td).split()
        check("D-10 run: every lease of a dnsmasq lease file is read (7 rows of 5 files; a file of another name is not)",
              got[:1] == ["n4=7"], got[:1])
        check("D-10 run: a main-network device keeps the name of ITS lease when a guest took a lease with its MAC",
              got[1:2] == ["nas"] and got[3:4] == ["nas"], got[1:4])
        check("D-10 run: the same MAC seen on the guest bridge gets the guest lease's name, there and only there", got[2:3] == ["printer"], got[1:4])
        check("D-10 run: a lease names nobody on another bridge; a file of no known network, or a neighbour with no bridge, names nobody",
              got[1:] == [q[2] for q in ASK], dict(zip(["%s@%s" % q[:2] for q in ASK], got[1:])))

    # -------------------------------------------------------------------------------------------- D-9: the rc service, run
    if gkd:
        exe, err = build("gkd", GKD_C % gkd)
        check("D-9: the 'gkd' service builds on the host", bool(exe), err)
        if exe:
            # action (1 stop, 2 start, 3 both), router mode, gk_enable, restore pending, running
            got = out_of([exe, "21100", "31100", "11100", "20100", "21000", "21110", "21101", "20011"])
            check("D-9 run: 'service start_gkd' starts the daemon alone, and only in router mode with Gatekeeper on, "
                  "no settings restore pending and no gkd running; it never touches Gatekeeper's rules",
                  got == "[X:gkd][X:gkd][][][][][][]", got)

    # -------------------------------------------------------------------------------------------- D-8 / D-9: the script parts, run
    TAB = "\t"
    def md5(s):
        return hashlib.md5(s.encode()).hexdigest()
    own_ip = FW_ALLOW.split()[-1] if FW_ALLOW.split() else "192.0.2.99"
    own_ip2 = FW_ALLOW.split()[0] if FW_ALLOW.split() else "192.0.2.98"
    own_name = FW_NAMES.split()[-1] if FW_NAMES.split() else "seed.example"
    HOSTILE = "203.0.113.0/24"
    for label, sh in SHELLS:
        # ---- D-8
        if rv_seeds:
            nseed = [0]
            def seed(lst, appended, marker, consts=True, base="192.0.2.0/24 198.51.100.7"):
                """-> True when the appended entries were adopted into the baseline"""
                nseed[0] += 1
                w = os.path.join(td, "s%s%d" % (label[:1], nseed[0])); j = os.path.join(w, "jffs")
                os.makedirs(os.path.join(j, "rwarden")); os.makedirs(os.path.join(w, "tmp"))
                p = os.path.join(j, "rwarden", lst)
                wr(os.path.join(w, "baseline"), "S%s%s%s%s 25 Dec 10 12:00\n" % (TAB, p, TAB, md5(base)))
                wr(p, base + appended)
                newv = "%s 40 Dec 10 23:00" % md5(base + appended)
                wr(os.path.join(w, "tmp", "review.diff"), "changed%sS%s%s%s%s\n" % (TAB, TAB, p, TAB, newv))
                if marker:
                    wr(os.path.join(j, "rwarden", ".seed_x"), marker + "\n")
                wr(os.path.join(w, "t.sh"),
                   "RV_JFFS='%s'; RV_TMP='%s/tmp'; RV_BASE='%s/baseline'; RV_TAB=$(printf '\\t')\n" % (j, w, w)
                   + ("RV_SEED_ALLOW='%s'\nRV_SEED_DNSALLOW='%s'\n" % (FW_ALLOW, FW_NAMES) if consts else "")
                   + "logger() { case $1 in -p) shift 2;; esac; shift 2; echo \"$*\" >> '%s/log'; }\n" % w + rv_seeds + "_rv_seeds; echo \"rc=$?\"\n")
                o = out_of(sh + [os.path.join(w, "t.sh")], cwd=w)
                basel = open(os.path.join(w, "baseline")).read()
                adopted = "rc=0" in o and newv in basel and open(os.path.join(w, "tmp", "review.diff")).read() == ""
                stays = "rc=1" in o and newv not in basel and "changed" in open(os.path.join(w, "tmp", "review.diff")).read()
                logged = open(os.path.join(w, "log")).read() if os.path.exists(os.path.join(w, "log")) else ""
                return "adopted" if adopted and "adopted, not a change" in logged else "stays" if stays and not logged else "unclear: " + o
            check("D-8 run (%s): the firmware's own entry with its marker is adopted, as before" % label,
                  seed("allow", " " + own_ip, "allow " + own_ip) == "adopted" and seed("allow", " %s %s" % (own_ip2, own_ip), "allow %s %s" % (own_ip2, own_ip)) == "adopted"
                  and seed("dnsallow", " " + own_name, "dnsallow " + own_name, base="lan.example") == "adopted")
            check("D-8 run (%s): an entry that is not the firmware's stays a change even when a marker names it" % label,
                  seed("allow", " " + HOSTILE, "allow " + HOSTILE) == "stays"
                  and seed("dnsallow", " evil.example", "dnsallow evil.example", base="lan.example") == "stays",
                  seed("allow", " " + HOSTILE, "allow " + HOSTILE))
            check("D-8 run (%s): the firmware's entry followed by another one, the marker naming both, stays a change" % label,
                  seed("allow", " %s %s" % (own_ip, HOSTILE), "allow %s %s" % (own_ip, HOSTILE)) == "stays")
            check("D-8 run (%s): an entry of the other list's constants is not taken for this list" % label,
                  seed("dnsallow", " " + own_ip, "dnsallow " + own_ip, base="lan.example") == "stays"
                  and seed("allow", " " + own_name, "allow " + own_name) == "stays")
            check("D-8 run (%s): without a marker nothing is adopted, own entry or not (as before)" % label,
                  seed("allow", " " + own_ip, "") == "stays" and seed("allow", " " + HOSTILE, "") == "stays")
            check("D-8 run (%s): a script without the two lists adopts nothing at all" % label,
                  seed("allow", " " + own_ip, "allow " + own_ip, consts=False) == "stays")
        # ---- D-9
        if keep:
            st = os.path.join(td, "k" + label[:1]); os.makedirs(os.path.join(st, "fwlog")); os.makedirs(os.path.join(st, "jffs"))
            body = keep.replace("/tmp/reaper/", st + "/").replace("/jffs/reaper/", st + "/jffs/")
            drv = os.path.join(st, "tick.sh")
            wr(drv, "ST='%s'\nHEALGRACE=300\n" % st +
               "_nv() { eval \"printf '%s\\n' \\\"\\$NV_$1\\\"\"; }\n_nvc() { _nv \"$1\"; }\n"
               "_ntf() { echo \"ALERT $1: $2\" >> \"$ST/calls\"; }\n"
               "logger() { case $1 in -p) shift 2;; esac; shift 2; echo \"LOG $*\" >> \"$ST/calls\"; }\n"
               "pidof() { [ -f \"$ST/run.$1\" ]; }\n"
               "service() { echo \"SERVICE $1\" >> \"$ST/calls\"; if [ -f \"$ST/works\" ]; then : > \"$ST/run.$(cat \"$ST/works\")\"; fi; return 0; }\n"
               + body)
            def reset(files=None):
                for f in os.listdir(st):
                    p = os.path.join(st, f)
                    if os.path.isfile(p) and f != "tick.sh":
                        os.remove(p)
                for f in ("fwlog/path", "jffs/restore_pending.json"):
                    if os.path.exists(os.path.join(st, f)):
                        os.remove(os.path.join(st, f))
                for f, txt in (files or {}).items():
                    wr(os.path.join(st, f), txt)
            def tick(up, **nv):
                calls = os.path.join(st, "calls")
                if os.path.exists(calls):
                    os.remove(calls)
                env = dict(os.environ); env["UP"] = str(up)
                env.update({"NV_sw_mode": "1", "NV_rconn_names": "0"})
                env.update({"NV_" + k: v for k, v in nv.items()})
                r = run(sh + [drv], env=env, cwd=st)
                lines = open(calls).read().split("\n")[:-1] if os.path.exists(calls) else []
                return lines + (["STDERR " + r.stderr.decode("latin1")[:200]] if r.stderr.strip() else [])
            WHAT = "Gatekeeper: new devices and timed approvals"
            def started(n):
                return ["LOG gkd (%s) was not running with its feature on - started again (%d of 3 this hour)" % (WHAT, n),
                        "ALERT watch-fail: gkd was not running and was started again (%s)" % WHAT, "SERVICE start_gkd"]
            GIVEUP = ["LOG gkd (%s) keeps stopping: it was started 3 times within an hour and is left alone until that hour is over" % WHAT,
                      "ALERT watch-fail: gkd keeps stopping (%s)" % WHAT]
            reset()
            seq = [(up, tick(up, gk_enable="1")) for up in (200, 400, 700, 1000, 1300, 1600, 1900, 2200, 2500, 2800, 3100, 3400, 4400, 4700)]
            want = [[], [], started(1), [], started(2), [], started(3), [], GIVEUP, [], [], [], started(1), []]
            check("D-9 run (%s): Gatekeeper on and its daemon gone for good - nothing inside the boot grace, nothing on the first miss, "
                  "a start on every second tick, three starts, then ONE 'keeps stopping' line and silence until the hour is over" % label,
                  [s[1] for s in seq] == want, [s for s, w in zip(seq, want) if s[1] != w][:2])
            reset({"works": "gkd"})
            a1, a2 = tick(400, gk_enable="1"), tick(700, gk_enable="1")
            a3 = tick(1000, gk_enable="1")
            os.remove(os.path.join(st, "run.gkd"))
            a4, a5 = tick(1300, gk_enable="1"), tick(1600, gk_enable="1")
            check("D-9 run (%s): a start that works is counted once and then it is quiet; the next stop is start 2 of 3" % label,
                  (a1, a2, a3, a4, a5) == ([], started(1), [], [], started(2)), (a1, a2, a3, a4, a5))
            reset()
            a1 = tick(400, gk_enable="1")
            wr(os.path.join(st, "run.gkd"), "")
            a2 = tick(700, gk_enable="1")
            os.remove(os.path.join(st, "run.gkd"))
            a3, a4 = tick(1000, gk_enable="1"), tick(1300, gk_enable="1")
            check("D-9 run (%s): missing on one tick and back on the next is no crash - it takes two ticks in a row" % label,
                  (a1, a2, a3, a4) == ([], [], [], started(1)), (a1, a2, a3, a4))
            reset()
            got = [tick(u, gk_enable="0") for u in (400, 700, 1000)]
            reset({"jffs/restore_pending.json": "{}"})
            got += [tick(u, gk_enable="1") for u in (400, 700, 1000)]
            reset()
            got += [tick(u, gk_enable="1", sw_mode="3") for u in (400, 700, 1000)]
            check("D-9 run (%s): feature off, a settings restore pending, or not router mode - never started" % label, got == [[]] * 9, got)
            reset({"fwlog/path": "nflog\n"})
            a1, a2 = tick(400), tick(700)
            check("D-9 run (%s): the firewall-log collector is started again while the log path needs it - a log line, no alert" % label,
                  a1 == [] and a2 == ["LOG rflogd (the firewall log) was not running with its feature on - started again (1 of 3 this hour)", "SERVICE start_rflog"], a2)
            reset({"fwlog/path": "syslog\n"})
            got = [tick(400), tick(700)]
            reset({"v6n.run": "1"})   # 2026-12-27 REAPER-V6N-ONDEMAND: the IPv6 names daemon marked itself running
            a1, a2 = tick(400, rconn_names=""), tick(700, rconn_names="")
            b1, b2 = tick(1000, rtraf_enable="1", rchq_enable="1", reaper_dns_v6names="1", amas_bh_park="1"), \
                     tick(1300, rtraf_enable="1", rchq_enable="1", reaper_dns_v6names="1", amas_bh_park="1")
            check("D-9 run (%s): the names daemon counts as on unless it is switched off; the other four follow their switches" % label,
                  got == [[], []] and a1 == [] and [l for l in a2 if l.startswith("SERVICE")] == ["SERVICE start_rdnsmap"] and b1 == []
                  and [l for l in b2 if l.startswith("SERVICE")] == ["SERVICE start_rtraf", "SERVICE start_rchqd", "SERVICE start_rv6names", "SERVICE start_amaspark"]
                  and not [l for l in a2 + b2 if l.startswith("ALERT")], (got, a2, b2))
            reset()
            v = [tick(u, reaper_dns_v6names="1") for u in (400, 700, 1000)]
            check("D-9 run (%s): the IPv6 names daemon without its mark (it left because IPv6 is off) is never started" % label,
                  not [l for t3 in v for l in t3 if "rv6names" in l], v)
            reset({"keep.gkd.n": "junk here\n"})
            a1, a2 = tick(400, gk_enable="1"), tick(700, gk_enable="1")
            reset({"keep.gkd.n": "5000 3\n"})
            b1, b2 = tick(400, gk_enable="1"), tick(700, gk_enable="1")
            check("D-9 run (%s): a state file that holds no numbers, or one from a later uptime, starts a new hour" % label,
                  (a1, a2, b1, b2) == ([], started(1), [], started(1)), (a2, b2))

# ---- the write of the private key to the key tool cannot end rc (REAPER-WG-KEYGEN-PIPE)
# A tool that is gone before it reads (it could not be run) would answer the write with SIGPIPE; inside rc that
# signal's handler is the fatal one. The signal is ignored for the two writes only, and put back.
_k = wg[wg.find("static int reaper_wg_key("):]
_k = _k[:_k.find("\n}\n")]
_a = _k.find("sigaction(SIGPIPE, &ign, &was);"); _b = _k.find("write(pi[1], in, strlen(in))"); _c = _k.find("sigaction(SIGPIPE, &was, NULL);")
check("F-4: the private key is written to the key tool with SIGPIPE ignored, and the old handling is put back after",
      "ign.sa_handler = SIG_IGN;" in _k and 0 < _a < _b < _c, (_a, _b, _c))

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
