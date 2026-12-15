#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The built image must stay installable from stock firmware that checks the board id (2026-12-07).

WHY. Stock firmware built with the upload board-id check (GT-BE98, GT-BE98 Pro, BQ16 Pro) looks for
"fdt_<the unit's board id>" in the uploaded image at start offsets 0..16383 only. The names sit in the boot image
list at the front of the file, about 210 bytes per device tree, alphabetical. The driver check of the published
v4.0.0 images found the last one at 14712: about seven more device trees and a unit on stock firmware would
refuse a Reaper image, with nothing in the build to say so. reaper_verify now runs check_boardid_window.py on
every built image (check "boardid-window").

WHAT IT DOES. Runs the real check_boardid_window.py on synthetic image heads: every board of the model inside the
window passes; one starting at 16384 fails and is named, one starting at 16383 passes; a missing board fails; a
prefix match counts exactly as in the closed check (and the Pro's names never stand in for the GT-BE98's own
list); little room left is a warning; an unknown model is "not judged"; and the layout of the real v4.0.0 image
list (26 names, last at 14712) passes for all eight models. Then checks reaper_verify.sh runs it on the image, for
the model being built, and fails the build on its failure. Needs no source tree and no image. Exit 0 pass, 1 fail.
"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "check_boardid_window.py")
VERIFY = os.path.join(HERE, "..", "reaper_verify.sh")
fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))


def image(entries, size=40000):
    """a file head with each (offset, name) written as the boot image list has it: the name, then a NUL"""
    b = bytearray(b"\xd0\x0d\xfe\xed" + b"\0" * (size - 4))
    for off, name in entries:
        s = b"fdt_" + name.encode() + b"\0"
        b[off:off + len(s)] = s
    return bytes(b)


td = tempfile.mkdtemp(prefix="bidwin-")


def run(data, model):
    p = os.path.join(td, "img.pkgtb")
    with open(p, "wb") as f:
        f.write(data)
    r = subprocess.run([sys.executable, SCRIPT, p, model], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


try:
    check("check_boardid_window.py is beside reaper_verify.sh", os.path.isfile(SCRIPT) and os.path.isfile(VERIFY))

    # the image list of the published v4.0.0 RT-BE96U image, as the driver check read it (names and offsets)
    REAL = [(9404, "BE12"), (9612, "BQ16_2556"), (9824, "BQ16_2556_2"), (10036, "BQ16_2566"), (10248, "BQ16_2566_2"),
            (10460, "BQ16_2566_3"), (10672, "BT12_255"), (10884, "BT12_256"), (11096, "GT-BE19000"),
            (11308, "GT-BE19000AI"), (11524, "GT-BE19000AI2"), (11740, "GT-BE96"), (11948, "GT-BE96_AI"),
            (12160, "GT-BE96_AI2"), (12372, "GT-BE96_ICP"), (12584, "GT-BE98"), (12792, "GT-BE98_BCM"),
            (13004, "GT-BE98_ICP"), (13216, "GT-BE98PRO"), (13428, "GT-BE98PRO_BCM"), (13644, "GT-BE98PRO_ICP"),
            (13860, "RT-BE86U"), (14072, "RT-BE86U_2666"), (14288, "RT-BE88U"), (14500, "RT-BE96U"),
            (14712, "RT-BE96U_B0"), (300, "uboot"), (500, "968880REF")]
    real = image(REAL)
    want = {"RT-BE96U": 2, "RT-BE86U": 2, "RT-BE88U": 1, "GT-BE98_PRO": 3, "GT-BE98": 3, "GT-BE19000": 1, "BQ16": 5, "BQ16_PRO": 5}
    for m, n in want.items():
        rc, out = run(real, m)
        check("v4.0.0 layout, %s: %d board id(s) inside the window" % (m, n), rc == 0 and out.startswith("%d board id(s) of %s " % (n, m)), (rc, out))
    rc, out = run(real, "RT-BE96U")
    check("...the summary names the last start offset and the bytes to spare (14712 -> 1671)", "last at 14712, 1671 bytes to spare" in out, out)
    rc, out = run(real, "GT-BE98")
    check("...the GT-BE98's list is its own three boards, not the Pro's", "(GT-BE98, GT-BE98_BCM, GT-BE98_ICP;" in out, out)
    rc, out = run(real, "GT-BE19000")
    check("...the GT-BE19000's list leaves out the GT-BE19000AI boards (another product)", "(GT-BE19000;" in out, out)

    # the edge of the window: start offset 16383 is tried, 16384 is not
    rc, out = run(image([(14000, "RT-BE96U"), (16383, "RT-BE96U_B0")]), "RT-BE96U")
    check("a name starting at 16383 is still found (exit 3: no room left is a warning)", rc == 3 and "last at 16383, 0 bytes to spare" in out, (rc, out))
    rc, out = run(image([(14000, "RT-BE96U"), (16384, "RT-BE96U_B0")]), "RT-BE96U")
    check("a name starting at 16384 fails, and is named", rc == 1 and "RT-BE96U_B0 at 16384" in out and "RT-BE96U at" not in out, (rc, out))
    rc, out = run(image([(14000, "RT-BE96U"), (30000, "RT-BE96U_B0")]), "RT-BE96U")
    check("...so does one far beyond it", rc == 1 and "RT-BE96U_B0 at 30000" in out, (rc, out))
    # 26 names today; each further device tree moves the last one by about 212 bytes
    grown = [(o + 8 * 212 if o > 9000 else o, n) for o, n in REAL]
    rc, out = run(image(grown), "RT-BE96U")
    check("eight more device trees ahead of it push the RT-BE96U B0 name out: the build fails", rc == 1 and "RT-BE96U_B0 at 16408" in out, (rc, out))
    rc, out = run(image(grown), "GT-BE98")
    check("...while a model whose names sit earlier still passes (each image is judged for its own model)", rc == 0, (rc, out))
    grown6 = [(o + 6 * 212 if o > 9000 else o, n) for o, n in REAL]
    rc, out = run(image(grown6), "RT-BE96U")
    check("six more: still inside, with a warning that fewer than two more fit", rc == 3 and "fewer than two more device trees fit" in out, (rc, out))

    # missing boards
    rc, out = run(image([(9000, "GT-BE98PRO"), (9300, "RT-BE96U")]), "GT-BE98")
    check("an image that names only the Pro's device tree does not count as carrying the GT-BE98's", rc == 1 and "no device tree of GT-BE98" in out, (rc, out))
    rc, out = run(image([(9000, "RT-BE88U")]), "RT-BE96U")
    check("an image without the model's own device tree fails", rc == 1 and "no device tree of RT-BE96U" in out, (rc, out))
    # the closed check matches a prefix: fdt_GT-BE98 is found where fdt_GT-BE98_BCM starts, if that comes first
    rc, out = run(image([(9000, "GT-BE98_BCM"), (20000, "GT-BE98")]), "GT-BE98")
    check("a prefix match counts, as in the closed check (the unit's name is found inside a longer one)", rc == 0 and "last at 9000" in out, (rc, out))
    rc, out = run(real, "RT-AX88U")
    check("a model with no board list is not judged (exit 3), never passed", rc == 3 and "not judged" in out, (rc, out))
    r = subprocess.run([sys.executable, SCRIPT, os.path.join(td, "absent.pkgtb"), "RT-BE96U"], capture_output=True, text=True)
    check("an unreadable image is an error, not a pass", r.returncode == 2, (r.returncode, r.stdout))

    # reaper_verify.sh runs it
    with open(VERIFY, encoding="utf-8") as f:
        v = "\n".join(l for l in f.read().split("\n") if not l.lstrip().startswith("#"))
    check("reaper_verify.sh runs the check on the built image, for the model being built",
          'python3 "$_cbw" "$IMAGE" "$MODEL"' in v and '_cbw="$(dirname "${BASH_SOURCE[0]}")/check_boardid_window.py"' in v)
    i = v.find('python3 "$_cbw"')
    blk = v[i:i + 900]
    check("...a board outside the window FAILS the build; 'not judged' and 'little room' only warn",
          'pass "boardid-window"' in blk and 'fail "boardid-window"' in blk and 'warn "boardid-window"' in blk
          and blk.find('0) pass') < blk.find('3) warn') < blk.find('*)') < blk.find('fail "boardid-window"'), blk)
    check("...and it runs before the summary line", 0 < i < v.find('echo "reaper_verify: $PASSN pass'))
finally:
    import shutil
    shutil.rmtree(td, ignore_errors=True)

if fails:
    print("\n%d FAILED:" % len(fails))
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("\nall checks passed")
sys.exit(0)
