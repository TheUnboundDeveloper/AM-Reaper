#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The web server's ETag hash in-process (REAPER-ETAG-INPROC, review 2026-12-20 P-17 / A-P1; T2 EB5, 2026-12-21).

WHY THIS EXISTS. Every static file the web server sends - pre-login files and 304 answers too - had its ETag from
`md5sum <file> | cut -b-32` in a shell: about 2 ms and three process starts per file. get_file_md5() (httpd/web.c) now
hashes with OpenSSL's MD5 in the server's own process and keeps the answer for a file whose device, inode, size and
times have not changed. The text must stay exactly what md5sum printed, or every ETag a browser holds changes once.
WHAT IT DOES. Compiles the function (between REAPER-ETAG-INPROC-BEGIN / -END) on the host against libcrypto and checks:
the 32 lowercase hex characters equal md5sum's for files of 0, 1, 16,383, 16,384, 16,385 and 200,000 bytes; a second
call answers the same; a file rewritten (same name, new size or time) is hashed again; the return codes stay: a missing
file and a name outside the path characters -2, a folder or a buffer under 33 bytes -3; no shell is left in it.
Exit 0 pass, 1 fail, 77 skipped (no router tree, no compiler or no libcrypto on the host).
"""
import hashlib, os, shutil, subprocess, sys, tempfile, time

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
W = os.path.join(SRC, "httpd", "web.c")
if not SRC or not os.path.isfile(W):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host compiler"); sys.exit(77)
w = open(W, encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(name)
a = w.find("/* REAPER-ETAG-INPROC-BEGIN"); b = w.find("/* REAPER-ETAG-INPROC-END */")
check("the block is marked", 0 < a < b)
body = w[a:b]
check("no shell or md5sum is left in get_file_md5", "popen(" not in body and "md5sum %s" not in body and "EVP_md5()" in body)
T = tempfile.mkdtemp(prefix="etag_")
try:
    c = os.path.join(T, "e.c")
    open(c, "w").write(r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/stat.h>
#include <openssl/evp.h>
#define _dprintf(...) do {} while (0)
static int f_exists(const char *p) { struct stat st; return stat(p, &st) == 0; }
''' + body + r'''
int main(int argc, char **argv)
{
	char out[64] = "";
	int len = argc > 2 ? atoi(argv[2]) : 33, i, rc = 0;
	for (i = 0; i < (argc > 3 ? atoi(argv[3]) : 1); i++)
		rc = get_file_md5(argv[1], out, len);
	printf("%d %s\n", rc, out);
	return 0;
}
''')
    exe = os.path.join(T, "e")
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-o", exe, c, "-lcrypto"], capture_output=True, text=True)
    if r.returncode != 0 and ("openssl/evp.h" in r.stderr or "-lcrypto" in r.stderr or "cannot find" in r.stderr):
        print("note: no libcrypto development files on the host - the hash checks are skipped (%s)" % r.stderr.strip().split("\n")[0][:120])
    else:
        check("compiles on the host (-Wall -Wextra -Werror, -lcrypto)", r.returncode == 0, r.stderr[-500:])
        if r.returncode == 0:
            def call(path, ln=33, times=1):
                o = subprocess.run([exe, path, str(ln), str(times)], capture_output=True, text=True).stdout.split()
                return (int(o[0]), o[1] if len(o) > 1 else "")
            for size in (0, 1, 16383, 16384, 16385, 200000):
                f = os.path.join(T, "f%d.js" % size)
                open(f, "wb").write(os.urandom(size))
                want = hashlib.md5(open(f, "rb").read()).hexdigest()
                rc, got = call(f)
                check("%d bytes: the same 32 lowercase hex characters md5sum prints" % size, rc == 0 and got == want, (rc, got, want))
            f = os.path.join(T, "f1.js")
            rc, got = call(f, times=3)
            check("asked three times in one process: the same answer (the cache)", rc == 0 and got == hashlib.md5(open(f, "rb").read()).hexdigest())
            open(f, "wb").write(b"changed content")
            os.utime(f, (time.time() + 5, time.time() + 5))
            rc, got = call(f)
            check("a rewritten file is hashed again", rc == 0 and got == hashlib.md5(b"changed content").hexdigest(), got)
            check("a missing file: -2", call(os.path.join(T, "none.js"))[0] == -2)
            sp = os.path.join(T, "has space.js"); open(sp, "w").write("x")
            check("a name outside the path characters: -2, as the shell form refused it", call(sp)[0] == -2)
            check("a folder: -3", call(T)[0] == -3)
            check("a buffer under 33 bytes: -3", call(os.path.join(T, "f1.js"), ln=32)[0] == -3)
finally:
    shutil.rmtree(T, ignore_errors=True)
if fails:
    print("FAILED %d check(s)" % len(fails)); sys.exit(1)
print("all checks passed: the ETag text is md5sum's, from the server's own process")
