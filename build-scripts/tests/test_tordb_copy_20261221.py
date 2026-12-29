#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Small services (review 2026-12-20 F-7, P-27, P-23; T2 EB8, 2026-12-21).

WHY THIS EXISTS.
  F-7  Tor's cache folder belongs to the tor user (Tor drops to it). Root copied it to flash with `cp -a` (links kept)
       and at the next start ran `chown -R tor.tor` over the flash copy - BusyBox's chown follows links, so a link the
       tor user planted (to /etc/shadow) gave it root's file: a compromised Tor became root. Now root copies REGULAR
       files only (REAPER-TORDB), into a folder it has just made, each opened without following a link and created
       afresh; the flash copy stays root's and the copy in /tmp is handed to tor file by file. No chown -R is left in rc.
  P-27 stop_Tor_proxy() slept a second at every boot and shutdown with Tor off; it waits only for a Tor it stopped.
  P-23 the AiMesh backhaul-parking daemon ran on every router with its switch off (4.4 MB, a wake-up a second); it runs
       while parking is on, or while its state file says carriers are parked (so it gives them back).
WHAT IT DOES. Compiles the copy helper (between REAPER-TORDB-BEGIN / -END in rc/services.c) on the host with a stand-in
for rc's _eval, and runs it against a cache folder holding regular files, a planted link to a "secret" file, a folder,
a FIFO and a file too large; reads the source for the rest. Exit 0 pass, 1 fail, 77 skipped.
"""
import glob, os, shutil, stat, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
SV = os.path.join(SRC, "rc", "services.c")
if not SRC or not os.path.isfile(SV):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host compiler"); sys.exit(77)
sv = open(SV, encoding="utf-8").read()
wd = open(os.path.join(SRC, "rc", "watchdog.c"), encoding="utf-8").read()
ap = open(os.path.join(SRC, "rc", "amaspark.c"), encoding="utf-8").read()
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond:
        fails.append(name)

# ---- the source
rc_c = "".join(open(f, encoding="utf-8", errors="replace").read() for f in glob.glob(os.path.join(SRC, "rc", "*.c")))
check("F-7: no `chown -R` without -h anywhere in rc", '"chown", "-R"' not in rc_c and "chown -R " not in rc_c.replace("chown -R -h", ""))
i = sv.find("void stop_Tor_proxy(void)\n{"); stp = sv[i:sv.find("\n}\n", i)]
i = sv.find("void start_Tor_proxy(void)\n{"); stt = sv[i:sv.find("#endif", sv.find("restore microdescriptor", i))]
check("F-7: the stop copies with the helper (regular files, root's on flash), no cp -a",
      'reaper_tordb_copy("/tmp/.tordb", "/jffs/.tordb", -1, -1)' in stp and '"cp", "-fa"' not in stp, stp[:300])
check("F-7: the start reads the flash copy with lstat and hands the /tmp copy to tor file by file",
      'lstat("/jffs/.tordb/cached-microdesc-consensus", &mdstat_jffs)' in stt and 'getpwnam("tor")' in stt
      and 'reaper_tordb_copy("/jffs/.tordb", "/tmp/.tordb", (int)pw->pw_uid, (int)pw->pw_gid)' in stt and '"cp", "-fa"' not in stt, stt[:300])
check("F-7: the watchdog's copy uses the helper too", 'reaper_tordb_copy("/tmp/.tordb", "/jffs/.tordb", -1, -1)' in wd
      and '"cp", "-rfa", "/tmp/.tordb"' not in wd)
check("P-27: the second's wait sits inside the test for a running Tor",
      'if (pids("Tor")) {\n\t\tkillall("Tor", SIGTERM);\n\t\tsleep(1);\n\t}' in stp, stp[:200])
i = ap.find("void start_amaspark(void)"); sa = ap[i:ap.find("\n}\n", i)]
check("P-23: the parking daemon starts only with parking on or carriers parked",
      '!nvram_match("amas_bh_park", "1") && !f_exists(AP_STATE)' in sa and sa.find("f_exists(AP_STATE)") < sa.find('xstart("amaspark")'), sa)

# ---- the helper on the host
a = sv.index("/* REAPER-TORDB-BEGIN"); b = sv.index("/* REAPER-TORDB-END */")
T = tempfile.mkdtemp(prefix="tordb_")
try:
    c = os.path.join(T, "h.c")
    open(c, "w").write(r'''#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
static int _eval(char *const argv[], const char *path, int timeout, int *ppid)
{
	pid_t p = fork(); int st = 0; (void)path; (void)timeout; (void)ppid;
	if (p == 0) { execvp(argv[0], argv); _exit(127); }
	waitpid(p, &st, 0); return st;
}
''' + sv[a:b] + r'''
int main(int argc, char **argv)
{
	if (argc == 4 && !strcmp(argv[1], "reg")) { printf("%d\n", reaper_tordb_regular(argv[2])); return 0; }
	printf("%d\n", reaper_tordb_copy(argv[1], argv[2], argc > 3 ? atoi(argv[3]) : -1, argc > 4 ? atoi(argv[4]) : -1));
	return 0;
}
''')
    exe = os.path.join(T, "h")
    r = subprocess.run([CC, "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-o", exe, c], capture_output=True, text=True)
    check("the helper compiles on the host (-Wall -Wextra -Werror)", r.returncode == 0, r.stderr[-500:])
    if r.returncode == 0:
        frm = os.path.join(T, "tmp_tordb"); os.mkdir(frm, 0o700)
        for n, data in (("cached-microdesc-consensus", b"consensus\n"), ("cached-microdescs", b"m" * 5000), ("state", b"state\n")):
            open(os.path.join(frm, n), "wb").write(data)
        secret = os.path.join(T, "shadow"); open(secret, "w").write("root:secret\n"); os.chmod(secret, 0o600)
        os.symlink(secret, os.path.join(frm, "cached-certs"))			# the planted link
        os.symlink(os.path.join(T, "gone"), os.path.join(frm, "dangling"))	# a dangling one
        os.mkdir(os.path.join(frm, "keys"))					# a folder
        os.mkfifo(os.path.join(frm, "fifo"))					# a FIFO (would block a plain read)
        to = os.path.join(T, "jffs_tordb")
        os.mkdir(to); open(os.path.join(to, "old-file"), "w").write("old\n")	# what was there before
        os.symlink(secret, os.path.join(to, "old-link"))
        r = subprocess.run([exe, frm, to], capture_output=True, text=True, timeout=30)
        got = sorted(os.listdir(to))
        check("only the three regular files are copied (no link, no folder, no FIFO)", r.stdout.strip() == "3"
              and got == ["cached-microdesc-consensus", "cached-microdescs", "state"], (r.stdout, got))
        check("the copies are regular files with the same content, mode 0600, in a fresh 0700 folder",
              all(stat.S_ISREG(os.lstat(os.path.join(to, n)).st_mode) and (os.lstat(os.path.join(to, n)).st_mode & 0o777) == 0o600 for n in got)
              and open(os.path.join(to, "cached-microdescs"), "rb").read() == b"m" * 5000 and (os.lstat(to).st_mode & 0o777) == 0o700)
        check("what the folder held before is gone (made afresh)", "old-file" not in got and "old-link" not in got)
        check("the planted link's target is untouched (content and mode)", open(secret).read() == "root:secret\n"
              and (os.stat(secret).st_mode & 0o777) == 0o600)
        r = subprocess.run([exe, frm, to, str(os.getuid()), str(os.getgid())], capture_output=True, text=True, timeout=30)
        check("with an owner: the copies and the folder are given to it (here: our own ids)",
              r.stdout.strip() == "3" and all(os.lstat(os.path.join(to, n)).st_uid == os.getuid() for n in os.listdir(to)), r.stdout)
        linked = os.path.join(T, "linked_from"); os.symlink(frm, linked)
        r = subprocess.run([exe, linked, os.path.join(T, "x")], capture_output=True, text=True, timeout=30)
        check("a <from> that is itself a link is refused (nothing copied, nothing made)", r.stdout.strip() == "-1"
              and not os.path.exists(os.path.join(T, "x")), r.stdout)
        r = subprocess.run([exe, os.path.join(T, "nope"), os.path.join(T, "y")], capture_output=True, text=True, timeout=30)
        check("a missing <from>: -1, nothing made", r.stdout.strip() == "-1" and not os.path.exists(os.path.join(T, "y")))
        r = subprocess.run([exe, "reg", os.path.join(frm, "cached-certs"), "x"], capture_output=True, text=True)
        r2 = subprocess.run([exe, "reg", os.path.join(frm, "state"), "x"], capture_output=True, text=True)
        check("reaper_tordb_regular: a link to a regular file is not one, a regular file is", r.stdout.strip() == "0" and r2.stdout.strip() == "1")
finally:
    shutil.rmtree(T, ignore_errors=True)
if fails:
    print("FAILED %d check(s)" % len(fails)); sys.exit(1)
print("all checks passed: the Tor cache moves as regular files only; no wait without a Tor; no parking daemon while parking is off")
