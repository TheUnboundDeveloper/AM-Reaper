#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Time Machine disk setting (tm_device_name) is one folder name - REAPER-TM-NAME (ASUS releases of 2026-11-17, B7).

WHY. tm_device_name names the mounted partition Time Machine backs up to: ONE folder under /tmp/mnt. ASUS's closed
input check list gained the key in stock 102_39444; Reaper's open gate (libwebapi/webapi.c) did not have it. In
rc/timemachine.c start_timemachine() the value went through sprintf() into a 100-byte log line and, as part of the
mount path, into two 80-byte buffers; the path is also written into the file server's configuration. A long value
overflowed the stack of rc, a value with a '/' or ".." pointed the share outside /tmp/mnt.
WHAT IT CHECKS.
  1. webapi.c: the key is on reaper_one_line[] (no control character) and the folder-name rule is applied to it.
  2. timemachine.c: the rule is checked before the first use of the value, no sprintf() is left in
     start_timemachine(), the buffers hold the longest allowed path.
  3. Both REAL rule functions, extracted and compiled on the host: plain names pass (blanks, an apostrophe, UTF-8),
     a '/' anywhere, "." and "..", 256 bytes and (rc side) a control character are refused; 255 bytes pass and the
     longest path built from them fits PATH_MAX.
Exit 0 pass, 1 fail, 77 skipped (no router source tree or no host compiler).
"""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
W = os.path.join(SRC, "libwebapi/webapi.c"); T = os.path.join(SRC, "rc/timemachine.c")
if not SRC or not os.path.isfile(W) or not os.path.isfile(T):
    print("SKIP: no router source tree"); sys.exit(77)
CC = shutil.which("gcc") or shutil.which("cc")
if not CC:
    print("SKIP: no host C compiler"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:600] if detail else ""))
def read(p): return open(p, encoding="utf-8", errors="surrogateescape").read()
def func(text, head):
    """the function that starts with `head`, up to its closing brace in column 0"""
    i = text.find(head); j = text.find("\n}\n", i)
    return text[i:j + 3] if i >= 0 and j > i else ""

w = read(W); t = read(T)
m = re.search(r"reaper_one_line\[\] = \{(.*?)NULL", w, re.S)
check("webapi.c: tm_device_name is on reaper_one_line[]", bool(m) and '"tm_device_name"' in m.group(1))
gate = func(w, "int reaper_validate_apply_input_value(char *name, char *value)")
check("webapi.c: the folder-name rule is applied to tm_device_name in the gate",
      'strcmp(name, "tm_device_name") == 0 && !reaper_mntname_ok(value)' in gate)
wfn = func(w, "static int reaper_mntname_ok(const char *s)")
check("webapi.c: reaper_mntname_ok() found, once", bool(wfn) and w.count("static int reaper_mntname_ok(") == 1)

st = func(t, "int start_timemachine()")
check("timemachine.c: start_timemachine() found", bool(st))
code = re.sub(r"/\*.*?\*/", "", st, flags=re.S); code = "\n".join(l.split("//")[0] for l in code.split("\n"))
check("timemachine.c: no sprintf() left in start_timemachine()", not re.search(r"(?<![a-z])sprintf\(", code), re.findall(r".*(?<![a-z])sprintf\(.*", code))
i_chk = code.find('reaper_tm_name_ok(nvram_safe_get("tm_device_name"))'); i_use = code.find("find_mountpoint(")
check("timemachine.c: the name is checked before its first use", 0 <= i_chk < i_use, (i_chk, i_use))
check("timemachine.c: a refused name stops the start", bool(re.search(
      r'if \(!reaper_tm_name_ok\(nvram_safe_get\("tm_device_name"\)\)\) \{[^}]*return -1;', code)))
check("timemachine.c: the path buffers are PATH_MAX", "char cnid_path[PATH_MAX];" in code and "char backup_path[PATH_MAX];" in code)
tfn = func(t, "static int reaper_tm_name_ok(const char *s)")
check("timemachine.c: reaper_tm_name_ok() found, once", bool(tfn) and t.count("static int reaper_tm_name_ok(") == 1)

if wfn and tfn:
    prog = r'''
#include <stdio.h>
#include <string.h>
#include <limits.h>
''' + wfn + tfn + r'''
int main(void) {
  char n255[256], n256[257], path[PATH_MAX]; int len;
  memset(n255, 'a', 255); n255[255] = 0; memset(n256, 'a', 256); n256[256] = 0;
  const char *good[] = {"sda1", "My Disk", "John's Backup", "Sicherung-\xc3\xa4", "a.b", "..x", "x..", n255};
  const char *bad[] = {"a/b", "/etc", "../../etc", "x/", ".", "..", n256};
  int g = 0, b = 0, i;
  for (i = 0; i < 8; i++) if (reaper_mntname_ok(good[i]) && reaper_tm_name_ok(good[i])) g++;
  for (i = 0; i < 7; i++) if (!reaper_mntname_ok(bad[i]) && !reaper_tm_name_ok(bad[i])) b++;
  printf("good=%d bad=%d\n", g, b);
  printf("page_empty=%d rc_empty=%d\n", reaper_mntname_ok(""), reaper_tm_name_ok(""));
  printf("rc_ctl=%d%d%d\n", reaper_tm_name_ok("a\nb"), reaper_tm_name_ok("a\x7f"), reaper_tm_name_ok("\x01"));
  len = snprintf(path, sizeof(path), "/tmp/mnt/%s/%s", n255, "CNID");
  printf("longest=%d fits=%d\n", len, len > 0 && (size_t)len < sizeof(path));
  return 0;
}
'''
    td = tempfile.mkdtemp(prefix="tmname_")
    c = os.path.join(td, "t.c"); exe = os.path.join(td, "t")
    open(c, "w").write(prog)
    r = subprocess.run([CC, "-O1", "-Wall", "-Werror", "-o", exe, c], capture_output=True, text=True)
    check("both rule functions compile cleanly on the host (-Wall -Werror)", r.returncode == 0, r.stderr)
    if r.returncode == 0:
        out = subprocess.run([exe], capture_output=True, text=True).stdout
        check("plain folder names pass both rules (blank, apostrophe, UTF-8, dots inside, 255 bytes)", "good=8 " in out, out)
        check("a '/', \".\", \"..\" and 256 bytes are refused by both rules", "bad=7" in out, out)
        check("an empty name: the page rule says no, the rc rule leaves it to the caller", "page_empty=0 rc_empty=1" in out, out)
        check("rc refuses a control character (line break, DEL, 0x01)", "rc_ctl=000" in out, out)
        check("the longest path built from an allowed name fits PATH_MAX", "fits=1" in out, out)
    shutil.rmtree(td, ignore_errors=True)

print("\n%s: %d failure(s)" % ("FAIL" if fails else "PASS", len(fails)))
for f in fails: print("  - " + f)
sys.exit(1 if fails else 0)
