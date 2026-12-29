#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Two small fixes of 2026-12-28 (test image _r15).

WHAT IT PINS.
  QoS page text    "Trust DSCP marking" (RQOS_16) said low-priority (CS1) traffic goes to Q5. The code sends it to Q4,
                   the bulk class, since 2026-08. All 25 language packs now name Q4, and the classes the text names
                   are the classes of rc/qos.c's map. The comment above that map said a connection takes the class of
                   its first MARKED packet; it takes the class of its FIRST packet.
  nmbd log line    With "bind interfaces only = yes" nmbd skips an interface entry that holds an IPv6 address and
                   logged the skip at level 0: one line every five minutes on a router whose LAN has an IPv6 address.
                   Samba reaper-patches/0004 makes it a level 5 line, as the loopback skip beside it. The patch changes
                   that one line and nothing else, applies to the shipped source archive, and the Samba build stops
                   when the change is not in the source it compiles (no text in the image could show it: the message
                   itself is unchanged).

Exit 0 pass, 1 fail, 77 skipped (no router source tree).
"""
import glob, os, re, shutil, subprocess, sys, tarfile, tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REAPER_ROUTER_SRC", "")
if not SRC or not os.path.isfile(os.path.join(SRC, "www", "EN.dict")):
    print("SKIP: no router source tree"); sys.exit(77)
HERE = os.path.dirname(os.path.abspath(__file__))
fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name + ((" :: " + str(detail)[:400]) if detail and not cond else ""))
    if not cond: fails.append(name)
def rb(rel): return open(os.path.join(SRC, rel), "rb").read()

# ---- the QoS text
packs = sorted(p for p in glob.glob(os.path.join(SRC, "www", "*.dict")) if os.path.basename(p) != "temp.dict")
check("25 language packs", len(packs) == 25, len(packs))
bad = []
for p in packs:
    ls = [l for l in open(p, "rb").read().split(b"\n") if l.startswith(b"RQOS_16=")]
    if len(ls) != 1 or b"Q5" in ls[0] or ls[0].count(b"Q4") != 1 or b"CS1" not in ls[0]:
        bad.append(os.path.basename(p))
check("RQOS_16 in every pack: one line, CS1 with Q4, no Q5", not bad, bad)
en = [l for l in rb("www/EN.dict").split(b"\n") if l.startswith(b"RQOS_16=")][0].decode("utf-8")
check("EN: the four classes the text names", "EF/CS5+ to Q1, AF4x to Q2, AF3x to Q3, CS1 scavenger to Q4" in en, en)
qc = rb("rc/qos.c").decode("latin-1")
a = qc.index("dscp_map[] = {"); m = qc[a:qc.index("};", a)]
want = {"EF": 1, "CS5": 1, "AF41": 2, "AF42": 2, "AF43": 2, "AF31": 3, "AF32": 3, "AF33": 3, "CS1": 4}
got = dict((k, int(v)) for k, v in re.findall(r'\{ "([A-Z0-9]+)", (\d) \}', m))
check("the code's map is what the text says (EF, CS5 -> 1; AF4x -> 2; AF3x -> 3; CS1 -> 4)",
      all(got.get(k) == v for k, v in want.items()), got)
names = re.search(r'"qos_class_names", "([^"]+)"', rb("shared/defaults.c").decode("latin-1"))
check("class 4 of the shipped template is the bulk class", bool(names) and names.group(1).split(",")[3] == "Downloads",
      names and names.group(1))
check("the comment above the map: the class comes from the FIRST packet",
      "of its first marked packet" not in qc and "from its FIRST packet (gum bit set, no re-detection)" in qc)

# ---- the nmbd line
pd = os.path.join(SRC, "samba-4.15.13", "reaper-patches")
pf = os.path.join(pd, "0004-nmbd-null-ip-address-log-level.patch")
check("Samba: the patch file is there", os.path.isfile(pf))
OLD = '\t\t\t\tDEBUG(0,("queue_query_name: interface %d has NULL IP address !\\n", i));'
NEW = '\t\t\t\tDEBUG(5,("queue_query_name: interface %d has NULL IP address !\\n", i));'
if os.path.isfile(pf):
    pt = open(pf, "rb").read().decode("latin-1")
    body = pt[pt.index("\n--- a/"):]
    minus = [l[1:] for l in body.split("\n") if l.startswith("-") and not l.startswith("---")]
    plus = [l[1:] for l in body.split("\n") if l.startswith("+") and not l.startswith("+++")]
    check("Samba: one file, one line out, one line in", body.count("\n+++ b/") == 1 and
          "\n+++ b/source3/nmbd/nmbd_packets.c\n" in body and minus == [OLD] and plus == [NEW], (minus, plus))
    check("Samba: the patch is plain ASCII", all(ord(c) < 128 for c in pt))
    tgz = os.path.join(SRC, "samba-4.15.13", "reaper-src", "samba-4.15.13.tar.gz")
    if os.path.isfile(tgz) and shutil.which("patch"):
        with tarfile.open(tgz) as t:
            src = t.extractfile("samba-4.15.13/source3/nmbd/nmbd_packets.c").read()
        T = tempfile.mkdtemp(prefix="sf28_")
        try:
            os.makedirs(os.path.join(T, "source3", "nmbd"))
            f = os.path.join(T, "source3", "nmbd", "nmbd_packets.c")
            open(f, "wb").write(src)
            r = subprocess.run(["patch", "-p1", "--batch", "-i", pf], cwd=T, capture_output=True, text=True)
            out = open(f, "rb").read()
            check("Samba: the patch applies to the shipped source archive", r.returncode == 0, r.stdout + r.stderr)
            check("Samba: after it, that line alone differs", out == src.replace(OLD.encode(), NEW.encode()) and
                  src.count(OLD.encode()) == 1 and out != src)
            check("Samba: the loopback skip beside it is level 5 too (the level this line was moved to)",
                  b'DEBUG(5,("queue_query_name: ignoring loopback interface' in out)
        finally:
            shutil.rmtree(T, ignore_errors=True)
    else:
        print("info the source archive or patch(1) is not here: the apply check was not run")
br = rb("samba-4.15.13/build-reaper.sh").decode("latin-1")
g = "grep -q 'DEBUG(5,(\"queue_query_name: interface %d has NULL IP address' source3/nmbd/nmbd_packets.c ||"
check("Samba: the build stops when the change is not in the source, before the version is stamped",
      g in br and "exit 1; }" in br[br.index(g):br.index(g) + 400] and
      br.index(g) < br.index("SAMBA_VERSION_VENDOR_SUFFIX=Reaper-b/"))
check("Samba: every patch of the folder is applied by the build (a loop over the folder, hard stop)",
      'for p in "$PKGDIR"/reaper-patches/*.patch; do' in br and "would not apply - aborting" in br)

# ---- the markers of this image
mk = open(os.path.join(HERE, "..", "verify_markers.txt"), encoding="utf-8").read().split("\n")
check("markers: the new text is asked for and the old one refused",
      "www/EN.dict|CS1 scavenger to Q4|1" in mk and "www/EN.dict|!CS1 scavenger to Q5" in mk)

print("\n%d failed" % len(fails) if fails else "\nall passed")
sys.exit(1 if fails else 0)
