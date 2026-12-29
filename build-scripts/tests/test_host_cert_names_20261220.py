#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Web server: the names in the served certificate count as the router's own (2026-12-20, field report R1).

WHY THIS EXISTS. A tester reaches the router as router.<their domain>, served with a Let's Encrypt certificate for
that name, and the host-name note (httpd.c, REAPER-HOST-NAME-LOG) logged their own name as a foreign one. The note
now also accepts every name of the certificate the HTTPS listener serves: REAPER-HOST-CERT-NAMES in httpd/web.c reads
the subject CN and the DNS subject-alternative names once per certificate file (inode, size, mtime), never per
request. A wildcard matches one label only.

WHAT IT DOES. Takes the marked block out of web.c, builds it for this machine against the system OpenSSL with
HTTPD_CERT pointed at a scratch file, makes real certificates with the openssl command, and runs the cases: CN, SAN,
wildcard depth, an IP SAN that is not a name, a changed certificate, a removed one, the build without HTTPS.
Exit 0 pass, 1 fail, 77 skipped (no router tree, gcc, OpenSSL headers or openssl command).
"""
import os, re, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("gcc") or not shutil.which("openssl") or not os.path.isfile("/usr/include/openssl/x509v3.h"):
    print("SKIP: no gcc, openssl command or OpenSSL headers"); sys.exit(77)
web = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8", errors="replace").read()
httpd = open(os.path.join(SRC, "httpd", "httpd.c"), encoding="utf-8", errors="replace").read()
hdr = open(os.path.join(SRC, "httpd", "httpd.h"), encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

a, b = web.find("/* REAPER-HOST-CERT-NAMES: begin"), web.find("/* REAPER-HOST-CERT-NAMES: end */")
blk = web[a:b] if 0 <= a < b else ""
check("the marked block is in web.c", bool(blk))
check("it is declared in httpd.h and called by the host-name note in httpd.c",
      "extern int reaper_cert_has_name(const char *h);" in hdr and "reaper_cert_has_name(h)" in httpd)
check("the block reads the file only when inode, size or mtime changed (never per request)",
      "st.st_ino != reaper_certn.ino || st.st_size != reaper_certn.size || st.st_mtime != reaper_certn.mtime" in blk)
check("the block has a stand-in for a build without HTTPS", "#else\nint reaper_cert_has_name(const char *h)\n{\n\t(void)h;\n\treturn 0;\n}\n#endif" in blk)
if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)

HARNESS = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <time.h>
#include <sys/stat.h>
#include <openssl/x509.h>
#include <openssl/pem.h>
#include <openssl/x509v3.h>
#include <openssl/opensslv.h>
#define HTTPD_CERT "%(cert)s"
%(blk)s
int main(int argc, char **argv)
{
	int i;
	for (i = 1; i < argc; i++)
		printf("%%s=%%d\n", argv[i], reaper_cert_has_name(argv[i]));
	return 0;
}
'''
T = tempfile.mkdtemp(prefix="hcn_")
try:
    cert = os.path.join(T, "cert.pem")
    def mk(out, cn, san):
        r = subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", os.path.join(T, "k.pem"),
                            "-out", out, "-days", "2", "-subj", "/CN=" + cn] + (["-addext", "subjectAltName=" + san] if san else []),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r.returncode == 0
    def build(extra):
        c = os.path.join(T, "t.c")
        open(c, "w", encoding="utf-8").write(HARNESS % {"cert": cert, "blk": blk})
        exe = os.path.join(T, "t")
        r = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra"] + extra + ["-o", exe, c, "-lcrypto"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        return r, exe
    def ask(exe, *names):
        # one process = one cache: the names are asked in order, so a file change between runs is a new process;
        # the in-process reload is tested by the "swap" helper below
        out = subprocess.run([exe] + list(names), stdout=subprocess.PIPE).stdout.decode()
        return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)

    r, exe = build(["-DRTCONFIG_HTTPS"])
    check("the block builds for this machine with no warning", r.returncode == 0 and not r.stdout.strip(), r.stdout.decode("utf-8", "replace"))
    if r.returncode == 0:
        check("a test certificate is made", mk(cert, "router.example.net", "DNS:router.example.net,DNS:*.lan.example.net,DNS:gw.example.org,IP:192.168.50.1"))
        A = ask(exe, "router.example.net", "ROUTER.EXAMPLE.NET", "gw.example.org", "a.lan.example.net", "A.Lan.Example.Net",
                "lan.example.net", "a.b.lan.example.net", "example.net", "www.router.example.net", "192.168.50.1", "other.example", "")
        for n in ("router.example.net", "ROUTER.EXAMPLE.NET", "gw.example.org", "a.lan.example.net", "A.Lan.Example.Net"):
            check("%r is named by the certificate (CN, SAN, wildcard, any case)" % n, A.get(n) == "1", A)
        for n in ("lan.example.net", "a.b.lan.example.net", "example.net", "www.router.example.net", "192.168.50.1", "other.example", ""):
            check("%r is not (wildcard one label only, no parent / child, an IP SAN is no name, empty)" % n, A.get(n) == "0", A)

        check("a certificate with only a CN is made", mk(cert, "only-cn.example.com", ""))
        B = ask(exe, "only-cn.example.com", "router.example.net")
        check("the CN alone counts; the old certificate's names are gone", B.get("only-cn.example.com") == "1" and B.get("router.example.net") == "0", B)

        os.remove(cert)
        C = ask(exe, "only-cn.example.com")
        check("no certificate file: nothing counts", C.get("only-cn.example.com") == "0", C)

        # the in-process reload: a helper that swaps the file between two questions
        SWAP = HARNESS.replace("int main(int argc, char **argv)\n{", "int main(int argc, char **argv)\n{\n\tif (argc > 3) { printf(\"first=%%d\\n\", reaper_cert_has_name(argv[1])); rename(argv[3], HTTPD_CERT); printf(\"second=%%d\\n\", reaper_cert_has_name(argv[2])); printf(\"old=%%d\\n\", reaper_cert_has_name(argv[1])); return 0; }")
        mk(cert, "one.example.com", "DNS:one.example.com")
        alt = os.path.join(T, "alt.pem"); mk(alt, "two.example.com", "DNS:two.example.com")
        c = os.path.join(T, "s.c"); open(c, "w", encoding="utf-8").write(SWAP % {"cert": cert, "blk": blk})
        exe2 = os.path.join(T, "s")
        r2 = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-DRTCONFIG_HTTPS", "-o", exe2, c, "-lcrypto"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        check("the swap helper builds", r2.returncode == 0, r2.stdout.decode("utf-8", "replace"))
        if r2.returncode == 0:
            out = subprocess.run([exe2, "one.example.com", "two.example.com", alt], stdout=subprocess.PIPE).stdout.decode()
            S = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
            check("a certificate replaced while the server runs is read again (new name in, old name out)",
                  S == {"first": "1", "second": "1", "old": "0"}, S)

    r3, exe3 = build([])
    check("without RTCONFIG_HTTPS the stand-in builds", r3.returncode == 0 and not r3.stdout.strip(), r3.stdout.decode("utf-8", "replace"))
    if r3.returncode == 0:
        mk(cert, "router.example.net", "DNS:router.example.net")
        D = ask(exe3, "router.example.net")
        check("... and answers 0 for every name", D.get("router.example.net") == "0", D)
finally:
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
