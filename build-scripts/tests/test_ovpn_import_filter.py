#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenVPN client import: lines of the file that run a program are left out (CVE-2024-0401, 2026-12-29).

WHY THIS EXISTS. The importer (libovpn/openvpn_options.c) copies every line that has no field of its own into the
client's custom settings, and the client is started with script-security 2. A profile from someone else could
therefore carry "up /some/program" and have it run as root when the client starts. From v4.5.1 the import leaves out
- lines that run a program, load code, change how the client's own scripts are found or run, write a file at a path
  the file names, or open the control port;
- lines that OpenVPN would not read back the way the importer read them. The custom settings are written out and
  parsed a second time, so a quoted or escaped word, a block between tags, or a line that grows past the line length
  could turn into another option on the second reading.
The page shows the names (vpn_upload_skip), the log keeps them. A line typed by hand is not touched.

WHAT IT DOES. Compiles the REAL openvpn_options.c on the build host against stand-in headers, imports small profiles
with it and reads the custom settings that come out:
- an ordinary provider profile comes through whole, nothing is reported;
- every option on the list is left out, bare and with "--" in front;
- the ways around a first-word test are closed: "setenv opt", escaped and nested quotes, a tab inside quotes, a
  block between tags, a line break carried by a backslash, a line that grows past 254 characters when written out,
  a source line longer than the reader's buffer, a risky "setenv" name, the control port;
- a second reading of what was written, done the way OpenVPN reads a file (256-byte lines), finds no refused option;
- a line with more words than the reader's list holds does not run past its end (the importer asked the line
  reader for all 16 places and left none for the end mark);
- the words the line reader allocates are freed (they never were: the web server lost that memory at every import);
- the names are listed once each, the count is of lines, and the next clean import empties the list;
- the list is compared with the option table of the OpenVPN source in the tree: every option that takes a script
  or a plug-in there is on it (one reviewed exception);
- the page and the 25 language packs carry the notice; no pack lost a line (packs are read by line position);
- three mutations: with the test taken out of the same source, the bad line arrives (so the checks are real).
Exit 0 pass, 1 fail, 77 skipped (pass release/src/router as argv[1] or REAPER_ROUTER_SRC; needs a host C compiler).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
OPT = os.path.join(SRC, "libovpn", "openvpn_options.c") if SRC else ""
if not SRC or not os.path.isfile(OPT):
    print("SKIP: no router source tree with libovpn/openvpn_options.c"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:700] if detail else ""))

SHARED_H = r'''
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define strlcpy t_strlcpy
#define strlcat t_strlcat
size_t t_strlcpy(char *d, const char *s, size_t n);
size_t t_strlcat(char *d, const char *s, size_t n);
void logmessage(const char *tag, const char *fmt, ...);
#define _dprintf(...) do { } while (0)
#define PEM_START_TAG "-----BEGIN"
int nvram_set(const char *k, const char *v);
int nvram_set_int(const char *k, int v);
char *nvram_safe_get(const char *k);
int nvram_get_int(const char *k);
int nvram_match(const char *k, const char *v);
int nvram_pf_set(const char *pf, const char *k, const char *v);
int nvram_pf_set_int(const char *pf, const char *k, int v);
char *nvram_pf_safe_get(const char *pf, const char *k);
int nvram_pf_get_int(const char *pf, const char *k);
int nvram_pf_match(const char *pf, const char *k, const char *v);
char *strcat_r(const char *a, const char *b, char *buf);
'''
CONFIG_H = r'''
typedef enum { OVPN_TYPE_CLIENT = 0, OVPN_TYPE_SERVER } ovpn_type_t;
typedef enum { OVPN_CLIENT_STATIC = 0, OVPN_CLIENT_CA, OVPN_CLIENT_CERT, OVPN_CLIENT_KEY, OVPN_CLIENT_CRL,
               OVPN_CLIENT_EXTRA, OVPN_SERVER_STATIC, OVPN_SERVER_CA, OVPN_SERVER_CA_KEY, OVPN_SERVER_CERT,
               OVPN_SERVER_KEY, OVPN_SERVER_DH, OVPN_SERVER_CRL, OVPN_SERVER_CLIENT_CERT, OVPN_SERVER_CLIENT_KEY,
               OVPN_SERVER_CA_EXTRA, OVPN_SERVER_EXTRA } ovpn_key_t;
int set_ovpn_key(ovpn_type_t type, int unit, ovpn_key_t key_type, char *buf, char *path);
int ovpn_key_exists(ovpn_type_t type, int unit, ovpn_key_t key_type);
char *get_ovpn_custom(ovpn_type_t type, int unit, char *buffer, int bufferlen);
int set_ovpn_custom(ovpn_type_t type, int unit, char *buffer);
'''
LOG_H = r'''
#include <stdarg.h>
#include <stdio.h>
#define LOG_WARNING 4
extern char t_log[1024];
static inline void reaper_log(int level, const char *tag, const char *fmt, ...)
{
	va_list a; int n = snprintf(t_log, sizeof(t_log), "<%d>%s: ", level, tag);
	va_start(a, fmt); vsnprintf(t_log + n, sizeof(t_log) - n, fmt, a); va_end(a);
}
'''
HARNESS = r'''
#include "%s"
char t_log[1024];
static char t_custom[8192];
static struct { char k[64]; char v[512]; } t_nv[128]; static int t_nn;
size_t t_strlcpy(char *d, const char *s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
size_t t_strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l >= n) return l + strlen(s); return l + t_strlcpy(d + l, s, n - l); }
void logmessage(const char *tag, const char *fmt, ...) { (void)tag; (void)fmt; }
int nvram_set(const char *k, const char *v) { int i; for (i = 0; i < t_nn; i++) if (!strcmp(t_nv[i].k, k)) break;
	if (i == t_nn) { if (t_nn == 128) return -1; t_nn++; snprintf(t_nv[i].k, sizeof(t_nv[i].k), "%%s", k); }
	snprintf(t_nv[i].v, sizeof(t_nv[i].v), "%%s", v ? v : ""); return 0; }
char *nvram_safe_get(const char *k) { int i; for (i = 0; i < t_nn; i++) if (!strcmp(t_nv[i].k, k)) return t_nv[i].v; return ""; }
int nvram_set_int(const char *k, int v) { char b[16]; snprintf(b, sizeof(b), "%%d", v); return nvram_set(k, b); }
int nvram_get_int(const char *k) { return atoi(nvram_safe_get(k)); }
int nvram_match(const char *k, const char *v) { return !strcmp(nvram_safe_get(k), v); }
char *strcat_r(const char *a, const char *b, char *buf) { strcpy(buf, a); strcat(buf, b); return buf; }
int nvram_pf_set(const char *pf, const char *k, const char *v) { char b[128]; return nvram_set(strcat_r(pf, k, b), v); }
int nvram_pf_set_int(const char *pf, const char *k, int v) { char b[128]; return nvram_set_int(strcat_r(pf, k, b), v); }
char *nvram_pf_safe_get(const char *pf, const char *k) { char b[128]; return nvram_safe_get(strcat_r(pf, k, b)); }
int nvram_pf_get_int(const char *pf, const char *k) { return atoi(nvram_pf_safe_get(pf, k)); }
int nvram_pf_match(const char *pf, const char *k, const char *v) { return !strcmp(nvram_pf_safe_get(pf, k), v); }
int set_ovpn_key(ovpn_type_t t, int u, ovpn_key_t k, char *b, char *p) { (void)t; (void)u; (void)k; (void)b; (void)p; return 0; }
int ovpn_key_exists(ovpn_type_t t, int u, ovpn_key_t k) { (void)t; (void)u; (void)k; return 1; }
char *get_ovpn_custom(ovpn_type_t t, int u, char *b, int l) { (void)t; (void)u; snprintf(b, l, "%%s", t_custom); return b; }
int set_ovpn_custom(ovpn_type_t t, int u, char *b) { (void)t; (void)u; snprintf(t_custom, sizeof(t_custom), "%%s", b); return 0; }

/* read the written custom settings the way OpenVPN reads a file: 256-byte lines, each parsed on its own */
static int reread(void)
{
	char line[256], *p[MAX_PARMS]; const char *s = t_custom; int bad = 0, n = 0;
	while (*s) {
		int i = 0;
		while (*s && i < 255) { line[i++] = *s; if (*s++ == '\n') break; }
		line[i] = 0;
		memset(p, 0, sizeof(p));
		if (parse_line(line, p, MAX_PARMS, ++n) && p[0]) {
			bypass_doubledash(&p[0]);
			if (reaper_ovpn_import_refused(p)) { bad++; printf("REREAD-REFUSED=%%s\n", p[0]); }
		}
	}
	return bad;
}
int main(int argc, char **argv)
{
	int i;
	for (i = 1; i < argc; i++) {
		t_log[0] = 0;
		read_config_file(argv[i], 1);
		printf("SKIP=%%s\nLOG=%%s\n", nvram_safe_get("vpn_upload_skip"), t_log);
	}
	printf("REREAD=%%d\nCUSTOM-BEGIN\n%%s\nCUSTOM-END\n", reread(), t_custom);
	return 0;
}
'''
td = tempfile.mkdtemp(prefix="ovimp-")
def build(name, text):
    inc = os.path.join(td, name + "_inc"); os.makedirs(inc)
    for f, body in (("shared.h", SHARED_H), ("shutils.h", ""), ("bcmnvram.h", ""), ("openvpn_config.h", CONFIG_H),
                    ("reaper_log.h", LOG_H)):
        open(os.path.join(inc, f), "w").write(body)
    shutil.copy(os.path.join(SRC, "libovpn", "openvpn_options.h"), inc)
    src = os.path.join(td, name + "_options.c"); open(src, "w", encoding="utf-8").write(text)
    c = os.path.join(td, name + ".c"); open(c, "w").write(HARNESS % src.replace("\\", "/"))
    exe = os.path.join(td, name)
    r = subprocess.run([CC, "-std=gnu99", "-w", "-I" + inc, "-o", exe, c], capture_output=True, text=True)
    return (exe if r.returncode == 0 else None), r.stderr[:1200]
class Res:
    def __init__(self, out):
        self.out = out
        self.skips = re.findall(r"^SKIP=(.*)$", out, re.M)
        self.logs = re.findall(r"^LOG=(.*)$", out, re.M)
        m = re.search(r"^REREAD=(\d+)$", out, re.M); self.reread = int(m.group(1)) if m else -1
        m = re.search(r"CUSTOM-BEGIN\n(.*)\nCUSTOM-END", out, re.S); self.custom = m.group(1) if m else "<none>"
        self.lines = [l for l in self.custom.split("\n") if l]
        self.skip = self.skips[-1] if self.skips else "<none>"
nfile = [0]
def imp(exe, *profiles):
    paths = []
    for body in profiles:
        nfile[0] += 1; p = os.path.join(td, "p%d.ovpn" % nfile[0])
        open(p, "wb").write(body if isinstance(body, bytes) else body.encode("utf-8")); paths.append(p)
    r = subprocess.run([exe] + paths, capture_output=True, text=True, timeout=30)
    return Res(r.stdout if r.returncode == 0 else "<exit %d>" % r.returncode)

GOOD = """client
dev tun
proto udp
remote vpn.example.net 1194
resolv-retry infinite
remote-cert-tls server
auth SHA512
tun-mtu 1500
setenv CLIENT_CERT 0
setenv opt block-outside-dns
setenv UV_PLAT router
setenv-safe NOTE hello
pull-filter ignore "dhcp-option DNS6"
up-restart
<ca>
-----BEGIN CERTIFICATE-----
MIIB
-----END CERTIFICATE-----
</ca>
"""
KEEP = ["resolv-retry infinite", "remote-cert-tls server", "tun-mtu 1500", "setenv CLIENT_CERT 0",
        "setenv opt block-outside-dns", "setenv UV_PLAT router", "setenv-safe NOTE hello",
        'pull-filter ignore "dhcp-option DNS6"', "up-restart"]

try:
    text = open(OPT, encoding="utf-8").read()
    m = re.search(r"reaper_ovpn_deny\[\] = \{(.*?)\n\};", text, re.S)
    deny = re.findall(r'"([a-z0-9-]+)"', re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)) if m else []
    check("the source holds the list of options an import leaves out (%d names)" % len(deny), len(deny) >= 25)
    exe, err = build("real", text)
    check("the real importer compiles on the build host", bool(exe), err)
    if exe:
        print("-- an ordinary profile")
        r = imp(exe, GOOD)
        check("every line without a field of its own arrives in the custom settings", all(k in r.lines for k in KEEP),
              r.custom)
        check("nothing is reported and no log line is written", r.skip == "" and r.logs == [""], (r.skip, r.logs))
        check("a second reading of the result finds nothing to refuse", r.reread == 0, r.out)

        print("-- the listed options")
        bad = []
        for d in deny + ["management", "management-client-user", "management-external-key"]:
            for form in (d + " /tmp/x 1\n", "--" + d + " /tmp/x 1\n"):
                r = imp(exe, "client\nverb 3\n" + form)
                if "/tmp/x" in r.custom or r.skip != d or r.reread != 0: bad.append((form.strip(), r.skip, r.custom))
        check("each of them is left out and named, bare and with -- in front (%d options)" % (len(deny) + 3), not bad, bad[:3])

        print("-- ways around a first-word test")
        # 11 words that each grow by one character when written out (a\ b -> "a b"); the filler is sized so that
        # the first 255 characters of the written line end just in front of "up"
        pad = 255 - len("echo " + '"a b" ' * 11) - 1
        grow = "echo " + "a\\ b " * 11 + "c" * pad + " up /tmp/x\n"
        cases = [
            ("setenv opt",                       "setenv opt up /tmp/x\n"),
            ("escaped quotes round the name",    '\\"up\\" /tmp/x\n'),
            ("apostrophes inside quotes",        "\"'up'\" /tmp/x\n"),
            ("a tab inside quotes",              '"up\t/tmp/x"\n'),
            ("a block between tags",             "<echo>\nhello\nup /tmp/x\n</echo>\n"),
            ("a connection block",               "<connection>\nremote a.example.net 1194\nup /tmp/x\n</connection>\n"),
            ("a line break carried by a backslash", "echo hello\\\nverb 3\n"),
            ("a line that grows past the line length when written out", grow),
            ("a source line longer than the reader's buffer", "echo " + "d" * 250 + " up /tmp/x\n"),
            ("setenv LD_PRELOAD",                "setenv LD_PRELOAD /tmp/x\n"),
            ("setenv PATH",                      "setenv PATH /tmp/x\n"),
            ("setenv opt setenv PATH",           "setenv opt setenv PATH /tmp/x\n"),
            ("a quoted first word with a space", '"up /tmp/x" y\n'),
            ("a first word that is not a name",  "up;x /tmp/x\n"),
            # 2027-01-01 (pre-release review B-1, B-2, B-9): OpenVPN strips "--" from a name when it reads the client's
            # file, so a name that keeps dashes after the import's own strip is the option again; an empty word is written
            # out as nothing; a word that starts with # or ; is written without quotes and starts a comment
            ("four dashes",                      "----up /tmp/x\n"),
            ("four dashes, script-security",     "----script-security 3\n"),
            ("four dashes, the control port",    "----management 0.0.0.0 5555\n"),
            ("an empty first word",              '"" up /tmp/x\n'),
            ("an empty first word, apostrophes", "'' up /tmp/x\n"),
            ("setenv opt and an empty word",     'setenv opt "" up /tmp/x\n'),
            ("an empty word in the middle",      'echo "" hello\n'),
            ("a word that starts a comment",     'echo "#x" hello\n'),
            ("a key file written at a path",     "genkey secret /jffs/scripts/firewall-start\n"),
            ("a one-shot mode",                  "show-ciphers\n"),
            # second review 2027-01-01 (B2-2): the two that print and end the client
            ("a one-shot mode, the help text",   "help\n"),
            ("a one-shot mode, the version",     "version\n"),
        ]
        for name, body in cases:
            r = imp(exe, "client\nverb 3\n" + body)
            ok = r.reread == 0 and not any(re.match(r"\s*(--)?[\"']*up[\"']*(\s|$)", l) for l in r.lines) \
                and not any("LD_PRELOAD" in l or "PATH" in l for l in r.lines) and r.skip not in ("", "<none>") \
                and not any(re.match(r"\s*-*(genkey|show-ciphers|help|version|management|script-security|echo)\b", l) for l in r.lines if name[:4] in ("four", "a ke", "a on", "an e", "a wo"))
            check("closed: " + name, ok, (r.skip, r.custom[-300:]))
        # third review 2027-01-01 (B3-1): lines that make OpenVPN read a file the profile names and send its first two lines
        # (a user name and a password are expected there) to a host the profile names
        for name, body, word in (("a sign-in file for an HTTP proxy",                 "http-proxy proxy.example 8080 /etc/shadow basic\n", "http-proxy"),
                                 ("a sign-in file for an HTTP proxy, no method",      "http-proxy proxy.example 8080 /etc/openvpn/client2/auth\n", "http-proxy"),
                                 ("... the console in its place",                     "http-proxy proxy.example 8080 stdin\n", "http-proxy"),
                                 ("the proxy sign-in file as a line of its own",      "http-proxy-user-pass /etc/shadow\n", "http-proxy-user-pass"),
                                 ("a sign-in file for a SOCKS proxy",                 "socks-proxy proxy.example 1080 /etc/shadow\n", "socks-proxy"),
                                 ("the server sign-in file behind setenv opt",        "setenv opt auth-user-pass /etc/shadow\n", "auth-user-pass"),
                                 ("a proxy sign-in file behind setenv opt",           "setenv opt http-proxy proxy.example 8080 /etc/shadow\n", "http-proxy"),
                                 ("a SOCKS sign-in file behind setenv opt",           "setenv opt socks-proxy proxy.example 1080 /etc/shadow\n", "socks-proxy")):
            r = imp(exe, "client\nverb 3\n" + body)
            check("closed: a file of the router sent out - " + name, r.reread == 0 and r.skip == word and not any("shadow" in l or "auth" in l or "stdin" in l or "proxy" in l for l in r.lines), (r.skip, r.lines))
        for body in ("http-proxy proxy.example 8080", "http-proxy proxy.example 8080 auto", "http-proxy proxy.example 8080 auto-nct basic",
                     "socks-proxy proxy.example 1080", "socks-proxy proxy.example", "http-proxy-option AGENT x"):
            r = imp(exe, "client\nverb 3\n" + body + "\n")
            check("kept: a proxy line that names no file (%s)" % body, r.reread == 0 and r.skip == "" and body in r.lines, (r.skip, r.lines))
        r = imp(exe, "client\nverb 3\nauth-user-pass\n")
        check("kept: the sign-in switch of the page (auth-user-pass alone is a field, nothing is left out)", r.skip == "" and not any("auth-user-pass" in l for l in r.lines), (r.skip, r.lines))
        check("the growing line really is under the limit as written in the file and over it as written out",
              len(grow) - 1 <= 254 and len(grow) - 1 + 11 > 254 and len(grow.replace("\\ ", "_").split()) == 15, len(grow))

        print("-- a line with more words than the reader holds")
        r = imp(exe, "client\necho " + " ".join("w%d" % i for i in range(1, 30)) + "\n")
        check("the reader keeps its end mark: 15 words arrive, the rest of the line is dropped",
              ("echo " + " ".join("w%d" % i for i in range(1, 15))) in r.lines and r.skip == "", r.custom)
        check("the importer asks the line reader for one word less than the list holds",
              "parse_line (line + offset, p, SIZE (p) - 1, line_num)" in text)
        loop = text[text.index("while (fgets(line, sizeof (line), fp))"):text.index("fclose (fp);")]
        check("the words of a line are freed once it is dealt with, the three strings of a block too",
              "memcpy (word, p, sizeof (word));" in loop and "free (word[w]);" in loop
              and all(("free (p[%d]);" % i) in loop for i in (0, 1, 2)))

        print("-- the report")
        r = imp(exe, "client\nup /tmp/a\nplugin /tmp/b.so\nup /tmp/c\nremote-cert-tls server\n")
        check("names are listed once each, in the order met", r.skip == "up plugin", r.skip)
        check("the log line counts lines and carries the names", "3 line(s)" in r.logs[-1] and r.logs[-1].endswith(": up plugin")
              and r.logs[-1].startswith("<4>OVPN: Import for client 1:"), r.logs)
        check("the harmless line of the same file still arrives", "remote-cert-tls server" in r.lines, r.custom)
        r = imp(exe, "client\nup /tmp/a\n", GOOD)
        check("the next clean import empties the list", r.skips == ["up", ""], r.skips)
        r = imp(exe, "client\n" + "".join("%s%d-x /tmp/x\n" % ("up\\\"", i) for i in range(40)))
        check("a file with many refused lines cannot overrun the name list", r.skip != "<none>" and len(r.skip) < 200
              and "40 line(s)" in r.logs[-1], (len(r.skip), r.logs))

        print("-- mutations")
        call = "if ((refused = reaper_ovpn_import_refused(p)) != NULL) {"
        mu, err = build("m1", text.replace(call, "if (0 && (refused = reaper_ovpn_import_refused(p)) != NULL) {"))
        check("MUTATION: without the test in add_custom() the script line arrives",
              text.count(call) == 1 and mu and "up /tmp/x" in imp(mu, "client\nup /tmp/x\n").lines, err)
        plain = "if (!p[i][0] || p[i][0] == '#' || p[i][0] == ';' || !reaper_ovpn_word_plain(p[i]))"   # 2027-01-01: the whole word test
        mu, err = build("m2", text.replace(plain, "if (0)"))
        r2 = imp(mu, "client\n<echo>\nhello\nup /tmp/x\n</echo>\n") if mu else None
        check("MUTATION: without the plain-word test a line inside a block is read back as the option",
              text.count(plain) == 1 and mu and r2.reread == 1 and "up /tmp/x" in r2.lines, err or r2.out)
        dash = "if (!o[0] || o[0] == '-' || (p[k] && strlen(o) != (size_t)n))"
        mu, err = build("m4", text.replace(dash, "if (p[k] && strlen(o) != (size_t)n)"))
        r4 = imp(mu, "client\n----up /tmp/x\n") if mu else None
        check("MUTATION: without the dash test, a name with four dashes is read back as the option",
              text.count(dash) == 1 and mu and r4.reread == 1, err or r4.out)
        lim = "if (len > REAPER_OVPN_LINE_MAX + 1)"
        mu, err = build("m3", text.replace(lim, "if (0)"))
        r3 = imp(mu, "client\n" + grow) if mu else None
        check("MUTATION: without the length test the tail of the long line is read back as the option",
              text.count(lim) == 1 and mu and r3.reread == 1, err or r3.out)

    print("-- the list against the OpenVPN source in the tree")
    oo = os.path.join(SRC, "openvpn", "src", "openvpn", "options.c")
    if os.path.isfile(oo):
        ot = open(oo, encoding="utf-8", errors="replace").read()
        heads = [(m.start(), m.group(0)) for m in re.finditer(r"else if \(([^{;]*?streq\(p\[0\], \"[a-z0-9-]+\"\)[^{;]*?)\)\s*\{", ot, re.S)]
        risky = set()
        for pos, head in heads:
            j = pos + len(head) - 1; depth = 0; k = j           # the head's own block, brace to brace
            while k < len(ot):
                if ot[k] == "{": depth += 1
                elif ot[k] == "}":
                    depth -= 1
                    if depth == 0: break
                k += 1
            body = ot[pos:k]
            if re.search(r"OPT_P_SCRIPT|OPT_P_PLUGIN|set_user_script\(", body):
                risky.update(re.findall(r'streq\(p\[0\], "([a-z0-9-]+)"\)', head))
        reviewed = {"route-noexec"}       # switches route setting off; takes no program
        # 2027-01-01 (B-2): options that write a file at a path the file names, or only make the client do one job and exit
        for o in ("genkey", "mktun", "rmtun", "test-crypto", "show-ciphers", "show-digests", "show-engines", "show-tls", "show-curves", "show-groups", "show-gateway", "show-pkcs11-ids", "help", "version"):
            check("%s exists in OpenVPN and is on the list" % o, re.search(r'streq\(p\[0\], "%s"\)' % re.escape(o), ot) is not None and o in deny)
        check("the option table was read (%d options take a script or a plug-in)" % len(risky), len(risky) >= 10, sorted(risky))
        check("every one of them is on the list", not (risky - set(deny) - reviewed), sorted(risky - set(deny) - reviewed))
        for o in ("iproute", "config", "cd", "chroot", "script-security", "log", "log-append", "writepid", "status"):
            if not re.search(r'streq\(p\[0\], "%s"\)' % re.escape(o), ot): fails.append("OpenVPN no longer has option " + o)
        check("the options listed for other reasons still exist there", not [f for f in fails if f.startswith("OpenVPN no longer")])
    else:
        print("note: no openvpn source in this tree - the comparison was left out")

    print("-- page and language packs")
    page = open(os.path.join(SRC, "www", "Reaper_VPNClient.asp"), encoding="utf-8").read()
    check("the page reads the list after an import and shows it", "pollKey('vpn_upload_skip'" in page and "<#RVCL_167#>" in page)
    packs = sorted(f for f in os.listdir(os.path.join(SRC, "www")) if re.fullmatch(r"[A-Z]{2}\.dict", f))
    en = open(os.path.join(SRC, "www", "EN.dict"), "rb").read().split(b"\n")
    idx = [i for i, l in enumerate(en) if l.startswith(b"RVCL_167=")]
    badp = []
    for f in packs:
        ls = open(os.path.join(SRC, "www", f), "rb").read().split(b"\n")
        if len(idx) != 1 or len(ls) != len(en) or not ls[idx[0]].startswith(b"RVCL_167=") or len(ls[idx[0]]) < 60 \
           or b"`" in ls[idx[0]] or b"${" in ls[idx[0]]: badp.append(f)
    check("all %d packs carry the notice on the same line, none lost a line" % len(packs), len(packs) == 25 and not badp, badp)
finally:
    shutil.rmtree(td, ignore_errors=True)

print("\n%d check(s) failed" % len(fails) if fails else "\nall checks passed")
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
