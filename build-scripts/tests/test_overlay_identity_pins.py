#!/usr/bin/env python3
"""check_overlays.py rule (6): identity pins (review 2026-11-30 F-2, built 2026-12-08, owner: "regression or fault
prevention").

An overlay file accepted on identity grounds - a closed object, a bootloader file, target.mak's build flags - used to
pass with ANY content, so a stale regeneration could swap a driver blob or drop a flag (the GT-BE98 Pro branch still
carries FW_CHK_BOARDID=n) and the gate said "identity only". Now overlays/identity-pins.txt pins each such file's
content (git's blob ids for a binary, the sha256 of the changed lines for text, the modes), and --repin is the only way
to move a pin; it prints every change for review.

Checks: the real overlays pass with the committed pins; doctored copies fail for each kind of drift - a binary with
another blob id, a changed target.mak flag, a mode change, an identity file nobody pinned, a pinned file that left the
overlay, a missing pin file; --repin writes pins that make the doctored copy pass and names the change.
Needs only the lean repo (no router tree). Exit 0 pass, 1 fail.
"""
import os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LEAN = os.path.dirname(os.path.dirname(HERE))
GATE = os.path.join(LEAN, "build-scripts", "ci", "check_overlays.py")
OV = os.path.join(LEAN, "overlays")
PY = sys.executable

fails = []
def check(name, cond, detail=""):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond: fails.append(name + (" - " + str(detail)[:400] if detail else ""))

def run(d, *args):
    r = subprocess.run([PY, GATE] + list(args[:1]) + [d] + list(args[1:]), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

def gate(d, *models):
    r = subprocess.run([PY, GATE, d] + list(models), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

rc, out = gate(OV)
check("the real overlays pass with the committed pins", rc == 0 and "overlay shape gate: pass" in out, out[-600:])
pins = open(os.path.join(OV, "identity-pins.txt"), encoding="utf-8").read()
check("the pins cover the four models that carry identity files inline, and (since 2026-12-20) the banner images",
      all(("%s\t" % m) in pins for m in ("RT-BE86U", "RT-BE88U", "GT-BE98_PRO", "RT-BE92U"))
      and "_REAPER_Header.webp\tblob " in pins and "release/src-rt/target.mak" in pins
      and "u-boot-2019.07/drivers/net/bcmbca/Makefile\tlines " in pins)
# REAPER-OVL-BUILDOUT (review 2026-12-20 G-B3, BA8 2026-12-21): the build output the RT-BE88U and GT-BE98 Pro overlays
# carried is gone, and no pin names it
check("no overlay and no pin carries build output (pktrunner.o, bcmmcast.o, generate_bundle_itb, airiq, bdmf links)",
      not any(x in pins for x in ("pktrunner.o", "bcmmcast.o", "generate_bundle_itb", "/airiq/", "bdmf_"))
      and not any(x in open(os.path.join(OV, "%s.patch" % m), encoding="utf-8", errors="replace").read()
                  for m in ("RT-BE88U", "GT-BE98_PRO") for x in ("pktrunner.o", "generate_bundle_itb", "/airiq/prebuilt/", "bdmf_")))

work = tempfile.mkdtemp(prefix="ovpins_")
try:
    def fresh():
        d = os.path.join(work, "ov"); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        for f in os.listdir(OV):
            if f.endswith(".patch") or f == "identity-pins.txt":
                shutil.copy(os.path.join(OV, f), d)
        return d
    def edit(d, model, fn):
        p = os.path.join(d, "%s.patch" % model); t = open(p, encoding="utf-8", errors="replace").read()
        t2 = fn(t); assert t2 != t, "doctoring changed nothing"
        open(p, "w", encoding="utf-8", newline="\n").write(t2)

    d = fresh()
    edit(d, "RT-BE88U", lambda t: re.sub(r"(RT-BE88U_REAPER_Header\.webp\nnew file mode 100755\nindex [0-9a-f]+\.\.)([0-9a-f])", lambda m: m.group(1) + ("1" if m.group(2) != "1" else "2"), t, count=1))
    rc, out = gate(d, "RT-BE88U")
    check("a pinned binary with another blob id fails (identity content CHANGED, with both ids)",
          rc == 1 and "RT-BE88U_REAPER_Header.webp: identity content CHANGED from its pin" in out and "was blob " in out, out[-500:])

    d = fresh()
    edit(d, "GT-BE98_PRO", lambda t: t.replace("BWDPI=n DUMP_OOPS_MSG=n", "BWDPI=y DUMP_OOPS_MSG=n", 1))
    rc, out = gate(d, "GT-BE98_PRO")
    check("a flipped build flag in target.mak fails", rc == 1 and "release/src-rt/target.mak: identity content CHANGED" in out, out[-500:])

    d = fresh()
    edit(d, "RT-BE88U", lambda t: t.replace("RT-BE88U_REAPER_Header.webp\nnew file mode 100755", "RT-BE88U_REAPER_Header.webp\nnew file mode 100644", 1))
    rc, out = gate(d, "RT-BE88U")
    check("a changed file mode fails (a mode the banner rule allows: only the pin sees it)",
          rc == 1 and "RT-BE88U_REAPER_Header.webp: identity content CHANGED" in out, out[-500:])

    d = fresh()
    extra = ("diff --git a/release/src/router/rc/prebuild/RT-BE88U/evil.o b/release/src/router/rc/prebuild/RT-BE88U/evil.o\n"
             "new file mode 100644\nindex 0000000000000000000000000000000000000000..1111111111111111111111111111111111111111\n"
             "GIT binary patch\nliteral 1\nIcmZpX000310RR91\n\nliteral 0\nHcmV?d00001\n\n")
    edit(d, "RT-BE88U", lambda t: t.rstrip("\n") + "\n" + extra)
    rc, out = gate(d, "RT-BE88U")
    check("a new identity file nobody pinned fails", rc == 1 and "evil.o: identity file not pinned" in out, out[-500:])

    d = fresh()
    def drop_uboot(t):
        blocks = re.split(r"(?m)^(?=diff --git )", t)
        return "".join(b for b in blocks if "drivers/net/bcmbca/Makefile" not in b.split("\n", 1)[0])
    edit(d, "RT-BE86U", drop_uboot)
    rc, out = gate(d, "RT-BE86U")
    check("a pinned file that left the overlay fails (a model difference vanished)",
          rc == 1 and "bcmbca/Makefile: pinned identity file is no longer in the RT-BE86U overlay" in out, out[-500:])

    # REAPER-OVL-BUILDOUT: each kind of build output is refused by name, before any identity rule could accept it
    P = "release/src-rt-5.04behnd.4916/"
    def binblock(path):
        return ("diff --git a/%s b/%s\nindex 1111111111111111111111111111111111111111..2222222222222222222222222222222222222222\n"
                "GIT binary patch\nliteral 1\nIcmZpX000310RR91\n\nliteral 1\nIcmZpX000310RR91\n\n" % (path, path))
    cases = [
        ("pktrunner.o (a link output)", binblock(P + "bcmdrivers/broadcom/char/pktrunner/impl2/pktrunner.o"), "pktrunner_dep.o"),
        ("an airiq binary (built on no model)",
         binblock(P + "bcmdrivers/broadcom/net/wl/impl103/main/components/apps/airiq/prebuilt/arm-glibc/airiq_service"), "RTCONFIG_AIRIQ"),
        ("an object compiled from open source (a mode change of bcmmcast.o)",
         "diff --git a/{0} b/{0}\nold mode 100644\nnew mode 100755\n".format(P + "bcmdrivers/opensource/char/mcast/impl1/bcmmcast.o"),
         "compiled from the open source"),
        ("the bootloader bundle script",
         "diff --git a/{0} b/{0}\nindex 1111111..2222222 100755\n--- a/{0}\n+++ b/{0}\n@@ -1 +1 @@\n-a\n+b\n".format(
             P + "bootloaders/build/work/generate_bundle_itb"), "generate_bundle_itb_base"),
        ("a bdmf header link turned into a regular file",
         "diff --git a/{0} b/{0}\ndeleted file mode 120000\nindex 1111111..0000000\n--- a/{0}\n+++ /dev/null\n@@ -1 +0,0 @@\n-x\n"
         "\\ No newline at end of file\n".format(P + "rdp/projects/BCM6813/target/bdmf/framework/bdmf_interface.h"), "symbolic link"),
    ]
    for name, block, why in cases:
        d = fresh()
        edit(d, "RT-BE88U", lambda t, b=block: t.rstrip("\n") + "\n" + b)
        rc, out = gate(d, "RT-BE88U")
        check("build output is refused: " + name, rc == 1 and "build output, not model identity" in out and why in out, out[-600:])

    d = fresh(); os.unlink(os.path.join(d, "identity-pins.txt"))
    rc, out = gate(d, "RT-BE86U", "GT-BE98")
    # 2026-12-20 (REAPER-OVL-PINIMG): banner images are pinned, so EVERY model has pinned files now - the GT-BE98,
    # which passed here with no pin file while images were left out, fails like the others
    check("no pin file: every model fails (each has at least its banner images to pin)",
          rc == 1 and "RT-BE86U: 1 problem" in out and "GT-BE98: 1 problem" in out and out.count("identity-pins.txt is missing") == 2
          and "GT-BE98: OK" not in out, out[-500:])

    d = fresh()
    edit(d, "GT-BE98_PRO", lambda t: t.replace("BWDPI=n DUMP_OOPS_MSG=n", "BWDPI=y DUMP_OOPS_MSG=n", 1))
    r = subprocess.run([PY, GATE, "--repin", d, "GT-BE98_PRO"], capture_output=True, text=True)
    rc2, out2 = gate(d, "GT-BE98_PRO")
    p2 = open(os.path.join(d, "identity-pins.txt"), encoding="utf-8").read()
    check("--repin names the change, rewrites only that model's pin, and the gate passes again",
          r.returncode == 0 and "CHANGED  GT-BE98_PRO release/src-rt/target.mak" in r.stdout and "1 change(s)" in r.stdout
          and rc2 == 0 and [l for l in p2.splitlines() if l.startswith("RT-BE88U\t")] == [l for l in pins.splitlines() if l.startswith("RT-BE88U\t")],
          r.stdout[-500:] + out2[-300:])
finally:
    shutil.rmtree(work, ignore_errors=True)

if fails:
    print("FAILED %d check(s):" % len(fails))
    for f in fails: print("  - " + f)
    sys.exit(1)
print("all checks passed: overlay identity content is pinned, and every kind of drift fails the gate")
