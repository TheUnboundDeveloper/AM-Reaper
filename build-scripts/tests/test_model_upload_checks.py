#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GT-BE98 / GT-BE98 Pro firmware-upload checks on, RT-BE86U reserved memory 64M (2026-12-07).

WHY. The per-model driver check of the published v4.0.0 images found two differences from stock that the owner
asked to close:
- Stock GT-BE98 (3006.102.39448) and GT-BE98 Pro (39442) build with FW_CHK_BOARDID (the upload is refused unless
  "fdt_<board id>" is in the image head; the bootloader's rescue page does the same) and DOWNGRADE_CHECK. Ours had
  neither on the GT-BE98 and only the downgrade check on the Pro: its overlay set FW_CHK_BOARDID=n in July 2026,
  when a local build could not link the bootloader's call (the definition is in the model's own closed tftp.o,
  which the published GT-BE98 and GT-BE98 Pro bootloaders carry in full).
- Stock RT-BE86U 39444 passes cma=64M; the tree passed 48M (as stock 39436). The RT-BE86U also loads the shared
  jumbo-frame packet-buffer module, whose buffers are about four times the size of its own.

WHAT IT CHECKS. target.mak: the GT-BE98 resolves FW_CHK_BOARDID=y and DOWNGRADE_CHECK=y; the GT-BE98 Pro block
has both and its overlay no longer turns the board-id check off; the RT-BE96U does not gain the board-id check.
The GT-BE98 platform archive carries the three closed objects the flags need (router check_pkgtb_boardid,
check_asus_downgrade_flag, bootloader check_pkgtb_boardid), and the tree carries the GT-BE98 Pro's router ones.
bcmbca-dtsetup.c: the RT-BE86U block sets cma=64M and no longer 48M.
Exit 0 pass, 1 fail, 77 skipped (no router tree - argv[1] or REAPER_ROUTER_SRC = .../release/src/router).
"""
import os, re, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
LEAN = os.path.abspath(os.path.join(HERE, "..", ".."))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isdir(SRC):
    print("SKIP: no router source tree (argv[1] or REAPER_ROUTER_SRC = .../release/src/router)")
    sys.exit(77)
REL = os.path.abspath(os.path.join(SRC, "..", ".."))           # .../release
TMAK = os.path.join(REL, "src-rt", "target.mak")
DTS = os.path.join(REL, "src-rt-5.04behnd.4916", "bootloaders", "u-boot-2019.07", "arch", "arm",
                   "mach-bcmbca", "bcmbca-dtsetup.c")
OVL = os.path.join(LEAN, "overlays")
fails = []


def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name + (" - " + str(detail)[:300] if detail else ""))


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def model_tokens(text, model):
    """NAME=value tokens of `export MODEL :=` / `+=` lines (continuations joined), last value wins"""
    joined = re.sub(r"\\\n", " ", text)
    vals = {}
    for line in joined.split("\n"):
        m = re.match(r"export\s+(\S+)\s*(\+?:?=)\s*(.*)$", line)
        if not m or m.group(1) != model:
            continue
        for tok in re.findall(r'([A-Z0-9_]+)=("[^"]*"|\S*)', m.group(3)):
            vals[tok[0]] = tok[1]
    return vals


try:
    tm = read(TMAK)
    be98 = model_tokens(tm, "GT-BE98")
    pro = model_tokens(tm, "GT-BE98_PRO")
    be96 = model_tokens(tm, "RT-BE96U")
    check("GT-BE98: FW_CHK_BOARDID=y", be98.get("FW_CHK_BOARDID") == "y", be98.get("FW_CHK_BOARDID"))
    check("GT-BE98: DOWNGRADE_CHECK=y", be98.get("DOWNGRADE_CHECK") == "y", be98.get("DOWNGRADE_CHECK"))
    check("GT-BE98: block still its own (BUILD_NAME)", be98.get("BUILD_NAME") == '"GT-BE98"', be98.get("BUILD_NAME"))
    check("GT-BE98 Pro block: FW_CHK_BOARDID=y", pro.get("FW_CHK_BOARDID") == "y", pro.get("FW_CHK_BOARDID"))
    check("GT-BE98 Pro block: DOWNGRADE_CHECK=y", pro.get("DOWNGRADE_CHECK") == "y", pro.get("DOWNGRADE_CHECK"))
    check("RT-BE96U does not gain the board-id check", "FW_CHK_BOARDID" not in be96, be96.get("FW_CHK_BOARDID"))

    ov = read(os.path.join(OVL, "GT-BE98_PRO.patch"))
    plus = [l for l in ov.split("\n") if l.startswith("+") and "FW_CHK_BOARDID" in l]
    check("GT-BE98 Pro overlay: no added line turns FW_CHK_BOARDID off",
          plus and not any("FW_CHK_BOARDID=n" in l for l in plus), plus)
    check("GT-BE98 Pro overlay: its GOOGLE_ASST=n decision is kept",
          any("GOOGLE_ASST=n" in l for l in plus), plus)
    for m in ("RT-BE86U", "RT-BE88U", "GT-BE98", "GT-BE19000", "BQ16", "BQ16_PRO"):
        o = read(os.path.join(OVL, m + ".patch"))
        check("%s overlay does not touch the upload-check flags" % m,
              not any(l[:1] in "+-" and re.search(r"FW_CHK_BOARDID=|export GT-BE98 \+= FW_CHK", l)
                      for l in o.split("\n") if not l.startswith(("+++", "---"))))

    # closed objects the flags call into
    def has(path, sym):
        with open(path, "rb") as f:
            return sym in f.read()
    sp = os.path.join(SRC, "shared", "prebuild", "GT-BE98_PRO", "private.o")
    hp = os.path.join(SRC, "httpd", "prebuild", "GT-BE98_PRO", "web_hook.o")
    check("GT-BE98 Pro private.o defines check_pkgtb_boardid", os.path.isfile(sp) and has(sp, b"check_pkgtb_boardid"))
    check("GT-BE98 Pro web_hook.o defines check_asus_downgrade_flag",
          os.path.isfile(hp) and has(hp, b"check_asus_downgrade_flag"))
    want = {
        "release/src/router/shared/prebuild/GT-BE98/private.o": b"check_pkgtb_boardid",
        "release/src/router/httpd/prebuild/GT-BE98/web_hook.o": b"check_asus_downgrade_flag",
        "release/src-rt-5.04behnd.4916/bootloaders/obj.gt-be98/net/tftp.o": b"check_pkgtb_boardid",
    }
    found = {}
    with tarfile.open(os.path.join(OVL, "GT-BE98-platform.tar.gz"), "r:gz") as tf:
        for mem in tf:
            if mem.name in want and mem.isfile():
                found[mem.name] = want[mem.name] in tf.extractfile(mem).read()
    for k in want:
        check("GT-BE98 platform archive: %s carries %s" % (k.rsplit("/", 3)[-3] + "/" + k.rsplit("/", 1)[-1],
                                                           want[k].decode()), found.get(k) is True, found.get(k))

    ds = read(DTS)
    m = re.search(r"#ifdef RTBE86U\n(.*?)#endif", ds, re.S)
    blk = m.group(1) if m else ""
    check("bcmbca-dtsetup.c has the RT-BE86U block", bool(m))
    check("RT-BE86U: bootargs_append set to cma=64M", 'env_set("bootargs_append","cma=64M")' in blk, blk[:200])
    check("RT-BE86U: no cma=48M left", "48M" not in re.sub(r"/\*.*?\*/", "", blk, flags=re.S), blk[:200])
    m95 = re.search(r"#ifdef RTBE95U\n(.*?)#endif", ds, re.S)
    check("other models' cma lines unchanged (BQ16 168M, RT-BE95U 64M)",
          'env_set("bootargs_append","cma=168M")' in ds and bool(m95)
          and 'env_set("bootargs_append","cma=64M")' in m95.group(1))
except Exception as e:  # a crash is a failure, not a pass
    check("test ran to the end", False, repr(e))

print("\n%d failure(s)" % len(fails))
for f in fails:
    print("  " + f)
sys.exit(1 if fails else 0)
