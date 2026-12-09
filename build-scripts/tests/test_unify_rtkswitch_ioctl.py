#!/usr/bin/env python3
"""Unified tree: the Realtek switch command form on the models built with their older driver object (2026-11-15).

WHY. The 3006.102.10 source sends every /dev/rtkswitch command in an encoded form,
_IOC(_IOC_NONE, 'R', n & 0xff, n >> 8), which the rtl8372 driver of that drop decodes. GT-BE98 and GT-BE19000 are
built here with the rtl8372 driver object of their own, older GPL drop, and that driver takes the plain command
number - the 3006.102.8 line's source calls ioctl(fd, val, p). With the encoded form no switch command got through
on those two models: the 2.5G WAN port's VLAN was not programmed, and port link, speed, counters and the port
address table read nothing. The build option of the compatibility layer (RTCONFIG_REAPER_LEGACY_BLOBS, set for the
four older-object models only) now selects the plain form, as ASUS's own header already does for other models with
an older driver.

WHAT IT DOES. Pins the header branch and its place, compiles the header's block on the host both ways, and checks
that every switch ioctl in the open code goes through the macro. Exit 0 pass, 1 fail, 77 skipped (no router tree, or
a tree without the compatibility layer)."""
import os, re, shutil, subprocess, sys, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
H = os.path.join(SRC, "shared", "shared.h") if SRC else ""
if not H or not os.path.isfile(H):
    print("SKIP: no router source tree (argv[1] / REAPER_ROUTER_SRC)"); sys.exit(77)
rd = lambda p: open(p, encoding="utf-8", errors="surrogateescape").read()
if "RTCONFIG_REAPER_LEGACY_BLOBS" not in rd(os.path.join(SRC, "rc", "Makefile")) + rd(os.path.join(SRC, "shared", "Makefile")) + rd(H):
    print("SKIP: this tree has no compatibility layer (not the unified tree)"); sys.exit(77)
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:500] if detail != "" else ""))

h = rd(H)
m = re.search(r"#include <sys/ioctl\.h>\n(#if defined\(WIFI7_SDK_20241007\).*?\n#define RTKSWITCH_IOCTL\(n\)\t_IOC\(_IOC_NONE, RTKSWITCH_IOC_MAGIC, \(n\) & 0xff, \(\(n\) >> 8\) & 0x3fff\)\n#endif\n)", h, re.S)
check("shared.h: the switch command block is found", m is not None)
blk = m.group(1) if m else ""
order = [blk.find("#if defined(WIFI7_SDK_20241007)"), blk.find("#elif defined(RTCONFIG_REAPER_LEGACY_BLOBS)"), blk.find("#else\n#define RTKSWITCH_IOC_MAGIC")]
check("shared.h: the older-object branch sits between ASUS's plain branch and the encoded form", 0 <= order[0] < order[1] < order[2], order)
check("shared.h: that branch is the plain number", re.search(r"#elif defined\(RTCONFIG_REAPER_LEGACY_BLOBS\)\n(/\*.*?\*/\n)?#define RTKSWITCH_IOCTL\(n\)\tn\n#else\n", blk, re.S) is not None)
check("shared.h: three definitions, one per branch", blk.count("#define RTKSWITCH_IOCTL(n)") == 3)

CC = shutil.which("gcc") or shutil.which("cc")
if CC and blk:
    with tempfile.TemporaryDirectory() as td:
        c = os.path.join(td, "t.c")
        open(c, "w").write("#include <stdio.h>\n#include <sys/ioctl.h>\n" + blk +
                           'int main(void){ printf("%lu %lu %lu %lu\\n", (unsigned long)RTKSWITCH_IOCTL(0), (unsigned long)RTKSWITCH_IOCTL(4), (unsigned long)RTKSWITCH_IOCTL(48), (unsigned long)RTKSWITCH_IOCTL(771)); return 0; }\n')
        out = {}
        for tag, flags in (("new", []), ("old", ["-DRTCONFIG_REAPER_LEGACY_BLOBS"])):
            exe = os.path.join(td, tag)
            r = subprocess.run([CC, "-Wall"] + flags + ["-o", exe, c], capture_output=True, text=True)
            out[tag] = subprocess.run([exe], capture_output=True, text=True).stdout.split() if r.returncode == 0 else [r.stderr[-300:]]
        check("older-object models: the plain command numbers, as the 3006.102.8 line sends them", out["old"] == ["0", "4", "48", "771"], out["old"])
        enc = lambda n: str((ord("R") << 8) | (n & 0xff) | (((n >> 8) & 0x3fff) << 16))
        check("every other model: the encoded form, unchanged", out["new"] == [enc(0), enc(4), enc(48), enc(771)], out["new"])
        check("the two forms differ for every command (so the branch matters)", all(a != b for a, b in zip(out["old"], out["new"])))
else:
    print("note: no host C compiler - the block was not compiled")

r = rd(os.path.join(SRC, "shared", "sysdeps", "broadcom", "rtkswitch.c"))
calls = re.findall(r"ioctl\(fd, ([^,]+),", r)
check("rtkswitch.c: every switch ioctl goes through the macro", len(calls) >= 10 and all(c.startswith("RTKSWITCH_IOCTL(") for c in calls), [c for c in calls if not c.startswith("RTKSWITCH_IOCTL(")])

if fails:
    print("\n%d check(s) failed:" % len(fails))
    for x in fails: print("  " + x)
    sys.exit(1)
print("\nall checks passed")
