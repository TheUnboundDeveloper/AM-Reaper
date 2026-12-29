#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Full-backup restore: the wipe of /jffs removes dot entries too, and follows nothing (2026-12-20, E-B1 + E-3).

WHY THIS EXISTS. The restore wiped /jffs with "rm -rf /jffs/*" before extracting the archive, and the shell's * does
not match a name that starts with a dot. Every dot entry of THIS router stayed - the SSH key-rotation mark in .ssh,
add-on state - while the archive ("tar -C /jffs .") brings every dot entry of the router it came from: the two mixed.
An archive made before the SSH rekey left this router's mark in place over the archive's old key (E-3). REAPER-RBK-WIPE
in httpd/web.c removes every entry in C, never through a link, leaves the mount point, and does not enter another
file system.

WHAT IT DOES. Takes the marked block out of web.c, points it at a scratch folder instead of /jffs, builds it for this
machine and runs it over a tree with dot files, dot folders, nested folders, a link to a folder OUTSIDE and a link to a
file outside. Then the E-3 case end to end: the router's /jffs has the rekey mark, the "old archive" has none; wipe +
extract = no mark. Pins the call site. Exit 0 pass, 1 fail, 77 skipped (no router tree, or no gcc).
"""
import os, shutil, subprocess, sys, tarfile, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "httpd", "web.c")):
    print("SKIP: no router source tree"); sys.exit(77)
if not shutil.which("gcc"):
    print("SKIP: no gcc"); sys.exit(77)
web = open(os.path.join(SRC, "httpd", "web.c"), encoding="utf-8", errors="replace").read()

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)

a, b = web.find("/* REAPER-RBK-WIPE: begin"), web.find("/* REAPER-RBK-WIPE: end */")
blk = web[a:b] if 0 <= a < b else ""
check("the marked block is in web.c", bool(blk))
check("the shell wipe is gone from the restore", 'system("rm -rf /jffs/*")' not in web)
i_seal = web.find("nvram_unset(RVIEW_SEAL_NV);\n\t\trbk_jffs_wipe();")
i_tar = web.find('r = system("tar -xzf " RBK_UPLOAD_JFFS " -C /jffs 2>/dev/null");', i_seal)
check("the restore calls the C wipe right before the extraction, after the seal is dropped", 0 < i_seal < i_tar < i_seal + 200)
check("the block opens directories with O_NOFOLLOW and reads entries without following links",
      "openat(dfd, name, O_RDONLY | O_DIRECTORY | O_NOFOLLOW)" in blk and 'open("/jffs", O_RDONLY | O_DIRECTORY | O_NOFOLLOW)' in blk
      and "fstatat(dfd, name, &st, AT_SYMLINK_NOFOLLOW)" in blk and "st.st_dev != dev" in blk)
check("the block names /jffs exactly twice (the lstat and the open of the mount point)", blk.count('"/jffs"') == 2, blk.count('"/jffs"'))
if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)

HARNESS = r'''
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <errno.h>
#include <fcntl.h>
#include <dirent.h>
#include <unistd.h>
#include <sys/stat.h>
static int nlog; static char last[512];
static void logmessage(const char *tag, const char *fmt, ...) { va_list ap; (void)tag; va_start(ap, fmt); vsnprintf(last, sizeof(last), fmt, ap); va_end(ap); nlog++; }
%(blk)s
int main(void) { int r = rbk_jffs_wipe(); printf("R=%%d\nLOG=%%d|%%s\n", r, nlog, last); return 0; }
'''
T = tempfile.mkdtemp(prefix="rbw_")
try:
    jffs = os.path.join(T, "jffs"); outside = os.path.join(T, "outside")
    os.makedirs(jffs); os.makedirs(outside)
    def put(p, text="x\n"):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w").write(text)
    put(os.path.join(outside, "keep.txt"), "must survive\n")
    put(os.path.join(outside, "sub", "deep.txt"), "must survive\n")
    put(os.path.join(jffs, "scripts", "services-start"))
    put(os.path.join(jffs, ".ssh", ".reaper_ecdsa_rekey"), "2\n")
    put(os.path.join(jffs, ".ssh", "dropbear_ecdsa_host_key"), "NEW KEY\n")
    put(os.path.join(jffs, ".hidden"))
    put(os.path.join(jffs, ".dotdir", ".inner", ".deeper", "f"))
    put(os.path.join(jffs, "reaper", "a", "b", "c", "d", "e.txt"))
    for i in range(300):
        put(os.path.join(jffs, "many", "f%03d" % i))
    os.symlink(outside, os.path.join(jffs, "link_to_dir"))
    os.symlink(os.path.join(outside, "keep.txt"), os.path.join(jffs, ".link_to_file"))
    os.symlink(outside, os.path.join(jffs, "reaper", "nested_link"))
    os.symlink("/nonexistent/target", os.path.join(jffs, "dangling"))

    c = os.path.join(T, "t.c")
    open(c, "w", encoding="utf-8").write(HARNESS % {"blk": blk.replace('"/jffs"', '"%s"' % jffs)})
    exe = os.path.join(T, "t")
    r = subprocess.run(["gcc", "-O1", "-Wall", "-Wextra", "-o", exe, c], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    check("the block builds for this machine with no warning", r.returncode == 0 and not r.stdout.strip(), r.stdout.decode("utf-8", "replace"))
    if r.returncode == 0:
        out = subprocess.run([exe], stdout=subprocess.PIPE).stdout.decode()
        res = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        check("the wipe reports success and logs nothing", res.get("R") == "0" and res.get("LOG", "").startswith("0|"), res)
        check("the mount point itself stays", os.path.isdir(jffs) and not os.path.islink(jffs))
        check("/jffs is empty: dot files, dot folders, nested folders and 300 files all gone", os.listdir(jffs) == [], os.listdir(jffs))
        check("nothing outside was touched through a link (to a folder, to a file, nested)",
              open(os.path.join(outside, "keep.txt")).read() == "must survive\n"
              and open(os.path.join(outside, "sub", "deep.txt")).read() == "must survive\n")

        # E-3 end to end: this router has the rekey mark; the archive (made before the rekey) has none
        put(os.path.join(jffs, ".ssh", ".reaper_ecdsa_rekey"), "2\n")
        put(os.path.join(jffs, ".ssh", "dropbear_ecdsa_host_key"), "THIS ROUTER'S NEW KEY\n")
        src = os.path.join(T, "old"); put(os.path.join(src, ".ssh", "dropbear_ecdsa_host_key"), "THE ARCHIVE'S OLD KEY\n")
        put(os.path.join(src, "scripts", "firewall-start"))
        arc = os.path.join(T, "old.tgz")
        with tarfile.open(arc, "w:gz") as tf:
            tf.add(src, arcname=".")
        out = subprocess.run([exe], stdout=subprocess.PIPE).stdout.decode()
        with tarfile.open(arc, "r:gz") as tf:
            tf.extractall(jffs)
        mark = os.path.join(jffs, ".ssh", ".reaper_ecdsa_rekey")
        check("E-3: after wipe + an old archive, no rekey mark is left - the old key will be replaced at the next start",
              not os.path.exists(mark) and open(os.path.join(jffs, ".ssh", "dropbear_ecdsa_host_key")).read() == "THE ARCHIVE'S OLD KEY\n",
              sorted(os.listdir(os.path.join(jffs, ".ssh"))))
        check("E-3: the archive's own files are what is there", sorted(os.listdir(jffs)) == [".ssh", "scripts"], sorted(os.listdir(jffs)))

        # a read-only folder inside: the wipe says it could not, and returns -1
        put(os.path.join(jffs, "ro", "f"))
        if os.geteuid() != 0:
            os.chmod(os.path.join(jffs, "ro"), 0o500)
            out = subprocess.run([exe], stdout=subprocess.PIPE).stdout.decode()
            res = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
            os.chmod(os.path.join(jffs, "ro"), 0o700)
            check("an entry that cannot be removed: -1 and one line naming the count",
                  res.get("R") == "-1" and res.get("LOG", "").startswith("1|full-backup restore: 1 entry of /jffs could not be removed"), res)
        else:
            print("note: running as root - the unremovable-entry case is not testable here")
finally:
    for root, dirs, files in os.walk(T):
        for d in dirs:
            try: os.chmod(os.path.join(root, d), 0o700)
            except OSError: pass
    shutil.rmtree(T, ignore_errors=True)

if fails:
    print("\n%d FAILED" % len(fails)); sys.exit(1)
print("\nall checks passed")
